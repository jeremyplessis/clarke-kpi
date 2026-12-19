# Tasks

## 1. Renommage du package Python

- [x] 1.1 `git mv src/kpi src/clarke_kpi` puis remplacer tous les imports `kpi.` / `from kpi` par `clarke_kpi.` / `from clarke_kpi` dans `src/clarke_kpi/`, `outils/` et `tests/` (le sous-package `clarke_kpi/kpi/` garde son nom). Vérification : `grep -rn "from kpi\|import kpi" src/ outils/ tests/` ne retourne que des imports `clarke_kpi` ou le sous-package métier.
- [x] 1.2 Mettre à jour `pyproject.toml` : `name = "clarke-kpi"`, `kpi = "kpi.app:main"` → `clarke-kpi = "clarke_kpi.app:main"`. Vérification : `uv sync` puis `.venv/bin/clarke-kpi -v` affiche la version.
- [x] 1.3 Mettre à jour `.gitignore` (retirer la ligne redondante `kpi.sqlite3`, le motif `*.sqlite3` couvre déjà le nouveau nom). Vérification : `git status` ne montre aucune base suivie.

- [x] 1.4 Remplacer les libellés « Suivi d'activité » par « Clarke KPI » : `base.html` (`<title>` par défaut et `<h1>`), les 10 gabarits (`Suivi d'activité — X` → `Clarke KPI — X`), `routes.py` (`FastAPI(title=...)`) ; mettre à jour l'assertion de `tests/test_web.py` et la mention dans `documentation/utilisateur/saisie-suivi.md`, puis régénérer les HTML. Vérification : `grep -rn "Suivi d'activité" src/ tests/ documentation/ | grep -v html/` ne retourne rien et la suite web passe.

## 2. Migration du nom de la base de données

- [x] 2.1 Dans `clarke_kpi/bdd/connexion.py` : constante `NOM_BASE_PAR_DEFAUT = "clarke-kpi.sqlite3"` et fonction de migration (renomme `kpi.sqlite3` → `clarke-kpi.sqlite3` si la cible est absente et l'ancien présent, erreur claire sinon) ; l'utiliser comme valeur par défaut de `Base.__init__`. Vérification : nouveau test unitaire dans `tests/test_bdd.py` (renommage effectif, cible déjà présente → aucun renommage, aucun fichier → création normale).
- [x] 2.2 Utiliser la constante dans `clarke_kpi/app.py` (`--base`), `clarke_kpi/web/routes.py`, `outils/rattacher_dossiers.py`, `outils/import_initial.py`, et appeler la migration aux points d'entrée utilisant le nom par défaut (jamais quand `--base` est fourni). Vérification : test de `app.py`/routes avec un `kpi.sqlite3` factice → la base renommée est ouverte.
- [x] 2.3 Lancer la suite complète : `.venv/bin/python -m unittest discover -s tests` et `.venv/bin/pycodestyle src/ tests/`. Vérification : 100 % des tests passent, aucun warning d'import.

## 3. Lanceur macOS

- [x] 3.1 `git mv KPI.command Clarke-KPI.command` ; renommer dans le script les variables `KPI_SANS_MISE_A_JOUR` → `CLARKE_KPI_SANS_MISE_A_JOUR`, `_KPI_MAJ_REEXEC` → `_CLARKE_KPI_MAJ_REEXEC`, le stamp `.venv/kpi-pyproject.sha256` → `.venv/clarke-kpi-pyproject.sha256`, et les messages mentionnant `KPI.command` / `.venv/bin/kpi`. Vérification : `grep -n "KPI_" Clarke-KPI.command` ne montre que `CLARKE_KPI_`.
- [x] 3.2 Mettre à jour `tests/test_lanceur.py` : nom du script copié dans le clone, variables d'environnement, chemins `.venv/bin/clarke-kpi`, messages attendus. Vérification : `.venv/bin/python -m unittest tests.test_lanceur` passe.

## 4. Documentation et vérification finale

- [x] 4.1 Mettre à jour `README.md`, `AGENTS.md` (nom, commandes, structure) et la documentation technique/utilisateur (`documentation/`) : toutes les occurrences opérationnelles de l'ancien nom deviennent `clarke-kpi` / `Clarke-KPI.command` (les mentions historiques du CHANGELOG restent inchangées). Vérification : `grep -rnw kpi README.md AGENTS.md documentation/ | grep -v clarke` ne retourne que des usages du concept métier KPI.
- [x] 4.2 Vérification d'intégration : `.venv/bin/python -m unittest discover -s tests` complet + `pip show clarke-kpi` + `.venv/bin/clarke-kpi --sans-navigateur --port 8765` démarre sur une base de test. Vérification : serveur joignable sur 127.0.0.1:8765, version affichée correcte.

## Workflow follow-up

- Test manuel de l'utilisatrice sur ses données réelles (premier lancement : `kpi.sqlite3` renommé en `clarke-kpi.sqlite3`, données intactes).
- Commit `feat`, archivage OpenSpec, validation `openspec validate --specs --strict`, CHANGELOG + `changelog.html`, push (par l'utilisatrice), MR.
- Renommage du dépôt GitHub `kpi` → `clarke-kpi` (hors périmètre, fait par l'utilisatrice après le merge).
