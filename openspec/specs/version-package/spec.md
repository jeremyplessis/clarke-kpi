# Spécification du versionnement du package

## Purpose

La version du package `kpi` est dérivée des tags git par setuptools-scm
(section `[tool.setuptools_scm]` du `pyproject.toml`, schéma
`post-release`). Cette capability garantit que la version rapportée par
pip/uv (`pip show kpi`, `uv pip list`) et celle affichée dans l'en-tête
de l'interface utilisateur proviennent de la même source et sont
cohérentes dans tous les contextes d'exécution (clone git, installation
pip/uv, sources brutes). Historique : bug 82 — la section avec un tiret
(`[tool.setuptools-scm]`) était silencieusement ignorée et la version
retombait sur `0.0.0`.

## Requirements

### Requirement: Métadonnées de version du package

Le système de build SHALL dériver la version du package `clarke-kpi` des
tags git via setuptools-scm, de sorte que les métadonnées du package
installé (`pip show clarke-kpi`, `uv pip list`, dist-info) rapportent la
version correspondant au tag git le plus proche (schéma
`post-release`), et non `0.0.0`.

#### Scenario: Installation depuis le clone git

- **WHEN** le package est construit/installé depuis le clone git
  (ex. `pip install .`, `uv pip install .`)
- **THEN** la version rapportée par pip/uv correspond au tag git le plus
  proche (exacte sur un tag, `X.Y.Z.postN` après)
- **AND** la version n'est pas `0.0.0`

#### Scenario: Section de configuration reconnue

- **WHEN** setuptools-scm lit `pyproject.toml` au moment du build
- **THEN** la section `[tool.setuptools_scm]` (underscore) est reconnue
  et déclenche l'inférence de la version
- **AND** aucune section `[tool.setuptools_scm]` (tiret) n'est présente

### Requirement: Cohérence de la version affichée

Le module `clarke_kpi` SHALL exposer une `__version__` cohérente avec la
version du package dans tous les contextes d'exécution :

- depuis un clone git (développement) : version calculée par
  setuptools-scm depuis les tags ;
- depuis une installation pip/uv : version lue dans les métadonnées du
  package ;
- dans aucun cas la valeur de repli `0.0.0+dev` ne SHALL être utilisée
  lorsque git ou les métadonnées sont disponibles.

#### Scenario: Interface utilisateur

- **WHEN** l'application est démarrée (clone git ou installation)
- **THEN** la version affichée dans l'en-tête de l'interface
  (`v{{ version }}`) est identique à la version rapportée par
  `pip show clarke-kpi` pour une installation, ou dérivée des mêmes tags
  git en développement
- **AND** l'UI n'affiche jamais `0.0.0` en dehors d'une exécution hors
  dépôt git et hors installation

#### Scenario: Repli explicite

- **WHEN** ni setuptools-scm ni les métadonnées du package ne peuvent
  déterminer la version (sources brutes sans dépôt git, sans
  installation)
- **THEN** `clarke_kpi.__version__` vaut `"0.0.0+dev"` (marqueur de repli
  explicite, distinct de la métadonnée `0.0.0` du bug)
