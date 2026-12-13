# Spec Delta

## MODIFIED Requirements

### Requirement: Déroulante unique des prestations sur les formulaires de dossier

Les formulaires de dossier (création « + Dossier » et modification)
MUST proposer une **seule liste « Prestation »** listant les
prestations actives ; la valeur choisie MUST être le couple enregistré
sur le dossier, et les déroulantes séparées « Nom » et « Détail »
disparaissent. Comme les autres listes de saisie, la liste
« Prestation » est **saisissable** : les couples actifs y sont
proposés en suggestions sous leur libellé calculé, et un libellé
absent des suggestions peut être saisi directement, sans passer par
l'écran « Listes ». À l'enregistrement, le libellé saisi est
décomposé en couple « Nom — Détail » (125), puis résolu :

1. si un couple correspond **sans tenir compte de la casse ni des
   accents** (nom et détail), il est réutilisé sous son orthographe
   enregistrée ;
2. si ce couple est retiré (`actif = 0`), il est **réactivé**
   (`actif = 1`) puis réutilisé ;
3. sinon, le couple est **créé**, actif, et devient la prestation du
   dossier.

#### Scenario: Libellés calculés et défauts de la déroulante

- **WHEN** la liste « Prestation » d'un formulaire de dossier est
  affichée
- **THEN** chaque prestation y porte un libellé calculé —
  « Nom — Détails » si le nom et le détail sont définis, « Nom » seul
  sinon (jamais « Nom — non défini »)
- **AND** quand aucun couple n'est stocké ni saisi (création vierge,
  dossier sans prestation), la liste présente par défaut la valeur
  obligatoire « prestation non définie », et aucune suggestion vide
  n'est proposée

#### Scenario: Libellés calculés de la liste

- **GIVEN** les prestations actives (« Séance », « Famille ») et
  (« Mariage », sans détail)
- **WHEN** le formulaire de création ou de modification d'un dossier
  est affiché
- **THEN** la liste « Prestation » propose « Séance — Famille » et
  « Mariage »
- **AND** aucune déroulante « Détail » séparée n'apparaît

#### Scenario: Création d'un dossier avec une prestation sans détail

- **WHEN** « + Dossier » est validé avec la prestation « Mariage »
- **THEN** la prestation du dossier est le couple (« Mariage », sans
  détail)
- **AND** la carte du dossier affiche « Mariage » seul

#### Scenario: Modification d'un dossier vers une autre prestation

- **GIVEN** un dossier dont la prestation est (« Mariage », « Château »)
- **WHEN** la prestation est modifiée en « Séance — Famille »
- **THEN** la prestation du dossier devient (« Séance », « Famille »)
- **AND** l'écran du dossier affiche « Séance — Famille »

#### Scenario: Pré-sélection de la prestation courante

- **GIVEN** un dossier dont la prestation est (« Mariage », « Château »)
- **WHEN** le formulaire de modification est affiché
- **THEN** la liste « Prestation » présente « Mariage — Château »
  dans son champ

#### Scenario: Re-affichage du formulaire après une erreur

- **GIVEN** une soumission refusée (par exemple téléphone déjà utilisé)
  avec la prestation « Séance — Famille » choisie
- **WHEN** le formulaire est ré-affiché avec les valeurs saisies
- **THEN** la liste « Prestation » maintient « Séance — Famille »
  dans son champ

#### Scenario: Défaut « prestation non définie » sans prestation

- **GIVEN** un dossier sans prestation stockée
- **WHEN** le formulaire de modification est affiché
- **THEN** la liste « Prestation » présente par défaut
  « prestation non définie »

#### Scenario: Saisie d'une prestation inconnue

- **GIVEN** aucune prestation (« Shooting », « Plage ») dans le
  référentiel
- **WHEN** « + Dossier » est validé avec la prestation saisie
  « Shooting — Plage »
- **THEN** le couple (« Shooting », « Plage ») est créé dans le
  référentiel (actif) et devient la prestation du dossier
- **AND** la carte du dossier affiche « Shooting — Plage »
- **AND** le couple apparaît dans la section « Prestations » de
  l'écran « Listes » et dans les suggestions

#### Scenario: Saisie avec casse ou accents différents

- **GIVEN** le couple actif (« Mariage », « Château »)
- **WHEN** le formulaire est validé avec la prestation saisie
  « mariage — chateau »
- **THEN** la prestation du dossier est le couple (« Mariage »,
  « Château ») existant
- **AND** aucun nouveau couple n'est créé

#### Scenario: Prestation retirée puis resaisie

- **GIVEN** le couple (« Shooting », « Plage ») retiré
  (`actif = 0`) depuis l'écran « Listes »
- **WHEN** le formulaire est validé avec la prestation saisie
  « Shooting — Plage »
- **THEN** le couple est réactivé (`actif = 1`) et devient la
  prestation du dossier
- **AND** le couple réapparaît dans la section « Prestations » de
  l'écran « Listes »
