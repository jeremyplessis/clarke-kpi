# Design

## Context

Un dossier porte aujourd'hui une seule personne (`dossier.personne_id`,
NOT NULL) ; la spec `contacts-dossiers` et le code (us-175) viennent de
refondre la gestion des coordonnées de la personne (listes dynamiques).
L'écran du dossier (`dossier_detail.html`) affiche déjà les événements
en lignes cliquables avec une icône 🗑️ en bout **gauche** de ligne et
un script générique `tr.ligne-cliquable` — le pattern demandé pour les
personnes existe donc déjà pour les événements.

Voir proposal.md pour la motivation et les décisions validées par
l'utilisateurice (principal modifiable mais non détachable, détachement
simple, formulaire d'ajout identique au bloc personne de
« + Dossier », événements rattachés au dossier sans choix de personne).

## Goals / Non-Goals

**Goals :**

- Plusieurs personnes par dossier avec un contact principal unique ;
- Gestion des personnes à l'écran du dossier (ajout, détachement,
  modification, désignation du principal) sur le modèle des lignes
  d'événements ;
- Migration idempotente des bases existantes.

**Non-Goals :**

- Suppression d'une personne de la base (le détachement préserve la
  personne) ;
- Rattachement d'une même personne à l'échelle d'un événement ;
- Historique des rattachements / changements de principal.

## Decisions

1. **Table d'association `dossier_personne` + colonne `personne_id`
   conservée et synchronisée.**
   `dossier_personne(dossier_id, personne_id, principale NOT NULL
   DEFAULT 0, UNIQUE(dossier_id, personne_id))`, avec un index partiel
   garantissant **au plus une personne principale par dossier**
   (`UNIQUE(dossier_id) WHERE principale = 1`).
   La colonne `dossier.personne_id` est gardée et mise à jour à chaque
   désignation du principal : les très nombreuses requêtes existantes
   qui joignent `dossier → personne` (cartes, filtres, import,
   rattachement des orphelins, cycle de vie) continuent de fonctionner
   sans réécriture. *Alternative écartée* : supprimer la colonne et
   tout réécrire sur la table d'association — risque élevé et faible
   bénéfice pour une application mono-utilisatrice.

2. **Migration idempotente à l'ouverture** (même mécanisme que les
   migrations us-175) : création de la table si absente, puis
   insertion d'une ligne `principale = 1` pour chaque dossier d'après
   sa colonne `personne_id`, sans toucher aux lignes existantes.

3. **La personne technique des événements est le contact principal.**
   `suivi_activite.personne_id` reste NOT NULL : à l'ajout d'un
   événement depuis l'écran du dossier, il reçoit la personne
   principale. Aucun choix de personne n'apparaît dans le formulaire
   (comportement demandé : l'événement est rattaché au dossier). Les
   filtres et KPI lisent désormais les personnes via la table
   d'association quand c'est pertinent.

4. **Cartes de dossier : contact principal explicite.**
   `lister_cartes()` lit le contact principal (colonne `personne_id`
   synchronisée) pour le nom (avec repli téléphone → email → Instagram
   si le nom est vide) et le statut. Les filtres de personnes
   (nom, téléphone, email, statut) passent sur un filtrage via
   `dossier_personne` (le dossier passe si l'une de ses personnes
   correspond).

5. **Routes web dédiées, pattern des événements** :
   - `GET/POST /dossier/<id>/personne/ajouter` (formulaire, mêmes
     règles de validation que le bloc personne de « + Dossier ») ;
   - `GET/POST /dossier/<id>/personne/<pid>/detacher` (page de
     confirmation puis détachement, refus pour le principal) ;
   - `GET/POST /dossier/<id>/personne/<pid>/modifier` (nom, coordonnées
     et statut ; le nom suit la règle anti-doublon par nom normalisé) ;
   - `POST /dossier/<id>/personne/<pid>/principale` (désignation,
     vérification d'origine).
   Toutes les écritures vérifient l'en-tête `Origin` ; les URL restent
   sous le préfixe `/dossier/<id>/…` pour les retours contextuels.

6. **Gabarit** : une section « Personnes du dossier » dans
   `dossier_detail.html` réutilise le pattern des lignes d'événements
   (même script `ligne-cliquable`, même pastille de surlignage),
   poubelle à gauche, badge « contact principal », action « Définir
   comme contact principal » en lien distinct (ignoré par le clic de
   ligne comme la poubelle). Le formulaire d'ajout réutilise le
   partiel de coordonnées de us-175 (`_coordonnees.html`).

7. **Modification d'un dossier recentrée sur la prestation** (ajustement
   du 22/12/2026) : le formulaire de modification d'un dossier (98) ne
   porte plus que la prestation — les personnes du dossier (nom,
   coordonnées, statut) se modifient depuis les lignes de l'écran du
   dossier. *Justification* : avec plusieurs personnes par dossier, le
   bloc personne du formulaire n'avait plus de sens (il ne pouvait
   viser qu'une personne) ; l'écran du dossier est le lieu naturel de
   la gestion des personnes. La remontée automatique du formulaire de
   personne en mode modification ne vide jamais les listes saisies :
   le nom n'est qu'une donnée de la fiche, pas son identifiant.

## Risks / Trade-offs

- [Colonne `personne_id` désynchronisée de la table d'association] →
  toute écriture du rattachement passe par une seule méthode du
  `DossierRepository` qui met à jour les deux dans la même transaction ;
  test d'invariance (principal ↔ `personne_id`).
- [Index partiel « au plus une principale » non supporté sur de vieux
  SQLite] → SQLite supporte les index partiels depuis 3.8.0 ; la
  version embarquée du projet est largement supérieure.
- [Détachement accidentel d'une personne] → page de confirmation,
  comme la suppression d'un dossier ; détachement réversible en
  re-ajoutant la personne.
- [Filtres multi-personnes plus coûteux] → jointure sur
  `dossier_personne` indexée ; la liste reste paginée et la base
  minuscule.
- [Renommage d'une personne partagée par plusieurs dossiers] → le
  renommage modifie l'entité partout (comportement voulu) ; l'anti-
  doublon par nom normalisé interdit la collision avec une autre
  personne existante.

## Migration Plan

1. Ouvrir la base : création de `dossier_personne` + index si absents ;
2. peuplement depuis `dossier.personne_id` (idempotent) ;
3. aucun code ne dépend d'une version antérieure : le schéma est
   migré au démarrage avant de servir. Rollback : la colonne
   `dossier.personne_id` reste juste ; supprimer la table
   d'association restaurait l'état antérieur.

## Open Questions

_(aucune — les points ouverts ont été tranchés avec l'utilisateurice :
principal modifiable mais non détachable, détachement simple, formula
d'ajout identique au bloc personne, événements rattachés au dossier)_
