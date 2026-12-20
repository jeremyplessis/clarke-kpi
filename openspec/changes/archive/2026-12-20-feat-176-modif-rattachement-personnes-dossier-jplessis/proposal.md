# Proposal

## Why

Aujourd'hui un dossier n'est rattaché qu'à une seule personne
(`dossier.personne_id`). En pratique, un même dossier — un mariage, une
séance de famille — concerne souvent plusieurs personnes : le couple,
plusieurs membres d'une famille. Il faut pouvoir rattacher plusieurs
personnes à un même dossier, l'une d'elles étant le contact principal,
et les manipuler depuis l'écran du dossier comme les événements.

## What Changes

- **BREAKING** : la relation dossier ↔ personne passe de
  `dossier.personne_id` (une personne) à une table d'association
  `dossier_personne` (plusieurs personnes), dont une seule est le
  **contact principal**. La colonne `dossier.personne_id` est conservée
  et toujours synchronisée avec la personne principale (les requêtes et
  l'import existants ne changent pas).
- Migration idempotente à l'ouverture de la base : chaque dossier
  existant reçoit une ligne `dossier_personne` (principale) pour sa
  personne actuelle.
- La **vue miniature du dossier** (carte de la liste des dossiers)
  affiche le nom du contact principal — à défaut son téléphone, à défaut
  son adresse email, à défaut son compte Instagram — ainsi que son
  statut (étiquette existante, lue sur le contact principal).
- L'écran du dossier affiche une section **« Personnes du dossier »** :
  chaque personne rattachée y est une ligne, présentée comme les lignes
  d'événements :
  - icône 🗑️ au bout gauche de la ligne : **détache** la personne du
    dossier (confirmation, la personne reste en base avec ses
    coordonnées et ses autres dossiers) ;
  - clic sur la ligne : ouvre la **modification de la personne**
    (coordonnées et statut ; le nom n'est pas figé, il peut également être modifié) ;
  - le contact principal porte un badge « contact principal » et ne
    peut pas être détaché tant qu'il est principal ;
  - chaque ligne non principale propose de **définir la personne comme
    contact principal** (le principal précédent redevient une personne
    rattachée ordinaire).
- Un lien **« Ajouter une personne »** en tête du dossier ouvre un
  formulaire identique au bloc personne de « + Dossier » : champ nom
  avec remontée automatique des coordonnées si la personne existe
  (elle est alors rattachée telle quelle), création avec coordonnées si
  elle est inconnue (au moins une coordonnée obligatoire, unicité par
  type parmi toutes les personnes). Rattacher une personne déjà
  rattachée au dossier est refusé avec un message clair.
- Les événements restent rattachés **au dossier**, pas à une personne :
  aucun choix de personne n'apparaît dans le formulaire d'événement ;
  à l'enregistrement depuis l'écran du dossier, la colonne technique
  `suivi_activite.personne_id` reçoit la personne principale.
- Le formulaire de **modification d'un dossier** (98) ne porte plus que
  la **prestation** : les personnes du dossier (nom, coordonnées,
  statut) se modifient désormais depuis l'écran du dossier, en cliquant
  sur leur ligne dans « Personnes du dossier ».
- Le filtre « personne » de la liste des dossiers porte sur toutes les
  personnes rattachées (nom, téléphone, email, statut) : un dossier
  apparaît si l'une de ses personnes correspond. *(hypothèse soumise à
  validation, confirmée par l'utilisateurice)*

## Capabilities

### New Capabilities

_(aucune)_

### Modified Capabilities

- `contacts-dossiers` : la relation dossier ↔ personne passe d'une
  personne unique à plusieurs personnes rattachées avec un contact
  principal (table d'association + migration), l'écran du dossier gère
  les personnes rattachées en lignes (ajout, détachement, modification,
  désignation du principal) et la carte de dossier affiche le contact
  principal ; les filtres de personnes s'étendent à toutes les
  personnes rattachées.

## Impact

- `src/clarke_kpi/bdd/connexion.py` : nouvelle table `dossier_personne`
  (index uniques), migration idempotente des dossiers existants.
- `src/clarke_kpi/bdd/modeles.py` : `DossierRepository` (personnes d'un
  dossier, désignation du principal, synchronisation `personne_id`),
  `PersonneRepository` (rattachement), exceptions.
- `src/clarke_kpi/web/routes.py` : routes d'ajout / détachement /
  modification / désignation principale d'une personne du dossier,
  alimentation de `dossier_detail.html` et des cartes.
- `src/clarke_kpi/web/gabarits/dossier_detail.html` : section
  « Personnes du dossier » (lignes cliquables, poubelle, badge
  principal, lien « Ajouter une personne ») ; nouveau gabarit de
  formulaire (ajout et modification d'une personne).
- Filtres de la liste des dossiers (`lister_cartes`, `_filtrer_cartes`).
- Tests : `tests/test_bdd.py`, `tests/test_web.py`.
