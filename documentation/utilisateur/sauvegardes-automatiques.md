# 💾 Guide : les sauvegardes automatiques de la base

Ce guide explique les fichiers de sauvegarde qui peuvent apparaître à
côté de votre base `clarke-kpi.sqlite3`, et comment revenir en arrière si une
mise à jour de l'application modifiait vos données de façon inattendue.
Il ne suppose aucune connaissance technique.

## 🤖 Pourquoi des sauvegardes apparaissent

L'application entretient elle-même votre base de données : à chaque
mise à jour, elle peut avoir besoin de la moderniser — ajouter une
colonne, réorganiser une liste, rattacher des événements à leurs
dossiers. Ces opérations automatiques sont conçues pour ne rien casser,
mais **avant** chacune d'elles, l'application prend une photo de votre
base : une copie complète, datée et heure, posée juste à côté.

Concrètement, vous pouvez voir apparaître des fichiers nommés ainsi
dans le dossier du projet :

```
clarke-kpi.sqlite3                              ← votre base (l'originale)
clarke-kpi.sqlite3.sauvegarde-2026-12-07T15-30-45
clarke-kpi.sqlite3.sauvegarde-2026-11-28T09-12-03
...
```

Le nom se lit comme une date et une heure : la sauvegarde ci-dessus a
été prise le **7 décembre 2026 à 15 h 30 min 45 s**.

## 🗂️ Combien de sauvegardes, et quand

- **Une seule sauvegarde par lancement** : même si l'application
  enchaîne plusieurs mises à jour de votre base au démarrage, une seule
  photo est prise — celle de l'état avant le lancement.
- **Au maximum 7 sauvegardes** sont conservées. Quand une nouvelle
  arrive, la plus ancienne est supprimée automatiquement : vous n'avez
  rien à nettoyer.
- Une sauvegarde n'est créée **que si quelque chose doit vraiment être
  modifié**. Un lancement ordinaire sur une base à jour n'en crée
  aucune : les fichiers n'apparaissent qu'aux moments où l'application
  modernise votre base.
- Vous pouvez les reconnaître sans risque d'erreur : leur nom commence
  toujours par celui de votre base (`clarke-kpi.sqlite3`), suivi de
  `.sauvegarde-` et de la date.

## ↩️ Revenir en arrière (restauration)

Chaque sauvegarde est une base complète : il suffit de remplacer
l'actuelle par la sauvegarde choisie. À faire **application fermée** :

1. **Fermez l'application** (fermez la fenêtre du Terminal).
2. Dans le dossier du projet, renommez votre base actuelle pour la
   mettre de côté, par exemple `clarke-kpi.sqlite3.abîmee`.
3. Copiez la sauvegarde choisie et nommez la copie `clarke-kpi.sqlite3`
   (exactement ce nom, sans la partie `.sauvegarde-…`).
4. Relancez l'application : elle démarre sur l'état de la sauvegarde
   et rejoue ses vérifications habituelles sans rien perdre.

> **Exemple concret** : après une mise à jour, vous constatez que des
> événements ont été rattachés au mauvais dossier. Fermez
> l'application, remplacez `clarke-kpi.sqlite3` par la sauvegarde datée juste
> avant la mise à jour, relancez : tout est revenu comme avant.

## 🧹 Faut-il les supprimer soi-même ?

Non, sauf besoin d'espace disque : la rotation automatique s'en charge
et n'en garde que 7. Si vous supprimez manuellement la plus récente
par erreur, vous perdez ce témoin ; en cas de doute, laissez-les en
place — chaque fichier ne dépasse pas la taille de votre base.

## 🔗 Pour aller plus loin

- Le détail technique du mécanisme (détection, copie atomique,
  rotation) est décrit dans la
  [documentation technique](../technique/sauvegarde-bdd.md).
