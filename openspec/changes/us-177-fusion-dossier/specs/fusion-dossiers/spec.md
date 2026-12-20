# Fusion de dossiers

## ADDED Requirements

### Requirement : Bouton « Fusionner » sur l'écran de détails d'un dossier

L'écran de détails d'un dossier DOIT afficher un bouton « Fusionner »
permettant de fusionner un autre dossier dans celui-ci, le dossier affiché
étant le dossier cible.

#### Scenario : Accès à la fusion depuis l'écran de détails

- **WHEN** l'utilisatrice ouvre l'écran de détails d'un dossier et clique
  sur le bouton « Fusionner »
- **THEN** un écran de sélection du dossier source s'affiche, laissant le
  choix parmi les autres dossiers existants.

### Requirement : Sélection du dossier source et confirmation

Le système DOIT présenter la liste des autres dossiers comme sources
possibles, et DEMANDER une confirmation explicite avant toute écriture.

#### Scenario : Sélection puis confirmation

- **WHEN** l'utilisatrice choisit un dossier source dans la liste puis
  confirme
- **THEN** la fusion est exécutée : les personnes et les événements du
  dossier source sont rattachés au dossier cible, et le dossier source est
  supprimé.

#### Scenario : Fusion

- **GIVEN** un dossier cible C et un dossier source S
- **WHEN** la fusion est confirmée
- **THEN** les personnes et les événements rattachés à S portent
  désormais `dossier_id = C.id`, et S n'existe plus.
