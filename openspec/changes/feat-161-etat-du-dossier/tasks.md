# Tasks

## 1. Règle d'état dans le repository

- [ ] 1.1 Adapter `DossierRepository.etat_affichage()` (`src/kpi/bdd/modeles.py`) : pour un dossier ouvert, retourner la dernière « Action du contact » (hors « - », par identité du catalogue obligatoire, et hors `NULL`) par ordre de saisie décroissant, avec repli « Demande » ; conserver la branche « motif de fermeture » et le repli hérité. Mettre à jour les docstrings. Vérifier : les tests `test_etat_affichage_*` adaptés en 1.2 passent.
- [ ] 1.2 Adapter les tests de `tests/test_bdd.py` (`test_etat_affichage_refus`, `test_etat_affichage_repli_herite`, `test_etat_affichage_dernier_marquant`, `test_etat_affichage_demande_par_defaut`) et ajouter les cas : action non marquante prise en compte (ex. « Réponse »), événements sans action du contact ignorés, repli « Demande ». Valeurs témoins calculées à la main et documentées dans les docstrings. Vérifier : `.venv/bin/python -m unittest tests.test_bdd` passe.
- [ ] 1.3 Supprimer la constante `ACTIONS_MARQUANTES` de `DossierRepository` et toute référence résiduelle à la notion d'événement marquant. Vérifier : `grep -rn "ACTIONS_MARQUANTES\|marquant" src/` ne retourne rien et la suite `tests.test_bdd` passe toujours.

## 2. Écran « Dossiers » et filtre « État »

- [ ] 2.1 Vérifier que l'état affiché sur les cartes (`lister_cartes`), la fiche dossier et l'écran de suppression reflète la nouvelle règle sans autre changement de code ; adapter si besoin les états attendus par les tests de `tests/test_web.py` (cartes de l'écran « Dossiers », fiche dossier, filtre avancé `filtre_etat`). Vérifier : `.venv/bin/python -m unittest tests.test_web` passe.
- [ ] 2.2 Tester manuellement sur l'écran « Dossiers » : un dossier ouvert dont le dernier événement porte « Réponse » affiche « Réponse » ; un dossier fermé affiche toujours son motif ; le filtre « État » retrouve un dossier par sa nouvelle valeur d'état. Vérifier : constat à l'écran avec `.venv/bin/kpi`.

## 3. Documentation

- [ ] 3.1 Mettre à jour la documentation technique (`documentation/technique/`) : règle de déduction de l'état d'un dossier (schéma/flux à jour, mention de l'ancienne notion d'événement marquant supprimée). Vérifier : la page documentée décrit la nouvelle règle.
- [ ] 3.2 Mettre à jour la documentation utilisateur (`documentation/utilisateur/`) : explication de l'indicateur d'état de la carte dossier avec exemples (Demande, Réponse, Relance, motif de fermeture). Vérifier : lecture de la page utilisateur par une utilisatrice non développeuse.

## Workflow follow-up

- Commit `docs(...)` de la spécification, puis commit `feat(...)` de l'implémentation (skill `redaction-commit`), tests complets, test manuel, archivage du change, CHANGELOG, push et MR : suivis par la skill `traiter-demande`, hors de cette liste.
