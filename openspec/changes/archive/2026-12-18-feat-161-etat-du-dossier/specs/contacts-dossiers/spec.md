# Spec Delta

## MODIFIED Requirements

### Requirement: État et fermeture du dossier (Ghost inclus)

Le dossier MUST posséder un état de fermeture explicite : `fermeture_motif`
∈ {Confirmation, Refus, Ghost} et `fermeture_date`, NULL tant que le
dossier est ouvert. L'état affiché d'un dossier est déduit de ses
événements : motif de fermeture si le dossier est fermé, sinon la
dernière « Action du contact » portée par ses événements (hors valeur
« - »), sinon « Demande ».

#### Scenario: Motifs de fermeture, réouverture et signaux d'inactivité

- **WHEN** l'état de fermeture ou les signaux d'inactivité d'un dossier
  sont évalués
- **THEN** les règles suivantes s'appliquent :

  - **Confirmation / Refus** : déduits des événements (règles existantes),
    la fermeture est renseignée à l'enregistrement de l'événement
    correspondant.
  - **Ghost** : fermeture manuelle, via un bouton dédié de l'écran du
    dossier.
  - **Réouverture** : l'ajout d'un événement à un dossier fermé efface sa
    fermeture.
  - **Signal « sans mouvement »** : un dossier ouvert sans événement depuis
    plus de `seuil_alerte_jours` jours (défaut 7, paramétrable par
    l'utilisateurice) est mis en surbrillance, sans changer son état.
  - **Signal « candidat au ghosting »** : un dossier ouvert sans événement
    depuis plus de `seuil_inactivite_jours` jours (défaut 30, paramétrable
    par l'utilisateurice) porte un badge « candidat au ghosting », sans
    changer son état.
  - **Disjonction des signaux** : les deux signaux sont exclusifs ; un
    dossier candidat au ghosting ne porte jamais le signal « sans
    mouvement » (ni surbrillance, ni décompte, ni vue filtrée).

#### Scenario: Fermeture ghost manuelle

- **WHEN** l'utilisateurice clique sur « Ghost » dans l'écran d'un
  dossier ouvert
- **THEN** le dossier est fermé avec le motif Ghost et la date du jour

#### Scenario: Réouverture par un nouvel événement

- **WHEN** un événement est ajouté à un dossier fermé (Ghost, Refus ou
  Confirmation)
- **THEN** le dossier redevient ouvert (fermeture effacée)

#### Scenario: Signal d'inactivité sans fermeture

- **WHEN** un dossier ouvert n'a reçu aucun événement depuis plus de 30
  jours
- **THEN** sa carte porte le badge « candidat au ghosting » et le dossier
  reste ouvert

#### Scenario: Surbrillance des dossiers sans mouvement

- **WHEN** un dossier ouvert n'a reçu aucun événement depuis plus de 7
  jours sans être candidat au ghosting
- **THEN** sa carte est mise en surbrillance et le dossier reste ouvert

#### Scenario: Disjonction des signaux d'inactivité

- **WHEN** un dossier ouvert n'a reçu aucun événement depuis plus de 30
  jours
- **THEN** sa carte porte uniquement le badge « candidat au ghosting »,
  sans surbrillance ni signal « sans mouvement »

#### Scenario: État déduit affiché

- **WHEN** un dossier ouvert a pour dernière « Action du contact » un
  « RDV »
- **THEN** l'état affiché est « RDV »

#### Scenario: Action du contact non marquante prise en compte

- **WHEN** un dossier ouvert porte successivement les actions du contact
  « Demande » puis « Réponse »
- **THEN** l'état affiché est « Réponse » (la dernière action du contact,
  même si elle ne fait pas partie des anciennes actions marquantes)

#### Scenario: Événements sans action du contact ignorés

- **WHEN** le dernier événement d'un dossier ouvert ne porte aucune
  action du contact (valeur « - »), et l'avant-dernier porte « Relance »
- **THEN** l'état affiché est « Relance » (les événements sans action du
  contact ne déterminent pas l'état)

#### Scenario: Repli sur « Demande »

- **WHEN** un dossier ouvert n'a aucun événement portant une action du
  contact
- **THEN** l'état affiché est « Demande »
