# 🔌 Guide : l'onglet GA4 (données Google Analytics)

Ce document décrit l'onglet **GA4** de l'application, qui récupère les
données de fréquentation du site — visiteurs, canaux d'arrivée, requêtes
de recherche — directement depuis **Google Analytics 4**, sans saisie
manuelle.

**Parcours pour récupérer ses données** :

```mermaid
flowchart LR
    A["🏠 Ouvrir l'application"] --> B["🔌 Cliquer sur « GA4 »<br/>dans la barre de navigation"]
    B --> C["🔢 Saisir le Property ID<br/>et choisir la période"]
    C --> D["🖱️ « Récupérer les données GA4 »"]
    D --> E["✅ Message de confirmation<br/>« N mois récupérés »"]
```

## 🔑 La préparation (une seule fois)

La première utilisation demande un petit réglage côté Google, décrit
pas à pas dans la documentation technique
([connecteur-ga4.md](../technique/connecteur-ga4.md), section « Créer
le compte de service ») :

1. télécharger une **clé** (fichier JSON) depuis Google Cloud Console
   et la nommer `ga4-credentials.json` à la racine du projet — ce
   fichier reste sur votre ordinateur, il n'est jamais partagé ;
2. donner à Google Analytics un accès en **Lecteur** au compte de
   service associé ;
3. noter le **Property ID** (numéro de la propriété, visible dans
   GA4 → Admin → Propriété).

Sans cette préparation, l'onglet GA4 affiche un message explicite —
rien ne casse, aucune donnée n'est touchée.

## 🖥️ Récupérer une période

1. Ouvrir l'onglet **GA4** ;
2. saisir le **Property ID** (le champ se pré-remplit si la variable
   `KPI_GA4_PROPERTY_ID` est configurée) ;
3. choisir le **mois et l'année de début** puis **de fin** de la
   période à récupérer ;
4. cliquer sur **« Récupérer les données GA4 »**.

La page confirme alors le nombre de mois récupérés et affiche la date
du **dernier relevé** enregistré.

## 🔁 Relancer sans risque

Une récupération peut être relancée sur une période déjà traitée —
y compris pour corriger un relevé après coup : les nouvelles valeurs
**remplacent** les anciennes, rien n'est jamais dupliqué. Les relevés
venant du connecteur sont marqués d'origine `api`, ceux de l'import du
classeur restent `manuel`.

## ⚠️ Messages d'erreur possibles

| Message | Que faire ? |
|---|---|
| « Clé du compte de service introuvable » | le fichier `ga4-credentials.json` n'est pas à la racine du projet : le replacer |
| « Clé du compte de service invalide » | re-télécharger la clé JSON depuis Google Cloud Console |
| « "G-…" est l'ID de mesure… » | tu as saisi l'ID de mesure du flux (`G-…`) : il faut le **nombre** du Property ID (GA4 → Admin → Propriété → Détails de la propriété) |
| « Propriété GA4 … inaccessible » | vérifier le Property ID, l'accès Lecteur du compte de service et la connexion internet |

Dans tous les cas, **aucune donnée n'est modifiée** tant que la
récupération n'a pas réussi.
