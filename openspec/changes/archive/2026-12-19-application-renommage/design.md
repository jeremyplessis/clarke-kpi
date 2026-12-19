# Design

## Context

Voir `proposal.md` — Why. Points techniques qui contraignent la mise en
œuvre :

- Le paquet Python vit dans `src/kpi` (layout `src`, découverte des
  packages par `[tool.setuptools.packages.find] where = ["src"]`) ; un
  nom de package Python ne peut pas contenir de tiret → `clarke_kpi`.
- Le lanceur `KPI.command` est testé par un harnais qui copie le vrai
  script dans un clone temporaire (`tests/test_lanceur.py`) : le
  renommage du fichier doit être répercuté sur le harnais et les noms de
  variables qu'il manipule.
- La base de données par défaut (`kpi.sqlite3`) est référencée en quatre
  endroits : `src/kpi/bdd/connexion.py`, `src/kpi/web/routes.py`,
  `src/kpi/app.py` (option `--base`), `outils/rattacher_dossiers.py` et
  `outils/import_initial.py`.
- La migration de schéma et les passes de correction de données
  s'exécutent déjà à l'ouverture de la base ; le renommage du fichier
  doit avoir lieu AVANT ces passes (une seule écriture « de
  renommage », sans touche au contenu).

## Goals / Non-Goals

**Goals :**

- Cohérence totale des noms : package, projet, commande, lanceur,
  variables d'environnement, base par défaut, documentation.
- Migration transparente des données réelles existantes (fichier
  `kpi.sqlite3` renommé au premier lancement).
- L'ancien nom ne subsiste nulle part dans le code exécuté.

**Non-Goals :**

- Renommage du dépôt GitHub distant (fait par l'utilisatrice).
- Renommage du sous-package métier `clarke_kpi/kpi/` (concept métier
  « indicateurs KPI », hors périmètre).
- Renommage des sauvegardes existantes (`kpi.sqlite3.sauvegarde-*`,
  fichiers datés) : elles restent telles quelles, gérées par la
  capability `sauvegarde-bdd` pour les nouvelles.
- Migration des données proprement dite (aucune : simple renommage de
  fichier, schéma inchangé).

## Decisions

1. **Nom du package : `clarke_kpi`** (underscore), dérivé du nom de
   projet `clarke-kpi` selon la convention setuptools. Le déplacement
   `git mv src/kpi src/clarke_kpi` conserve l'historique.
2. **Migration de la base par renommage au démarrage** (choix de
   l'utilisatrice) : le point unique est l'ouverture de la base par
   défaut. Implémentation : une fonction utilitaire (dans
   `clarke_kpi/bdd/connexion.py`) appelée aux points d'entrée qui
   utilisent le nom par défaut (`app.py`, `routes.py`) : si la cible
   `clarke-kpi.sqlite3` n'existe pas et que `kpi.sqlite3` existe →
   `os.rename`. Pas de copie, pas de doublon ; avec `--base` explicite,
   aucune migration. Alternative écartée : valeur par défaut inchangée
   (ne répond pas à la demande) ou repli silencieux sur l'ancien nom
   (l'ancien nom resterait visible pour toujours).
3. **Renommage du lanceur en `Clarke-KPI.command`** (choix de
   l'utilisatrice), avec variables `CLARKE_KPI_SANS_MISE_A_JOUR` et
   `_CLARKE_KPI_MAJ_REEXEC`. Pas de compatibilité avec l'ancienne
   variable : usage strictement personnel, un seul poste.
4. **Stamp pip renommé** (`.venv/clarke-kpi-pyproject.sha256`) : le
   changement de nom du package rend l'ancien stamp obsolète ; ne pas le
   lire garantit un `pip install -e .` au premier lancement suivant,
   qui installe le paquet renommé (et désinstalle l'entrée `kpi` via la
   réinstallation de l'environnement).
5. **Constante unique pour le nom de base par défaut** : une constante
   (ex. `NOM_BASE_PAR_DEFAUT = "clarke-kpi.sqlite3"`) dans
   `clarke_kpi/bdd/connexion.py`, importée par `app.py`, `routes.py` et
   les outils, pour éviter de dupliquer le littéral.
6. **Tests** : chaque test existant continue de couvrir le même
   comportement sous les nouveaux noms ; un nouveau cas couvre la
   migration de la base (renommage effectif, non-renommage si la cible
   existe, aucune migration avec `--base`).

## Risks / Trade-offs

- [Perte de données si le renommage échoue à mi-course] → `os.rename`
  est atomique sur un même système de fichiers ; en cas d'échec (cible
  apparue entre-temps, permissions), l'erreur est remontée clairement
  sans toucher aux fichiers.
- [Anciennes références oubliées] → vérification finale par recherche
  exhaustive (`grep`) de `kpi` hors occurrences légitimes (concept
  métier KPI, `clarke_kpi/kpi`, historique CHANGELOG).
- [.venv existant incohérent après le renommage] → le développeur
  relance `uv sync` / `pip install -e .` ; le harnais de tests du
  lanceur reconstruit toujours son propre environnement.
- [Références au dépôt `kpi` dans la documentation] → mises à jour
  dans ce change ; l'URL distante continue de fonctionner après le
  renommage GitHub (redirection automatique), l'utilisatrice mettra à
  jour l'URL `origin` si elle le souhaite.

## Migration Plan

1. Renommer le paquet et mettre à jour imports/`pyproject.toml`/tests.
2. Renommer le lanceur et ses variables ; mettre à jour le harnais.
3. Ajouter la migration de la base + constante du nom par défaut.
4. Reconstruire l'environnement local (`uv sync`), relancer les tests.
5. Test manuel de l'utilisatrice sur ses données réelles (le
   renommage de `kpi.sqlite3` s'observe au premier lancement).
6. Rollback : aucune transformation de données ; revenir au commit
   précédent suffit (le fichier renommé peut être renommé à la main).

## Open Questions

Aucune.
