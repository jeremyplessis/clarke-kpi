# 🏷️ Versionnement du package clarke-kpi

Ce document décrit comment le numéro de version du package `clarke-kpi` est
déterminé, du tag git jusqu'à l'affichage dans l'interface utilisateur.
Retour à l'[index technique](README.md).

## 🧭 Vue d'ensemble

La version est **dérivée des tags git** par
[setuptools-scm](https://setuptools-scm.readthedocs.io/) : il n'existe
aucun numéro codé en dur dans les sources. Une seule source de vérité —
le tag — alimente deux consommateurs : les métadonnées du package
(visibles par `pip`/`uv`) et l'affichage dans l'UI.

```mermaid
flowchart LR
    A["🏷️ Tag git<br/>(v1.2.3)"] --> B["⚙️ setuptools-scm<br/>[tool.setuptools_scm]<br/>(pyproject.toml)"]
    B --> C["📦 Métadonnées du package<br/>(pip show clarke-kpi,<br/>uv pip list)"]
    B -.-> D["💻 kpi.__version__<br/>(clone git : scm)"]
    C -.-> D
    D --> E["🖥️ Interface utilisateur<br/>(v{{ version }})"]
```

## ⚠️ Le piège du tiret (bug 82)

setuptools-scm ne reconnaît que la section
**`[tool.setuptools_scm]`** (avec un *underscore*). Une section
`[tool.setuptools-scm]` (avec un *tiret*) est **silencieusement
ignorée** : comme la version est déclarée `dynamic = ["version"]`
dans le `[project]`, setuptools retombe alors sur `0.0.0` dans les
métadonnées, alors que l'UI continue d'afficher la vraie version.

C'est exactement le bug de la demande 82 : `pip show clarke-kpi` rapportait
`0.0.0` alors que l'interface affichait `1.0.0.post23`.

## 📐 Schémas de version

La section `[tool.setuptools_scm]` du `pyproject.toml` fixe deux
schémas :

| Option | Valeur | Effet |
|---|---|---|
| `version_scheme` | `post-release` | Après un tag : `1.0.0.postN` (N = nombre de commits depuis le tag) ; sur le tag : `1.0.0` exact |
| `local_scheme` | `dirty-tag` | Ajoute `+dirty` si l'arbre de travail contient des modifications non commitées |

Exemples réels observés :

```text
git describe            → version du package
─────────────────────────────────────────────
v1.0.0 (HEAD sur tag)  → 1.0.0
v1.0.0-23-gc1ee72b     → 1.0.0.post23
idem + fichiers modifiés→ 1.0.0.post23+dirty
```

## 🔎 Résolution de `kpi.__version__` à l'exécution

`src/clarke_kpi/__init__.py` résout la version par une chaîne de trois
tentatives, dans cet ordre :

1. **`setuptools_scm.get_version()`** — contexte de développement
   (clone git) : version la plus fraîche, recalculée à chaque import.
   Échoue hors d'un dépôt git.
2. **`importlib.metadata.version("kpi")`** — package installé par
   pip/uv : lit la métadonnée `Version:` de la `dist-info`, générée au
   moment de l'installation (désormais correcte grâce à la section
   reconnue).
3. **Repli `"0.0.0+dev"`** — sources brutes sans dépôt git ni
   installation : marqueur explicite, distinct du `0.0.0` du bug.

L'ordre scm → métadonnées garantit qu'en développement (install
éditable) la version affichée suit les commits en cours, même si la
métadonnée a été figée à l'installation ; les deux sources dérivent
des mêmes tags, elles restent donc cohérentes.

## ✅ Tests de cohérence

`tests/test_version.py` vérifie :

- `kpi.__version__` est non vide et différente de `0.0.0` ;
- cohérence entre `kpi.__version__` et la métadonnée du package
  installé (identiques ou dérivées du même tag) ;
- le `pyproject.toml` contient bien `[tool.setuptools_scm]`
  (underscore) et plus la variante avec tiret — garde anti-régression
  du bug 82.

## 🔍 Vérifier la version dans la pratique

```bash
# Version dérivée des tags git
git describe --tags

# Version embarquée dans une wheel fraîchement construite
uv build --wheel -o /tmp && ls /tmp/kpi-*.whl
# → kpi-1.0.0.post24-py3-none-any.whl (et non kpi-0.0.0)

# Version rapportée après installation
uv pip install -e .
uv pip list | grep kpi
pip show clarke-kpi
```

## 🔗 Lectures croisées

- Le workflow de publication d'une version (tag `vX.Y.Z`) est décrit
  dans la skill `publier-version` et le [CHANGELOG](../../CHANGELOG.md).
- Le lanceur `Clarke-KPI.command` met à jour le dépôt puis resynchronise
  l'environnement : voir [lancement-application](lancement-application.md).
