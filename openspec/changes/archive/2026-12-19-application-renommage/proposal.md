# Proposal

## Why

L'application change d'identité : elle s'appellera désormais **Clarke KPI**
(`clarke-kpi`) au lieu de `kpi`. Le dépôt GitHub va être renommé en
`clarke-kpi` par l'utilisatrice ; le code, le package Python, la commande,
le lanceur macOS et la base de données par défaut doivent suivre ce nouveau
nom pour rester cohérents (documentation, interface, `pip show`, scripts).

## What Changes

- **BREAKING** — Package Python : `src/kpi` → `src/clarke_kpi` (tous les
  imports `kpi.*` deviennent `clarke_kpi.*`) ; le sous-package métier
  `clarke_kpi/kpi/` (indicateurs) garde son nom `kpi`, concept métier
  inchangé.
- **BREAKING** — Projet et distribution : `name = "kpi"` →
  `name = "clarke-kpi"` dans `pyproject.toml` ; commande console
  `kpi` → `clarke-kpi` (`clarke-kpi = "clarke_kpi.app:main"`) ;
  `pip show kpi` devient `pip show clarke-kpi`.
- **BREAKING** — Lanceur macOS : `KPI.command` → `Clarke-KPI.command` ;
  variables d'environnement `KPI_SANS_MISE_A_JOUR` →
  `CLARKE_KPI_SANS_MISE_A_JOUR` et `_KPI_MAJ_REEXEC` →
  `_CLARKE_KPI_MAJ_REEXEC` ; stamp `.venv/kpi-pyproject.sha256` →
  `.venv/clarke-kpi-pyproject.sha256` (l'ancien stamp est ignoré, forçant
  une resynchronisation après le renommage du package).
- **BREAKING** — Base de données : nom par défaut `kpi.sqlite3` →
  `clarke-kpi.sqlite3`. Au premier lancement, si `clarke-kpi.sqlite3`
  est absent et `kpi.sqlite3` présent, l'application renomme
  automatiquement l'ancien fichier (données réelles conservées, aucun
  doublon créé).
- Libellés de l'interface : « Suivi d'activité » → « Clarke KPI » (titre
  navigateur, en-tête commun des pages, titre FastAPI) ; les sous-titres
  de page deviennent « Clarke KPI — <page> ».
- Mise à jour des tests (`tests/test_lanceur.py` en particulier, qui
  exécute le vrai script), des outils (`import_initial`,
  `rattacher_dossiers`), de `.gitignore`, du README et de
  `AGENTS.md`.
- Le renommage du dépôt GitHub distant reste à la charge de l'utilisatrice
  (hors périmètre de ce change).

## Capabilities

### New Capabilities

- `nommage-application` : identité de l'application — nom du package
  Python (`clarke_kpi`), nom du projet (`clarke-kpi`), commande console
  (`clarke-kpi`), lanceur (`Clarke-KPI.command`), variables
  d'environnement `CLARKE_KPI_*`, nom de la base par défaut
  (`clarke-kpi.sqlite3`) et migration automatique de l'ancienne base
  `kpi.sqlite3` au premier lancement.

### Modified Capabilities

- `lanceur` : le fichier, la variable d'échappatoire et le garde-fou de
  ré-exécution changent de nom (`Clarke-KPI.command`,
  `CLARKE_KPI_SANS_MISE_A_JOUR`, `_CLARKE_KPI_MAJ_REEXEC`) ; le stamp
  pip devient `.venv/clarke-kpi-pyproject.sha256`.
- `lancement-application` : toutes les références au lanceur, au binaire
  `.venv/bin/kpi` (→ `.venv/bin/clarke-kpi`) et aux variables sont mises
  au nouveau nom.
- `version-package` : la version porte sur le package `clarke-kpi`
  (`pip show clarke-kpi`, module `clarke_kpi.__version__`).

## Impact

- Code : `src/kpi/**` (déplacé vers `src/clarke_kpi/**`), imports dans
  `outils/`, `pyproject.toml`, `.gitignore`, `KPI.command` (renommé).
- Tests : tous les fichiers de `tests/` importent le package ;
  `tests/test_lanceur.py` et `tests/test_version.py` référencent les
  nouveaux noms.
- Données locales : `kpi.sqlite3` (réelles) — migration par renommage
  automatique au premier lancement, sauvegardes existantes inchangées.
- Environnement : `.venv` doit être reconstruit (`uv sync` /
  `pip install -e .`) après le renommage du package.
- Documentation : README.md, AGENTS.md, documentation technique et
  utilisateur, CHANGELOG.
- Dépôt distant : renommage GitHub `kpi` → `clarke-kpi` réalisé par
  l'utilisatrice après le merge (l'URL `origin` suit
  automatiquement côté GitHub).
