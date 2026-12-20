# Tasks : Fusion de dossiers

## 1. Spécification

- [x] proposal.md, specs delta, design.md, tasks.md rédigés et validés.

## 2. Implémentation

- [x] `DossierRepository.fusionner(_cible_id, _source_id)` : rattacher
      événements au dossier cible, transférer les rattachements
      `dossier_personne`, puis supprimer le dossier source (une
      transaction).
- [x] Route GET de sélection du dossier source (liste des autres
      dossiers) et gabarit associé.
- [x] Gabarit de confirmation avec avertissement (suppression du dossier
      source).
- [x] Route POST de fusion + redirection vers l'écran du dossier cible.
- [x] Bouton « Fusionner » dans `dossier_detail.html`.

## 3. Tests

- [x] Test de la fusion en base (repository) : personnes et événements
      déplacés, dossier source disparu.
- [x] Test des routes (GET sélection, POST fusion) via le client de
      test.

## 4. Finalisation

- [x] Documentation utilisateur et technique à jour.
- [ ] CHANGELOG.md + changelog.html.
- [ ] Archivage du change OpenSpec.
