# Proposal

## Why

Aujourd'hui une personne ne possède qu'un seul téléphone et une seule adresse
email (colonnes `personne.telephone` et `personne.email`). Cécile constate en
pratique qu'une même personne peut être joignable via plusieurs numéros,
plusieurs adresses email et plusieurs comptes Instagram, et que certains
contacts ne sont identifiables que par leur compte Instagram, leur numéro de téléphone ou leur adresse mail. Il faut donc
pouvoir rattacher à chaque personne une liste de coordonnées, chacune
demeurant unique d'une personne à l'autre pour préserver le dédoublonnage.

## What Changes

- **BREAKING** : les colonnes uniques `personne.telephone` et `personne.email`
  sont remplacées par trois tables de coordonnées, une par type :
  - `personne_telephone` (numéros de téléphone),
  - `personne_email` (adresses email),
  - `personne_instagram` (comptes Instagram).
- Chaque coordonnée (numéro de téléphone, adresse email, compte Instagram)
  est **unique parmi toutes les personnes** : une valeur ne peut être
  rattachée qu'à une seule personne (index unique partiel par table, valeur
  non vide).
- Une personne DOIT posséder **au moins une** coordonnée (téléphone OU email
  OU Instagram) : à défaut, sa création est refusée.
- Dans la fiche de la personne des formulaires « + Dossier » et
  « modification d'un dossier », chaque type de coordonnée est présenté sous
  forme d'une **liste de zones de saisie** :
  - une seule ligne à l'ouverture du formulaire pour une personne nouvelle ;
  - un bouton « + » à droite du libellé (« Téléphone », « Email »,
    « Instagram ») ajoute une ligne ;
  - une icône 🗑️ poubelle à gauche de chaque ligne supprime celle-ci ;
  - la modification se fait directement dans la zone de saisie.
- Les données existantes (`personne.telephone`, `personne.email`) sont
  migrées vers les nouvelles tables ; les colonnes sont ensuite supprimées
  du schéma courant (migration idempotente à l'ouverture de la base).
- La remontée automatique des informations d'une personne connue (formulaire
  « + Dossier ») affiche désormais toutes ses coordonnées, une ligne par
  valeur.
- Le filtre par téléphone et le filtre par email de la liste des dossiers
  portent sur les nouvelles tables.
- L'import initial et les règles d'unicité (`TelephoneUtiliseError`) sont
  adaptés aux trois types de coordonnées.

## Capabilities

### New Capabilities

_(aucune)_

### Modified Capabilities

- `contacts-dossiers` : la modélisation et la gestion des coordonnées de la
  personne passent d'un téléphone + un email uniques à des listes de
  téléphones, d'emails et de comptes Instagram, chacun unique parmi toutes
  les personnes, avec au moins une coordonnée obligatoire et une saisie en
  lignes dynamiques dans la fiche de la personne.

## Impact

- `src/clarke_kpi/bdd/connexion.py` : schéma (nouvelles tables, index uniques,
  suppression des colonnes), migration des données existantes.
- `src/clarke_kpi/bdd/modeles.py` : `Personne` (listes de coordonnées),
  `PersonneRepository` (lecture/écriture des listes, unicité par type,
  règle « au moins une coordonnée »), exceptions (`TelephoneUtiliseError`
  généralisée).
- `src/clarke_kpi/web/routes.py` : formulaires « + Dossier » et modification
  de dossier (listes dynamiques, validation, erreurs par ligne).
- `src/clarke_kpi/web/gabarits/nouveau_dossier.html`,
  `modifier_dossier.html` : blocs de saisie en lignes dynamiques (bouton « + »,
  poubelle), JavaScript léger côté client.
- `outils/import_initial.py` : alimentation des nouvelles tables.
- Filtres de la liste des dossiers (`filtre_telephone`, `filtre_email`).
- Tests : `tests/test_bdd.py`, `tests/test_web.py` (ou fichiers équivalents).
