# Spécification du lancement de l'application

## Purpose

Le lanceur `Clarke-KPI.command` démarre l'application quoi qu'il arrive : premier
lancement sur une machine neuve, déplacement du dossier du projet, réseau
absent, dépôt distant injoignable. Il s'appuie sur uv pour préparer
l'environnement virtuel `.venv` (création, mise à jour, réparation), ce qui
rend le déplacement du dossier transparent pour l'utilisatrice.

## Requirements

### Requirement: Le lanceur s'appuie sur uv

Le lanceur `Clarke-KPI.command` MUST s'appuyer sur uv pour obtenir et
maintenir l'environnement virtuel `.venv` : `uv sync` (dépendances
d'exécution uniquement) crée, met à jour ou répare l'environnement à
chaque lancement, et la mise à jour du code (`git fetch` borné +
`git pull --ff-only`, ré-exécution du script,
`CLARKE_KPI_SANS_MISE_A_JOUR=1`) MUST précéder la synchronisation.

#### Scenario: Premier lancement (pas de .venv)

- **WHEN** `Clarke-KPI.command` est lancé et `.venv` n'existe pas
- **THEN** `uv sync` est exécuté, l'environnement est créé, l'application démarre

#### Scenario: Lancement avec tout à jour

- **WHEN** le code est à jour et l'environnement est synchronisé
- **THEN** aucun `git pull` n'a lieu, l'application est lancée une seule fois

### Requirement: uv est installé automatiquement s'il est absent

Si uv n'est pas présent sur la machine (PATH, `~/.local/bin`,
`~/.cargo/bin`), `Clarke-KPI.command` MUST exécuter l'installateur
officiel autonome, augmenter son PATH des emplacements d'installation,
relancer la localisation, puis poursuivre le lancement normalement.

#### Scenario: uv absent, installation réussie

- **WHEN** `Clarke-KPI.command` est lancé et uv est absent de la machine
- **THEN** l'installateur officiel autonome
  (`curl -LsSf https://astral.sh/uv/install.sh | sh`) est exécuté, le PATH
  du script est augmenté des emplacements d'installation, uv est localisé,
  puis `uv sync` et l'application démarrent

#### Scenario: uv absent, installation impossible

- **WHEN** l'installateur officiel échoue (hors ligne, pas de `curl`)
- **THEN** un message affiche la commande à jouer manuellement et le
  script s'arrête proprement, sans lancement de l'application
- **AND** le message précise qu'un simple relancement de
  `Clarke-KPI.command` une fois en ligne rejouera l'installation
  automatiquement

#### Scenario: uv absent du PATH mais déjà installé

- **WHEN** uv est présent dans `~/.local/bin` mais pas sur le PATH du script
- **THEN** le script l'utilise sans relancer l'installation

### Requirement: Le lanceur survit au déplacement du dossier

Un virtualenv déplacé (shebang obsolète dans `.venv/bin/clarke-kpi`) MUST
être détecté et réparé par `uv sync` sans intervention manuelle :
l'environnement invalide est reconstruit et l'application démarre depuis
le nouvel emplacement.

#### Scenario: Dossier déplacé

- **WHEN** le dossier du projet est déplacé (ou renommé) et
  `Clarke-KPI.command` est lancé depuis le nouvel emplacement
- **THEN** `uv sync` reconstruit l'environnement et l'application démarre

#### Scenario: Synchronisation impossible (hors ligne)

- **WHEN** `uv sync` échoue et un `.venv/bin/clarke-kpi` fonctionnel existe
- **THEN** un avertissement s'affiche et l'application est lancée avec
  l'environnement existant
- **WHEN** `uv sync` échoue et aucun environnement utilisable n'existe
- **THEN** un message d'erreur clair s'affiche (aucun lancement silencieux)

### Requirement: CLARKE_KPI_SANS_MISE_A_JOUR ne désactive que la mise à jour du code

La variable `CLARKE_KPI_SANS_MISE_A_JOUR=1` MUST désactiver le
`git pull` mais pas la synchronisation uv, qui reste le seul moyen
d'obtenir un environnement utilisable au premier lancement.

#### Scenario: Mise à jour désactivée

- **WHEN** `CLARKE_KPI_SANS_MISE_A_JOUR=1` est positionné
- **THEN** aucun `git pull` n'a lieu, `uv sync` s'exécute, l'application démarre

### Requirement: Tests automatisés du lanceur

`tests/test_lanceur.py` MUST exécuter le vrai `Clarke-KPI.command` dans un
clone temporaire avec un faux binaire `uv` journalisant ses appels, un
`$HOME` isolé et un faux `curl`, sans jamais toucher au dépôt ni au venv
réels.

#### Scenario: Harnais isolé

- **WHEN** les tests du lanceur s'exécutent
- **THEN** aucune commande n'est exécutée contre le vrai `.venv` du projet

#### Scenario: Scénarios couverts par le harnais

- **WHEN** la suite du lanceur s'exécute
- **THEN** elle couvre : uv absent (installation automatique simulée et
  échec d'installation), premier lancement, lancements répétés, repli
  hors ligne, déplacement simulé et comportement git inchangé
