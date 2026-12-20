# Design

## Context

La personne porte aujourd'hui un téléphone et un email uniques (colonnes
`personne.telephone` / `personne.email`, index unique partiel sur le
téléphone), avec la classe `Personne`, `PersonneRepository`
(`obtenir_ou_creer`, `definir_coordonnees`, `telephone_utilise*`,
`TelephoneUtiliseError`) et deux formulaires web (« + Dossier »,
modification de dossier) qui exposent une zone par coordonnée. Voir
proposal.md — Why.

## Goals / Non-Goals

**Goals**
- Trois types de coordonnées en listes (téléphone, email, Instagram),
  uniques parmi toutes les personnes, au moins une par personne.
- Migration idempotente des données existantes.
- Saisie en lignes dynamiques (bouton « + », poubelle) dans les deux
  formulaires.

**Non-Goals**
- Historisation des coordonnées (pas de table d'audit).
- Validation fine du format des numéros / emails / comptes (texte libre non
  vide, comme aujourd'hui).
- Recherche de doublons par Instagram dans les KPI ou l'import initial
  (l'import reste limité à téléphone + email ; pas de colonne Instagram au
  classeur aujourd'hui).

## Decisions

### 1. Une table par type de coordonnée

```sql
CREATE TABLE IF NOT EXISTS personne_telephone (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    personne_id INTEGER NOT NULL REFERENCES personne(id),
    valeur TEXT NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS idx_personne_telephone_valeur
    ON personne_telephone(valeur) WHERE valeur != '';
-- idem : personne_email, personne_instagram
CREATE INDEX IF NOT EXISTS idx_personne_telephone_personne
    ON personne_telephone(personne_id);
-- idem : idx_personne_email_personne, idx_personne_instagram_personne
```

- *Pourquoi pas une table unique `coordonnee(personne_id, type, valeur)` ?*
  Trois tables rendent l'unicité par type déclarative (index unique SQLite),
  sans colonne discriminante à valider côté code ; les requêtes de filtre
  restent simples. Si un quatrième type apparaissait, une table générique
  deviendrait préférable — décision revisitée alors.
- La valeur vide `''` est exclue de l'index unique (lignes vides tolérées
  côté client, ignorées à l'enregistrement).

### 2. Migration : ajout des tables, copie, suppression des colonnes

Dans `connexion.py`, à l'ouverture de la base (même mécanisme
idempotent que les migrations existantes) :

1. créer les trois tables et leurs index si absentes ;
2. si les colonnes `personne.telephone` / `personne.email` existent encore,
   copier les valeurs non vides (INSERT OR IGNORE — l'index unique protège
   d'un doublon historique, la première personne rencontrée gagne) ;
3. supprimer les colonnes (recréation de `personne` sans elles, SQLite ≥
   3.35 `DROP COLUMN` possible).

La suppression des colonnes casse `TelephoneUtiliseError` sur la colonne :
c'est un changement voulu, couvert par les nouveaux contrôles du dépôt.

### 3. Repository : listes typées et unicité vérifiée en Python

- `Personne` expose `telephones`, `emails`, `instagram` (trois listes de
  `str`, triées par id d'insertion).
- `PersonneRepository` :
  - `definir_coordonnees(id, telephones, emails, instagram)` remplace
    l'ancien couple (téléphone, email) : valide la règle « au moins une »,
    l'unicité intra-personne, puis remplace l'intégralité des lignes des
    trois tables dans une transaction (`base.valider()` / `base.annuler()`) ;
  - `telephone_utilise` / `telephone_utilise_par_autre` deviennent
    `coordonnee_utilisee(type, valeur)` / `coordonnee_utilisee_par_autre(...)`
    avec `type ∈ TABLES_COORDONNEES = ("personne_telephone",
    "personne_email", "personne_instagram")` (tuple de liste blanche, même
    convention que `TABLES_REFERENTIELLES`) ;
  - `TelephoneUtiliseError` devient `CoordonneeUtiliseeError(type, valeur,
    personne)` — garde le comportement de message clair ; les autres
    exceptions (`ValeurObligatoireError`…) restent inchangées.
- `obtenir_ou_creer` accepte désormais trois listes de coordonnées
  (contrôle d'unicité pour les valeurs fournies) mais **n'impose pas** le
  minimum d'une coordonnée : l'import initial crée des personnes sans
  coordonnée (le classeur n'en porte pas) et les personnes historiques
  migrées peuvent en être dépourvues. La règle « au moins une coordonnée »
  est appliquée à la couche web (validation des formulaires « + Dossier »
  et modification de dossier) et par `definir_coordonnees`, qui refuse un
  remplacement par trois listes vides.

### 4. Formulaires : lignes dynamiques en HTML + JS léger (pas de HTMX)

Les lignes sont générées côté serveur (Jinja2) avec un préfixe de nommage
`telephone[]`, `email[]`, `instagram[]` (formulaire POST multi-valeurs) ;
le bouton « + » et la poubelle sont du JavaScript vanilla (~30 lignes,
fichier `coordonnees.js` servi statiquement, ou bloc `<script>` du gabarit
de base partagé par les deux formulaires) :

- « + » clone une ligne vide dans la liste du libellé cliqué ;
- 🗑️ retire la ligne (les listes restent affichables à zéro ligne ; la
  validation serveur refuse un ensemble vide) ;
- aucune requête serveur : le comportement reste fonctionnel sans JS
  complexe et sans dépendance nouvelle.

Cohérence avec la charte existante (mêmes classes CSS que les lignes de
saisie actuelles, icône poubelle déjà utilisée ailleurs dans l'interface).

### 5. Validation web

- `routes.py` lit `form.getlist("telephone[]")` etc., filtre les valeurs
  vides, et en cas d'erreur de dépôt réaffiche le formulaire avec les
  lignes saisies et le message sur la ligne en cause (index transmis dans
  le message d'erreur, ex. « téléphone 2 déjà utilisé par… »).
- Règle « au moins une coordonnée » appliquée à la création ET à la
  modification (hypothèse validée par la spec : une personne ne peut jamais
  se retrouver sans coordonnée).
- Personne existante du « + Dossier » : les lignes saisies remplacent ses
  coordonnées (choix retenu dans la spec, « Personne existante,
  coordonnées fournies »).

### 6. Filtres de la liste des dossiers

`filtre_telephone` / `filtre_email` passent d'une comparaison sur la
colonne à un EXISTS sur `personne_telephone` / `personne_email`. Pas de
filtre Instagram (non demandé).

## Risks / Trade-offs

- [Perte de l'index unique SQLite si une valeur vide était autorisée] →
  l'index partiel `WHERE valeur != ''` et le filtrage des vides côté Python
  couvrent les deux niveaux.
- [Base réelle avec deux personnes partageant le même email (aucune
  contrainte aujourd'hui)] → l'INSERT OR IGNORE de la migration garde la
  première personne ; les doublons restants sont listés par un contrôle
  après migration (log) plutôt que bloquer l'ouverture.
- [JS vanilla dupliqué entre deux gabarits] → un seul script partagé dans
  `base.html`, activé par la présence des listes.
- [`DROP COLUMN` impossible si SQLite < 3.35] → la recréation de la table
  `personne` est le chemin de repli ; vérifier la version embarquée au
  moment de l'implémentation.

## Migration Plan

1. Ouvrir une copie de la base réelle, vérifier la migration (données
   copiées, colonnes supprimées, ouverture suivante sans effet).
2. Lancer les suites de tests (`tests/test_bdd.py`, `tests/test_web.py`).
3. Repli : restaurer la sauvegarde de la base (skill sauvegarde-bdd).

## Open Questions

Aucune : la règle « au moins une coordonnée » à la modification a été
retenue comme prolongement naturel de la création (spécifiée dans le delta).
