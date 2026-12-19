# Proposal

## Why

Les listes déroulantes présentées à l'utilisatrice sont triées par le tri binaire de SQLite (`ORDER BY nom`) : sensible à la casse et aux accents. Les valeurs comme « échantillon » ou « Instagram » n'apparaissent donc pas là où l'utilisatrice les attend, ce qui rend la saisie maladroite.

## What Changes

- Trier toutes les listes de choix présentées à l'utilisatrice par ordre alphabétique insensible à la casse et aux accents (diacritiques ignorés pour la comparaison, valeur d'origine affichée inchangée).
- Écrans concernés :
  - **Dossiers / +Dossier** (`nouveau_dossier.html`) : Statut, Prestation, Action du contact, Canal du contact, Provenance, Action de la photographe, Canal de réponse.
  - **Dossiers / Modifier le dossier** (`modifier_dossier.html`) : Statut, Prestation.
  - **Détails du dossier / Événements / Modifier un événement** (`saisie.html` réutilisé) : Action du contact, Canal du contact, Provenance, Action de la photographe, Canal de réponse.
- Point unique de correction : `ReferentielRepository.lister()` alimente toutes ces listes ; le tri est déplacé côté Python avec une clé de comparaison normalisée.

## Capabilities

### New Capabilities

- `tri-listes` : ordre de présentation des listes de choix (insensible à la casse et aux accents) sur tous les écrans de saisie et de modification.

### Modified Capabilities

- (aucune)

## Impact

- `src/clarke_kpi/bdd/modeles.py` : méthode `ReferentielRepository.lister()` (tri Python des deux branches, simple et prestation en couple « Nom — Détail »).
- Aucun changement de schéma, d'API ni de dépendance.
- Tests : `tests/test_bdd.py` (nouveaux cas de tri), vérification des gabarits existants.
