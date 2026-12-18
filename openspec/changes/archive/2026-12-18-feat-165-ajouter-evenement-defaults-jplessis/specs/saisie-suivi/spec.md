# Spec Delta

## ADDED Requirements

### Requirement: Valeurs par défaut du formulaire d'ajout d'événement

Le formulaire « Nouvel événement », ouvert depuis l'écran d'un
dossier, présente toujours les mêmes valeurs initiales, que la
personne du dossier ait déjà des événements ou non : les listes
« Canal du contact », « Provenance » et « Canal de réponse » MUST
être initialisées sur leur valeur obligatoire « non définie », sans
reprendre les valeurs du dernier événement de la personne.

#### Scenario: Ouverture pour une personne ayant déjà des événements

- **GIVEN** la personne du dossier a déjà des événements dont le
  dernier porte « Instagram » en canal du contact
- **WHEN** la page « Nouvel événement » est ouverte depuis l'écran de
  ce dossier
- **THEN** la liste « Canal du contact » sélectionne « canal non
  défini », la liste « Provenance » sélectionne « provenance non
  définie » et la liste « Canal de réponse » sélectionne « canal non
  défini »
- **AND** aucune valeur du dernier événement n'est reprise

#### Scenario: Premier événement d'un dossier

- **WHEN** la page « Nouvel événement » est ouverte depuis l'écran d'un
  dossier dont la personne n'a aucun événement antérieur
- **THEN** le formulaire présente exactement les mêmes valeurs
  initiales que pour une personne ayant déjà des événements

#### Scenario: Valeurs du formulaire

- **WHEN** la page « Nouvel événement » est ouverte depuis l'écran
  d'un dossier
- **THEN** la date vaut aujourd'hui et le commentaire est vide
- **AND** l'action du contact vaut « Demande » et l'action de la
  photographe vaut « Réponse »
- **AND** aucune liste du formulaire ne propose l'option « — »

#### Scenario: Écran de modification inchangé

- **WHEN** l'écran « Modifier un événement » est ouvert
- **THEN** les champs affichent les valeurs stockées de l'événement

## REMOVED Requirements

### Requirement: Pré-remplissage du formulaire pour une personne existante

**Reason**: les valeurs héritées du dernier événement de la personne
peuvent être anciennes ou relever d'un autre dossier de la même
personne : l'utilisatrice enregistre sans s'en rendre compte un
événement neuf avec des valeurs obsolètes, ce qui fausse les
indicateurs par canal et par provenance (US 165).

**Migration**: l'exigence est remplacée par « Valeurs par défaut du
formulaire d'ajout d'événement » : le formulaire démarre toujours sur
les valeurs obligatoires « non définies », comme c'était déjà le cas
pour le premier événement d'une personne. La méthode
`SuiviRepository.dernier_evenement_personne`, qui ne servait qu'à ce
pré-remplissage, est retirée ; les écrans « Modifier un événement » et
le ré-affichage après erreur conservent leur comportement.
