# Tasks

## 1. Gabarit

- [ ] 1.1 `src/clarke_kpi/web/gabarits/modifier_dossier.html` : passer
  `defauts.statut_contact` comme défaut au macro `champ_select` pour le
  champ `statut_contact` (suppression de l'option « — »).

## 2. Routes

- [ ] 2.1 `src/clarke_kpi/web/routes.py`, `_valeurs_modification` :
  présenter `_defauts["statut_contact"]` (résolu par identité) quand la
  personne n'a pas de statut stocké ; une valeur stockée prime.
- [ ] 2.2 `src/clarke_kpi/web/routes.py`, `enregistrer_modification` :
  inclure `statut_contact` dans la passe de `_normaliser_defauts`
  (repli défensif du statut vide sur « prospect ») ; mettre à jour le
  commentaire et la docstring de `_normaliser_defauts`.

## 3. Tests

- [ ] 3.1 `tests/test_web.py` : la liste « Statut » de la modification
  d'un dossier ne propose plus d'option vide « — ».
- [ ] 3.2 `tests/test_web.py` : sans statut stocké, la liste sélectionne
  « prospect » (résolu par identité après renommage).
- [ ] 3.3 `tests/test_web.py` : avec un statut stocké (« client »), la
  liste sélectionne la valeur stockée.
- [ ] 3.4 `tests/test_web.py` : un POST forgé avec statut vide enregistre
  « prospect » ; le passage client définitif reste refusé.
- [ ] 3.5 Lancer la suite complète :
  `.venv/bin/python -m unittest discover -s tests`.

## 4. Documentation

- [ ] 4.1 `documentation/technique/valeurs-obligatoires.md` : retirer la
  sémantique « — = ne pas toucher au statut » sur la modification d'un
  dossier ; décrire le défaut « prospect ».
- [ ] 4.2 `documentation/utilisateur/` (écran du dossier) : mettre à jour
  la description de la liste « Statut » du formulaire de modification.
