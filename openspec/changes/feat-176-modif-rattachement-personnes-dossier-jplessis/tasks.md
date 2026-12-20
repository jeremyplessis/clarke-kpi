# Tasks

## 1. Base de données et migration

- [ ] 1.1 Ajouter la table `dossier_personne` (colonnes `dossier_id`,
  `personne_id`, `principale`, index unique `(dossier_id, personne_id)`,
  index partiel « au plus une principale par dossier ») au schéma de
  `src/clarke_kpi/bdd/connexion.py`. Vérifier : la base de test crée la
  table (`tests/test_bdd.py`).
- [ ] 1.2 Implémenter la migration idempotente : peupler
  `dossier_personne` depuis `dossier.personne_id` à l'ouverture si la
  table est vide de rattachements principaux, sans dupliquer.
  Vérifier : test de migration puis second démarrage sans changement
  (`tests/test_bdd.py`).

## 2. Repositories

- [ ] 2.1 `DossierRepository` : lister les personnes d'un dossier (avec
  l'indicateur de principale), détacher une personne (refus si
  principale, via exception dédiée), désigner la personne principale
  (mise à jour de `dossier_personne` **et** de `dossier.personne_id`
  dans la même transaction). Vérifier : tests unitaires
  `tests/test_bdd.py`.
- [ ] 2.2 `PersonneRepository` : rattacher une personne existante à un
  dossier (refus si déjà rattachée). Vérifier : test de refus de
  doublon de rattachement (`tests/test_bdd.py`).
- [ ] 2.3 Cartes et filtres : `lister_cartes()` affiche le contact
  principal (nom, repli téléphone → email → Instagram, statut) ; les
  filtres nom / téléphone / email / statut passent par toutes les
  personnes rattachées. Vérifier : tests de cartes et de filtres
  (`tests/test_bdd.py`).

## 3. Routes web

- [ ] 3.1 Routes d'ajout d'une personne au dossier
  (`GET/POST /dossier/<id>/personne/ajouter`) : champ nom avec
  remontée automatique, listes de coordonnées dynamiques, règles
  « au moins une coordonnée », unicité, refus de doublon de
  rattachement, vérification d'origine. Vérifier : tests
  `tests/test_web.py`.
- [ ] 3.2 Routes de détachement (`GET/POST …/personne/<pid>/detacher`)
  avec page de confirmation, refus du détachement du principal.
  Vérifier : tests `tests/test_web.py`.
- [ ] 3.3 Route de modification d'une personne rattachée
  (`GET/POST …/personne/<pid>/modifier`) : nom (anti-doublon par nom
  normalisé), coordonnées et statut, mêmes règles que le bloc personne
  de « + Dossier ». Vérifier : tests `tests/test_web.py`.
- [ ] 3.4 Route de désignation du contact principal
  (`POST …/personne/<pid>/principale`) avec vérification d'origine.
  Vérifier : test `tests/test_web.py`.
- [ ] 3.5 Alimentation de l'écran du dossier : section « Personnes du
  dossier » ; à l'ajout d'un événement depuis le dossier, la personne
  technique est le contact principal. Vérifier : tests
  `tests/test_web.py`.

## 4. Gabarits et style

- [ ] 4.1 `dossier_detail.html` : section « Personnes du dossier »
  (lignes cliquables, poubelle à gauche, badge « contact principale »,
  action « Définir comme contact principale » hors clic de ligne, lien
  « Ajouter une personne »). Vérifier : rendu manuel + tests.
- [ ] 4.2 Nouveau gabarit de formulaire (ajout et modification d'une
  personne du dossier) réutilisant le partiel de coordonnées
  `_coordonnees.html`, avec remontée automatique au nom. Vérifier :
  rendu manuel + tests.
- [ ] 4.3 Style : surlignage / curseur des lignes de personnes
  identiques aux lignes d'événements, badge et pastilles dans la
  palette de la charte. Vérifier : inspection manuelle.

## 5. Vérification globale

- [ ] 5.1 Lancer toutes les suites : `.venv/bin/python -m unittest
  discover -s tests` et `.venv/bin/pycodestyle src/ tests/`.
- [ ] 5.2 Test manuel : créer un dossier, y ajouter une seconde
  personne, la définir comme principale, vérifier la carte, détacher
  l'ancienne principale après changement, modifier une personne par
  clic sur sa ligne.
