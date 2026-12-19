# Spec Delta

## REMOVED Requirements

### Requirement: Valeur obligatoire unique sélectionnée par défaut dans les listes de saisie

**Reason** : le scénario « Le Statut de la modification d'un dossier
garde « — » » pérennise une option vide « — » absente du référentiel
`statut_contact` ; la sémantique « le vide signifie ne pas toucher au
statut stocké » est abandonnée. Un scénario ne pouvant pas être retiré
isolément d'un requirement modifié, le requirement est retiré puis
recréé sous un nouveau nom.

**Migration** : le requirement « Listes de saisie sans option vide,
défaut obligatoire sélectionné » (ci-dessous) reprend l'intégralité des
scénarios encore valables et remplace le scénario « — » par les
scénarios du défaut « prospect » sur la modification d'un dossier.

## ADDED Requirements

### Requirement: Listes de saisie sans option vide, défaut obligatoire sélectionné

Sur les écrans de saisie et de modification de dossier (« + Dossier »,
modification d'un dossier) comme d'événement (ajout, modification,
ré-affichage après erreur), toute liste déroulante dont le référentiel
possède exactement une valeur obligatoire SHALL présenter cette valeur
sélectionnée par défaut à la place de l'option vide « — ».

#### Scenario: Exceptions et valeur stockée

- **WHEN** les listes de ces écrans sont affichées
- **THEN** l'option vide « — » disparaît de ces listes
- **AND** « Action du contact » présente « Demande » et « Action de
  la photographe » présente « Réponse » (valeur obligatoire unique
  de leur référentiel respectif)
- **AND** seule exception : le Statut, bien que portant deux valeurs
  obligatoires, présente « prospect » par défaut sur le formulaire
  « + Dossier » comme sur la modification d'un dossier (et perd son
  option « — » sur les deux écrans)
- **AND** une valeur stockée prime toujours sur le défaut

#### Scenario: Défauts du formulaire « + Dossier »

- **GIVEN** le formulaire « + Dossier » affiché sans valeur saisie
- **THEN** « Prestation » présente « prestation non définie »,
  « Canal du contact » et « Canal de réponse » présentent
  « canal non défini », « Provenance » présente
  « provenance non définie »
- **AND** « Action du contact » présente « Demande »
- **AND** « Action de la photographe » présente « Réponse »
- **AND** « Statut » présente « prospect » et ne propose plus
  l'option « — »

#### Scenario: Défauts du formulaire d'événement

- **GIVEN** le formulaire d'ajout d'un événement affiché depuis
  l'écran d'un dossier
- **THEN** « Canal du contact » et « Canal de réponse » présentent
  « canal non défini », « Provenance » présente
  « provenance non définie »
- **AND** « Action du contact » présente « Demande »
- **AND** « Action de la photographe » présente « Réponse »
- **AND** aucune de ces listes ne propose l'option « — »

#### Scenario: Repli d'un champ vide sur la valeur obligatoire

- **GIVEN** le formulaire d'ajout d'un événement affiché
- **WHEN** il est soumis avec « Action de la photographe » vide
  (POST forgé : la liste n'offre pas de choix vide)
- **THEN** l'événement stocké porte « Réponse » comme action de la
  photographe

#### Scenario: Défaut en modification sans valeur stockée

- **GIVEN** un événement stocké sans canal du contact
- **WHEN** son formulaire de modification est affiché
- **THEN** la liste « Canal du contact » sélectionne
  « canal non défini »

#### Scenario: La valeur stockée prime sur le défaut

- **GIVEN** un événement stocké avec le canal du contact « Instagram »
- **WHEN** son formulaire de modification est affiché
- **THEN** la liste « Canal du contact » sélectionne « Instagram »,
  pas « canal non défini »

#### Scenario: Le Statut de la modification d'un dossier sans statut stocké

- **GIVEN** le formulaire de modification d'un dossier affiché pour
  une personne sans statut stocké
- **THEN** la liste « Statut » propose « prospect » (statut
  obligatoire résolu par identité) et ne propose plus l'option
  vide « — »
- **AND** si le formulaire est enregistré sans toucher au champ
  Statut, la personne reçoit le statut « prospect » : le vide ne
  signifie plus « ne pas toucher au statut stocké »

#### Scenario: Le Statut stocké prime sur la modification d'un dossier

- **GIVEN** le formulaire de modification d'un dossier affiché pour
  une personne dont le statut stocké est « client »
- **THEN** la liste « Statut » sélectionne « client » et ne propose
  pas d'option vide

#### Scenario: Le Statut vide d'un POST forgé retombe sur le défaut

- **GIVEN** le formulaire de modification d'un dossier soumis avec
  « Statut » vide (POST forgé : la liste n'offre pas de choix vide)
- **WHEN** l'enregistrement est traité
- **THEN** le statut stocké de la personne devient la valeur
  obligatoire par défaut « prospect » (résolu par identité)

#### Scenario: Le défaut du Statut alimente la création

- **WHEN** « + Dossier » est validé sans toucher au champ Statut
- **THEN** la personne créée porte le statut obligatoire
  « prospect » (résolu par identité)
