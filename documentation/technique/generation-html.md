# 🖨️ Génération HTML de la documentation

Ce guide décrit l'outillage qui produit les **versions HTML** de la
documentation du projet et du `CHANGELOG.md` (115) : comment les
régénérer, où elles vivent, et comment l'application les sert localement.

## 🎯 Pourquoi des versions HTML ?

L'en-tête de l'application comporte deux liens — « changements » et
« documentation ». Ils pointent vers des pages HTML **servies par
l'application elle-même**, consultables hors ligne et correctement
mises en forme, plutôt que vers des fichiers markdown bruts publiés
sur GitHub. Les sources markdown restent la référence : les pages HTML
sont un contenu **dérivé**, jamais édité à la main.

## 🚀 Générer les pages

Depuis la racine du projet :

```bash
.venv/bin/python -m outils.generer_html
```

Le script convertit chaque source couverte en une page HTML
autonome (charte graphique embarquée, aucune ressource externe) :

| Source markdown | Page générée |
|---|---|
| `README.md` (racine) | `documentation/html/accueil.html` |
| `CHANGELOG.md` | `documentation/html/changelog.html` |
| `documentation/README.md` | `documentation/html/README.html` |
| `documentation/technique/*.md` | `documentation/html/technique/*.html` |
| `documentation/utilisateur/*.md` | `documentation/html/utilisateur/*.html` |

Les liens relatifs entre documents sont réécrits vers les pages `.html`
correspondantes (y compris les liens de dossier, qui visent le
`README.html` du dossier). Les URL externes sont conservées telles
quelles.

## 🎨 Charte graphique

Les pages reprennent la charte **Cécile Plessis Photographe** : palette
(beige `#F4F2ED`, sapin `#353F38`, vert `#879675`, vert foncé `#475836`),
motif papier millimétré en arrière-plan, contenu dans une carte blanche
arrondie, titres **Fraunces** et corps **Red Hat Display**. Les polices
sont **embarquées** (sous-ensemble latin, woff2 dans
`documentation/html/polices/`, commitées comme `mermaid.min.js`) et
déclarées par `@font-face` avec un chemin relatif propre à la profondeur
de la page — aucun chargement en ligne, la page reste consultable **hors
ligne** ; en cas d'absence des fichiers, des replis système (Georgia,
Segoe UI) prennent le relais. Le style est embarqué dans chaque page
(aucune balise `<link>`, aucun CDN).

## 🧜 Schémas mermaid rendus en diagrammes

Les blocs ```` ```mermaid ```` des sources sont convertis en
`<pre class="mermaid">` et rendus **en diagrammes vectoriels** par la
bibliothèque [`mermaid.min.js`](https://mermaid.js.org/) (v11,
~3,4 Mo), **commitée dans `documentation/html/`** : aucun accès réseau
n'est nécessaire, la page reste consultable hors ligne. Seules les
pages contenant au moins un schéma chargent la bibliothèque, par un
chemin relatif (`mermaid.min.js` ou `../mermaid.min.js` selon la
profondeur). Le nettoyage des pages orphelines ne touche que les
fichiers `.html` : la bibliothèque est préservée.

## 🔁 Un script rejouable

- **Sortie déterministe** : aucun horodatage n'est inséré ; relancer
  le script sur des sources inchangées ne produit **aucune
  différence** dans `git diff`.
- **Pages orphelines supprimées** : une page dont la source markdown
  a disparu est retirée à la régénération.
- **Sources vérifiées** : si `README.md`, `CHANGELOG.md` ou le dossier
  `documentation/` est absent, le script s'arrête avec une erreur
  explicite, sans rien écrire.

```mermaid
flowchart LR
    A["📄 Sources markdown<br/>documentation/ · CHANGELOG.md · README.md"]
    B["🖨️ outils/generer_html.py<br/>conversion + réécriture des liens"]
    C["🌳 documentation/html/<br/>pages autonomes commitées"]
    D["🌐 Application<br/>montage /documentation"]
    E["👓 Consultation locale<br/>liens de l'en-tête"]
    A --> B
    B --> C
    C --> D
    D --> E
```

## 🌐 Service par l'application

`ApplicationWeb` (`src/clarke_kpi/web/routes.py`) monte le dossier
`documentation/html/` via `StaticFiles(html=True)` sur le préfixe
`/documentation`. Deux routes sont exposées à l'en-tête :

- « changements » → `/documentation/changelog.html`
- « documentation » → `/documentation/utilisateur/README.html`

Le dossier est résolu depuis la racine du dépôt (installation
éditable, usage local via `Clarke-KPI.command`). Une page inexistante répond
`404`.

## ✅ À faire après chaque mise à jour de la documentation

Chaque fois qu'un fichier markdown couvert est modifié (ou le
`CHANGELOG.md`), **régénérer les pages** et committer les deux ensemble
— le diff git rend visible tout oubli :

```bash
.venv/bin/python -m outils.generer_html
git status --short documentation/html/   # doit montrer les pages à jour
```

## 🧪 Tests

`tests/test_generer_html.py` couvre la génération sur des sources
synthétiques : couverture, rendu markdown (titres, listes, tableaux,
code, émojis), réécriture des liens, déterminisme, suppression des
orphelins et erreur sur source manquante. Les tests de l'en-tête
(`tests/test_web.py`) vérifient le service local des pages et
l'absence d'URL `github.com` dans l'en-tête.
