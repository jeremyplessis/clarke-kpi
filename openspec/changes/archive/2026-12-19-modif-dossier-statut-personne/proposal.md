# Proposal

## Why

Dans le formulaire de modification d'un dossier, la liste « Statut » de
la personne présente encore une option vide « — » qui n'existe pas dans
le référentiel `statut_contact` de l'onglet « Listes » (client,
prospect). Cette valeur, héritée de la sémantique « ne pas toucher au
statut stocké » (US 133), est une valeur par défaut fantôme : la spec
`valeurs-obligatoires` fait disparaître l'option « — » de toutes les
listes de saisie, sauf celle-ci. Elle doit disparaître aussi ; la valeur
à présenter par défaut est le statut obligatoire « prospect » (résolu
par identité, comme sur le formulaire « + Dossier »).

## What Changes

- Supprimer l'option vide « — » de la liste « Statut » du formulaire de
  modification d'un dossier : la liste ne propose plus que les valeurs
  du référentiel `statut_contact`.
- Présenter « prospect » (statut obligatoire résolu par identité) comme
  valeur par défaut quand la personne n'a pas de statut stocké ; une
  valeur stockée prime toujours sur le défaut.
- À l'enregistrement, le statut présenté est désormais toujours transmis
  : le vide ne signifie plus « ne pas toucher au statut stocké » ; un
  POST forgé avec un statut vide retombe sur la valeur obligatoire par
  défaut (repli défensif existant, étendu au statut sur cet écran).
- Le comportement « client » reste inchangé : le statut d'une personne
  cliente ne peut pas être ramené à « prospect » (passage client
  définitif, règle US 117).

## Capabilities

### New Capabilities

(néant)

### Modified Capabilities

- `valeurs-obligatoires` : la liste « Statut » du formulaire de
  modification d'un dossier perd son option vide « — » et présente le
  statut obligatoire « prospect » par défaut ; le scénario « Le Statut
  de la modification d'un dossier garde « — » » est remplacé.

## Impact

- `src/clarke_kpi/web/gabarits/modifier_dossier.html` : passage du
  défaut au macro `champ_select` pour le champ `statut_contact`.
- `src/clarke_kpi/web/routes.py` : valeur par défaut du statut dans
  `_valeurs_modification` ; normalisation défensive du statut vide à
  l'enregistrement de la modification.
- `tests/test_web.py` : scénarios de la modification d'un dossier.
- `documentation/technique/` et `documentation/utilisateur/` : mention
  de la sémantique « — = ne pas toucher au statut » à retirer.
