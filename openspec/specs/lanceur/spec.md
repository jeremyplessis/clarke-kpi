# Lanceur macOS Specification

## Purpose

Le lanceur `Clarke-KPI.command` met automatiquement à jour le code (git pull) et les dépendances (pip install) avant de démarrer l'application, tout en restant un lanceur macOS classique (double-clic Finder, fenêtre Terminal).

## Requirements

### Requirement: Mise à jour du code depuis le dépôt distant

Au lancement de `Clarke-KPI.command`, si le dossier du projet est un
dépôt git ayant un remote `origin`, le script MUST vérifier si la branche
courante est en retard, MUST exécuter `git pull --ff-only` avant de
lancer l'application, puis MUST se ré-exécuter une fois.

#### Scenario: La branche courante est en retard

- **WHEN** `git fetch origin` indique que la branche amont contient des commits absents de `HEAD`
- **THEN** `git pull --ff-only` est exécuté, le script se ré-exécute, et l'application démarre avec le nouveau code

#### Scenario: Le code local est à jour

- **WHEN** `git fetch origin` n'indique aucun commit absent de `HEAD`
- **THEN** aucun `git pull` ni ré-exécution n'a lieu, l'application démarre directement

#### Scenario: Pas d'upstream configuré

- **WHEN** la branche courante n'a pas de branche amont configurée
- **THEN** le script utilise `origin/<branche-courante>` ; si inexistante, la vérification est ignorée sans erreur

#### Scenario: Hors ligne ou remote injoignable

- **WHEN** `git fetch origin` échoue (pas de réseau, remote injoignable)
- **THEN** un avertissement est affiché et le script poursuit avec le code local

#### Scenario: Arbre de travail sale

- **WHEN** l'arbre de travail contient des modifications non validées
- **THEN** un avertissement est affiché et le script poursuit sans ré-exécution

#### Scenario: Dossier hors dépôt git

- **WHEN** le dossier du projet n'est pas un dépôt git
- **THEN** la vérification git est ignorée silencieusement

### Requirement: Mise à jour des dépendances de l'environnement virtuel

Si le hash SHA-256 de `pyproject.toml` diffère du stamp
`.venv/clarke-kpi-pyproject.sha256`, le script MUST exécuter
`.venv/bin/pip install -e . --quiet` puis MUST réécrire le stamp. Le
stamp porte le nouveau nom de l'application : un stamp
`.venv/kpi-pyproject.sha256` hérité de l'ancien nom n'est plus lu, ce qui
provoque une réinstallation du package renommé au premier lancement.

#### Scenario: pyproject.toml a changé

- **WHEN** le hash SHA-256 de `pyproject.toml` diffère du stamp
- **THEN** `pip install -e .` est exécuté, le stamp réécrit, l'application démarre après

#### Scenario: Dépendances déjà à jour

- **WHEN** le stamp correspond au hash SHA-256 courant de `pyproject.toml`
- **THEN** aucune commande pip n'est exécutée

#### Scenario: Environnement virtuel absent

- **WHEN** `.venv` n'existe pas au lancement
- **THEN** le venv est créé, les dépendances installées, le stamp écrit

#### Scenario: Échec de l'installation pip

- **WHEN** `.venv/bin/pip install -e . --quiet` échoue
- **THEN** un avertissement est affiché et le script poursuit

#### Scenario: Ancien stamp de l'ancien nom

- **WHEN** le lancement suit le renommage de l'application et seul l'ancien stamp `.venv/kpi-pyproject.sha256` existe
- **THEN** le stamp étant absent au nouveau nom, `pip install -e .` est exécuté et le nouveau stamp `.venv/clarke-kpi-pyproject.sha256` est écrit

### Requirement: Ordre des opérations

Le lanceur MUST enchaîner les opérations dans cet ordre : mise à jour
git, mise à jour des dépendances, lancement de l'application.

#### Scenario: Enchaînement du lanceur

- **WHEN** le lanceur démarre
- **THEN** la mise à jour git s'exécute d'abord, puis la mise à jour
  des dépendances, puis l'application démarre

### Requirement: Échappatoire à la mise à jour automatique

La variable d'environnement `CLARKE_KPI_SANS_MISE_A_JOUR=1` MUST
désactiver la mise à jour (git pull, pip install) ; la création du venv a
toujours lieu.

#### Scenario: Mise à jour désactivée

- **WHEN** le lanceur démarre avec `CLARKE_KPI_SANS_MISE_A_JOUR=1`
- **THEN** git pull et pip install ne s'exécutent pas
- **AND** le venv est créé s'il manque

### Requirement: Protection contre les boucles de ré-exécution

Un garde-fou (`_CLARKE_KPI_MAJ_REEXEC`) MUST bloquer toute ré-exécution
récursive du lanceur au-delà d'une seule fois.

#### Scenario: Ré-exécution bloquée

- **WHEN** le lanceur est relancé par lui-même une seconde fois
- **THEN** le garde-fou `_CLARKE_KPI_MAJ_REEXEC` interrompt la chaîne : aucune
  ré-exécution supplémentaire n'a lieu

### Requirement: Comportement de lancement inchangé

Le mode d'emploi du lanceur MUST rester inchangé (double-clic Finder,
`cd` dans le dossier du projet, lancement de `.venv/bin/clarke-kpi`,
fenêtre Terminal maintenue ouverte) et la commande `clarke-kpi` (code
Python) MUST ne pas être modifiée.

#### Scenario: Lancement par double-clic

- **WHEN** l'utilisatrice double-clique le lanceur depuis le Finder
- **THEN** le dossier du projet devient le dossier courant,
  `.venv/bin/clarke-kpi` est lancé et la fenêtre Terminal reste ouverte
