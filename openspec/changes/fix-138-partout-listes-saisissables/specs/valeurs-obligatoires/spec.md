# Spec Delta

## MODIFIED Requirements

### Requirement: Valeur obligatoire unique sélectionnée par défaut dans les listes de saisie

Sur les écrans de saisie et de modification de dossier (« + Dossier »,
modification d'un dossier) comme d'événement (ajout, modification,
ré-affichage après erreur), toute liste — déroulante ou saisissable —
dont le référentiel possède exactement une valeur obligatoire SHALL
présenter cette valeur par défaut à la place de l'option vide « — ».
La saisie libre d'une autre valeur (138) remplace ce défaut ;
une valeur vide à la soumission retombe toujours sur la valeur
obligatoire.

#### Scenario: Exceptions et valeur stockée

- **WHEN** les listes de ces écrans sont affichées
- **THEN** l'option vide « — » disparaît de ces listes
- **AND** exceptions : « Action du contact » a « Demande » pour
  valeur par défaut ; le Statut, bien que portant deux valeurs
  obligatoires, présente « prospect » par défaut sur le formulaire
  « + Dossier » (et y perd son option « — »)
- **AND** une valeur stockée prime toujours sur le défaut

#### Scenario: Défauts du formulaire « + Dossier »

- **GIVEN** le formulaire « + Dossier » affiché sans valeur saisie
- **THEN** « Prestation » présente « prestation non définie »,
  « Canal du contact » et « Canal de réponse » présentent
  « canal non défini », « Provenance » présente
  « provenance non définie », « Action de la photographe » présente
  « action non définie »
- **AND** « Action du contact » présente « Demande »
- **AND** « Statut » présente « prospect » et ne propose plus
  l'option « — »

#### Scenario: Défauts du formulaire d'événement

- **GIVEN** le formulaire d'ajout d'un événement affiché depuis
  l'écran d'un dossier
- **THEN** « Canal du contact » et « Canal de réponse » présentent
  « canal non défini », « Provenance » présente
  « provenance non définie », « Action de la photographe » présente
  « action non définie »
- **AND** « Action du contact » présente « Demande »
- **AND** aucune de ces listes ne propose l'option « — »

#### Scenario: Défaut en modification sans valeur stockée

- **GIVEN** un événement stocké sans canal du contact
- **WHEN** son formulaire de modification est affiché
- **THEN** la liste « Canal du contact » présente
  « canal non défini »

#### Scenario: La valeur stockée prime sur le défaut

- **GIVEN** un événement stocké avec le canal du contact « Instagram »
- **WHEN** son formulaire de modification est affiché
- **THEN** la liste « Canal du contact » présente « Instagram »,
  pas « canal non défini »

#### Scenario: La saisie libre remplace le défaut, le vide le restaure

- **GIVEN** le formulaire « + Dossier » affiché
- **WHEN** « Canal du contact » reçoit la saisie « Snapchat »
- **THEN** « Snapchat » remplace le défaut « canal non défini » dans
  le champ (et est créée à l'enregistrement, 138)
- **WHEN** « Tout effacer » est activé, ou le champ est vidé puis
  soumis
- **THEN** le champ présente à nouveau « canal non défini », et
  l'événement enregistré porte « canal non défini »

#### Scenario: Le Statut de la modification d'un dossier garde « — »

- **GIVEN** le formulaire de modification d'un dossier affiché
- **THEN** la liste « Statut » propose « — » : le vide y signifie
  « ne pas toucher au statut stocké »

#### Scenario: Le défaut du Statut alimente la création

- **WHEN** « + Dossier » est validé sans toucher au champ Statut
- **THEN** la personne créée porte le statut obligatoire
  « prospect » (résolu par identité)
