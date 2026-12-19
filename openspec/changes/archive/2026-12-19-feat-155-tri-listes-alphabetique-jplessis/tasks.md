# Tasks

## 1. Tri dans le repository

- [x] 1.1 Ajouter dans `src/clarke_kpi/bdd/modeles.py` la fonction utilitaire de clé de tri : NFD, suppression des marques combinantes, `casefold()`.
- [x] 1.2 Dans `ReferentielRepository.lister()`, trier la liste retournée avec cette clé (branche prestation en couple : tri sur le libellé ; branche simple : tri sur le nom).

## 2. Tests

- [x] 2.1 `tests/test_bdd.py` : scénario casse (« Instagram » vs « bouche à oreille »).
- [x] 2.2 `tests/test_bdd.py` : scénario accents (« Échantillon » vs « Email »).
- [x] 2.3 `tests/test_bdd.py` : tri des couples prestation (nom puis détail) et affichage inchangé (accents conservés).

## 3. Vérification

- [x] 3.1 Lancer la suite complète : `.venv/bin/python -m unittest discover -s tests`.
- [x] 3.2 Vérifier le style : `.venv/bin/pycodestyle src/ tests/`.
- [x] 3.3 Test manuel : ouvrir « +Dossier », « Modifier le dossier » et « Modifier un événement » et constater l'ordre alphabétique insensible à la casse et aux accents.
