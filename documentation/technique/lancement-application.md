# 🚀 Lancement de l'application (Clarke-KPI.command)

Ce document décrit le fonctionnement du lanceur `Clarke-KPI.command`, le script que
l'utilisatrice double-clique depuis le Finder (macOS) pour démarrer
l'application. Retour à la [table des matières](README.md).

## 🎯 Rôle du lanceur

`Clarke-KPI.command` doit démarrer l'application **quoi qu'il arrive** :

- premier lancement sur une machine neuve (ni uv, ni environnement virtuel) ;
- lancement après un déplacement ou un renommage du dossier du projet ;
- lancement hors ligne, ou avec le dépôt distant injoignable ;
- lancement avec une modification locale non commitée.

Pour cela, le lanceur s'appuie sur [uv](https://docs.astral.sh/uv/) :
`uv sync` crée, met à jour ou répare l'environnement virtuel `.venv` en
quelques secondes, y compris après un déplacement du dossier.

## 🧩 Pourquoi uv ?

Un virtualenv classique n'est **pas déplaçable** : le script d'entrée
`.venv/bin/clarke-kpi` embarque le chemin absolu du projet dans son shebang, et
`.venv/pyvenv.cfg` enregistre le chemin de création. Déplacer le dossier
cassait donc le lancement, et la seule issue était une reconstruction
manuelle.

uv résout ce problème : `uv sync` invalide et reconstruit l'environnement
depuis son cache local (`~/.cache/uv`) en quelques secondes, sans
téléchargement lorsque le cache contient déjà les roues. Il remplace
également l'ancienne logique de stamp SHA-256 de `pyproject.toml` (uv
n'installe rien quand rien n'a changé).

L'installation d'uv tient en une commande officielle autonome
(`curl -LsSf https://astral.sh/uv/install.sh | sh`, macOS arm64/x86_64,
sans Rust ni Python prérequis) : le lanceur l'exécute **automatiquement**
si uv est absent.

## 🔄 Flux du lanceur

```mermaid
flowchart TD
    A[Double-clic Clarke-KPI.command] --> B{uv installé ?<br/>PATH, ~/.local/bin, ~/.cargo/bin}
    B -- non --> B2["curl install.sh | sh<br/>PATH augmenté, re-cherche"]
    B2 --> B3{uv utilisable ?}
    B3 -- non --> C[Message : commande curl manuelle<br/>arrêt propre]
    B3 -- oui --> D
    B -- oui --> D{KPI_SANS_MISE_A_JOUR ?}
    D -- non --> E[git fetch + pull --ff-only<br/>ré-exécution si pull]
    D -- oui --> F[uv sync]
    E --> F
    F --> G{sync réussi ?}
    G -- oui --> H[.venv/bin/clarke-kpi]
    G -- non --> I[Avertissement<br/>.venv/bin/clarke-kpi s'il existe]
    I --> H
    H --> J[read : fenêtre ouverte]
```

### Étape 1 — Localisation d'uv

uv est recherché dans l'ordre : PATH courant, `~/.local/bin`,
`~/.cargo/bin`. Le chemin résolu est conservé (variable `UV`) : le script
n'exécute jamais un simple `uv` en supposant qu'il est sur le PATH.

### Étape 2 — Installation automatique

Si uv est absent, le lanceur exécute l'installateur officiel
(`curl -LsSf https://astral.sh/uv/install.sh | sh`), puis augmente son
`PATH` avec `~/.local/bin` et `~/.cargo/bin` — l'installateur place uv dans
un répertoire **absent du PATH du script en cours** — et relance la
localisation. En cas d'échec (hors ligne, pas de `curl`), un message affiche
la commande à jouer manuellement et précise qu'un simple relancement de
`Clarke-KPI.command` une fois en ligne réussira l'installation ; le script
s'arrête proprement sans lancer l'application.

> ⚠️ Décision assumée : le lanceur pipe `curl` vers `sh` depuis
> `https://astral.sh` (installateur officiel), sans vérification de
> signature ou de hash du bundle téléchargé.

### Étape 3 — Mise à jour du code

Identique à la version précédente : `git fetch` borné par
`http.lowSpeed*` (macOS n'a pas `timeout`), `git pull --ff-only` si le
dépôt distant a pris de l'avance, ré-exécution du script après un pull (le
script vient peut-être d'être réécrit), garde-fou `_KPI_MAJ_REEXEC`
anti-boucle. Désactivable avec `KPI_SANS_MISE_A_JOUR=1`.

### Étape 4 — Synchronisation uv

`uv sync` s'exécute **toujours**, même avec `KPI_SANS_MISE_A_JOUR=1` : c'est
le seul moyen d'obtenir un environnement utilisable au premier lancement, et
il est inopérant quand tout est à jour. Il installe les dépendances
d'exécution uniquement (pas l'extra `dev`), en mode éditable, d'après
`pyproject.toml` et `uv.lock` (créé au premier sync, commité au dépôt).

En cas d'échec : avertissement à l'écran, puis lancement avec
`.venv/bin/clarke-kpi` existant ; si aucun environnement n'est utilisable, message
d'erreur clair et arrêt propre.

## 🗃️ Migration du nom de la base (us-137)

L'application s'appelle désormais **Clarke KPI** : le fichier de base par
défaut est `clarke-kpi.sqlite3`. Au premier lancement qui suit ce
renommage, si le dossier du projet contient encore l'ancienne base
`kpi.sqlite3` (données réelles) et pas de base au nouveau nom,
l'application **renomme automatiquement** l'ancien fichier avant d'ouvrir
la base :

- aucun doublon ni copie : le fichier est déplacé (`os.rename`, atomique) ;
- toutes les données antérieures sont conservées à l'identique ;
- si une base `clarke-kpi.sqlite3` existe déjà, l'ancien fichier est
  laissé intact (ignoré) ;
- un lancement avec `--base <chemin>` explicite n'effectue **jamais** de
  migration : le chemin fourni est utilisé tel quel.

La migration est implémentée dans `src/clarke_kpi/bdd/connexion.py`
(fonction `renommer_ancienne_base`, constante `NOM_BASE_PAR_DEFAUT`) : la
recherche de l'ancien fichier se fait **à côté de la base cible**, jamais
dans le répertoire courant du processus.

## 🧪 Tests

`tests/test_lanceur.py` exécute le **vrai** `Clarke-KPI.command` dans un clone git
temporaire (remote bare local), avec un `$HOME` isolé, un PATH contrôlé et
des faux binaires journalisant leurs appels dans `$KPI_TEST_LOG` :

- un faux `uv` (mode échec activable par `$KPI_TEST_UV_ECHEC`) qui simule
  `uv sync` en recréant `.venv/bin/clarke-kpi` ;
- un faux `curl` (mode échec activable par `$KPI_TEST_CURL_ECHEC`) qui
  simule l'installateur en plaçant le faux uv dans `$HOME/.local/bin` ;
- un faux `kpi` qui journalise son dossier de travail — c'est lui qui prouve
  le lancement depuis le bon emplacement après un déplacement simulé.

Cas couverts : uv absent (installation automatique réussie et impossible),
uv hors PATH mais déjà installé, premier lancement, lancements répétés,
échec de `uv sync` avec et sans `.venv`, déplacement du dossier,
comportement git (pull, hors ligne, arbre sale, `KPI_SANS_MISE_A_JOUR`).

## 🔗 Lectures croisées

- Le [guide utilisateur de l'écran de saisie](../utilisateur/saisie-suivi.md)
  décrit le double-clic sur `Clarke-KPI.command`.
- L'[architecture](architecture.md) présente la stack et le déploiement
  applicatif du lanceur (étape de la feuille de route).
