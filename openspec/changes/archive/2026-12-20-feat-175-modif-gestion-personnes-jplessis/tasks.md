# Tasks

## 1. Schéma et migration (bdd)

- [x] 1.1 Ajouter les tables `personne_telephone`, `personne_email`,
  `personne_instagram` et leurs index (unicité globale par valeur non vide,
  index sur `personne_id`) dans le `SCHEMA` de
  `src/clarke_kpi/bdd/connexion.py`. Vérifier :
  `tests/test_bdd.py` — ouverture d'une base vierge crée les trois tables.
- [x] 1.2 Implémenter la migration idempotente : copie des valeurs non
  vides de `personne.telephone` / `personne.email` vers les nouvelles
  tables, puis suppression des colonnes. Vérifier : test d'ouverture d'une
  base « ancien format » (valeurs copiées, colonnes absentes, seconde
  ouverture sans duplication).

## 2. Dépôt (modeles.py)

- [x] 2.1 Adapter la classe `Personne` (listes `telephones`, `emails`,
  `instagram`) et la lecture dans `PersonneRepository.obtenir` /
  `lister_actives`. Vérifier : test de lecture d'une personne avec
  plusieurs coordonnées de chaque type.
- [x] 2.2 Remplacer `definir_coordonnees` par la version à trois listes :
  règle « au moins une coordonnée », unicité intra-personne, remplacement
  transactionnel (`valider`/`annuler`). Vérifier : tests
  `CoordonneeObligatoireError` (aucune coordonnée) et remplacement
  complet des coordonnées.
- [x] 2.3 Généraliser `telephone_utilise*` en `coordonnee_utilisee*` avec
  la liste blanche `TABLES_COORDONNEES`, et remplacer
  `TelephoneUtiliseError` par `CoordonneeUtiliseeError`. Vérifier : tests
  de doublon pour chacun des trois types, y compris via une autre personne.

## 3. Interface web (routes + gabarits)

- [x] 3.1 Ajouter le script partagé de lignes dynamiques (bouton « + » à
  droite du libellé, poubelle 🗑️ à gauche de chaque ligne) dans
  `base.html`, actif sur les listes de coordonnées. Vérifier : test manuel
  — ajout et suppression de lignes dans les deux formulaires.
- [x] 3.2 Mettre à jour le formulaire « + Dossier »
  (`nouveau_dossier.html`, `routes.py`) : listes de coordonnées, remontée
  automatique multi-lignes d'une personne connue, validation « au moins une
  coordonnée », remplacement des coordonnées d'une personne existante,
  erreurs par ligne. Vérifier : `tests/test_web.py` (création avec
  plusieurs coordonnées, doublon refusé, personne sans coordonnée refusée,
  réaffichage des lignes après erreur).
- [x] 3.3 Mettre à jour le formulaire de modification de dossier
  (`modifier_dossier.html`, `routes.py`) : listes pré-remplies, unicités,
  refus si toutes les coordonnées supprimées. Vérifier : `tests/test_web.py`
  (pré-remplissage, coordonnée déjà utilisée, suppression totale refusée).
- [x] 3.4 Porter les filtres `filtre_telephone` / `filtre_email` sur les
  nouvelles tables. Vérifier : test de filtrage sur un second numéro /
  une adresse secondaire.

## 4. Import initial et vérification globale

- [x] 4.1 Vérifier l'import initial face aux nouvelles tables : le
  classeur ne porte aucune coordonnée (téléphone, email, Instagram), les
  personnes importées sont créées sans coordonnée via le dépôt — aucune
  adaptation nécessaire, la règle « au moins une coordonnée » ne s'applique
  qu'à la couche web. Vérifier : `tests/test_import_excel.py` passe.
- [x] 4.2 Lancer toutes les suites : `.venv/bin/python -m unittest discover
  -s tests` et `.venv/bin/pycodestyle src/ tests/`. Vérifier : zéro échec
  (hors échec préexistant `test_version`, présent avant le change), aucun
  avertissement de style nouveau.
- [x] 4.3 Migration sur une copie de la base réelle : coordonnées copiées,
  unicité respectée, application utilisable. Vérifier : ouverture de la
  copie avec `--base`, contrôle des personnes migrées.

## Workflow follow-up

- Test manuel de l'utilisatrice (scénario proposé à l'étape 3.5 du
  workflow).
- Documentation utilisateur (`documentation/utilisateur/`) et technique
  (`documentation/technique/`) à mettre à jour avant le commit
  d'implémentation.
- Commit de la spécification (type `docs`), puis archivage du change,
  `openspec validate --specs --strict`, `CHANGELOG.md` et commit final —
  selon le workflow traiter-demande.
