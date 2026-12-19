# clarke-kpi

Outil de saisie d'activité et de restitution des KPI, destiné aux
entrepreneurs individuels (en cours de développement : voir
`documentation/technique/architecture.md`).

## État du projet

| Étape | Contenu | État |
|---|---|---|
| 1 | Base SQLite, référentiels, import du classeur | Terminé |
| 2 | Moteur de calcul des indicateurs existants | Terminé |
| 3 | Écran de saisie du suivi | Terminé |
| 4 | Écrans de consultation KPI + export PDF | 🟡 Tableau de bord fait, PDF à venir |
| 5 | Connecteur Google Analytics 4 | Terminé |

## Mise en route

Le lancement se fait par le script `Clarke-KPI.command` (double-clic), qui utilise
[uv](https://docs.astral.sh/uv/) : uv est installé automatiquement s'il est
absent de la machine, et l'environnement virtuel `.venv` est créé, mis à jour
ou réparé à chaque lancement (le dossier du projet peut être déplacé sans
casser le lancement).

> **💡 Note** : l'application s'appelle désormais **clarke-kpi**. La base
> par défaut est `clarke-kpi.sqlite3` : au premier lancement suivant la
> mise à jour, l'ancienne base `kpi.sqlite3` est renommée automatiquement,
> sans perte de données.

```bash
# 1. lancer l'application (uv et .venv sont préparés automatiquement)
./Clarke-KPI.command

# 2. importer les données du classeur d'origine
.venv/bin/python -m outils.import_initial chemin/vers/KPI.xlsx [chemin/base.sqlite3]

# 3. lancer les tests automatisés (dépendances de dev : une seule fois)
uv sync --extra dev
.venv/bin/python -m unittest discover -s tests
```

Sous Linux, `source .venv/bin/activate` permet ensuite d'utiliser `python`
directement au lieu de `.venv/bin/python`.

Le code est mis à jour automatiquement au lancement (`git pull`) ; passer la
variable `KPI_SANS_MISE_A_JOUR=1` pour lancer sans mise à jour du code.

## Documentation

La documentation est rédigée au fil du développement, dans le dossier
`documentation/`, répartie en deux volets :

- `documentation/technique/` : pour les personnes qui développent ou
  maintiennent l'application (voir sa [table des matières](documentation/technique/README.md)) —
  - `analyse-classeur-excel.md` : analyse du classeur d'origine et valeurs témoins ;
  - `architecture.md` : architecture de l'application et décisions actées ;
  - `import-initial.md` : guide de l'import du classeur et des tests ;
- `documentation/utilisateur/` : pour l'utilisatrice au quotidien (voir sa
  [table des matières](documentation/utilisateur/README.md)) —
  - `saisie-suivi.md` : guide de l'écran de saisie du suivi ;
  - `consultation-kpi.md` : guide de l'écran de consultation des KPI (tableau de bord) ;
  - `sauvegardes-automatiques.md` : guide des sauvegardes horodatées de la base.

## Conventions de code

- Python 3.13, programmation orientée objet, PEP 8 ;
- les variables locales sont préfixées par `_` ;
- chaque classe et méthode est documentée (docstrings) ;
- tests automatisés (unittest) ajoutés au fil du développement.
