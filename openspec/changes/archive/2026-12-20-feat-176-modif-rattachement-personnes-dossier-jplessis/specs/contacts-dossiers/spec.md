# Spec Delta — contacts-dossiers

## ADDED Requirements

### Requirement: Plusieurs personnes rattachées à un dossier

Un dossier MUST pouvoir porter **plusieurs** personnes rattachées, dont
une seule est le **contact principal**. Les personnes rattachées sont
stockées dans une table d'association (`dossier_personne`) référençant
le dossier et la personne, avec l'indicateur de contact principal.
La colonne `dossier.personne_id` est conservée et MUST toujours porter
la personne principale (synchronisée à chaque désignation). La
migration à l'ouverture de la base est idempotente : chaque dossier
existant reçoit une ligne de rattachement principale pour sa personne
actuelle ; un second démarrage ne modifie rien. Une même personne ne
peut pas être rattachée deux fois au même dossier. Les événements
restent rattachés au dossier et non à une personne : le formulaire
d'événement ne propose aucun choix de personne.

#### Scenario: Migration des dossiers existants

- **WHEN** la base est ouverte et ne possède pas la table
  `dossier_personne`
- **THEN** la table est créée et chaque dossier existant reçoit une
  ligne de rattachement (contact principal) pour la personne qu'il
  porte déjà
- **AND** un second démarrage ne crée aucune ligne supplémentaire

#### Scenario: Unicité du rattachement d'une personne à un dossier

- **WHEN** une personne déjà rattachée à un dossier est de nouveau
  soumise au formulaire « Ajouter une personne » de ce dossier
- **THEN** le rattachement est refusé avec un message clair et aucune
  donnée n'est modifiée

#### Scenario: Une seule personne principale par dossier

- **WHEN** une personne rattachée est définie comme contact principal
- **THEN** elle devient la seule personne principale du dossier et la
  colonne `dossier.personne_id` porte son identifiant

#### Scenario: Événement enregistré sans choix de personne

- **WHEN** un événement est ajouté depuis l'écran d'un dossier à
  plusieurs personnes
- **THEN** l'événement est rattaché au dossier sans qu'aucune personne
  soit choisie dans le formulaire
- **AND** la personne technique portée par l'événement est le contact
  principal du dossier

### Requirement: Nom du contact principal sur la vue miniature du dossier

La carte de dossier de la liste des dossiers (vue miniature) MUST
afficher le nom du **contact principal** du dossier ; à défaut de nom,
son premier téléphone ; à défaut, sa première adresse email ; à défaut,
son compte Instagram. L'étiquette de statut de la carte est lue sur le
contact principal.

#### Scenario: Carte affichant le contact principal

- **GIVEN** un dossier dont le contact principal est « Justine Têtu »
  et une seconde personne rattachée « Marc Dupont »
- **WHEN** la carte du dossier est affichée dans la liste des dossiers
- **THEN** elle affiche « Justine Têtu » comme nom de la personne, et
  l'étiquette de statut porte le statut du contact principal

#### Scenario: Repli sur les coordonnées sans nom exploitable

- **WHEN** le contact principal d'un dossier n'a pas de nom
  exploitable
- **THEN** la carte affiche son premier téléphone, ou à défaut sa
  première adresse email, ou à défaut son compte Instagram

### Requirement: Section « Personnes du dossier » à l'écran du dossier

L'écran de détail d'un dossier MUST afficher une section « Personnes
du dossier », placée au-dessus de la liste des événements, où chaque
personne rattachée apparaît en ligne, présentée comme les lignes
d'événements :

- une icône 🗑️ au bout **gauche** de chaque ligne détache la personne
  du dossier après confirmation ; le clic sur cette icône ne MUST PAS
  ouvrir la modification ; la personne détachée reste en base avec ses
  coordonnées et ses autres dossiers ;
- le contact principal ne peut pas être détaché : sa ligne ne porte
  pas d'icône 🗑️ et le POST de détachement le concernant est refusé
  avec un message explicite ;
- un clic n'importe où ailleurs sur la ligne ouvre la modification de
  la personne ; le curseur, le surlignage au survol et au focus
  clavier suivent le modèle des lignes d'événements ;
- le contact principal porte un badge « contact principal » ;
- chaque ligne d'une personne non principale propose une action
  distincte « Définir comme contact principal », hors du déclenchement
  du clic de ligne ;
- le lien « Ajouter une personne » en tête de la section (ou de
  l'en-tête du dossier) ouvre le formulaire d'ajout.

#### Scenario: Liste des personnes du dossier

- **GIVEN** un dossier portant le contact principal « Justine Têtu »
  et la personne rattachée « Marc Dupont »
- **WHEN** l'écran du dossier est affiché
- **THEN** la section « Personnes du dossier » montre deux lignes,
  celle de « Justine Têtu » portant le badge « contact principal » et
  celle de « Marc Dupont » portant l'action « Définir comme contact
  principale »

#### Scenario: Détachement d'une personne rattachée

- **WHEN** l'utilisateurice confirme le détachement de « Marc Dupont »
  depuis l'icône 🗑️ de sa ligne
- **THEN** « Marc Dupont » n'apparaît plus dans les personnes du
  dossier
- **AND** la personne « Marc Dupont » existe toujours en base avec ses
  coordonnées et ses autres dossiers

#### Scenario: Détachement du contact principal refusé

- **WHEN** l'utilisateurice tente de détacher le contact principal du
  dossier
- **THEN** l'opération est refusée avec un message clair invitant à
  définir d'abord un autre contact principal, et le rattachement est
  conservé

#### Scenario: Modification par clic sur la ligne

- **WHEN** l'utilisateurice clique n'importe où sur la ligne d'une
  personne rattachée (ou y accède au clavier puis valide par Entrée)
- **THEN** le formulaire de modification de cette personne s'ouvre
- **AND** le clic sur l'icône 🗑️ de la ligne n'ouvre pas ce formulaire

#### Scenario: Désignation d'un nouveau contact principal

- **WHEN** l'utilisateurice choisit « Définir comme contact
  principale » sur la ligne de « Marc Dupont »
- **THEN** « Marc Dupont » devient l'unique contact principal (badge
  déplacé, `dossier.personne_id` mis à jour) et « Justine Têtu »
  redevient une personne rattachée ordinaire, détachable

### Requirement: Formulaire « Ajouter une personne » du dossier

Le lien « Ajouter une personne » de l'écran d'un dossier MUST ouvrir
un formulaire composé comme le bloc personne de « + Dossier » : champ
nom avec remontée automatique des coordonnées et du statut dès que le
nom correspond à une personne connue (même règle de nom normalisé),
listes de coordonnées dynamiques (téléphones, emails, Instagram, avec
bouton « + » et poubelle), statut. À la validation :

- personne connue → elle est rattachée au dossier telle quelle ; les
  lignes de coordonnées saisies mettent à jour ses coordonnées dans la
  limite de la règle « au moins une coordonnée » ;
- personne nouvelle → elle est créée (nom + au moins une coordonnée
  obligatoire, unicité de chaque coordonnée parmi toutes les personnes)
  puis rattachée au dossier ;
- personne déjà rattachée à ce dossier → rattachement refusé avec un
  message clair ;
- la personne est rattachée sans devenir contact principal.

En cas d'erreur, le formulaire est réaffiché avec les valeurs saisies
et des messages par champ. La vérification d'origine s'applique comme
à toute écriture.

#### Scenario: Rattachement d'une personne connue

- **WHEN** le nom saisi correspond à une personne existante possédant
  deux téléphones, une adresse email et un compte Instagram, et le
  formulaire est validé
- **THEN** la personne est rattachée au dossier, sans changer son
  statut de rattachement (elle n'est pas principale) et sans créer de
  doublon

#### Scenario: Création et rattachement d'une personne nouvelle

- **WHEN** le formulaire est validé avec un nom inconnu et un numéro
  de téléphone
- **THEN** la personne est créée avec cette coordonnée, rattachée au
  dossier et l'écran du dossier l'affiche dans sa section des personnes

#### Scenario: Personne nouvelle sans coordonnée refusée

- **WHEN** le formulaire est validé avec un nom inconnu et aucune
  coordonnée
- **THEN** le formulaire est réaffiché avec un message clair et rien
  n'est créé ni rattaché

#### Scenario: Coordonnée déjà utilisée refusée

- **WHEN** une coordonnée saisie pour une personne nouvelle est déjà
  portée par une autre personne
- **THEN** le formulaire est réaffiché avec une erreur sur la ligne en
  cause et rien n'est créé ni rattaché

#### Scenario: Rattachement d'une personne déjà rattachée refusé

- **WHEN** le nom saisi correspond à une personne déjà rattachée à ce
  dossier et le formulaire est validé
- **THEN** le formulaire est réaffiché avec un message clair et
  aucune donnée n'est modifiée

### Requirement: Formulaire de modification d'une personne du dossier

Le formulaire ouvert par le clic sur une ligne de personne du dossier
MUST permettre de corriger le nom, les coordonnées et le statut de
cette personne. Il applique les règles du bloc personne de
« + Dossier » : le nom est obligatoire et son changement suit la règle
anti-doublon (un nom dont la forme normalisée correspond à une autre
personne existante est refusé). Le nom n'est qu'une donnée de la fiche
de la personne, pas son identifiant : la remontée automatique des
coordonnées quand le nom correspond à une personne connue ne vide
JAMAIS les listes déjà saisies, ni les coordonnées enregistrées — une
modification du nom conserve les coordonnées de la personne. En cas de
succès, l'utilisateurice est redirigée vers l'écran du dossier avec un
bandeau de confirmation ; en cas d'erreur, le formulaire est réaffiché
avec les valeurs saisies.

#### Scenario: Modification du nom en conservant les coordonnées

- **WHEN** l'utilisateurice modifie le nom de la personne rattachée
  « Marc Dupont » en « Marc Dupuis » dans le formulaire de
  modification, sans toucher aux listes de coordonnées, et valide
- **THEN** le nom est changé et toutes les coordonnées saisies et
  enregistrées de « Marc Dupuis » sont conservées à l'identique

#### Scenario: La remontée automatique ne vide pas les listes saisies

- **WHEN** dans le formulaire de modification, le nom saisi cesse de
  correspondre à une personne connue
- **THEN** les listes de coordonnées gardent leurs lignes telles que
  saisies (elles ne se vident pas) et le statut reste affiché

#### Scenario: Modification des coordonnées d'une personne rattachée

- **WHEN** l'utilisateurice modifie les coordonnées de la personne
  rattachée « Marc Dupont » et valide
- **THEN** les coordonnées de « Marc Dupont » sont mises à jour et
  l'écran du dossier est affiché avec un bandeau de confirmation

#### Scenario: Renommage d'une personne rattachée

- **WHEN** l'utilisateurice modifie le nom de la personne rattachée
  « Marc Dupont » en « Marc Dupuis » et valide
- **THEN** la personne est renommée partout (écran du dossier, carte
  de la liste, autres dossiers où elle est rattachée)

#### Scenario: Renommage en collision refusé

- **WHEN** l'utilisateurice renomme la personne avec un nom dont la
  forme normalisée correspond à une autre personne existante
- **THEN** le formulaire est réaffiché avec un message d'erreur et le
  nom de la personne est inchangé

#### Scenario: Règles du bloc personne appliquées

- **WHEN** une coordonnée saisie est déjà portée par une autre
  personne, ou que toutes les coordonnées sont supprimées, ou que le
  statut d'une cliente est ramené à « prospect »
- **THEN** le formulaire est réaffiché avec un message d'erreur et les
  données existantes sont conservées

### Requirement: Filtres de personnes portant sur toutes les personnes du dossier

Les filtres de personnes de la liste des dossiers (nom, téléphone,
email, statut) MUST rechercher parmi **toutes** les personnes
rattachées à chaque dossier : un dossier apparaît dès que l'une de ses
personnes correspond au filtre.

#### Scenario: Filtre nom trouve une personne secondaire

- **WHEN** l'utilisateurice filtre la liste des dossiers par le nom
  d'une personne rattachée non principale
- **THEN** les dossiers auxquels cette personne est rattachée
  apparaissent dans la liste, y compris si son nom n'est pas celui
  affiché sur la carte

#### Scenario: Filtre téléphone trouve un téléphone d'une personne secondaire

- **WHEN** l'utilisateurice filtre par téléphone avec le numéro d'une
  personne rattachée non principale
- **THEN** les dossiers auxquels elle est rattachée apparaissent dans
  la liste

#### Scenario: Filtre statut portant sur les personnes rattachées

- **WHEN** l'utilisateurice filtre par statut « client »
- **THEN** la liste garde les dossiers dont au moins une personne
  rattachée porte le statut stocké « client »

## MODIFIED Requirements

### Requirement: Formulaire de modification d'un dossier (hors événements)

Depuis us-176, le formulaire de modification d'un dossier (route
`/dossier/<id>/modifier`) MUST permettre de corriger **la prestation
seule**, dans un bloc pré-rempli avec la valeur actuelle. Les personnes
du dossier (nom, coordonnées, statut) ne se modifient plus ici : elles
se gèrent depuis l'écran du dossier, section « Personnes du dossier »
(voir le requirement « Formulaire de modification d'une personne du
dossier »). Le formulaire rappelle la personne du dossier en lecture
seule et n'affiche aucun champ d'événement.

#### Scenario: Blocs et règles d'enregistrement du formulaire

- **WHEN** le formulaire est affiché puis enregistré (POST)
- **THEN** il affiche :

  - **Personnes du dossier** : rappel en lecture seule de la personne
    du dossier (aucune saisie de nom, de coordonnées ni de statut) ;
  - **Prestation** : la déroulante unique (libellés calculés du couple
    nom + détail) est modifiable.

- **AND** les champs sont pré-remplis avec les valeurs actuelles
- **AND** à l'enregistrement, la vérification d'origine s'applique comme à
  toute écriture ; un nom ou un détail de prestation absent du
  référentiel est créé automatiquement (même règle que « + Dossier ») ;
  les coordonnées et le statut des personnes du dossier restent
  inchangés, quel que soit le POST
- **AND** en cas de succès, l'utilisateurice est redirigée avec un
  bandeau de confirmation vers l'écran du dossier, ou vers la liste
  des dossiers quand le formulaire a été ouvert depuis l'icône d'une
  carte (`retour=liste`) ; en cas d'erreur, le formulaire est
  réaffiché avec les valeurs saisies et des messages par champ

#### Scenario: Accès et pré-remplissage

- **WHEN** l'utilisateurice ouvre le formulaire de modification d'un
  dossier dont la prestation est « Mariage — Château »
- **THEN** le formulaire rappelle la personne du dossier en lecture
  seule, n'offre aucune saisie de coordonnée ni de statut, et la
  déroulante « Prestation » sélectionne « Mariage — Château »

#### Scenario: Enregistrement valide

- **WHEN** l'utilisateurice valide le formulaire avec une prestation
  valide
- **THEN** la prestation du dossier devient le couple (nom, détail)
  saisi, les coordonnées et le statut des personnes du dossier sont
  inchangés, et la redirection mène à l'écran du dossier avec un
  bandeau confirmant l'enregistrement

#### Scenario: Enregistrement depuis la liste des dossiers

- **WHEN** le formulaire a été ouvert depuis l'icône de modification
  d'une carte de la liste (`retour=liste`) et l'utilisateurice clique
  « Enregistrer »
- **THEN** la redirection mène à la liste des dossiers avec le bandeau
  confirmant l'enregistrement, et les données sont bien enregistrées

#### Scenario: Prestation ou détail inconnu créé

- **WHEN** l'utilisateurice saisit un nom ou un détail de prestation
  absent du référentiel
- **THEN** la valeur est créée automatiquement à l'enregistrement et
  la prestation du dossier référence le couple (nom, détail)

#### Scenario: Téléphone déjà utilisé

- **WHEN** le POST du formulaire de modification porte des coordonnées
  (téléphone, email ou Instagram), y compris déjà portées par une
  autre personne
- **THEN** ces coordonnées sont ignorées : aucune erreur de
  coordonnée n'est levée et les coordonnées enregistrées des personnes
  du dossier restent inchangées

#### Scenario: Toutes les coordonnées supprimées

- **WHEN** le POST du formulaire de modification porte des listes de
  coordonnées vides
- **THEN** elles sont ignorées : les coordonnées enregistrées des
  personnes du dossier sont conservées

#### Scenario: Rétrogradation d'une cliente refusée

- **WHEN** le POST du formulaire de modification porte un statut
  (« prospect », par exemple) pour la personne d'un dossier
- **THEN** le statut est ignoré : le statut stocké de la personne
  reste inchangé (le statut se modifie depuis le formulaire de
  modification d'une personne du dossier, avec la règle de
  définitivité)

#### Scenario: Origine vérifiée

- **WHEN** une requête POST d'enregistrement provient d'une origine
  inconnue
- **THEN** la requête est refusée comme toute écriture, sans
  modification des données

#### Scenario: Annulation depuis l'écran du dossier

- **WHEN** le formulaire a été ouvert depuis l'icône de modification
  ✏️ de l'écran du dossier et l'utilisateurice clique « Annuler »
  (ou « Fermer »)
- **THEN** elle revient à l'écran du dossier

#### Scenario: Annulation depuis la liste des dossiers

- **WHEN** le formulaire a été ouvert depuis l'icône de modification
  d'une carte de la liste et l'utilisateurice clique « Annuler »
  (ou « Fermer »)
- **THEN** elle revient à la liste des dossiers

### Requirement: Statut « client » définitif (cycle de vie prospect → client)

La personne MUST porter son statut stocké (« prospect » ou « client ») ;
les événements ne portent plus de statut (la colonne disparaît de la
table des événements, le champ « Statut » du formulaire d'événement est
retiré — voir la capability `saisie-suivi`).

#### Scenario: Évolution du statut stocké et migration

- **WHEN** le statut d'une personne évolue ou que la base est migrée
- **THEN** le statut évolue par :

  - le **passage client automatique** : dès que `date_passage_client`
    est renseignée (règles existantes du cycle de vie), le statut stocké
    devient « client » — le passage en client est définitif, une cliente
    ne redevient jamais « prospect » ;
  - la **modification manuelle** depuis le formulaire de modification
    d'une personne du dossier (voir le requirement « Formulaire de
    modification d'une personne du dossier »), sous la même règle de
    définitivité.

- **AND** à la migration, chaque personne reçoit le statut de son dernier
  événement (ou « client » si `date_passage_client` est renseignée)
  avant que la colonne ne soit supprimée
- **AND** les classes et couleurs des étiquettes (`badge-client`,
  `badge-prospect`, statut inconnu) sont inchangées

#### Scenario: Cliente malgré un dernier événement « prospect »

- **WHEN** une personne a `date_passage_client` renseignée alors que
  son dernier événement portait `statut_contact = "prospect"` avant la
  migration
- **THEN** son statut stocké et affiché est « client »

#### Scenario: Prospect tant qu'aucun passage client

- **WHEN** une personne n'a pas de `date_passage_client` et son
  dernier événement portait `statut_contact = "prospect"` avant la
  migration
- **THEN** son statut stocké et affiché est « prospect »

#### Scenario: Passage client automatique

- **WHEN** un dossier abouti fait passer une personne cliente
  (`date_passage_client` renseignée automatiquement)
- **THEN** le statut stocké de la personne devient « client »

#### Scenario: Migration du statut vers la personne

- **WHEN** l'application démarre sur une base dont les événements
  portent encore `statut_contact_id`
- **THEN** chaque personne reçoit le statut de son dernier événement
  (ou « client » si elle est déjà cliente) dans sa colonne de statut
  stocké, puis la colonne `statut_contact_id` disparaît des événements
