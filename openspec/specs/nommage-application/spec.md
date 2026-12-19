# nommage-application Specification

## Purpose

Cette capability définit l'identité de l'application : nom du projet et du
package Python (`clarke-kpi` / `clarke_kpi`), commande console
(`clarke-kpi`), lanceur macOS (`Clarke-KPI.command`), variables
d'environnement `CLARKE_KPI_*` et base de données par défaut
(`clarke-kpi.sqlite3`), avec migration automatique de l'ancienne base
`kpi.sqlite3` au premier lancement.

## Requirements

### Requirement: Identité de l'application

L'application SHALL s'appeler `clarke-kpi` partout où son nom est visible
par l'utilisatrice : nom du projet dans `pyproject.toml` (`clarke-kpi`),
package Python (`clarke_kpi`, importable sous ce nom), commande console
(`clarke-kpi` pointant sur `clarke_kpi.app:main`), lanceur macOS
(`Clarke-KPI.command`) et base de données par défaut
(`clarke-kpi.sqlite3`). Le sous-package métier des indicateurs conserve
le nom `kpi` (concept métier, non affecté par le renommage de
l'application).

#### Scenario: Installation et commande

- **WHEN** le package est installé (`uv sync` ou `pip install -e .`)
- **THEN** la commande `.venv/bin/clarke-kpi` est disponible et lance
  l'application
- **AND** `pip show clarke-kpi` trouve le package

#### Scenario: Import du package

- **WHEN** un module de l'application ou un outil importe le package
- **THEN** l'import s'effectue sous le nom `clarke_kpi` (ex.
  `from clarke_kpi.web.routes import ApplicationWeb`)
- **AND** l'ancien nom `kpi` n'est plus importé nulle part dans le projet

#### Scenario: Lanceur macOS

- **WHEN** l'utilisatrice double-clique sur le lanceur dans le Finder
- **THEN** le fichier `Clarke-KPI.command` démarre l'application selon le
  comportement décrit par les capabilities `lanceur` et
  `lancement-application`

### Requirement: Migration automatique du nom de la base de données

Au démarrage de l'application, si le fichier de base par défaut
`clarke-kpi.sqlite3` n'existe pas et que l'ancien fichier
`kpi.sqlite3` existe dans le répertoire courant, le système SHALL
renommer `kpi.sqlite3` en `clarke-kpi.sqlite3` avant toute autre
opération sur la base, sans créer de copie ni de doublon, et SHALL
consulter désormais le fichier renommé.

#### Scenario: Premier lancement après le renommage

- **WHEN** l'application démarre dans un répertoire contenant
  `kpi.sqlite3` (données réelles) et sans `clarke-kpi.sqlite3`
- **THEN** `kpi.sqlite3` est renommé en `clarke-kpi.sqlite3`
- **AND** l'application ouvre la base renommée et retrouve toutes les
  données antérieures

#### Scenario: Base déjà au nouveau nom

- **WHEN** l'application démarre et `clarke-kpi.sqlite3` existe déjà
- **THEN** aucun renommage n'a lieu, même si `kpi.sqlite3` existe
  également (l'ancien fichier est ignoré et laissé intact)

#### Scenario: Nouvelle installation sans ancienne base

- **WHEN** l'application démarre sans `clarke-kpi.sqlite3` ni
  `kpi.sqlite3`
- **THEN** aucune migration n'a lieu et la base est créée au nouveau nom
  `clarke-kpi.sqlite3`

#### Scenario: Base explicite en ligne de commande

- **WHEN** l'application est lancée avec `--base <chemin>`
- **THEN** aucune migration automatique n'a lieu : le chemin explicite
  est utilisé tel quel

### Requirement: Libellés de l'interface

L'interface SHALL afficher le nom de l'application « Clarke KPI » partout
où « Suivi d'activité » servait de titre : titre des pages dans le
navigateur (`<title>`), en-tête commun `<h1>` de toutes les pages et titre
de l'application FastAPI. Les sous-titres de page conservent leur suffixe
descriptif (ex. « Clarke KPI — saisie »).

#### Scenario: Titre et en-tête de la page de saisie

- **WHEN** l'utilisatrice ouvre la page de saisie
- **THEN** le titre du navigateur est « Clarke KPI — saisie »
- **AND** l'en-tête de la page affiche « Clarke KPI » (avec la version)

#### Scenario: Aucun libellé « Suivi d'activité »

- **WHEN** une page quelconque de l'application est affichée
- **THEN** aucun libellé « Suivi d'activité » n'apparaît dans le titre ou
  l'en-tête

### Requirement: Variables d'environnement du lanceur

Les variables d'environnement du lanceur SHALL porter le préfixe du nom
de l'application : `CLARKE_KPI_SANS_MISE_A_JOUR` (échappatoire à la mise
à jour automatique) et `_CLARKE_KPI_MAJ_REEXEC` (garde-fou anti-boucle
de ré-exécution).

#### Scenario: Échappatoire au nouveau nom

- **WHEN** le lanceur démarre avec `CLARKE_KPI_SANS_MISE_A_JOUR=1`
- **THEN** la mise à jour automatique (git pull) est désactivée
- **AND** l'ancienne variable `KPI_SANS_MISE_A_JOUR` n'a plus d'effet

#### Scenario: Garde-fou au nouveau nom

- **WHEN** le lanceur se ré-exécute après une mise à jour du code
- **THEN** la variable `_CLARKE_KPI_MAJ_REEXEC` bloque toute seconde
  ré-exécution
