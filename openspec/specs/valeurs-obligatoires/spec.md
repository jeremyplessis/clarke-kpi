# Spécification des valeurs obligatoires des listes déroulantes

## Purpose

Garantir en permanence la présence et l'activité des valeurs de référentiel
indispensables au fonctionnement de l'application, et permettre au moteur
de calcul de les résoudre de façon stable même après renommage.

## Requirements

### Requirement: Valeurs obligatoires définies par référentiel

Le système SHALL garantir un jeu de valeurs obligatoires par
référentiel, couvrant les statuts de contact, les prestations (avec
leur détail obligatoire), les actions du contact et de la
photographe, les canaux et les provenances.

#### Scenario: Détail du catalogue des valeurs obligatoires

- **WHEN** le système garantit son jeu de valeurs obligatoires
- **THEN** « client » et « prospect » sont garantis pour le statut
  de contact ; le couple « prestation non définie » (sans détail)
  pour les prestations ; « Demande » pour les actions du contact ;
  « Réponse » pour les actions de la photographe ; « canal non
  défini » pour les canaux ; « provenance non définie » pour les
  provenances
- **AND** le détail « non défini » est garanti pour les prestations,
  valeur décomposée représentant l'absence de détail (voir le
  requirement « Détail obligatoire « non défini » des prestations »)

#### Scenario: Liste des valeurs obligatoires

- **GIVEN** n'importe quelle base (vierge ou existante)
- **THEN** le référentiel `statut_contact` garantit « client » et
  « prospect »
- **AND** le référentiel `prestation` garantit le couple
  (« prestation non définie », sans détail)
- **AND** le référentiel `action_contact` garantit « Demande »
- **AND** le référentiel `action_photographe` garantit « Réponse »
- **AND** le référentiel `canal` garantit « canal non défini »
- **AND** le référentiel `provenance` garantit
  « provenance non définie »
- **AND** les prestations garantissent le détail « non défini »
  (l'absence de détail)

#### Scenario: Retrait interdit des valeurs obligatoires d'action

- **WHEN** une demande de retrait vise « Demande » de la liste
  « Actions du contact » ou « Réponse » de la liste « Actions de la
  photographe », même non utilisée par aucun événement
- **THEN** le retrait est refusé avec un message d'erreur explicitant
  le caractère obligatoire de la valeur
- **AND** la valeur reste active dans son référentiel

#### Scenario: Renommage des valeurs obligatoires d'action autorisé

- **WHEN** l'utilisatrice renomme « Demande » ou « Réponse »
- **THEN** le renommage est accepté et l'identité suivie est
  conservée (les événements référencent toujours la même valeur, et
  les défauts suivent le nouveau nom)

### Requirement: Détail obligatoire « non défini » des prestations

Le détail « non défini » est la valeur obligatoire de l'absence de
détail d'une prestation : il n'est **pas** une ligne du référentiel
`prestation` mais l'état « sans détail » des couples (nom, détail).
Il MUST être affiché dans la colonne « Détails » de la section
« Prestations » pour chaque prestation sans détail, et proposé par le
formulaire de correction ; son retrait et son renommage MUST être
refusés.

#### Scenario: Affichage dans la colonne « Détails »

- **GIVEN** la prestation active (« Mariage », sans détail)
- **WHEN** la page `/listes` est affichée
- **THEN** la colonne « Détails » de cette prestation affiche
  « non défini »

#### Scenario: Présence garantie sans prestation

- **GIVEN** une base où seule la prestation obligatoire « non définie »
  existe
- **WHEN** la page `/listes` est affichée
- **THEN** la colonne « Détails » affiche « non défini » pour cette
  prestation

#### Scenario: Correction vers « non défini »

- **GIVEN** la prestation (« Mariage », « Château »)
- **WHEN** l'utilisatrice la corrige avec le détail « non défini »
- **THEN** la prestation devient (« Mariage », sans détail)
- **AND** le détail « Château » ne disparaît pas des autres
  prestations qui le portent

#### Scenario: Jamais renommé ni retiré

- **WHEN** une demande de renommage ou de retrait visant le détail
  « non défini » est soumise
- **THEN** la demande est refusée avec un message d'erreur explicitant
  que « non défini » dénote l'absence de détail

### Requirement: Création automatique à l'ouverture de la base

À chaque ouverture de la base, le système SHALL créer toute valeur
obligatoire absente du référentiel et réactiver toute valeur obligatoire
inactive. Ce mécanisme couvre aussi bien une base vierge qu'une base
existante où la valeur aurait manqué ou déjà été retirée.

#### Scenario: Base vierge

- **GIVEN** une base créée pour la première fois, tous les référentiels vides
- **WHEN** la base est ouverte
- **THEN** chaque valeur obligatoire existe, active, dans son référentiel

#### Scenario: Base existante où une valeur obligatoire manque

- **GIVEN** une base existante dont le référentiel `canal` ne contient pas
  « non défini »
- **WHEN** la base est ouverte
- **THEN** « non défini » est créé actif dans `canal`
- **AND** les autres valeurs existantes de `canal` sont inchangées

#### Scenario: Valeur obligatoire précédemment retirée

- **GIVEN** une base existante où « prospect » est présent mais inactif
- **WHEN** la base est ouverte
- **THEN** « prospect » est réactivé (actif), sans création de doublon

### Requirement: Résolution stable des valeurs obligatoires par identité

Le moteur de calcul des KPI et la logique de passage client SHALL résoudre
les valeurs obligatoires par leur identité en base plutôt que par
comparaison de leur nom en dur, de sorte qu'un renommage ultérieur d'une
valeur obligatoire n'altère pas les règles métier (demandes, réponses,
passage client, statuts « client » / « prospect »).

#### Scenario: Calcul des KPI après renommage du statut « prospect »

- **GIVEN** une base où le statut de contact obligatoire « prospect » a été
  renommé « lead »
- **WHEN** les indicateurs sont calculés pour des événements portant ce statut
- **THEN** chaque événement est traité comme portant le statut obligatoire
  « prospect » (résolu par identité, pas par nom)

#### Scenario: Passage client après renommage du statut « client »

- **GIVEN** une base où le statut de contact obligatoire « client » a été
  renommé « cliente »
- **WHEN** une personne passe cliente (date de passage renseignée)
- **THEN** son statut contact devient le statut obligatoire « client » (résolu
  par identité), quel que soit son nom actuel

#### Scenario: Valeur obligatoire absente au moment du calcul

- **GIVEN** une base où l'amorçage n'a pas encore créé une valeur
  obligatoire attendue par le moteur
- **WHEN** le moteur résout cette valeur obligatoire
- **THEN** la résolution échoue explicitement (erreur claire), sans valeur
  silencieusement substituée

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

### Requirement: Enregistrement explicite de la valeur par défaut

Quand un formulaire est enregistré avec une liste présentant sa valeur
obligatoire par défaut, le système SHALL stocker cette valeur
explicitement en base (identifiant du référentiel), et non une absence
de valeur NULL.

#### Scenario: Enregistrement sans toucher aux listes

- **WHEN** un événement est enregistré depuis le formulaire d'ajout
  sans modifier « Canal du contact », « Provenance », « Action de la
  photographe » ni « Canal de réponse »
- **THEN** l'événement stocké porte « canal non défini » comme canal
  du contact, « provenance non définie » comme provenance,
  « Réponse » comme action de la photographe et « canal non défini »
  comme canal de réponse
- **AND** aucune de ces colonnes n'est NULL

#### Scenario: La valeur obligatoire stockée s'affiche telle quelle

- **GIVEN** un événement stocké avec le canal du contact
  « canal non défini »
- **WHEN** la liste des événements du dossier est affichée
- **THEN** le canal du contact de cet événement s'affiche
  « canal non défini », au même titre que n'importe quelle valeur du
  référentiel

### Requirement: Absence de canal unifiée sous la valeur obligatoire dans les KPI

Dans les tableaux de consultation des KPI, l'absence de canal (colonne
NULL) et la valeur obligatoire « canal non défini » désignent le même
état : le système SHALL les regrouper sous le nom courant de la valeur
obligatoire du référentiel `canal`, résolu par identité. L'étiquette
« (vide) » n'est plus utilisée pour les canaux.

#### Scenario: Regroupement des événements sans canal

- **GIVEN** un événement sans canal (NULL) et un événement portant le
  canal obligatoire, renommé entre-temps « sans canal » dans le
  référentiel
- **WHEN** un indicateur groupant par canal est calculé
- **THEN** les deux événements sont regroupés sous l'étiquette
  « sans canal » (nom courant de la valeur obligatoire)

#### Scenario: Plus d'étiquette « (vide) » pour les canaux

- **GIVEN** un événement sans canal du contact ni canal de réponse
- **WHEN** les indicateurs groupant par canal ou canal de réponse
  sont calculés
- **THEN** aucune ligne « (vide) » n'apparaît : l'absence est portée
  par la valeur obligatoire du référentiel `canal`

### Requirement: Migration des actions vers deux listes à l'ouverture de la base

À l'ouverture d'une base existante, le système SHALL migrer l'état
historique vers le catalogue courant : renommage des anciens noms
d'action vers « Demande », fusions du doublon « Demande » et du tiret
(« — » / « - ») dans la valeur obligatoire, puis éclatement du
référentiel `action` en deux listes (`action_contact`,
`action_photographe`) avec re-pointage des événements vers la copie
de leur colonne. Un renommage libre de l'utilisatrice MUST être
respecté.

#### Scenario: Éclatement selon l'usage

- **GIVEN** une base dont le référentiel `action` contient des
  valeurs : « Réservation » utilisée uniquement en colonne contact,
  « RDV » utilisée uniquement en colonne photographe, « Devis »
  utilisée dans les deux colonnes, « Relance » utilisée par aucun
  événement
- **WHEN** la base est ouverte
- **THEN** `action_contact` contient « Réservation », « Devis » et
  « Relance » ; `action_photographe` contient « RDV », « Devis » et
  « Relance »
- **AND** les événements de chaque colonne référencent la copie de
  leur liste
- **AND** la table `action` a disparu

#### Scenario: Valeur inutilisée créée dans les deux listes

- **GIVEN** une valeur de `action` utilisée par aucun événement
- **WHEN** la base est ouverte
- **THEN** la valeur existe, avec son état actif, dans
  `action_contact` et dans `action_photographe`

#### Scenario: Références de l'ancienne valeur obligatoire

- **GIVEN** des événements dont la colonne contact ou photographe
  référence la valeur obligatoire d'action (renommée « Demande »,
  ex-tirets fusionnés compris)
- **WHEN** la base est ouverte
- **THEN** leurs références de colonne contact pointent « Demande »
  dans `action_contact` (identité suivie migrée)
- **AND** leurs références de colonne photographe pointent
  « Réponse » dans `action_photographe` (valeur obligatoire de la
  liste photographe)

#### Scenario: Fusion du doublon « Demande »

- **GIVEN** une base où la valeur obligatoire d'action porte encore
  « action non définie » et où une valeur ordinaire « Demande »
  existe, référencée par des événements
- **WHEN** la base est ouverte
- **THEN** la valeur obligatoire porte « Demande »
- **AND** les événements de l'ancienne valeur « Demande »
  référencent la valeur obligatoire renommée
- **AND** la ligne doublon « Demande » a disparu du référentiel

#### Scenario: Fusion du doublon « Réponse » photographe

- **GIVEN** une base où une valeur ordinaire « Réponse » est utilisée
  en colonne photographe et en colonne contact
- **WHEN** la base est ouverte
- **THEN** les références de colonne photographe pointent la valeur
  obligatoire « Réponse » de `action_photographe`, sans doublon dans
  cette liste
- **AND** les références de colonne contact pointent une valeur
  ordinaire « Réponse » de `action_contact`

#### Scenario: Fusion du tiret historique

- **GIVEN** une base dont le référentiel `action` contient une ligne
  « - » référencée par des événements (action du contact ou action
  photographe)
- **WHEN** la base est ouverte
- **THEN** ces événements référencent la valeur obligatoire
  (« Demande » pour la colonne contact, « Réponse » pour la colonne
  photographe)
- **AND** la ligne « - » a disparu du référentiel

#### Scenario: Renommage libre respecté

- **GIVEN** une base où la valeur obligatoire du canal a été renommée
  « N/D » par l'utilisatrice, et une base où la valeur obligatoire
  d'action a été renommée « Sans action »
- **WHEN** la base est ouverte
- **THEN** ces valeurs portent toujours leur nom libre, aucune
  valeur « canal non défini » ni « Demande » n'est créée en doublon
  pour elles

#### Scenario: Ancien nom migré à l'ouverture

- **GIVEN** une base où la valeur obligatoire du canal porte encore
  l'ancien nom « non défini »
- **WHEN** la base est ouverte
- **THEN** la valeur porte « canal non défini », son identité suivie
  est inchangée et aucun doublon n'est créé

#### Scenario: Base déjà migrée non réécrite

- **GIVEN** une base où les tables `action_contact` et
  `action_photographe` existent et la table `action` a disparu
- **WHEN** la base est ouverte
- **THEN** aucune écriture de migration n'a lieu (passe idempotente)
### Requirement: Valeurs obligatoires d'action dans les indicateurs

Le système SHALL traiter les valeurs obligatoires d'action comme des
actions pleines dans le moteur d'indicateurs : « Demande » en colonne
contact compte comme une demande (au même titre que
« Réservation ») ; « Réponse » en colonne contact compte comme une
réponse du contact ; « Réponse » en colonne photographe n'alimente
aucun indicateur (ni RDV, ni conversions). Les événements historiques
re-pointés par la migration suivent ce traitement.

#### Scenario: Événements historiques renommés comptent comme demandes

- **GIVEN** une base dont des événements portent, en colonne contact,
  la valeur obligatoire d'action encore nommée « action non définie »
- **WHEN** la base est ouverte puis les indicateurs sont calculés
- **THEN** la valeur porte « Demande » dans `action_contact` et ces
  événements comptent comme des demandes (nb demandes, taux de
  ghosting)

#### Scenario: « Réponse » du contact compte comme une réponse

- **GIVEN** un événement portant « Réponse » en action du contact
- **WHEN** les indicateurs sont calculés (réponses, taux de
  ghosting)
- **THEN** l'événement compte comme une réponse du contact

#### Scenario: « Réponse » de la photographe est neutre

- **GIVEN** un événement portant « Réponse » en action de la
  photographe
- **WHEN** les indicateurs sont calculés (RDV, conversions,
  ghosting)
- **THEN** cet événement n'entre dans le comptage d'aucun de ces
  indicateurs par le fait de cette action
