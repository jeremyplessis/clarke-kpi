# Tasks

## 1. Formulaire d'ajout d'événement

- [ ] 1.1 Supprimer le bloc de pré-remplissage contextuel dans
  `page_saisie` (`src/kpi/web/routes.py`) : plus d'appel à
  `dernier_evenement_personne`, les listes « Canal du contact »,
  « Provenance » et « Canal de réponse » restent sur les valeurs
  posées par `_valeurs_formulaire_vierges` — vérifier en affichant la
  page que le code ne référence plus `SuiviRepository` pour le dernier
  événement
- [ ] 1.2 Réécrire `test_pre_remplissage_depuis_dernier_evenement`
  (`tests/test_web.py`) en test des valeurs par défaut : un dossier
  dont le dernier événement porte des canaux/provenance renseignés
  ouvre « Nouvel événement » sur « canal non défini » /
  « provenance non définie » / « canal non défini » — vérifier par
  `.venv/bin/python -m unittest tests.test_web`

## 2. Code mort et tests associés

- [ ] 2.1 Retirer `SuiviRepository.dernier_evenement_personne`
  (`src/kpi/bdd/modeles.py`) et ses deux tests
  (`tests/test_bdd.py`) — vérifier par
  `grep -r "dernier_evenement_personne" src/ tests/` qu'il ne reste
  aucune référence (hors `__pycache__`)
- [ ] 2.2 Lancer la suite complète
  `.venv/bin/python -m unittest discover -s tests` et
  `.venv/bin/pycodestyle src/ tests/` — les deux passent

## 3. Documentation

- [ ] 3.1 Mettre à jour `documentation/utilisateur/saisie-suivi.md`
  (et son double HTML `documentation/html/utilisateur/saisie-suivi.html`
  via `outils/generer_html.py`) : les listes démarrent sur les valeurs
  « non définies », plus de reprise du dernier événement — vérifier en
  relisant la page générée
