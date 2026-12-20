# Delta : contacts-dossiers

## RENAMED Requirements

- FROM: `### Requirement: Coordonnées structurées de la personne (téléphone, email)`
- TO: `### Requirement: Coordonnées de la personne (téléphones, emails, Instagram)`

## MODIFIED Requirements

### Requirement: Coordonnées de la personne (téléphones, emails, Instagram)

Les coordonnées d'une personne sont stockées dans trois tables dédiées :
`personne_telephone`, `personne_email` et `personne_instagram`. Chaque
coordonnée non vide MUST être rattachée à une seule personne (unicité
globale par type). Une personne DOIT posséder au moins une coordonnée
(téléphone OU email OU Instagram) : une personne sans aucune coordonnée ne
peut pas être créée, et une personne existante ne peut pas se retrouver
sans aucune coordonnée.

#### Scenario: Création d'une personne avec coordonnées

- **WHEN** le formulaire de saisie est soumis avec une personne inconnue,
  deux numéros de téléphone (« 06 12 34 56 78 » et « 07 98 76 54 32 ») et
  une adresse email « a@b.fr »
- **THEN** la personne est créée avec ces trois coordonnées rattachées

#### Scenario: Personne existante, coordonnées fournies

- **WHEN** le formulaire « + Dossier » est soumis pour une personne
  existante avec des lignes de coordonnées saisies
- **THEN** les coordonnées de la personne sont remplacées par celles des
  lignes saisies (dans la limite de la règle « au moins une coordonnée »)

#### Scenario: Doublon de téléphone

- **WHEN** une personne est créée ou modifiée avec un numéro de téléphone,
  une adresse email ou un compte Instagram déjà porté par une autre
  personne
- **THEN** l'enregistrement est refusé avec un message clair identifiant la
  coordonnée en cause (champ en erreur côté web) et rien n'est enregistré

#### Scenario: Personne sans aucune coordonnée refusée

- **WHEN** le formulaire « + Dossier » est soumis avec une personne
  inconnue sans numéro de téléphone, sans adresse email et sans compte
  Instagram
- **THEN** la création est refusée avec un message clair invitant à
  renseigner au moins une coordonnée, et aucune donnée n'est enregistrée

#### Scenario: Personne modifiée sans aucune coordonnée refusée

- **WHEN** le formulaire de modification du dossier est soumis en ayant
  supprimé toutes les lignes de coordonnées de la personne
- **THEN** l'enregistrement est refusé avec un message clair et les
  coordonnées existantes de la personne sont conservées

#### Scenario: Unicité au sein d'une même personne

- **WHEN** une même valeur (numéro, email ou compte Instagram) est saisie
  deux fois pour la même personne
- **THEN** l'enregistrement est refusé avec un message clair (une valeur ne
  peut pas figurer deux fois)

#### Scenario: Migration d'une base existante

- **WHEN** la base est ouverte et possède encore les colonnes
  `personne.telephone` et `personne.email`
- **THEN** les valeurs non vides sont migrées vers les tables
  `personne_telephone` et `personne_email`, les colonnes sont ensuite
  supprimées, et la migration est idempotente (elle ne duplique rien lors
  des ouvertures suivantes)

## ADDED Requirements

### Requirement: Saisie des coordonnées en lignes dynamiques dans la fiche de la personne

Dans la fiche de la personne des formulaires « + Dossier » et
« modification d'un dossier », chaque type de coordonnée (Téléphone, Email,
Instagram) MUST être présenté sous forme d'une liste de zones de saisie :
une seule zone vide à l'ouverture pour une personne nouvelle ; un bouton
« + » à droite du libellé ajoute une ligne ; une icône 🗑️ à gauche de
chaque ligne la supprime ; la modification se fait dans la zone de saisie.

#### Scenario: Ajout d'une ligne de coordonnée

- **WHEN** l'utilisateurice clique sur le bouton « + » à droite du libellé
  « Téléphone »
- **THEN** une nouvelle zone de saisie vide apparaît sous la ligne
  existante, prête à recevoir un second numéro

#### Scenario: Suppression d'une ligne de coordonnée

- **WHEN** l'utilisateurice clique sur l'icône 🗑️ poubelle d'une ligne de
  coordonnée
- **THEN** la ligne disparaît de la fiche, et sa valeur ne sera pas
  enregistrée à la validation du formulaire

#### Scenario: Fiche d'une personne connue pré-remplie

- **WHEN** le formulaire « + Dossier » est ouvert et que le nom saisi
  correspond à une personne connue possédant deux numéros de téléphone,
  une adresse email et un compte Instagram
- **THEN** chaque coordonnée est affichée sur sa propre ligne, dans la
  liste de son type

#### Scenario: Persistance des lignes après erreur

- **WHEN** l'enregistrement du formulaire est refusé (coordonnée déjà
  utilisée par une autre personne, par exemple)
- **THEN** le formulaire est réaffiché avec les lignes de coordonnées
  telles que saisies et un message d'erreur identifie la ligne en cause

### Requirement: Filtres téléphone et email sur les coordonnées multiples

Les filtres avancés « téléphone » et « email » de la liste des dossiers
MUST rechercher parmi **toutes** les coordonnées de ce type portées par la
personne du dossier, et non plus une valeur unique.

#### Scenario: Filtre téléphone trouve un second numéro

- **WHEN** l'utilisateurice filtre la liste des dossiers par téléphone avec
  la valeur du second numéro d'une personne
- **THEN** les dossiers de cette personne apparaissent dans la liste

#### Scenario: Filtre email trouve une adresse secondaire

- **WHEN** l'utilisateurice filtre la liste des dossiers par email avec une
  adresse secondaire de la personne
- **THEN** les dossiers de cette personne apparaissent dans la liste

## MODIFIED Requirements

### Requirement: Remontée automatique des informations d'une personne connue

Dans le formulaire « + Dossier », dès que le nom saisi correspond à
une personne connue (comparaison par nom normalisé, même règle que
l'anti-doublon), les listes de coordonnées et le statut MUST se remplir
automatiquement à l'écran avec les informations enregistrées de cette
personne, chaque coordonnée sur sa propre ligne. Les champs restent
éditables ; si le nom ne correspond plus à une personne connue, les listes
se vident (une seule zone de saisie vide par type) et le statut se vide.

#### Scenario: Personne connue reconnue

- **WHEN** l'utilisatrice saisit dans le champ nom une valeur dont le
  nom normalisé correspond à une personne connue (par exemple
  « justine tetu » pour « Justine Têtu »)
- **THEN** les listes de coordonnées affichent automatiquement chaque
  téléphone, email et compte Instagram de cette personne, chacun sur sa
  ligne, et le champ statut affiche son statut dérivé

#### Scenario: Statut dérivé d'une personne devenue cliente

- **WHEN** le nom saisi correspond à une personne dont la date de
  passage client est renseignée
- **THEN** le champ statut affiche « client », quel que soit le statut
  de son dernier événement

#### Scenario: Nom redevenu inconnu

- **WHEN** l'utilisatrice modifie le nom de façon qu'il ne corresponde
  plus à aucune personne connue
- **THEN** les listes de coordonnées se vident (une seule zone de saisie
  vide par type) et le champ statut redevient saisissable pour une
  nouvelle personne

### Requirement: Bouton « + Dossier » (R1)

Le bouton principal de l'écran « Evénements » est « + Dossier ». Il MUST
ouvrir un formulaire composite en trois blocs : personne, prestation,
premier événement obligatoire. À la validation, le dossier est créé avec
la prestation et la date du premier événement, l'événement y est
rattaché, et l'utilisateurice est redirigée vers l'écran du dossier.

#### Scenario: Contenu des trois blocs du formulaire « + Dossier »

- **WHEN** le formulaire « + Dossier » est affiché
- **THEN** il présente trois blocs :

  - **Personne** : si elle existe déjà, ses coordonnées (téléphones,
    emails, Instagram, une ligne par valeur) et son statut stocké
    remontent automatiquement dans les champs dès que le nom est
    reconnu (voir le requirement « Remontée automatique des
    informations d'une personne connue ») ; à la validation, les lignes
    de coordonnées saisies remplacent les coordonnées portées par la
    personne, dans la limite de la règle « au moins une coordonnée ».
    Si elle est nouvelle, les champs nom, listes de coordonnées et
    statut (prospect ou client) sont saisis et enregistrés, avec au
    moins une coordonnée obligatoire. Le champ statut alimente le
    statut stocké de la personne ; il présente « prospect » par défaut
    (résolu par identité) et l'option vide « — » a disparu de sa liste.
  - **Prestation** : le nom se choisit dans le référentiel, avec la
    valeur obligatoire « prestation non définie » sélectionnée par
    défaut ; une valeur inconnue déclenche la saisie guidée du détail.
    Le couple (nom, détail) est enregistré sur le dossier.
  - **Premier événement (obligatoire)** : date (défaut : date du jour),
    action du contact (défaut : « Demande », liste
    « Actions du contact »), canal du contact (défaut : « canal non
    défini »), provenance (défaut : « provenance non définie »),
    action photographe (défaut : « Réponse », liste « Actions de la
    photographe »), canal de réponse (défaut : « canal non défini »),
    commentaire (vide). Les validations actuelles s'appliquent
    (listes fermées, origine vérifiée) ; l'option « — » n'est plus
    proposée par ces listes.

#### Scenario: Personne nouvelle avec premier événement

- **WHEN** « + Dossier » est validé avec une personne inconnue possédant
  au moins une coordonnée, une prestation nouvelle et le premier
  événement complet
- **THEN** la personne, le dossier et l'événement sont créés et liés, et
  l'écran du dossier s'affiche

#### Scenario: Personne nouvelle sans coordonnée

- **WHEN** « + Dossier » est validé avec une personne inconnue sans
  aucune coordonnée
- **THEN** le formulaire est réaffiché avec un message d'erreur sur le
  bloc personne et aucune donnée n'est créée

#### Scenario: Personne existante réutilisée

- **WHEN** la personne saisie existe déjà
- **THEN** le dossier est créé pour cette personne, et les lignes de
  coordonnées saisies dans le formulaire mettent à jour ses coordonnées

#### Scenario: Coordonnées vides pour une personne existante

- **WHEN** « + Dossier » est validé pour une personne existante avec les
  listes de coordonnées laissées telles que remontées puis vidées de
  toute valeur nouvelle
- **THEN** les coordonnées enregistrées de la personne restent inchangées
  (une ligne vide ne supprime pas une coordonnée existante)

#### Scenario: Téléphone d'une autre personne refusé

- **WHEN** « + Dossier » est validé avec une coordonnée (téléphone, email
  ou Instagram) portée par une autre personne
- **THEN** le formulaire est réaffiché avec une erreur sur la ligne en
  cause, aucun dossier n'est créé

#### Scenario: Premier événement obligatoire

- **WHEN** « + Dossier » est validé sans premier événement
- **THEN** le formulaire est réaffiché avec un message d'erreur, aucun
  dossier n'est créé

#### Scenario: Statut d'une personne nouvelle

- **WHEN** « + Dossier » est validé avec une personne inconnue et le
  statut « client »
- **THEN** la personne créée a pour statut stocké « client » et le
  premier événement n'enregistre aucun statut

#### Scenario: Défauts du formulaire affiché

- **GIVEN** le formulaire « + Dossier » affiché sans valeur saisie
- **THEN** « Prestation » sélectionne « prestation non définie »,
  « Action du contact » sélectionne « Demande », « Canal du
  contact » et « Canal de réponse » sélectionnent
  « canal non défini », « Provenance » sélectionne
  « provenance non définie » et « Action de la photographe »
  sélectionne « Réponse »
- **AND** « Statut » sélectionne « prospect » et ne propose plus
  « — »

### Requirement: Formulaire de modification d'un dossier (hors événements)

Le formulaire de modification d'un dossier (route
`/dossier/<id>/modifier`) MUST permettre de corriger les informations
du dossier sans toucher aux événements, dans deux blocs pré-remplis
avec les valeurs actuelles.

#### Scenario: Blocs et règles d'enregistrement du formulaire

- **WHEN** le formulaire est affiché puis enregistré (POST)
- **THEN** il affiche deux blocs :

  - **Personne** : le nom est figé (affiché, non modifiable — le dossier
    ne peut pas être réaffecté à une autre personne) ; les listes de
    coordonnées (téléphones, emails, Instagram, une ligne par valeur,
    avec bouton « + » et poubelle) et le statut sont modifiables ;
  - **Prestation** : le nom et le détail sont modifiables.

- **AND** les champs sont pré-remplis avec les valeurs actuelles
- **AND** à l'enregistrement, la vérification d'origine s'applique comme à
  toute écriture ; chaque coordonnée non vide doit rester unique parmi les
  autres personnes, et la personne doit conserver au moins une coordonnée ;
  un nom ou un détail de prestation absent du référentiel est créé
  automatiquement (même règle que « + Dossier ») ; le statut d'une
  personne devenue cliente ne peut pas être ramené à « prospect » (passage
  client définitif)
- **AND** en cas de succès, l'utilisateurice est redirigée avec un
  bandeau de confirmation vers l'écran du dossier, ou vers la liste
  des dossiers quand le formulaire a été ouvert depuis l'icône d'une
  carte (`retour=liste`) ; en cas d'erreur, le formulaire est
  réaffiché avec les valeurs saisies et des messages par champ

#### Scenario: Accès et pré-remplissage

- **WHEN** l'utilisateurice ouvre le formulaire de modification d'un
  dossier dont la personne possède deux numéros de téléphone, une adresse
  email et un compte Instagram, pour statut « prospect », et dont la
  prestation est « Mariage » / « Château »
- **THEN** le formulaire affiche chaque coordonnée sur sa propre ligne,
  le nom de la personne est présent mais non modifiable, et aucun champ
  d'événement n'apparaît

#### Scenario: Enregistrement valide

- **WHEN** l'utilisateurice valide le formulaire avec des coordonnées, un
  statut, un nom et un détail de prestation valides
- **THEN** les coordonnées et le statut de la personne sont mis à jour,
  la prestation du dossier devient le couple (nom, détail) saisi,
  et la redirection mène à l'écran du dossier avec un bandeau
  confirmant l'enregistrement

#### Scenario: Enregistrement depuis la liste des dossiers

- **WHEN** le formulaire a été ouvert depuis l'icône de modification
  d'une carte de la liste (`retour=liste`) et l'utilisateurice clique
  « Enregistrer »
- **THEN** la redirection mène à la liste des dossiers avec le bandeau
  confirmant l'enregistrement, et les données sont bien enregistrées

#### Scenario: Téléphone déjà utilisé

- **WHEN** l'utilisateurice valide une coordonnée (téléphone, email ou
  Instagram) déjà portée par une autre personne
- **THEN** le formulaire est réaffiché avec un message d'erreur sur la
  ligne en cause et aucune donnée n'est modifiée

#### Scenario: Toutes les coordonnées supprimées

- **WHEN** l'utilisateurice supprime toutes les lignes de coordonnées et
  valide
- **THEN** le formulaire est réaffiché avec un message d'erreur et les
  coordonnées existantes de la personne sont conservées

#### Scenario: Rétrogradation d'une cliente refusée

- **WHEN** la personne du dossier est cliente
  (`date_passage_client` renseignée) et l'utilisateurice valide le
  statut « prospect »
- **THEN** le formulaire est réaffiché avec un message d'erreur sur le
  champ statut et le statut reste « client »

#### Scenario: Prestation ou détail inconnu créé

- **WHEN** l'utilisateurice saisit un nom ou un détail de prestation
  absent du référentiel
- **THEN** la valeur est créée automatiquement à l'enregistrement et
  la prestation du dossier référence le couple (nom, détail)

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
- **AND** le formulaire réaffiché après une erreur d'enregistrement
  conserve ce retour contextuel
