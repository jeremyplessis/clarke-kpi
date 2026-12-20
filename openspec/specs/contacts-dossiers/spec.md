# Spécification des contacts et des dossiers

## Purpose

Structurer les contacts (téléphone, email, passage client daté) et
modéliser les « dossiers » : un dossier regroupe les événements d'une même
demande, du premier contact jusqu'au refus ou à la confirmation (demande
D2). Les coordonnées alimentent le dédoublonnage et la relance ; les
dossiers permettent de tracer chaque demande de bout en bout.

## Requirements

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

### Requirement: Table `dossier` et rattachement des événements

Une table `dossier` MUST regrouper les événements d'une même demande :
`suivi_activite.dossier_id` (nullable) MUST référencer le dossier selon
les règles de rattachement ci-dessous.

#### Scenario: Règles de rattachement d'un événement sans dossier précisé

- **WHEN** un événement est enregistré sans dossier précisé
- **THEN** les règles suivantes s'appliquent :

  - à l'enregistrement d'une action « Demande » ou « Réservation » sans
    dossier précisé (import initial, rattachement rétroactif) → un
    dossier est créé (date d'ouverture = date de l'événement, prestation =
    prestation de l'événement) et l'événement y est rattaché ;
  - à l'enregistrement d'un autre événement sans dossier précisé (import
    initial, rattachement rétroactif) → rattachement au dossier **ouvert**
    le plus récent de la personne (un dossier est ouvert tant qu'aucun de
    ses événements n'a `action_public = "Refus"` ou
    `action_photographe = "Confirmation"`) ;
  - si aucun dossier ouvert → `dossier_id` reste NULL ;
  - le dossier n'est jamais choisi ni modifié depuis le formulaire
    d'événement : depuis le web, l'ajout n'est possible que depuis l'écran
    d'un dossier et l'événement y est toujours rattaché ; à la
    modification, le `dossier_id` stocké est conservé tel quel.

#### Scenario: Ouverture automatique d'un dossier

- **WHEN** l'import initial enregistre `action_public = "Demande"`,
  prestation = "Mariage", date = 2026-06-28 pour une personne
- **THEN** un dossier est créé (`date_ouverture = 2026-06-28`,
  `prestation_id` = Mariage)
- **AND** l'événement a ce `dossier_id`

#### Scenario: Rattachement au dossier ouvert

- **WHEN** l'import initial enregistre ensuite
  `action_photographe = "Devis"` pour la même personne, sans dossier
  précisé
- **THEN** l'événement est rattaché au dossier ouvert de la personne

#### Scenario: Dossier clôturé par une confirmation

- **WHEN** un événement du dossier porte `action_photographe =
  "Confirmation"`, puis qu'un nouvel import enregistre une « Demande »
  pour la même personne
- **THEN** la nouvelle demande ouvre un **nouveau** dossier (l'ancien
  est clôturé) ; un refus public (`action_public = "Refus"`) clôture aussi

#### Scenario: Pas de dossier ouvert

- **WHEN** un événement sans action de demande est enregistré sans
  dossier précisé pour une personne sans dossier ouvert
- **THEN** `dossier_id` vaut NULL

#### Scenario: Ajout depuis l'écran d'un dossier

- **WHEN** le formulaire « Nouvel événement » est ouvert depuis l'écran
  d'un dossier et enregistré
- **THEN** l'événement est rattaché à ce dossier, même si son action est
  « Demande » ou « Réservation » (aucun nouveau dossier n'est ouvert)

#### Scenario: Modification d'un événement

- **WHEN** un événement existant est modifié
- **THEN** son `dossier_id` stocké est conservé tel quel : la correction
  ne peut ni rattacher l'événement à un autre dossier, ni l'en détacher,
  ni rattacher un événement détaché

#### Scenario: Migration d'une base existante

- **WHEN** la base est ouverte et ne possède ni la table `dossier` ni la
  colonne `dossier_id`
- **THEN** la table est créée et la colonne ajoutée (NULL partout), de
  façon idempotente
- **AND** aucun événement existant n'est modifié

### Requirement: Date de passage client

La table `personne` MUST comporter `date_passage_client` (date ISO, nullable).
Elle est renseignée automatiquement avec la date du premier événement de
la personne portant le statut « client », et jamais modifiée ensuite.

#### Scenario: Premier événement client

- **WHEN** on enregistre pour une personne un événement avec
  `statut_contact = "client"` et date = 2026-06-28, alors que
  `date_passage_client` est NULL
- **THEN** `date_passage_client` vaut "2026-06-28"

#### Scenario: Événement client ultérieur

- **WHEN** un autre événement « client » est enregistré le 2026-10-27
- **THEN** `date_passage_client` reste "2026-06-28"

#### Scenario: Personne jamais cliente

- **WHEN** aucun événement de la personne n'a le statut « client »
- **THEN** `date_passage_client` reste NULL

<!-- Requirements (amendement du 5 décembre 2026 : refonte de l'écran « Evénements ») -->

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

### Requirement: Système d'alertes d'inactivité

Un bandeau d'alertes en tête de l'écran « Evénements » MUST afficher deux
décomptes disjoints : les dossiers ouverts sans mouvement et les candidats
au ghosting, chacun ouvrant en un clic la liste des dossiers
correspondante. Le bandeau est masqué lorsque les deux listes sont vides.

#### Scenario: Décomptes, seuils et accès du bandeau d'alertes

- **WHEN** l'écran « Evénements » est affiché avec des dossiers ouverts
- **THEN** le bandeau affiche le décompte des dossiers ouverts sans
  mouvement depuis plus de `seuil_alerte_jours` jours (défaut 7) mais
  moins de `seuil_inactivite_jours` jours, et le décompte des candidats
  au ghosting (plus de `seuil_inactivite_jours` jours, défaut 30)
- **AND** les deux décomptes sont disjoints
- **AND** chaque décompte ouvre en un clic la liste des dossiers
  correspondante (vue filtrée de la liste générale, combinable avec les
  autres filtres et la pagination)

#### Scenario: Accès aux dossiers sans mouvement

- **WHEN** l'utilisateurice clique sur l'alerte « sans mouvement »
- **THEN** la liste des dossiers affiche uniquement les dossiers ouverts
  sans événement depuis plus de 7 jours et moins de 30 jours, à
  l'exclusion des candidats au ghosting

#### Scenario: Accès aux candidats au ghosting

- **WHEN** l'utilisateurice clique sur l'alerte « candidats au
  ghosting »
- **THEN** la liste des dossiers affiche uniquement les dossiers ouverts
  sans événement depuis plus de 30 jours

#### Scenario: Bandeau masqué sans alerte

- **WHEN** aucun dossier ouvert ne dépasse le seuil d'alerte
- **THEN** le bandeau n'apparaît pas

#### Scenario: Comptage indépendant des filtres

- **WHEN** des filtres réduisent la liste affichée
- **THEN** les décomptes du bandeau portent sur l'ensemble des dossiers
  ouverts

### Requirement: Liste des dossiers (R7)

La route « / » MUST afficher la liste des dossiers, groupée par date de
dernier événement en ordre décroissant. Chaque carte affiche : nom de la
personne, statut de la personne sous forme d'étiquette colorée, type et
détail de la prestation, état du dossier.

#### Scenario: Groupes, pagination et accès aux cartes

- **WHEN** la liste des dossiers est affichée
- **THEN** chaque groupe affiche la date, une ligne horizontale, puis les
  cartes de dossiers de ce groupe, au maximum 3 par ligne
- **AND** la pagination limite l'affichage à 5 dates distinctes par page
- **AND** la barre de pagination apparaît **en haut et en bas** de la
  liste, immédiatement au-dessus du premier groupe de dates et après le
  dernier ; les deux barres sont identiques (mêmes liens, mêmes
  libellés, même indicateur « Page X / Y ») et sont absentes lorsque la
  liste tient sur une seule page
- **AND** chaque barre offre quatre **boutons ronds à icône vectorielle**
  (type lecteur multimédia), **toujours tous visibles** sur une liste
  multi-pages : barre et triangle vers la gauche (première page),
  triangle vers la gauche (page précédente), triangle vers la droite
  (page suivante), et triangle et barre vers la droite (dernière page)
- **AND** un bouton dont la cible n'existe pas — première/précédente en
  page 1, suivante/dernière sur la dernière page — est **grisé et
  inerte** : sans `href` (non cliquable, non focusable au clavier) et
  `aria-disabled="true"`
- **AND** le texte est le **fallback systématique** : chaque bouton porte
  un `aria-label` et un `title` explicites (« Première page »,
  « Page précédente », « Page suivante », « Dernière page ») et l'icône
  est décorative (`aria-hidden`) ; les liens actifs conservent les
  filtres actifs
- **AND** un clic sur une carte ouvre l'écran du dossier avec la liste de
  ses événements, où chaque événement peut être ajouté, modifié ou
  supprimé

#### Scenario: Groupement et tri

- **WHEN** la liste est affichée
- **THEN** les dates de dernier événement apparaissent en ordre
  décroissant, chacune suivie d'une ligne horizontale puis des cartes des
  dossiers de cette date

#### Scenario: Contenu de la carte

- **WHEN** un dossier est affiché
- **THEN** sa carte contient le nom de la personne, son statut sous forme
  d'étiquette colorée, le type et le détail de la prestation et l'état du
  dossier, et ouvre l'écran du dossier au clic

#### Scenario: Pagination par dates

- **WHEN** plus de 5 dates distinctes correspondent aux filtres
- **THEN** seules 5 dates sont affichées par page, avec la pagination
  existante

#### Scenario: Pagination en haut et en bas

- **WHEN** la liste des dossiers s'étend sur plusieurs pages
- **THEN** la barre de pagination apparaît en haut de la liste (entre
  les filtres et le premier groupe de dates) et en bas de la liste
  (après le dernier groupe), à l'identique : mêmes boutons ronds à
  icône vectorielle selon la position, même indicateur
  « Page X / Y »

#### Scenario: Boutons à icônes vectorielles

- **WHEN** la liste des dossiers s'étend sur plusieurs pages
- **THEN** chaque barre affiche toujours les quatre boutons ronds à
  icône vectorielle — triangle seul pour page précédente / suivante,
  triangle et barre pour première / dernière page
- **AND** chaque bouton porte un `aria-label` et un `title` parmi
  « Première page », « Page précédente », « Page suivante »,
  « Dernière page », l'icône étant décorative (`aria-hidden`)

#### Scenario: Boutons grisés et inertes sans effet

- **WHEN** la page affichée est la première
- **THEN** les boutons « Première page » et « Page précédente »
  sont grisés et inertes sur chaque barre : sans `href`,
  `aria-disabled="true"`
- **WHEN** la page affichée est la dernière
- **THEN** les boutons « Page suivante » et « Dernière page » sont
  grisés et inertes sur chaque barre : sans `href`,
  `aria-disabled="true"`

#### Scenario: Liens première et dernière page

- **WHEN** la liste des dossiers s'étend sur plusieurs pages et que
  la page affichée n'est ni la première ni la dernière
- **THEN** chaque barre affiche un bouton actif vers la page 1
  (« Première page ») et un bouton actif vers la dernière page
  (« Dernière page »)
- **AND** ces liens conservent les filtres actifs, comme les liens
  de page adjacente

#### Scenario: Page unique

- **WHEN** la liste tient sur une seule page (au plus 5 dates
  distinctes)
- **THEN** aucune barre de pagination n'apparaît, ni en haut ni en bas

### Requirement: Étiquette du type de personne (prospect / client)

Le type de la personne (statut stocké sur la personne : « prospect »
ou « client », voir le requirement « Statut porté par la personne »)
MUST s'afficher sous forme d'étiquette (badge) dans la liste des
dossiers et dans l'en-tête de l'écran du dossier.

#### Scenario: Couleurs de l'étiquette selon le statut

- **WHEN** une étiquette de type de personne est affichée
- **THEN** la couleur de l'étiquette dépend du statut et provient
  exclusivement de la palette de la charte graphique : « client » en
  nuances de vert, « prospect » en nuances de jaune
- **AND** un statut inconnu ou vide s'affiche dans une étiquette neutre
  avec le libellé « statut inconnu »

#### Scenario: Prospect dans la liste des dossiers

- **WHEN** la carte d'un dossier dont la personne est « prospect » est
  affichée
- **THEN** le statut apparaît dans une étiquette de classe
  `badge-prospect` portant le libellé « prospect »
- **AND** aucune autre couleur que les nuances de jaune de la palette
  (fond #F1E3A1, bord #DAB941, texte #353F38) n'est utilisée

#### Scenario: Client dans la liste des dossiers

- **WHEN** la carte d'un dossier dont la personne est « client » est
  affichée
- **THEN** le statut apparaît dans une étiquette de classe `badge-client`
  portant le libellé « client »
- **AND** aucune autre couleur que les nuances de vert de la palette
  (fond #E8E6D0, bord #ABA857, texte #475836) n'est utilisée

#### Scenario: Statut dans l'en-tête du dossier

- **WHEN** l'écran du dossier est affiché
- **THEN** l'en-tête porte une étiquette du type de la personne, de la
  même classe de badge que dans la liste (`badge-prospect` ou
  `badge-client`), aux côtés de l'étiquette « État »

#### Scenario: Statut inconnu

- **WHEN** la personne d'un dossier n'a aucun statut stocké
- **THEN** la carte et l'en-tête du dossier affichent une étiquette au
  style neutre (sans classe de couleur) avec le libellé
  « statut inconnu »

#### Scenario: Cohérence de la charte graphique

- **WHEN** une étiquette de type de personne est affichée
- **THEN** toutes ses couleurs (fond, bordure, texte) appartiennent à la
  palette officielle (jaune #ECD981 et nuances, vert #879675 et nuances,
  vert clair #D1CF95 et nuances, sapin #353F38 et nuances, beige
  #F4F2ED et nuances, bleu #C1D3CE et nuances)

### Requirement: Filtres de la liste des dossiers (R2-R6)

Le champ « Personne… », le bouton « Filtrer » et le lien « Effacer les
filtres » MUST conserver leur fonctionnalité et rester toujours visibles.
Les autres filtres sont masqués par défaut ; un bouton « Filtres avancés »
MUST les révéler, et les filtres s'appliquent aux dossiers.

#### Scenario: Champs couverts par les filtres avancés

- **WHEN** l'utilisateurice clique sur « Filtres avancés »
- **THEN** des filtres complémentaires couvrent le reste des champs des
  personnes (téléphone, email, statut — lus sur la personne), des
  prestations (nom, détail — lus sur la prestation du dossier) et des
  événements (action, canal, provenance, action photographe, canal de
  réponse, commentaire, état du dossier)

#### Scenario: Filtres de base visibles seuls

- **WHEN** la liste est affichée sans action
- **THEN** seuls « Personne… », « Filtrer » et « Effacer les filtres »
  sont visibles

#### Scenario: Filtres avancés révélés

- **WHEN** l'utilisateurice clique sur « Filtres avancés »
- **THEN** les filtres complémentaires apparaissent et le filtrage
  s'applique aux dossiers ; l'état déplié est conservé après « Filtrer »

#### Scenario: Filtres statut et détail lus sur le dossier

- **WHEN** l'utilisateurice filtre par statut « client » et par détail
  « Famille »
- **THEN** la liste ne garde que les dossiers dont la personne a le
  statut stocké « client » et dont la prestation du dossier porte le
  détail « Famille », quel que soit le statut ou le détail de leurs
  événements

### Requirement: Rattachement rétroactif des événements orphelins

Les événements sans dossier (`dossier_id` NULL) MUST être rattachés à des
dossiers reconstruits par une opération idempotente, intégrée au
démarrage de l'application, qui ne perd aucun événement.

#### Scenario: Reconstruction par rejeu des règles d'ouverture et de rattachement

- **WHEN** les événements orphelins sont rattachés
- **THEN** le parcours se fait par personne dans l'ordre de saisie, par
  rejeu des règles d'ouverture/rattachement (une Demande ou Réservation
  ouvre un dossier, les événements suivants s'y rattachent jusqu'à
  fermeture, un nouveau cycle ouvre un nouveau dossier)
- **AND** un événement antérieur à toute demande ouvre un dossier implicite
- **AND** l'outil manuel reste disponible pour un rapport sans écriture

#### Scenario: Événements du classeur rattachés

- **WHEN** l'application démarre sur une base importée
- **THEN** chaque événement orphelin appartient à un dossier et une
  seconde exécution ne change rien

#### Scenario: Deux cycles d'une même personne

- **WHEN** une personne a deux demandes séparées par une fermeture
- **THEN** deux dossiers distincts sont créés

<!-- Requirements (amendement du 5 décembre 2026 : demande 92 — onglet « Dossiers » et code couleur des statuts) -->

### Requirement: Onglet « Dossiers »

Le lien de navigation vers la page « / » MUST être libellé « Dossiers »
dans l'en-tête de toutes les pages. Les routes, URLs et identifiants
internes (`onglet_actif = "evenements"`, gabarit `evenements.html`)
restent inchangés.

#### Scenario: Navigation principale

- **WHEN** n'importe quelle page de l'application est affichée
- **THEN** l'en-tête contient un lien « Dossiers » pointant vers « / »
- **AND** plus aucun lien « Evénements » n'apparaît dans la navigation

#### Scenario: Onglet actif

- **WHEN** la page « / » est affichée
- **THEN** le lien « Dossiers » porte la classe `actif` et
  l'attribut `aria-current="page"`, lui seul parmi les onglets

<!-- Requirements (amendement du 7 décembre 2026 : demande 104 — couleur des demandes distincte de l'étiquette client) -->

### Requirement: Code couleur du statut des dossiers

Chaque carte de dossier de la liste MUST porter une classe CSS de
statut, déterminée par son état et les signaux d'inactivité, dont
toutes les couleurs (liseré gauche de 4 px, fond, texte) proviennent
exclusivement de la palette de la charte graphique. Priorité :
ghosté > fermé > candidat au ghosting > sans mouvement > en cours.

#### Scenario: Classes et couleurs des statuts

- **WHEN** la carte d'un dossier est affichée
- **THEN** sa classe et ses couleurs dépendent de son statut :

  - **ghosté** (fermé, motif Ghost) : `carte-ghoste`, liseré jaune
    foncé #DAB941, fond jaune très clair #F1EAC9 ;
  - **fermé** (Confirmation ou Refus) : `carte-ferme`, liseré sapin
    clair #B4B6B1, fond beige foncé #EAE6DC, texte atténué #757B74 ;
  - **candidat au ghosting** (ouvert, inactif ≥ seuil de ghosting) :
    `carte-candidat-ghost`, liseré jaune foncé #DAB941, fond jaune
    clair #F1E3A1 ;
  - **sans mouvement** (ouvert, seuil d'alerte ≤ inactivité < seuil de
    ghosting) : `carte-sans-mouvement`, liseré bleu foncé #92AFA6,
    fond bleu clair #E3E8E3 ;
  - **en cours** (ouvert sans signal) : `carte-en-cours`, liseré vert
    foncé #ABB59D, fond vert clair #D0D3C5 (nuances du vert de la
    charte), distinct des nuances de vert clair portées par l'étiquette
    « client ».

#### Scenario: Dossier en cours

- **WHEN** la carte d'un dossier ouvert sans signal d'inactivité est
  affichée
- **THEN** elle porte la classe `carte-en-cours` et ses couleurs
  proviennent des nuances du vert (#ABB59D, #D0D3C5)

#### Scenario: Distinction demande / étiquette client

- **WHEN** la carte d'un dossier en cours dont la personne est
  « client » est affichée
- **THEN** le fond et le liseré de la carte (#D0D3C5, #ABB59D)
  diffèrent des couleurs de l'étiquette « client » (#E8E6D0,
  #ABA857), qui reste en nuances de vert clair

#### Scenario: Dossier fermé

- **WHEN** la carte d'un dossier fermé avec le motif Confirmation ou
  Refus est affichée
- **THEN** elle porte la classe `carte-ferme`, un liseré #B4B6B1 et
  un fond #EAE6DC, et son texte est atténué (#757B74)

#### Scenario: Dossier ghosté

- **WHEN** la carte d'un dossier fermé avec le motif Ghost est
  affichée
- **THEN** elle porte la classe `carte-ghoste` avec un liseré et fond
  dans les nuances du jaune (#DAB941, #F1EAC9)

#### Scenario: Signaux d'inactivité

- **WHEN** la carte d'un dossier ouvert inactif est affichée
- **THEN** elle porte `carte-candidat-ghost` (inactif ≥ seuil de
  ghosting) ou `carte-sans-mouvement` (seuil d'alerte ≤ inactivité <
  seuil de ghosting), en lieu et place de `carte-en-cours`
- **AND** les couleurs des badges et liserés des signaux
  appartiennent à la palette (jaune pour le candidat au ghosting,
  bleu pour le sans mouvement)

#### Scenario: Aucune couleur hors palette

- **WHEN** la liste des dossiers est affichée
- **THEN** aucune couleur hors palette (#d97706, #fffbeb, #dc2626,
  #fef2f2) n'apparaît dans les cartes, liserés ou badges

### Requirement: Cohérence du code couleur sur l'écran du dossier

L'en-tête de l'écran du dossier (`dossier_detail.html`) MUST suivre le même
code couleur que la liste : liseré gauche de 4 px aux couleurs du
statut (jaune pour un dossier ghosté ou candidat au ghosting, bleu
pour un dossier sans mouvement, vert pour un dossier en cours,
neutre pour un dossier fermé).

#### Scenario: En-tête d'un dossier signalé

- **WHEN** l'écran d'un dossier candidat au ghosting est affiché
- **THEN** son en-tête porte un liseré jaune (#DAB941) et le badge
  « candidat au ghosting » aux couleurs de la palette

#### Scenario: En-tête d'un dossier en cours

- **WHEN** l'écran d'un dossier ouvert sans signal d'inactivité est
  affiché
- **THEN** son en-tête porte un liseré vert (#ABB59D), cohérent avec
  le fond de sa carte dans la liste (#D0D3C5)

<!-- Requirements (amendement du 5 décembre 2026 : demande 93 — suppression d'un dossier depuis la liste) -->

### Requirement: Icône de suppression sur chaque carte de dossier

Chaque carte de dossier de la liste (écran « Dossiers », route « / »)
MUST porter une icône corbeille (🗑️) qui est un lien distinct vers la page
de confirmation de suppression de ce dossier. La carte conserve son
lien principal vers l'écran du dossier et son code couleur de statut
(demande 92) : l'icône n'altère ni le lien principal, ni le liseré,
ni les badges. L'écran d'un dossier porte la même icône, à droite
du nom de la personne dans son en-tête.

#### Scenario: Icône présente sur chaque carte

- **WHEN** la liste des dossiers est affichée avec au moins un dossier
- **THEN** chaque carte affiche une icône corbeille cliquable
  pointant vers `/dossier/<id>/supprimer` pour l'identifiant de
  cette carte
- **AND** chaque icône porte un `aria-label` explicite de la forme
  « Supprimer le dossier de <personne> »

#### Scenario: Le lien principal reste intact

- **WHEN** une carte porte l'icône de suppression
- **THEN** le contenu de la carte reste un lien vers
  `/dossier/<id>` (écran du dossier)
- **AND** l'icône de suppression est un lien frère, dans un
  conteneur unique par carte (pas de lien imbriqué dans un lien)

#### Scenario: Icône présente sur l'écran du dossier

- **WHEN** l'écran d'un dossier (`/dossier/<id>`) est affiché
- **THEN** le nom de la personne dans l'en-tête est suivi d'une
  icône corbeille pointant vers `/dossier/<id>/supprimer`
- **AND** cette icône porte un `aria-label` de la forme « Supprimer
  le dossier de <personne> »

#### Scenario: Dossier inconnu

- **WHEN** l'icône d'un dossier supprimé est suivie (URL
  `/dossier/<id>/supprimer` avec identifiant inexistant)
- **THEN** la réponse est 404

### Requirement: Confirmation obligatoire avant suppression

La suppression d'un dossier MUST passer par une page de confirmation
dediée affichée en GET : elle rappelle la personne, la prestation,
la date d'ouverture, l'état du dossier et le nombre d'événements
qu'il contient, avec un avertissement d'irréversibilité. Aucune
suppression ne s'exécute depuis la liste en un seul clic.

#### Scenario: Page de confirmation

- **WHEN** l'utilisatrice clique sur l'icône corbeille d'un dossier
- **THEN** une page de confirmation affiche la personne, la
  prestation, la date d'ouverture et le nombre d'événements du
  dossier
- **AND** un message indique que la suppression est irréversible
- **AND** un bouton « Oui, supprimer » et un lien « Non, revenir
  aux dossiers » sont proposés

#### Scenario: Annulation

- **WHEN** l'utilisatrice choisit « Non » sur la page de confirmation
- **THEN** elle revient à la liste des dossiers si la confirmation a
  été ouverte depuis la liste, ou à l'écran du dossier si elle a été
  ouverte depuis l'écran de ce dossier
- **AND** le dossier et ses événements sont intacts

### Requirement: Suppression en cascade du dossier et de ses événements

La suppression confirmée (POST `/dossier/<id>/supprimer`) MUST supprimer
définitivement le dossier **et tous les événements qui lui sont
rattachés**, dans une même transaction. La personne liée au dossier
est conservée, ainsi que ses autres dossiers et événements. La
requête est soumise à la vérification d'origine (`Origin`) comme
toute écriture.

#### Scenario: Suppression confirmée

- **WHEN** l'utilisatrice confirme la suppression d'un dossier
  contenant des événements
- **THEN** le dossier et tous ses événements sont supprimés de la
  base
- **AND** la personne concernée existe toujours avec ses
  coordonnées
- **AND** l'utilisatrice est redirigée vers la liste des dossiers
  avec un bandeau « Dossier supprimé. »

#### Scenario: Dossier supprimé absent de la liste

- **WHEN** la liste des dossiers est réaffichée après suppression
- **THEN** la carte du dossier supprimé n'apparaît plus, ni dans
  les alertes d'inactivité (comptages recalculés)

#### Scenario: Les autres données sont préservées

- **WHEN** un dossier est supprimé
- **THEN** les autres dossiers de la même personne et les
  événements des autres dossiers sont intacts
- **AND** la suppression d'un événement isolé via l'écran du
  dossier reste possible, sauf s'il s'agit du dernier événement du
  dossier (exigence « Préservation du dernier événement d'un
  dossier »)

#### Scenario: Origine invalide

- **WHEN** le POST de suppression arrive avec un en-tête `Origin`
  non autorisé
- **THEN** la requête est rejetée (403) et rien n'est supprimé

<!-- Requirements (amendement du 8 décembre 2026 : demande 122 — préservation du dernier événement d'un dossier) -->

### Requirement: Préservation du dernier événement d'un dossier

Un dossier MUST toujours contenir au moins un événement : le dernier
événement d'un dossier ne MUST pas pouvoir être supprimé. Pour un
événement unique de son dossier, la page de confirmation de
suppression n'offre aucun bouton de suppression et explique la règle ;
le POST de suppression est refusé avec un message d'erreur explicite.
La suppression redevient possible dès qu'un autre événement existe
dans le dossier, et un événement sans dossier reste supprimable.

#### Scenario: Confirmation sans bouton pour l'unique événement

- **GIVEN** un dossier contenant exactement un événement
- **WHEN** l'utilisateurice ouvre la page de confirmation de
  suppression de cet événement (`GET /evenements/<id>/supprimer`)
- **THEN** la page n'affiche aucun bouton « Oui, supprimer »
- **AND** elle explique qu'un dossier doit toujours conserver au moins
  un événement
- **AND** elle propose uniquement de revenir aux événements du dossier

#### Scenario: POST refusé pour l'unique événement

- **GIVEN** un dossier contenant exactement un événement
- **WHEN** le POST `/evenements/<id>/supprimer` est envoyé pour cet
  événement
- **THEN** l'événement n'est pas supprimé et le dossier le contient
  toujours
- **AND** l'utilisateurice est ramenée à l'écran du dossier avec un
  message d'erreur explicite

#### Scenario: Suppression possible à plusieurs événements

- **GIVEN** un dossier contenant au moins deux événements
- **WHEN** l'utilisateurice supprime l'un d'eux après confirmation
- **THEN** l'événement est supprimé et le dossier conserve au moins
  un événement

#### Scenario: Événement sans dossier supprimable

- **GIVEN** un événement rattaché à aucun dossier
- **WHEN** l'utilisateurice supprime cet événement après confirmation
- **THEN** l'événement est supprimé

<!-- Requirements (amendement du 6 décembre 2026 : demande 89 — cycle de vie prospect → client) -->

<!-- Requirements (amendement du 7 décembre 2026 : demande 98 — modification des informations d'un dossier) -->

### Requirement: Bouton de modification d'un dossier

Chaque dossier MUST offrir un accès direct à la modification de ses
informations (hors événements) : l'écran de détail d'un dossier porte
une icône de modification ✏️ à côté de l'icône de suppression, et
chaque carte de dossier de la liste des dossiers porte la même icône
de modification, distincte de l'icône de suppression. Comme l'icône
de suppression, l'icône de modification n'altère ni le lien principal
de la carte vers l'écran du dossier, ni le liseré, ni les badges.

#### Scenario: Icône de modification sur l'écran du dossier

- **WHEN** l'écran de détail d'un dossier est affiché
- **THEN** une icône de modification ✏️ est présente à côté de
  l'icône de suppression, dans la ligne du nom de l'en-tête du
  dossier, et ouvre le formulaire de modification de ce dossier

#### Scenario: Icône de modification sur chaque carte

- **WHEN** la liste des dossiers est affichée
- **THEN** chaque carte de dossier porte une icône de modification
  qui est un lien distinct vers le formulaire de modification de ce
  dossier, aux côtés de l'icône de suppression
- **AND** ce lien porte le paramètre `retour=liste` : l'abandon du
  formulaire ramène à la liste des dossiers
- **AND** le lien principal de la carte, son liseré et ses badges
  restent inchangés

### Requirement: Surlignage au survol des boutons d'action d'un dossier

Les icônes de suppression 🗑️ et de modification ✏️ d'un dossier
MUST présenter au survol (et au focus clavier `:focus-visible`)
un surlignage net : pastille de fond arrondie de la palette
officielle — jaune pour la suppression, bleu pour la modification —
et léger agrandissement. Le surlignage s'applique aux icônes des
cartes de la liste des dossiers **et** à celles de l'en-tête de
l'écran de détail d'un dossier. Il n'altère ni le lien principal
d'une carte, ni son liseré, ni ses badges.

#### Scenario: Surlignage au survol de l'icône de suppression d'une carte

- **WHEN** la liste des dossiers est affichée et le pointeur survole
  l'icône corbeille d'une carte
- **THEN** l'icône présente une pastille de fond jaune (palette
  officielle) et apparaît légèrement agrandie
- **AND** le lien principal, le liseré et les badges de la carte
  restent inchangés

#### Scenario: Surlignage au survol de l'icône de modification d'une carte

- **WHEN** le pointeur survole l'icône crayon d'une carte de la
  liste des dossiers
- **THEN** l'icône présente une pastille de fond bleu (palette
  officielle) et apparaît légèrement agrandie
- **AND** le lien principal, le liseré et les badges de la carte
  restent inchangés

#### Scenario: Surlignage des icônes de l'écran de détail d'un dossier

- **WHEN** l'écran de détail d'un dossier (`/dossier/<id>`) est
  affiché et le pointeur survole l'icône corbeille puis l'icône
  crayon de l'en-tête
- **THEN** l'icône corbeille présente la pastille de fond jaune et
  l'icône crayon la pastille de fond bleu, toutes deux légèrement
  agrandies

#### Scenario: Surlignage au focus clavier

- **WHEN** l'utilisatrice navigue au clavier et une icône de
  suppression ou de modification (carte de la liste ou écran de
  détail) reçoit le focus (`:focus-visible`)
- **THEN** la même pastille de surlignage que pour le survol est
  affichée

#### Scenario: Retour à l'état repos

- **WHEN** le pointeur quitte une icône (fin du survol ou perte du
  focus)
- **THEN** l'icône retrouve son style d'origine, sans pastille ni
  agrandissement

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

### Requirement: Prestation du dossier (entité nom + détail)

La prestation MUST être une entité porteuse du couple (nom, détail) :
chaque couple est une ligne unique du référentiel prestation (un nom
sans détail reste une ligne valide), référencé par le dossier et par
les événements.

#### Scenario: Portée du couple (nom, détail) et migration

- **WHEN** un dossier ou un événement référence une prestation, ou que
  l'application démarre sur une base existante
- **THEN** le dossier référence ce couple — la prestation du dossier
  porte elle-même son détail, indépendamment des événements
- **AND** la carte de dossier et l'en-tête de l'écran du dossier
  affichent le nom et le détail de la prestation du dossier
- **AND** les événements référencent le même couple : la prestation
  d'un événement est le couple (nom, détail) saisi
- **AND** une migration idempotente au démarrage transforme les
  données existantes : chaque événement reçoit le couple (sa
  prestation, son détail), chaque dossier reçoit le couple formé de sa
  prestation et du dernier détail connu de ses événements, et le
  référentiel `detail_prestation` est supprimé au profit des couples ;
  un second démarrage ne modifie rien

#### Scenario: Affichage du détail depuis la prestation du dossier

- **WHEN** la prestation du dossier est le couple (« Mariage »,
  « Château ») alors qu'aucun événement du dossier ne porte ce détail
- **THEN** la carte et l'en-tête du dossier affichent
  « Mariage — Château »

#### Scenario: Modification du détail sans événement

- **WHEN** l'utilisateurice modifie le détail de la prestation d'un
  dossier depuis le formulaire de modification
- **THEN** l'affichage du dossier reflète le nouveau détail sans
  qu'aucun événement ne soit créé ou modifié

#### Scenario: Migration des événements existants

- **WHEN** l'application démarre sur une base dont un événement porte
  la prestation « Mariage » et le détail « Famille »
- **THEN** l'événement référence le couple (« Mariage », « Famille »)
  de la table prestation et le référentiel `detail_prestation`
  n'existe plus

#### Scenario: Migration idempotente

- **WHEN** l'application démarre une seconde fois sur la même base
- **THEN** aucune donnée de prestation n'est modifiée

### Requirement: Passage client automatique par dossier abouti

Un dossier est **abouti** s'il est fermé et contient au moins un
événement avec action photographe « Confirmation » ou « Paiement ».
Toute personne d'un dossier abouti MUST passer automatiquement en statut
« client » : sa `date_passage_client` reçoit la date de fermeture du
dossier si elle n'est pas déjà renseignée. La date une fois inscrite
n'est jamais écrasée, ni par un événement ultérieur, ni par un autre
dossier, ni par la réouverture du dossier.

#### Scenario: Passage client par dossier abouti

- **WHEN** un dossier d'une personne « prospect » est fermé (fermeture
  le 2026-09-15) et contient un événement avec action photographe
  « Confirmation » ou « Paiement »
- **THEN** `date_passage_client` vaut "2026-09-15", même si aucun
  événement ne porte le statut « client »

#### Scenario: Dossier abouti d'une personne déjà cliente

- **WHEN** un dossier abouti est fermé pour une personne dont
  `date_passage_client` est déjà renseignée
- **THEN** `date_passage_client` garde sa valeur antérieure

#### Scenario: Dossier fermé sans aboutissement

- **WHEN** un dossier est fermé avec le motif « Refus » ou « Ghost » et
  ne contient aucun événement avec action photographe
  « Confirmation » ni « Paiement »
- **THEN** `date_passage_client` n'est pas renseignée par ce dossier

#### Scenario: Réouverture d'un dossier abouti

- **WHEN** un dossier abouti est rouvert par l'ajout d'un nouvel
  événement
- **THEN** `date_passage_client` reste renseignée (le passage en
  client est définitif)

### Requirement: Fermeture du dossier par l'action photographe « Paiement »

Un événement avec action photographe « Paiement » MUST fermer le dossier
avec le motif « Confirmation », exactement comme l'action
photographe « Confirmation » : la date de fermeture est la date de
l'événement. La règle s'applique à l'ajout comme à la modification
d'événement.

#### Scenario: Fermeture par paiement

- **WHEN** un événement avec action photographe « Paiement » est
  ajouté au dossier
- **THEN** le dossier est fermé avec le motif « Confirmation » et la
  date de fermeture est la date de l'événement

#### Scenario: Paiement sur un dossier déjà fermé

- **WHEN** un événement avec action photographe « Paiement » est
  ajouté à un dossier déjà fermé (Ghost ou Refus)
- **THEN** le dossier reste fermé avec son motif d'origine et devient
  abouti : la personne passe en client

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

### Requirement: Reprise des données existantes (cycle de vie)

Au démarrage de l'application, après le rattachement des orphelins,
une passe idempotente MUST appliquer rétroactivement les règles du
cycle de vie ; un second démarrage ne modifie rien.

#### Scenario: Règles appliquées par la passe de reprise

- **WHEN** la passe de reprise s'exécute
- **THEN** elle applique :

  1. tout dossier ouvert contenant un événement avec action
     photographe « Confirmation » ou « Paiement » est fermé avec le
     motif « Confirmation », daté du premier de ces événements
     (ordre chronologique, puis ordre de saisie) ;
  2. toute personne d'un dossier abouti reçoit
     `date_passage_client = fermeture_date` du dossier si sa date
     n'est pas déjà renseignée.

- **AND** les fermetures déjà posées et les dates déjà inscrites sont
  conservées

#### Scenario: Fermeture rétroactive d'un dossier payé

- **WHEN** l'application démarre sur une base contenant un dossier
  ouvert avec un événement action photographe « Paiement »
- **THEN** le dossier est fermé avec le motif « Confirmation » et la
  date de fermeture du premier événement « Confirmation » ou
  « Paiement » du dossier

#### Scenario: Passage client rétroactif

- **WHEN** l'application démarre sur une base contenant un dossier
  abouti fermé (fermeture le 2026-03-10) dont la personne est
  « prospect » sans `date_passage_client`
- **THEN** après la passe, `date_passage_client` de la personne
  vaut "2026-03-10" et son statut dérivé est « client »

#### Scenario: Idempotence de la passe

- **WHEN** l'application démarre une seconde fois sur la même base
- **THEN** aucune fermeture ni date de passage client n'est modifiée

#### Scenario: Dossiers non aboutis ignorés

- **WHEN** la base contient des dossiers ouverts sans événement
  photographe « Confirmation » ni « Paiement », ou fermés avec le
  motif « Refus » ou « Ghost » sans tel événement
- **THEN** la passe ne les ferme pas et ne renseigne pas
  `date_passage_client` de leurs personnes

### Requirement: Accès à la modification d'un événement par clic sur la ligne

Sur l'écran de détail d'un dossier (`/dossier/<id>`), la liste
« Événements du dossier » n'affiche plus de lien « Modifier » en bout
de ligne. Chaque ligne d'événement MUST être elle-même l'accès à la
modification : un clic n'importe où sur la ligne ouvre le formulaire
de modification de cet événement (`/evenements/<id>/modifier`). La
suppression d'un événement reste proposée dans la colonne d'actions,
et son clic ne MUST PAS ouvrir la modification.

#### Scenario: Clic sur une ligne d'événement

- **WHEN** l'écran de détail d'un dossier est affiché et
  l'utilisateurice clique n'importe où sur la ligne d'un événement
- **THEN** le formulaire de modification de cet événement s'ouvre,
  prérempli comme avant

#### Scenario: Disparition du lien « Modifier »

- **WHEN** l'écran de détail d'un dossier est affiché
- **THEN** aucune ligne du tableau « Événements du dossier » ne porte de
  lien « Modifier » vers `/evenements/<id>/modifier`
- **AND** chaque ligne porte une icône de suppression 🗑️, lien vers
  `/evenements/<id>/supprimer` avec un `aria-label` du type
  « Supprimer l'événement du <date> »

#### Scenario: Suppression depuis la ligne cliquable

- **WHEN** l'utilisateurice clique l'icône de suppression 🗑️ d'une
  ligne
- **THEN** la suppression suit son cours (confirmation existante) et le
  clic n'ouvre pas le formulaire de modification de l'événement

#### Scenario: Surlignage de l'icône de suppression au survol et au focus

- **WHEN** le pointeur survole l'icône de suppression 🗑️ d'un événement,
  ou qu'elle reçoit le focus clavier (`:focus-visible`)
- **THEN** l'icône présente la pastille de fond jaune (palette
  officielle) et le léger agrandissement, identiques à l'icône
  corbeille d'un dossier
- **AND** hors survol et hors focus, l'icône retrouve son style
  d'origine

### Requirement: Signal visuel et accessibilité de la ligne cliquable

Chaque ligne d'événement cliquable MUST être signalée comme telle :
curseur pointeur et surlignage net au survol, ainsi qu'au focus clavier
(`:focus-visible`), avec retour à l'état repos hors interaction. La
navigation clavier vers la modification MUST rester possible depuis
chaque ligne, avec un libellé accessible décrivant l'action. Le reste de
l'écran (en-tête du dossier, icônes ✏️/🗑️ du dossier, formulaire
d'ajout, retours contextuels du formulaire de modification) MUST rester
inchangé.

#### Scenario: Surlignage au survol et au focus

- **WHEN** le pointeur survole une ligne d'événement, ou qu'une ligne
  reçoit le focus clavier (`:focus-visible`)
- **THEN** la ligne présente un surlignage net et le curseur pointeur
- **AND** hors survol et hors focus, la ligne retrouve son style
  d'origine

#### Scenario: Navigation clavier

- **WHEN** l'utilisateurice atteinte au clavier la ligne d'un événement
  puis valide (touche Entrée)
- **THEN** le formulaire de modification de cet événement s'ouvre

#### Scenario: Abandon du formulaire inchangé

- **WHEN** l'utilisateurice ouvre la modification d'un événement par clic
  sur sa ligne puis clique « Fermer »
- **THEN** elle revient à l'écran du dossier, comme avec l'ancien lien
  « Modifier » (retour contextuel inchangé)

### Requirement: Déroulante unique des prestations sur les formulaires de dossier

Les formulaires de dossier (création « + Dossier » et modification)
MUST proposer une **seule déroulante « Prestation »** listant les
prestations actives ; la valeur choisie MUST être le couple enregistré
sur le dossier, et les déroulantes séparées « Nom » et « Détail »
disparaissent.

#### Scenario: Libellés calculés et défauts de la déroulante

- **WHEN** la déroulante « Prestation » d'un formulaire de dossier est
  affichée
- **THEN** chaque prestation y porte un libellé calculé —
  « Nom — Détails » si le nom et le détail sont définis, « Nom » seul
  sinon (jamais « Nom — non défini »)
- **AND** quand aucun couple n'est stocké ni saisi (creation vierge,
  dossier sans prestation), la déroulante sélectionne par défaut la
  valeur obligatoire « prestation non définie », et l'option vide
  « — » n'est plus proposée

#### Scenario: Libellés calculés de la liste

- **GIVEN** les prestations actives (« Séance », « Famille ») et
  (« Mariage », sans détail)
- **WHEN** le formulaire de création ou de modification d'un dossier
  est affiché
- **THEN** la déroulante « Prestation » propose « Séance — Famille »
  et « Mariage »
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
- **THEN** la déroulante « Prestation » sélectionne « Mariage —
  Château »

#### Scenario: Re-affichage du formulaire après une erreur

- **GIVEN** une soumission refusée (par exemple téléphone déjà utilisé)
  avec la prestation « Séance — Famille » choisie
- **WHEN** le formulaire est ré-affiché avec les valeurs saisies
- **THEN** la déroulante « Prestation » maintient « Séance — Famille »
  sélectionnée

#### Scenario: Défaut « prestation non définie » sans prestation

- **GIVEN** un dossier sans prestation stockée
- **WHEN** le formulaire de modification est affiché
- **THEN** la déroulante « Prestation » sélectionne
  « prestation non définie », et l'option « — » n'est pas proposée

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
