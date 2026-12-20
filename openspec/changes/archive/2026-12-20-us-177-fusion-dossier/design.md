# Design : Fusion de dossiers

## Context

Des dossiers dupliqués existent (saisies en double). Depuis us-176, un
dossier porte ses événements (`suivi_activite.dossier_id`) et ses
personnes rattachées (table `dossier_personne`, contrainte
`UNIQUE(dossier_id, personne_id)` et index partiel unique sur le
contact principal). Toute fusion doit respecter ces deux contraintes
sous peine d'échec de clé étrangère à la suppression du dossier source.

## Goals / Non-Goals

**Goals :**
- Regrouper deux dossiers sans perdre aucun événement ni rattachement
- Garder la cohérence de `dossier_personne` (pas de doublon, un seul
  contact principal par dossier)
- Obliger une confirmation explicite avant toute écriture

**Non-Goals :**
- Fusion en masse (plusieurs sources d'un coup)
- Fusion de personnes (autre mécanique, hors périmètre)
- Restauration après fusion (l'action est définitive)

## Decisions

### Decision 1 : Le dossier affiché est la cible

Le bouton « Fusionner » vit sur l'écran du dossier cible : l'utilisa-
trice ouvre le dossier qu'elle veut conserver, puis choisit le source.
Cohérent avec le geste existant (les icônes d'action de l'en-tête
agissent sur le dossier affiché).

### Decision 2 : Une méthode unique `DossierRepository.fusionner()`

La fusion est une opération de données : elle vit dans le repository
(pattern repository, aucune écriture SQL hors de `modeles.py`), dans
une transaction validée par la route. Ordre des opérations :

1. `UPDATE suivi_activite SET dossier_id = cible WHERE dossier_id = source` ;
2. transfert des rattachements `dossier_personne` avec
   `INSERT OR IGNORE` — tous en `principale = 0` pour ne pas heurter
   l'index partiel unique si la cible a déjà son contact principal ;
   le contact principal du source n'est promu que si la cible n'en a
   pas ;
3. suppression des lignes `dossier_personne` du source puis du dossier
   source (`DELETE FROM dossier`).

`INSERT OR IGNORE` avec `principale = 1` du source aurait été rejeté
en bloc quand la cible a déjà un principal : la personne du source
aurait disparu au lieu d'arriver en secondaire.

### Decision 3 : Sélection puis confirmation en deux temps

- `GET /dossier/{id}/fusionner` : écran de choix du source
  (déroulante des autres dossiers, issue de `lister_cartes()`) ;
- `POST` sans `confirmer=oui` : réaffichage du gabarit en mode
  confirmation (résumé + champ caché) ;
- `POST` avec `confirmer=oui` : fusion puis redirection vers l'écran
  du dossier cible.

Le même gabarit `fusion_dossier.html` porte les deux états ; la
vérification `Origin` et le refus d'auto-fusion (400) protègent le
POST, comme pour la suppression.

## Risques / Trade-offs

- La fusion est définitive (pas d'annulation) : la confirmation
  explicite et le rappel d'irréversibilité limitent le risque.
- Une base très ancienne sans ligne `dossier_personne` pour la cible
  est gérée : la promotion du principal du source ne se déclenche que
  si la cible n'a aucun principal.
