# Design

## Approche

**Point unique de tri.** Toutes les listes concernées (les trois écrans) sont alimentées par `ReferentielRepository.lister()` (`src/clarke_kpi/bdd/modeles.py`). Corriger à ce niveau couvre l'ensemble du périmètre sans toucher aux gabarits ni aux routes.

**Pourquoi Python et pas SQL.** SQLite n'offre pas de collation insensible aux accents (`NOCASE` gère la casse ASCII mais pas les diacritiques). Une collation personnalisée enregistrée auprès de la connexion ajouterait un état global à chaque connexion ; le tri Python sur la liste déjà chargée (quelques dizaines de valeurs) est plus simple et testable directement.

**Clé de comparaison.** Fonction utilitaire (dans `modeles.py`) :

1. `unicodedata.normalize('NFD', valeur)` → décompose les caractères accentués ;
2. suppression des marques combinantes (`combining`) ;
3. `casefold()` → insensibilité à la casse.

La valeur retournée par `lister()` reste la valeur d'origine, seule la clé de tri est normalisée (l'affichage n'est pas altéré).

**Branches concernées** dans `lister()` :
- prestation en couple : tri sur le libellé affiché `libelle_couple(nom, detail)` — le nom puis le détail sont ainsi couverts par la même clé ;
- référentiels simples : tri sur `nom`.

## Alternatives écartées

- `ORDER BY nom COLLATE NOCASE` : ne traite pas les accents.
- Collation SQLite personnalisée : état global par connexion, plus lourd pour un besoin de présentation.
- Tri dans les gabarits (filtre Jinja2) : dupliquerait la règle sur trois écrans au lieu d'un.

## Tests

- `tests/test_bdd.py` : cas de tri (casse, accents, couple prestation nom puis détail), valeurs d'origine inchangées.
- Les gabarits consomment déjà les listes telles quelles : pas de nouveau test web nécessaire, la couverture passe par le repository.
