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
- le contact principal porte un badge « contact principale » ;
- chaque ligne d'une personne non principale propose une action
  distincte « Définir comme contact principale », hors du déclenchement
  du clic de ligne ;
- le lien « Ajouter une personne » en tête de la section (ou de
  l'en-tête du dossier) ouvre le formulaire d'ajout.

#### Scenario: Liste des personnes du dossier

- **GIVEN** un dossier portant le contact principal « Justine Têtu »
  et la personne rattachée « Marc Dupont »
- **WHEN** l'écran du dossier est affiché
- **THEN** la section « Personnes du dossier » montre deux lignes,
  celle de « Justine Têtu » portant le badge « contact principale » et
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
personne existante est refusé). En cas de succès, l'utilisateurice est
redirigée vers l'écran du dossier avec un bandeau de confirmation ; en
cas d'erreur, le formulaire est réaffiché avec les valeurs saisies.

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
