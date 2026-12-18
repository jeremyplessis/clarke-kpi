# Proposal

## Why

Sur l'écran « Dossiers », l'état affiché d'un dossier ouvert est aujourd'hui
déduit du dernier événement **marquant** parmi une liste figée
(`Réservation`, `RDV`, `Devis`, `Paiement`), avec repli sur « Demande ». Cette
règle ignore les autres actions du contact (Réponse, Relance, Signature…),
pourtant éditables dans le référentiel, et ne reflète donc pas la dernière
interaction réelle du contact. L'utilisateurice veut voir, pour chaque dossier
de client ou de prospect, la dernière « Action du contact » portée par les
événements du dossier.

## What Changes

- L'état affiché d'un dossier **ouvert** devient la dernière « Action du
  contact » (hors « - ») portée par les événements du dossier, dans l'ordre de
  saisie (la plus récente), avec repli sur « Demande » si aucun événement
  n'en porte.
- L'état affiché d'un dossier **fermé** reste son motif de fermeture
  (Confirmation, Refus, Ghost), inchangé.
- Les actions purement photographe (Devis, Confirmation…) sans action du
  contact ne déterminent plus l'état d'un dossier ouvert : un événement dont
  l'action du contact est « - » est ignoré lors de la recherche.
- La constante `ACTIONS_MARQUANTES` et la notion d'« événement marquant »
  disparaissent du calcul de l'état.

## Capabilities

### New Capabilities

- aucune.

### Modified Capabilities

- `contacts-dossiers` : le requirement « État et fermeture du dossier (Ghost
  inclus) » change la règle de déduction de l'état affiché d'un dossier
  ouvert — dernière « Action du contact » réelle au lieu du dernier
  événement marquant.

## Impact

- `src/kpi/bdd/modeles.py` : `DossierRepository.etat_affichage()` (nouvelle
  règle pour les dossiers ouverts, suppression de `ACTIONS_MARQUANTES`) et
  ses docstrings.
- `src/kpi/web/routes.py` : rien à changer (l'état est calculé par le
  repository, le filtre avancé « État » compare la même valeur) ; à vérifier.
- Tests : `tests/test_bdd.py` (tests `test_etat_affichage_*` à adapter et à
  compléter), `tests/test_web.py` (états attendus sur les cartes).
- Documentation : dossier technique et utilisateur décrivant la règle
  actuelle de l'état.
