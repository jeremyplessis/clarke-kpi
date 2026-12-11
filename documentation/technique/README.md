# 🛠️ Documentation technique

Ce volet s'adresse aux personnes qui développent ou maintiennent l'application.
Retour à l'[index général](../README.md).

## 📑 Table des matières

| Document | Contenu |
|---|---|
| [`analyse-classeur-excel.md`](analyse-classeur-excel.md) | 📊 Analyse du classeur `KPI.xlsx` d'origine : onglets, règles de calcul observées, valeurs témoins pour les tests |
| [`architecture.md`](architecture.md) | 🏗️ Architecture de l'application : décisions actées, stack technique, modèle de données SQLite, indicateurs, feuille de route |
| [`connecteur-ga4.md`](connecteur-ga4.md) | 🔌 Connecteur GA4 : création du compte de service Google, page `/ga4`, stockage idempotent dans les tables GA, tests |
| [`import-initial.md`](import-initial.md) | 📥 Guide de l'import initial du classeur vers SQLite et tests associés |
| [`generation-html.md`](generation-html.md) | 🖨️ Génération des pages HTML de la documentation et du CHANGELOG : script `outils/generer_html.py`, arborescence `documentation/html/`, service local `/documentation` |
| [`lancement-application.md`](lancement-application.md) | 🚀 Fonctionnement du lanceur `KPI.command` : uv, installation automatique, synchronisation de l'environnement, garde-fous |
| [`listes-saisissables.md`](listes-saisissables.md) | ✍️ Listes saisissables des formulaires : motif `input` + `datalist`, résolution à l'enregistrement (rapprochement normalisé, réactivation, création) |
| [`sauvegarde-bdd.md`](sauvegarde-bdd.md) | 💾 Sauvegardes horodatées automatiques de la base : détection en lecture seule, copie atomique, rotation à 7, restauration manuelle |
| [`valeurs-obligatoires.md`](valeurs-obligatoires.md) | 🔒 Valeurs obligatoires des listes déroulantes : catalogue centralisé, amorçage à l'ouverture, protection contre le retrait, résolution par identité (rôle canonique) |
| [`versionnement-package.md`](versionnement-package.md) | 🏷️ Versionnement du package : tags git → setuptools-scm → métadonnées pip/uv → affichage dans l'UI, piège du tiret (bug 82) |

## 🔗 Lectures croisées

- Les règles de calcul détaillées dans l'[analyse du classeur](analyse-classeur-excel.md)
  sont implémentées par le moteur décrit dans l'[architecture](architecture.md).
- La procédure d'[import initial](import-initial.md) s'appuie sur le modèle de données
  défini dans l'[architecture](architecture.md).
