# Proposal : Fusionner deux dossiers

## Why

Des dossiers dupliqués peuvent exister (saisies en double, rattachements
successifs d'une même personne). Aujourd'hui, il n'existe aucun moyen de
regrouper deux dossiers : l'utilisatrice doit supprimer l'un des deux et
ressaisir ou déplacer les événements un par un.

## What Changes

- Ajouter un bouton « Fusionner » (icône au choix, ex. deux flèches
  convergentes) dans l'écran de détails d'un dossier.
- Le dossier affiché est le **dossier cible** de la fusion.
- Au clic sur le bouton : présentation d'une liste des autres dossiers
  (dossiers **sources** candidats), avec sélection puis confirmation
  explicite.
- À la confirmation :
  - les personnes (rattachements `personne.dossier_id`) et les événements
    (`suivi_activite.dossier_id`) du dossier source sont rattachés au
    dossier cible ;
  - le dossier source est supprimé.

## Capabilities

### New Capabilities
- `fusion-dossiers` : fusion d'un dossier source dans le dossier affiché
  (cible).

## Impact

- `src/clarke_kpi/web/routes.py` : routes GET (liste des dossiers
  candidats) et POST (fusion).
- `src/clarke_kpi/bdd/modeles.py` : opérations de rattachement
  (`DossierRepository` et/ou `SuiviRepository`).
- `src/clarke_kpi/web/gabarits/dossier_detail.html` et un nouveau gabarit
  de sélection/confirmation.
- Tests : `tests/test_web.py` (ou fichier dédié).
