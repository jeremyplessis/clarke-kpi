# Spécification de la saisie du suivi

## Purpose

L'écran de saisie du suivi d'activité garantit l'hygiène des données : les actions sont choisies dans une liste fermée, le formulaire se pré-remplit depuis le dernier événement de la personne, les doublons de personne sont évités par normalisation du nom, et les colonnes de filtre de `suivi_activite` sont indexées pour des calculs de KPI rapides.

## Requirements

### Requirement: Liste fermée pour le référentiel `action` à la saisie web

Lors de l'enregistrement d'un événement via le formulaire web, les
champs `action_public` et `action_photographe` MUST contenir une valeur
**active** du référentiel de leur colonne — `action_contact` pour
« Action du contact », `action_photographe` pour « Action de la
photographe » : une valeur inconnue est refusée (formulaire réaffiché
avec un message d'erreur, aucune ligne enregistrée, aucune valeur créée
dans le référentiel), et l'import initial depuis le classeur Excel
conserve la création automatique des valeurs inconnues.

#### Scenario: Saisie d'une action inconnue

- **WHEN** le formulaire web est soumis avec `action_public = "rdv programmé 20/02"` (valeur absente du référentiel `action_contact`)
- **THEN** aucun événement n'est enregistré
- **AND** le formulaire est réaffiché avec un message « Action inconnue »
- **AND** le référentiel `action_contact` est inchangé (aucune nouvelle ligne)

#### Scenario: Saisie d'une action connue

- **WHEN** le formulaire web est soumis avec `action_public = "Demande"` (valeur active du référentiel `action_contact`)
- **THEN** l'événement est enregistré normalement

#### Scenario: Action retirée de la liste

- **WHEN** une valeur de `action_photographe` a été retirée (`actif = 0`) et que le formulaire est soumis avec cette valeur
- **THEN** la saisie est refusée comme une valeur inconnue (seules les valeurs actives sont acceptées)

#### Scenario: Import Excel avec valeur inconnue

- **WHEN** l'import initial rencontre une action absente du référentiel de sa colonne (contact ou photographe)
- **THEN** la valeur est créée dans le référentiel de cette colonne (comportement historique conservé)

### Requirement: Nettoyage des valeurs one-shot du référentiel `action`

Les valeurs des référentiels `action_contact` et
`action_photographe` utilisées par un seul événement et
manifestement saisies pour une seule occasion (ex. « rdv programmé
20/02 », « Ghost ») MUST être retirées de leur liste (`actif = 0`),
les événements qui les référencent restant inchangés et continuant
d'afficher la valeur.

#### Scenario: Retrait d'une valeur one-shot

- **WHEN** l'utilisatrice retire « rdv programmé 20/02 » depuis l'écran Listes
- **THEN** la valeur passe à `actif = 0` et n'apparaît plus dans les listes déroulantes
- **AND** les événements qui la référencent l'affichent toujours

### Requirement: Champ Statut absent du formulaire d'événement

Le formulaire d'événement — ajout (`/evenements`), modification
(`/evenements/{id}/modifier`) et ré-affichage après erreur — MUST être
dépourvu de champ « Statut » : les événements ne portent plus de
statut, le statut d'une personne se gère sur la personne (formulaire
« + Dossier » à la création, formulaire de modification du dossier
ensuite — voir la capability `contacts-dossiers`).

#### Scenario: Ajout d'un événement

- **WHEN** l'écran « Nouvel événement » est affiché
- **THEN** aucun champ statut n'apparaît dans le formulaire et
  l'événement enregistré ne porte aucun statut

#### Scenario: Modification d'un événement

- **WHEN** l'écran « Modifier un événement » est affiché
- **THEN** aucun champ statut n'apparaît dans le formulaire et
  l'événement modifié ne porte aucun statut

### Requirement: Champ Dossier absent du formulaire d'événement

Le formulaire d'événement — ajout (`/evenements`), modification
(`/evenements/{id}/modifier`) et ré-affichage après erreur — MUST être
dépourvu de champ « Dossier » : le rattachement au dossier n'est pas
une information de saisie.

#### Scenario: Rattachement implicite et conservation du dossier

- **WHEN** un événement est ajouté ou modifié depuis le formulaire web
- **THEN** à l'ajout, l'événement est toujours créé depuis l'écran
  d'un dossier et y est rattaché ; il n'existe plus de saisie
  « sans dossier précisé » depuis le web (les règles automatiques
  d'ouverture et de rattachement restent la règle de l'import initial
  et du rattachement rétroactif — voir la capability
  `contacts-dossiers`)
- **AND** à la modification, le dossier stocké de l'événement est
  conservé tel quel

#### Scenario: Ajout d'un événement

- **WHEN** l'écran « Nouvel événement » est affiché
- **THEN** aucun champ dossier n'apparaît dans le formulaire

#### Scenario: Modification d'un événement

- **WHEN** l'écran « Modifier un événement » est affiché
- **THEN** aucun champ dossier n'apparaît dans le formulaire

#### Scenario: Ré-affichage après erreur

- **WHEN** le formulaire est soumis avec une erreur de validation et
  ré-affiché avec les valeurs saisies
- **THEN** aucun champ dossier n'apparaît dans le formulaire

#### Scenario: Ajout depuis l'écran d'un dossier

- **WHEN** le formulaire « Nouvel événement » est ouvert depuis l'écran
  d'un dossier (paramètre `?dossier=N`)
- **THEN** aucun champ dossier n'apparaît dans le formulaire
- **AND** l'événement enregistré est rattaché à ce dossier

#### Scenario: Modification sans changement de dossier

- **WHEN** un événement rattaché à un dossier est modifié (date, action,
  commentaire, etc.)
- **THEN** l'événement reste rattaché au même dossier
- **AND** si l'événement n'était rattaché à aucun dossier, il en reste
  détaché

### Requirement: Pré-remplissage du formulaire pour une personne existante

Quand la page de saisie est ouverte depuis l'écran d'un dossier, les
champs canal, provenance et canal de réponse MUST être pré-remplis avec
les valeurs du **dernier événement** de la personne du dossier (dernier
au sens date puis ordre de saisie).

#### Scenario: Valeurs par défaut des champs non repris

- **WHEN** la page de saisie est ouverte depuis l'écran d'un dossier
- **THEN** la date vaut aujourd'hui et le commentaire est vide
- **AND** l'action du contact vaut « Demande » et l'action de la
  photographe vaut « Réponse »
- **AND** les champs sans valeur reprise prennent leur valeur
  obligatoire par défaut (« canal non défini » pour les canaux,
  « provenance non définie » pour la provenance), et aucune liste du
  formulaire ne propose l'option « — »
- **AND** la personne, le téléphone, l'email et la prestation ne sont
  plus pré-remplis : ces champs n'existent plus dans le formulaire
  d'événement (portés par le dossier)

#### Scenario: Enchaînement sur la même personne

- **WHEN** l'utilisateurice enregistre un événement pour « Alice Grare »
  puis ouvre « Nouvel événement » depuis le dossier d'Alice
- **THEN** le formulaire s'ouvre avec canal / provenance / canal de
  réponse égaux à ceux du dernier événement d'Alice Grare
- **AND** aucun champ personne ni prestation n'apparaît

#### Scenario: Personne sans événement

- **WHEN** la page de saisie est ouverte depuis un dossier dont la
  personne n'a aucun événement antérieur
- **THEN** seul le champ date est pré-rempli (aujourd'hui), le
  commentaire est vide
- **AND** l'action du contact vaut « Demande », l'action de la
  photographe vaut « Réponse », les canaux valent
  « canal non défini » et la provenance vaut
  « provenance non définie »

#### Scenario: Dernier événement sans canal

- **GIVEN** un dernier événement sans canal du contact (colonne NULL)
- **WHEN** la page de saisie est ouverte depuis l'écran de son dossier
- **THEN** la liste « Canal du contact » sélectionne
  « canal non défini », et l'option « — » n'est pas proposée

### Requirement: Pas de doublon de personne à la saisie

Deux noms qui ne diffèrent que par la casse, les accents ou les
espaces MUST être considérés comme la même personne dans les
formulaires de dossier (« + Dossier » à la création, modification du
dossier ensuite).

#### Scenario: Comportement de la normalisation et périmètre

- **WHEN** le nom saisi (normalisé) dans un formulaire de dossier
  correspond à une personne active existante
- **THEN** c'est cette personne qui est utilisée, aucune nouvelle
  ligne n'est créée dans `personne`, et l'utilisateurice en est
  informée
- **AND** le formulaire d'événement ne saisit plus de nom : il ne
  crée ni ne réutilise aucune personne

#### Scenario: Nom saisi avec casse différente

- **WHEN** le formulaire « + Dossier » est soumis avec
  `personne = "justine têtu"` alors que « Justine Têtu » existe
- **THEN** le dossier est rattaché à la personne « Justine Têtu »
  existante
- **AND** aucune nouvelle personne n'est créée

#### Scenario: Nouveau nom

- **WHEN** le formulaire « + Dossier » est soumis avec un nom sans
  équivalent normalisé
- **THEN** une nouvelle personne est créée (comportement inchangé)

#### Scenario: Le formulaire d'événement ne crée personne

- **WHEN** un événement est enregistré depuis l'écran d'un dossier
- **THEN** la table `personne` est inchangée par cet enregistrement

### Requirement: Index sur les colonnes de filtre de `suivi_activite`

La table `suivi_activite` MUST comporter des index sur
`prestation_id`, `canal_id`, `canal2_id`, `provenance_id`,
`action_public_id` et `action_photographe_id` ; les colonnes
`statut_contact_id` et `detail_prestation_id` n'existent plus (le
statut migre vers `personne`, le détail vers la prestation) et la
création est idempotente (réouverture de la base ne recrée rien).

#### Scenario: Ouverture d'une base existante

- **WHEN** la base est ouverte et ne possède pas encore ces index
- **THEN** les index sont créés
- **AND** une réouverture ultérieure ne change rien (idempotent)

### Requirement: Formulaire d'événement en pleine largeur (90)

L'écran de formulaire d'événement — qu'il s'agisse de l'ajout
(`/evenements`), de la modification (`/evenements/{id}/modifier`) ou
du ré-affichage après erreur de validation — MUST occuper toute la
largeur de l'interface : la carte du formulaire s'étend sur
l'ensemble du conteneur de page (largeur maximale de la charte,
1240 px).

#### Scenario: Grilles multi-colonnes et anciennes classes

- **WHEN** l'écran du formulaire d'événement est affiché (ajout,
  modification ou ré-affichage après erreur)
- **THEN** les grilles internes de champs s'organisent
  automatiquement sur plusieurs colonnes selon la largeur disponible
- **AND** l'ancienne disposition à deux colonnes (colonne de saisie
  étroite réservée au formulaire) n'est plus utilisée : aucune classe
  `disposition`, `colonne-saisie` ou `colonne-liste` ne figure dans
  le rendu de ces écrans

#### Scenario: Écran de modification en pleine largeur

- **WHEN** l'écran « Modifier un événement » est affiché
- **THEN** la carte du formulaire s'étend sur toute la largeur du
  conteneur de page, et le rendu ne contient ni `class="disposition"`
  ni `colonne-saisie`

#### Scenario: Écran de nouvel événement en pleine largeur

- **WHEN** l'écran « Nouvel événement » est affiché
- **THEN** la carte du formulaire s'étend sur toute la largeur du
  conteneur de page, comme l'écran de modification

#### Scenario: Ré-affichage après erreur

- **WHEN** le formulaire est soumis avec une erreur de validation et
  ré-affiché (statut 400)
- **THEN** la mise en page reste identique : formulaire en pleine
  largeur, bandeaux (succès, info, erreurs) au-dessus de la carte

#### Scenario: Champs répartis sur la largeur

- **WHEN** l'écran du formulaire est affiché sur un écran large
- **THEN** les champs de chaque groupe (`fieldset`) s'affichent
  côte à côte sur plusieurs colonnes (grille `auto-fit` avec largeur
  minimale de 210 px par champ) au lieu de s'empiler en colonne

#### Scenario: Non-régression des autres écrans

- **WHEN** les autres écrans de l'application sont affichés (liste
  des dossiers, écran d'un dossier, consultation des KPI)
- **THEN** leur mise en page est inchangée

<!-- Requirements (amendement du 7 décembre 2026 : demandes 106 et 107 — retour contextuel de l'abandon, puis effacement local de « Tout effacer ») -->

### Requirement: Retour contextuel de l'abandon du formulaire d'événement en modification

Le formulaire de modification d'un événement (route
`/evenements/<id>/modifier`) MUST ramener l'abandon (« Fermer ») à
l'écran du dossier de l'événement (`/dossier/<id>`), où se trouve la
liste des événements d'où vient l'utilisateurice, ou sur la liste des
dossiers (« / ») si l'événement n'a pas de dossier.

#### Scenario: Variantes du retour

- **WHEN** le formulaire de modification est affiché, y compris
  réaffiché après une erreur de validation
- **THEN** ce retour est conservé par le formulaire réaffiché après
  une erreur de validation
- **AND** « Tout effacer » n'est plus un abandon : il ne quitte pas le
  formulaire (exigence « Effacement local des champs par "Tout
  effacer" »)
- **AND** le formulaire d'ajout n'est pas concerné

#### Scenario: Abandon depuis la modification d'un événement rattaché

- **WHEN** l'utilisateurice ouvre la modification d'un événement
  rattaché à un dossier (depuis la liste des événements de ce dossier)
  et clique « Fermer »
- **THEN** elle revient à l'écran du dossier (`/dossier/<id>`), où se
  trouve la liste des événements d'où elle vient

#### Scenario: Le lien « Tout effacer » partage le même retour

- **WHEN** le formulaire de modification d'un événement rattaché à un
  dossier est affiché et l'utilisateurice clique « Tout effacer »
- **THEN** le formulaire reste affiché : seuls les six champs de la
  demande et de la réponse sont vidés (« Effacement local des champs
  par "Tout effacer" »), aucune navigation n'a lieu

#### Scenario: Conservation du retour après une erreur de validation

- **WHEN** l'enregistrement de la correction échoue (champ invalide)
  et le formulaire est réaffiché avec les erreurs
- **THEN** le lien « Fermer » pointe toujours vers l'écran du dossier
  de l'événement

#### Scenario: Événement sans dossier

- **WHEN** l'utilisateurice modifie un événement qui n'est rattaché à
  aucun dossier et clique « Fermer »
- **THEN** elle revient à la liste des dossiers (« / »)

#### Scenario: Non-régression du formulaire d'ajout

- **WHEN** l'utilisateurice ouvre le formulaire d'ajout d'un événement
  depuis l'écran d'un dossier puis clique « Fermer »
- **THEN** elle revient à l'écran de ce dossier, comme avant le
  changement

### Requirement: Effacement local des champs par « Tout effacer »

Sur le formulaire d'événement (ajout comme modification), « Tout
effacer » MUST réinitialiser uniquement les champs « Action du
contact », « Canal du contact », « Provenance », « Action de la
photographe », « Canal de réponse » et « Commentaire » à leurs valeurs
par défaut, sans recharger la page ni quitter le formulaire.

#### Scenario: Valeurs réinitialisées et champs protégés

- **WHEN** l'utilisateurice clique « Tout effacer » sur le formulaire
  d'événement
- **THEN** les valeurs par défaut sont : « Demande » pour l'action du
  contact, « non défini » pour les canaux, « non définie » pour la
  provenance et l'action de la photographe, commentaire vide
- **AND** le champ date, y compris sa valeur du jour, reste inchangé,
  ainsi que le champ caché « dossier » qui porte le rattachement

#### Scenario: Effacement sur le formulaire d'ajout depuis un dossier

- **WHEN** l'utilisateurice ouvre « Ajouter un événement » depuis
  l'écran d'un dossier et clique « Tout effacer »
- **THEN** les listes reprennent leurs valeurs par défaut (action du
  contact « Demande », canal du contact et canal de réponse
  « canal non défini », provenance « provenance non définie », action
  de la photographe « action non définie ») et le commentaire est
  vidé, sans changement de page
- **AND** la date reste remplie comme avant le clic

#### Scenario: Effacement sur le formulaire de modification

- **WHEN** l'utilisateurice ouvre la modification d'un événement
  rattaché à un dossier et clique « Tout effacer »
- **THEN** les listes reprennent leurs valeurs par défaut et le
  commentaire est vidé, sans changement de page
- **AND** l'utilisateurice reste sur le formulaire de modification

#### Scenario: Le rattachement au dossier est conservé

- **WHEN** l'utilisateurice clique « Tout effacer » sur le formulaire
  d'ajout ouvert depuis l'écran d'un dossier puis enregistre
  l'événement
- **THEN** l'événement est rattaché à ce dossier (le champ caché
  « dossier » n'a pas été vidé)

#### Scenario: Le lien « Fermer » n'est pas affecté

- **WHEN** « Tout effacer » réinitialise les champs du formulaire
- **THEN** le lien « Fermer » conserve son retour contextuel (écran du
  dossier, ou liste des dossiers sans dossier)

### Requirement: Retour contextuel du refus de suppression d'un événement

La page de confirmation de suppression d'un événement (route
`/evenements/<id>/supprimer`) MUST ramener le refus de suppression
(« Non, revenir à la saisie ») à l'écran du dossier de l'événement
(`/dossier/<id>`), où se trouve la liste des événements d'où vient
l'utilisateurice. Si l'événement n'est rattaché à aucun dossier, le
refus MUST retomber sur la liste des dossiers (« / »).

#### Scenario: Refus depuis l'écran d'un dossier

- **GIVEN** un événement rattaché à un dossier
- **WHEN** l'utilisateurice ouvre la confirmation de suppression de cet événement depuis la liste des événements du dossier puis clique sur « Non, revenir à la saisie »
- **THEN** elle est ramenée à l'écran du dossier (`/dossier/<id>`), qui affiche la liste des événements du dossier

#### Scenario: Événement sans dossier

- **GIVEN** un événement rattaché à aucun dossier
- **WHEN** l'utilisateurice ouvre la confirmation de suppression de cet événement puis clique sur « Non, revenir à la saisie »
- **THEN** elle est ramenée à la liste des dossiers (« / »)

#### Scenario: Événement inconnu

- **WHEN** la confirmation de suppression est demandée pour un identifiant d'événement inexistant
- **THEN** la page répond avec une erreur 404, sans afficher de confirmation

### Requirement: Champs personne et prestation absents du formulaire d'événement

Le formulaire d'événement — ajout (`/evenements`), modification
(`/evenements/{id}/modifier`) et ré-affichage après erreur — MUST être
dépourvu des champs « Personne », « Téléphone », « Email »,
« Prestation » et « Détail » : l'identité (personne, coordonnées) et la
prestation sont portées par le dossier.

#### Scenario: Reprise depuis le dossier

- **WHEN** un événement est ajouté ou modifié depuis le formulaire web
- **THEN** à l'ajout, la personne enregistrée est celle du dossier
  d'ouverture et la prestation de la ligne est reprise du dossier
- **AND** à la modification, la personne et la prestation stockées
  sont conservées telles quelles

#### Scenario: Ajout depuis l'écran d'un dossier

- **WHEN** le formulaire « Nouvel événement » est ouvert depuis l'écran
  d'un dossier puis enregistré
- **THEN** aucun champ personne, téléphone, email, prestation ni détail
  n'apparaît dans le formulaire
- **AND** l'événement enregistré porte la personne du dossier

#### Scenario: Aucune création de personne depuis l'événement

- **WHEN** un événement est enregistré depuis l'écran d'un dossier
- **THEN** aucune personne n'est créée ni modifiée par ce
  enregistrement (la personne du dossier est utilisée telle quelle)

#### Scenario: Prestation reprise du dossier

- **WHEN** un événement est ajouté à un dossier dont la prestation est
  « Mariage — Samedi »
- **THEN** la ligne enregistrée porte la prestation du dossier
- **AND** un dossier sans prestation donne un événement sans prestation

#### Scenario: Modification sans toucher à l'identité

- **WHEN** un événement existant est modifié (date, actions, commentaire)
- **THEN** sa personne stockée et sa prestation stockée restent
  inchangées

### Requirement: Ajout d'événement limité au contexte d'un dossier

L'écran « Nouvel événement » MUST être accessible uniquement depuis
l'écran d'un dossier : le paramètre `?dossier=N` est obligatoire et
doit désigner un dossier existant ; sans paramètre, la page renvoie à
la liste des dossiers, un identifiant inconnu répond 404, et
l'enregistrement (`POST /evenements`) sans dossier valide est refusé
de la même façon.

#### Scenario: Ouverture sans paramètre de dossier

- **WHEN** la page `/evenements/nouveau` est demandée sans paramètre
  `dossier` (ou avec un paramètre vide)
- **THEN** la liste des dossiers (« / ») est affichée, sans formulaire

#### Scenario: Dossier inconnu

- **WHEN** la page `/evenements/nouveau?dossier=999` est demandée pour
  un dossier inexistant
- **THEN** la page répond avec une erreur 404

#### Scenario: Enregistrement sans dossier

- **WHEN** le formulaire est envoyé en `POST /evenements` sans champ
  « dossier » valide
- **THEN** aucun événement n'est enregistré et l'utilisateurice est
  ramenée à la liste des dossiers
