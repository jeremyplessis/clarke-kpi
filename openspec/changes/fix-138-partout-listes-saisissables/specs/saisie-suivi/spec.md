# Spec Delta

## RENAMED Requirements

- FROM: ### Requirement: Liste fermée pour le référentiel `action` à la saisie web
- TO: ### Requirement: Listes saisissables des valeurs de référentiel dans les formulaires web

## MODIFIED Requirements

### Requirement: Listes saisissables des valeurs de référentiel dans les formulaires web

Les listes **Action du contact**, **Canal du contact**, **Provenance**,
**Action de la photographe** et **Canal de réponse** des formulaires
web (« + Dossier », ajout et modification d'événement, ré-affichage
après erreur inclus) MUST se comporter comme le champ
« Personne - Nom » : elles proposent en suggestions les valeurs
**actives** du référentiel correspondant, et une valeur absente des
suggestions MUST pouvoir être saisie directement, sans passer par
l'écran « Listes ». Une valeur retirée (`actif = 0`) n'apparaît pas
dans les suggestions.

À l'enregistrement, une valeur saisie non vide est résolue ainsi :

1. si une valeur du référentiel correspond **sans tenir compte de la
   casse ni des accents**, elle est réutilisée sous son orthographe
   enregistrée (aucun quasi-doublon créé) ;
2. si cette valeur correspondante est retirée (`actif = 0`), elle est
   **réactivée** (`actif = 1`) puis réutilisée — même logique que le
   ré-ajout manuel depuis l'écran « Listes » ;
3. sinon, la valeur est **créée** dans le référentiel, active, et
   utilisée pour l'événement.

Une valeur vide à la soumission retombe sur la valeur obligatoire
par défaut (voir la capability `valeurs-obligatoires`). L'import
initial depuis le classeur Excel conserve son comportement de
création automatique des valeurs inconnues.

#### Scenario: Saisie d'une action inconnue

- **WHEN** le formulaire web est soumis avec `action_public = "rdv programmé 20/02"` (valeur absente du référentiel `action`)
- **THEN** l'événement est enregistré avec cette action
- **AND** la valeur est créée dans le référentiel `action` (active) et apparaît dans l'écran « Listes » et dans les suggestions

#### Scenario: Saisie d'une action connue

- **WHEN** le formulaire web est soumis avec `action_public = "Demande"` (valeur active du référentiel)
- **THEN** l'événement est enregistré normalement

#### Scenario: Saisie avec casse ou accents différents

- **GIVEN** le référentiel `canal` contient « Instagram »
- **WHEN** le formulaire est soumis avec `canal = "instagram"`
- **THEN** l'événement est enregistré avec le canal « Instagram » (orthographe enregistrée)
- **AND** aucune nouvelle valeur n'est créée dans le référentiel `canal`

#### Scenario: Action retirée de la liste

- **GIVEN** une valeur de `action` retirée (`actif = 0`) depuis l'écran « Listes »
- **WHEN** le formulaire est soumis avec cette valeur
- **THEN** la valeur est réactivée (`actif = 1`) et l'événement est enregistré avec elle
- **AND** la valeur réapparaît dans l'écran « Listes » et dans les suggestions

#### Scenario: Valeur vide à la soumission

- **WHEN** le formulaire est soumis avec `canal` vide (POST forgé)
- **THEN** l'événement est enregistré avec la valeur obligatoire « canal non défini » (comportement 133 inchangé)

#### Scenario: Import Excel avec valeur inconnue

- **WHEN** l'import initial rencontre une action absente du référentiel
- **THEN** la valeur est créée dans le référentiel (comportement historique conservé)
