# Tasks : Fusion de dossiers

## 1. Spécification

- [ ] proposal.md, specs delta, design.md, tasks.md rédigés et validés.

## 2. Implémentation

- [ ] `DossierRepository.fusionner(_cible_id, _source_id)` : rattacher
      personnes + événements au dossier cible, puis supprimer le dossier
      source (une transaction).
- [ ] Route GET de sélection du dossier source (liste des autres
      dossiers) et gabarit associé.
- [ ] Gabarit de confirmation avec avertissement (suppression du dossier
      source).
- [ ] Route POST de fusion + redirection vers l'écran du dossier cible.
- [ ] Bouton « Fusionner » dans `dossier_detail.html`.

## 3. Tests

- [ ] Test de la fusion en base (repository) : personnes et événements
      déplacés, dossier source disparu.
- [ ] Test des routes (GET sélection, POST fusion) via le client de
      test.

## 4. Finalisation

- [ ] Documentation utilisateur et technique à jour.
- [ ] CHANGELOG.md + changelog.html.
- [ ] Archivage du change OpenSpec.
