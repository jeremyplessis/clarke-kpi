# ✍️ Guide : saisir le suivi d'activité

Ce guide explique comment utiliser l'écran de saisie de l'application Clarke KPI, qui
remplace la saisie manuelle dans le classeur Excel. Il ne suppose aucune
connaissance technique.

## ▶️ Démarrer l'application

Double-cliquez sur le fichier **`Clarke-KPI.command`** à la racine du projet : le lanceur
met l'application à jour si besoin (et prépare automatiquement son environnement,
même si uv doit encore être installé ou si le dossier du projet a été déplacé),
puis ouvre automatiquement votre navigateur sur l'écran de saisie.

- L'application n'est accessible que depuis cet ordinateur : rien n'est exposé
  sur Internet.
- Pour arrêter l'application : fermez la fenêtre du Terminal.

### 🧭 L'en-tête de chaque page

Chaque page porte le même en-tête : le titre **Clarke KPI**, suivi du
numéro de version entre parenthèses — par exemple
`(v1.2.3 - changements · documentation)`. Deux liens y sont attachés :

- **changements** ouvre la liste des nouveautés de chaque version (le
  `CHANGELOG.md` du projet), dans un nouvel onglet ;
- **documentation** ouvre la table des matières de cette documentation
  utilisateur, dans un nouvel onglet également.

> **Exemple concret** : après une mise à jour, cliquez sur « changements »
> pour découvrir les nouveautés ; en cas de doute sur une manipulation,
> « documentation » vous ramène au bon guide sans chercher.

> 💡 **Sauvegarde** : pour sauvegarder vos données, il suffit de copier le fichier
> `clarke-kpi.sqlite3` (à la racine du projet) — il contient tout le suivi.

## ✍️ Le suivi, organisé par dossier

**Parcours de saisie, étape par étape** :

```mermaid
flowchart TD
    A["🏠 Double-clic sur Clarke-KPI.command<br/>le navigateur s'ouvre sur les dossiers"] --> B["👀 Voir la liste des dossiers"]
    B --> C["➕ Cliquer sur « + Dossier »"]
    C --> D["📝 Renseigner personne,<br/>prestation, premier événement"]
    D --> E{"Tout est correct ?"}
    E -- "non" --> F["⚠️ Message d'erreur<br/>la saisie est conservée"]
    F --> D
    E -- "oui" --> G["💾 Créer le dossier"]
    G --> H["📂 Écran du dossier :<br/>personne, prestation, événements"]
    H --> I{"Autre événement<br/>pour ce dossier ?"}
    I -- "oui" --> J["➕ « Ajouter un événement »"]
    J --> H
    I -- "non" --> K["← Retour à la liste des dossiers"]
```

> **Exemple concret** : Léa, contactée via Instagram, demande un devis pour un
> mariage en juin. Cliquez sur « + Dossier » : tapez « Léa » dans le champ
> personne (elle est créée automatiquement avec son téléphone), choisissez
> « prospect », puis prestation « Mariage » et détail « Famille ». Le premier
> événement est pré-rempli : action « Demande », canal « instagram », provenance
> « Instagram ». Créez le dossier : vous arrivez sur son écran, prêt à suivre
> la demande de bout en bout. Quand elle vous répond, cliquez simplement sur
> « Ajouter un événement » : Léa et sa prestation « Mariage — Famille »
> sont celles du dossier, l'événement le rejoint automatiquement.

L'écran « **Dossiers** » (le premier onglet de la navigation, anciennement
« Evénements ») affiche la **liste des dossiers** : c'est votre tableau
de bord du suivi. Chaque dossier est le fil conducteur d'une demande (une
personne + une prestation + les événements qui en découlent).

## ➕ Créer un dossier

Le bouton « **+ Dossier** » ouvre un formulaire en trois blocs :

| Bloc | Champs |
|---|---|
| Personne | nom, téléphones, emails, comptes Instagram, statut (« prospect » par défaut, prospect ou client) |
| Prestation | nom (ex. Mariage, Séance), détail (ex. Famille, Nouveau-né) |
| Premier événement (obligatoire) | date (le jour même par défaut), action du contact (« Demande » par défaut), canal (« canal non défini » par défaut), provenance (« provenance non définie » par défaut), action de la photographe (« Réponse » par défaut), canal de réponse (« canal non défini » par défaut), commentaire |

Points importants :

- **Personne** : le champ **Statut** est présélectionné sur
  **« prospect »** et ne propose plus de choix vide « — » : enregistrez
  sans y toucher pour une nouvelle personne à suivre comme prospect,
  choisissez « client » si elle l'est déjà. Le champ propose les noms
  déjà connus pendant la frappe ;
  dès que le nom correspond à une personne connue (même sans les accents
  ni les majuscules), **tous ses téléphones, emails et comptes
  Instagram** (un par ligne) et son **statut** (prospect ou client,
  selon son parcours) remontent automatiquement — plus besoin de les
  chercher ailleurs. Les lignes restent modifiables :
  - le bouton **« + »** à droite du libellé (« Téléphone », « Email »,
    « Instagram ») ajoute une ligne — une personne peut porter plusieurs
    numéros, plusieurs emails et plusieurs comptes Instagram ;
  - l'icône **🗑️** à gauche d'une ligne supprime celle-ci ;
  - une coordonnée se corrige directement dans sa zone de saisie.
  À l'enregistrement, les lignes non vides **remplacent** les
  coordonnées de la fiche (les lignes vides sont ignorées) ; une
  coordonnée déjà portée par un autre contact est refusée avec un
  message, et une personne **doit conserver au moins une** coordonnée
  (téléphone, email ou Instagram) — une création sans aucune est
  refusée ;
- **Prestation** : une seule liste propose les prestations existantes,
  chacune affichée « **Nom — Détails** » (ex. « Séance — Grossesse »)
  ou par son nom seul quand elle n'a pas de détail (ex. « Mariage »).
  Elle est présélectionnée sur **« prestation non définie »** (la
  valeur obligatoire, voir plus bas) : c'est le choix à conserver
  quand la prestation n'est pas encore connue. Une prestation absente
  se crée depuis la page « Listes » ;
- **Premier événement obligatoire** : la date est pré-remplie avec le jour
  même, l'action du contact avec « Demande » et l'action de la
  photographe avec « Réponse » ; les listes du parcours (canaux,
  provenance) sont présélectionnées sur leur valeur obligatoire —
  « canal non défini », « provenance non définie » — au lieu du
  tiret « — » : enregistrez sans y toucher et chaque liste porte déjà
  sa valeur par défaut ;
- **Validation** : si un champ obligatoire manque ou si la date est incorrecte,
  la création est refusée avec un message explicatif et **la saisie est
  intégralement conservée** : rien n'est perdu.

À la création, vous arrivez directement sur **l'écran du dossier**.

## 📂 L'écran d'un dossier

L'écran d'un dossier récapitule tout ce qui concerne la demande :

- la **personne** (nom, téléphone, email) et son **type** (prospect ou
  client, affiché comme dans la liste en étiquette colorée 🟢 / 🟡, à côté
  de l'étiquette « État »), la **prestation** et l'**état** du dossier
  (la dernière action du contact : Demande, Réponse, RDV… ou le motif de
  fermeture : Refus, Confirmation, Ghost) ;
- la **liste de ses événements**, du premier au dernier : **un clic
  n'importe où sur la ligne** d'un événement ouvre sa correction (la
  ligne est surlignée au survol pour le signaler), et l'**icône 🗑️** en
  début de ligne supprime l'événement (avec écran de confirmation, la
  suppression est définitive ; l'icône se surligne en jaune au survol,
  comme la corbeille d'un dossier) ;
- le bouton « **Ajouter un événement** » : le formulaire s'ouvre dans le
  contexte de ce dossier — la personne et la prestation de l'événement
  sont celles du dossier, l'événement le rejoint automatiquement ;
- l'icône « **✏️** », à côté de la corbeille 🗑️ à droite du nom :
  corrige les informations du dossier sans toucher aux événements
  (voir ci-dessous) ;
- le lien « **Fusionner** » (icône de fusion, à côté de la corbeille 🗑️) :
  regroupe dans ce dossier les personnes et les événements d'un autre
  dossier — utile quand le même client a été suivi dans deux dossiers
  (voir « Fusionner deux dossiers » ci-dessous) ;
- le bouton « **Ghost 👻** » : ferme le dossier quand un contact ne répond
  plus. Un dossier fermé affiche son motif et sa date ; lui ajouter un
  événement le **réouvre** automatiquement ;
- le lien « **← Tous les dossiers** » pour revenir à la liste.

### 👥 Les personnes du dossier

Un même dossier peut concerner **plusieurs personnes** — un couple, une
famille. L'écran du dossier les affiche dans une section « **Personnes
du dossier** », sous la même forme que les événements :

- l'une d'elles est le **contact principal** 🔵 : c'est son nom (à
  défaut son téléphone, puis son email, puis son Instagram) qui
  apparaît sur la carte du dossier dans la liste ;
- le lien « **Ajouter une personne** » ouvre un formulaire identique au
  bloc personne de « + Dossier » : saisissez un nom — une personne
  connue est reconnue (ses coordonnées remontent) et rattachée telle
  quelle ; une personne nouvelle est créée (au moins une coordonnée
  obligatoire) — puis rattachée au dossier ;
- **un clic n'importe où sur la ligne** d'une personne ouvre sa fiche
  (nom, coordonnées, statut) pour la corriger — modifier le nom
  conserve ses coordonnées, et un nom déjà porté par une autre personne
  est refusé ;
- l'**icône 🗑️** en début de ligne **détache** la personne du dossier
  (après confirmation) : elle reste enregistrée avec ses coordonnées et
  ses autres dossiers, et pourra être rattachée de nouveau à tout
  moment ;
- le bouton **⭐** désigne la personne comme contact principal : le
  principal précédent redevient une personne ordinaire du dossier. Le
  contact principal ne peut pas être détaché tant qu'il est principal :
  définissez d'abord un autre contact principal (⭐).

> 📝 **Exemple** — Un dossier « Mariage » ouvert pour Justine Têtu :
> « Ajouter une personne » → « Marc Dupont » (connu, avec son numéro) →
> rattaché. ⭐ sur Marc : la carte du dossier affiche désormais
> « Marc Dupont », et Justine reste rattachée au dossier.

### ✍️ Le formulaire d'événement

Que vous **ajoutiez** un événement ou **corrigiez** un événement existant
(**clic sur sa ligne** dans la liste des événements du dossier), le
formulaire occupe **toute la largeur
de l'écran** pour une lecture plus confortable. En cas d'erreur
d'enregistrement, le formulaire réapparaît à l'identique, avec la saisie
conservée et les champs à corriger signalés.

Le formulaire d'événement est **volontairement minimal** : il ne saisit
que le parcours. Trois blocs seulement :

- **Quand** — la date de l'événement (seul champ de ce bloc) ;
- **La demande** — Action du contact, Canal du contact, Provenance ;
- **La réponse de la photographe** — Action de la photographe, Canal de
  réponse, Commentaire.

À l'ouverture du formulaire d'**ajout**, chaque liste démarre sur sa valeur
par défaut : la date vaut le jour même, l'action du contact « Demande »,
l'action de la photographe « Réponse », et les listes du parcours sur leur
valeur obligatoire — « canal non défini » pour les canaux, « provenance non
définie » pour la provenance — que ce soit le premier événement du dossier ou
un événement supplémentaire : le parcours d'un événement précédent n'est
jamais repris automatiquement. (À la **correction** d'un événement, le
formulaire affiche ses valeurs enregistrées.)

La **personne** (nom, coordonnées) et la **prestation** (nom et
détail) ne s'y saisissent pas : elles sont portées par le **dossier**
d'ouverture. L'ajout d'un événement n'est possible que depuis l'écran
d'un dossier, et l'événement enregistré porte la prestation de ce
dossier. La correction d'un événement ne peut donc ni changer sa
personne, ni changer sa prestation : la prestation se corrige par
l'icône ✏️ du dossier, et les personnes se gèrent dans la section
« Personnes du dossier » de son écran.

> 📝 **Exemple** — Depuis le dossier de Justine (prestation
> « Mariage — Samedi »), vous cliquez « Ajouter un événement »,
> choisissez la date du 14/06/2026, l'action « Demande », le canal
> « instagram » et enregistrez : l'événement rejoint le dossier de
> Justine avec sa prestation « Mariage — Samedi », sans que rien de
> tout cela n'ait à être ressaisi.

Le formulaire ne comporte **pas de champ statut** : le type prospect ou
client appartient à la personne (il se règle à la création du dossier ou
dans la fiche de la personne, ouverte par un clic sur sa ligne dans
« Personnes du dossier »), pas aux événements.

Il ne comporte **pas non plus de champ dossier** : le rattachement d'un
événement à son dossier ne se choisit pas. Depuis l'écran d'un dossier,
l'événement rejoint ce dossier automatiquement — il n'existe plus de
saisie « sans dossier » : ouvrez d'abord un dossier (bouton
« + Dossier ») pour y ajouter des événements. La correction d'un
événement ne change jamais son dossier : c'est une information figée.

Le lien « **Fermer** », en haut à droite du formulaire, vous ramène
d'où vous venez. Pour **corriger un événement** (ouvert par **clic sur sa
ligne**), il ramène à **l'écran du dossier** et à sa liste
d'événements, d'où la correction avait été ouverte ; si l'événement
n'est rattaché à aucun dossier, il ramène à la liste des dossiers.
Pour **ajouter un événement**, il ramène à l'écran du dossier depuis
lequel le formulaire a été ouvert.

Le bouton « **Tout effacer** », sous le bouton d'enregistrement, ne
quitte pas le formulaire : il réinitialise d'un clic les champs de la
demande et de la réponse — **Action du contact** (retour à
« Demande »), **Canal du contact** et **Canal de réponse** (retour à
« canal non défini »), **Provenance** (retour à
« provenance non définie »), **Action de la photographe** (retour à
« Réponse »), et **Commentaire** (vidé) — sans toucher
au reste. La date reste en place, et l'événement continue d'être
rattaché à son dossier.

Un dossier se ferme de quatre façons : un **Refus** du contact, une
**Confirmation** ou un **Paiement** de la photographe (toutes trois
automatiques à l'enregistrement de l'événement), ou un **Ghost** manuel.

### ✏️ Modifier les informations d'un dossier

Deux accès identiques, sans toucher aux événements : l'icône « **✏️** »
à côté de la corbeille 🗑️ à droite du nom dans l'écran d'un dossier,
ou la même icône en haut à droite de chaque carte
de la liste. Au survol (ou à la navigation clavier), l'icône se
surligne en **bleu** pour bien montrer que vous visez la correction
— et non l'ouverture du dossier. Le formulaire se pré-remplit
avec les valeurs actuelles :

| Bloc | Champs modifiables | Règles |
|---|---|---|
| Personnes du dossier | — (rappel en lecture seule) | les personnes se modifient depuis l'écran du dossier, en cliquant sur leur ligne dans « Personnes du dossier » (voir ci-dessus) |
| Prestation | la prestation | une seule liste propose les prestations existantes, affichées « Nom — Détails » ou « Nom » seul ; la prestation du dossier est pré-sélectionnée |

À l'enregistrement, un bandeau « **Dossier modifié.** » s'affiche et
la correction est immédiate : la carte de la liste, l'étiquette de
statut et la ligne « prestation — détail » reflètent la correction,
même si aucun événement ne porte ces valeurs. L'écran qui réapparaît
dépend d'où vous veniez, comme pour « Annuler » (voir ci-dessous) :
l'écran du dossier après l'icône ✏️ de son en-tête, ou la liste des
dossiers après l'icône ✏️ d'une carte.

Le lien « **Annuler** » (comme « Fermer ») vous ramène d'où vous
venez : à l'écran du dossier si le formulaire a été ouvert par son
icône ✏️, ou à la liste des dossiers si vous l'avez ouvert
par l'icône ✏️ d'une carte — même après un enregistrement refusé qui
réaffiche le formulaire.

**Exemple concret** : le détail d'un dossier affiché « Famille » alors
que la séance était en extérieur s'ouvre en un clic sur ✏️, se corrige
en « Château » et s'enregistre — sans créer ni modifier le moindre
événement.

## 🔄 Le cycle de vie prospect → client (automatique)

Dès qu'un dossier **aboutit à une prestation** — c'est-à-dire dès qu'il est
fermé et contient un événement avec action de la photographe
« Confirmation » ou « Paiement » — la personne passe **automatiquement**
en statut « client ». Rien à saisir : l'étiquette 🟢 verte remplace la 🟡
jaune sur ses dossiers, et sa **date de passage client** est inscrite avec
la date de fermeture du dossier.

**Exemple concret** : Léa (prospect) règle son acompte : vous enregistrez
l'événement avec l'action de la photographe « Paiement ». Le dossier se
ferme automatiquement (motif « Confirmation ») et Léa devient cliente,
datée du jour du paiement.

Ce passage est **définitif** : une cliente reste cliente, même si le
dossier abouti est rouvert par un nouvel événement, et le formulaire de
modification du dossier refuse de la faire revenir en « prospect ». La
première date de passage client l'emporte toujours.

**Les données existantes sont reprises automatiquement** : au démarrage de
l'application, une passe vérifie les dossiers déjà enregistrés — les
dossiers payés ou confirmés restés ouverts sont fermés, et leurs personnes
passent en client. Cette passe ne modifie jamais ce qui a déjà été traité.

> Un dossier fermé par **Refus** ou **Ghost**, sans Confirmation ni
> Paiement, ne fait pas passer la personne en client : un refus ou un
> contact perdu n'est pas une prestation aboutie.

```mermaid
flowchart LR
    A["🟡 Prospect"] -->|"Dossier abouti<br/>(fermé + Confirmation ou Paiement)"| B["🟢 Client<br/>(définitif)"]
    A -->|"Refus ou Ghost<br/>sans aboutissement"| C["🟡 Prospect"]
    B -->|"Événement « prospect »<br/>ou dossier rouvert"| B
```

## 📋 La liste des dossiers

Les dossiers sont **regroupés par date de dernier événement**, de la plus
récente à la plus ancienne : chaque date s'affiche sous forme de titre suivi
d'une ligne horizontale, puis des cartes de dossiers (4 à 5 par ligne selon la
largeur de la fenêtre).
La liste est **paginée par dates** (5 dates par page). La barre de
pagination apparaît **en haut et en bas** de la liste : inutile de
faire défiler jusqu'en bas pour changer de page. Les liens y sont
des **boutons ronds à icônes**, dans l'esprit des boutons d'un
lecteur multimédia :

| Icône | Effet |
|---|---|
| barre + triangle vers la gauche | revenir à la **première page** |
| triangle vers la gauche | page **précédente** |
| triangle vers la droite | page **suivante** |
| triangle + barre vers la droite | aller à la **dernière page** |

Les quatre boutons sont **toujours visibles** ; ceux qui n'auraient
pas d'effet sur la page affichée (« première page » en page 1, par
exemple) sont **grisés et inactifs** — la barre entière disparaît
seulement quand tout tient sur une seule page.

Chaque carte affiche le nom de la personne, la prestation (nom et détail),
l'état du dossier, et le **type de la personne sous forme d'étiquette
colorée** :

- l'**état** du dossier est la dernière **Action du contact** enregistrée
  (Demande, Réponse, Relance, RDV…), ou le motif de fermeture pour un
  dossier clos (Refus, Confirmation, Ghost) ;

- 🟢 étiquette **verte** = **client** ;
- 🟡 étiquette **jaune** = **prospect** (à transformer !) ;
- étiquette grise = « statut inconnu » (aucun événement ne porte encore de
  statut pour cette personne).

Le passage de 🟡 à 🟢 est **automatique et définitif** dès qu'un dossier
aboutit (voir « 🔄 Le cycle de vie prospect → client » plus haut).

**Cliquer sur une carte ouvre l'écran du dossier.**

### 🎨 Le code couleur des statuts

Chaque carte porte un **liseré de couleur à gauche** (issu de la charte
graphique) qui dit d'un coup d'œil où en est le dossier :

| Liseré | Statut | Signification |
|---|---|---|
| 🟢 vert | **en cours** | dossier ouvert, aucune alerte |
| 🔵 bleu | **sans mouvement** | ouvert, sans événement depuis 7 à 30 jours |
| 🟡 jaune | **candidat au ghosting** | ouvert, sans événement depuis plus de 30 jours |
| ⚪ gris | **fermé** | clôturé (Confirmation ou Refus), texte atténué |
| 🟡 jaune, fond très clair | **ghosté** | clôturé avec le motif Ghost |

Le jaune signale tout ce qui touche au ghosting : un dossier **candidat**
(jaune vif, encore ouvert) est en route vers le ghosting ; un dossier
**ghosté** (fond jaune très clair) est définitivement clôturé. Un dossier
fermé autrement (Confirmation ou Refus) devient discret en gris-beige pour
laisser la vedette aux dossiers actifs. Le vert des dossiers en cours se
distingue du vert clair de l'étiquette « client » : un coup d'œil suffit
pour repérer les dossiers de demande actifs et les contacts déjà
cliente·s. L'écran d'un dossier reprend le même
liseré dans son en-tête.

### ⏰ Les alertes d'inactivité

Un bandeau en haut de la liste signale les dossiers qui n'ont pas bougé :

- **⏰ sans mouvement** : aucun événement depuis plus de **7 jours** (mais
  moins de 30) ;
- **👻 candidat au ghosting** : aucun événement depuis plus de **30 jours**.

Les deux alertes sont **disjointes** : un dossier silencieux depuis plus de
30 jours ne compte que comme candidat au ghosting (sa carte porte uniquement
le badge 👻, avec le liseré jaune 🟡 et non le bleu 🔵).
Chaque alerte est un lien : il affiche la liste des dossiers concernés (les
cartes concernées sont aussi mises en surbrillance dans la liste normale).
Les deux délais sont **paramétrables**. Le bandeau disparaît quand tout est à
jour, et un dossier fermé (Confirmation, Refus ou Ghost) n'alerte plus.

### 🔎 Filtrer la liste

- le champ **« Personne… »**, le bouton **« Filtrer »** et le lien
  **« Effacer les filtres »** sont toujours visibles ;
- le bouton **« Filtres avancés »** révèle des filtres complémentaires :
  statut, téléphone, email (recherchés parmi **toutes** les coordonnées
  de la personne — us-175), prestation, détail, provenance, action, canal,
  photographe, commentaire, état du dossier (essayez « ouvert », « ghost »…).
  La recherche ne tient pas compte de la casse et plusieurs filtres se
  combinent ; la zone dépliée **reste visible après « Filtrer »** (et
  reste repliée si elle l'était), et elle se déplie d'elle-même dès
  qu'au moins un filtre avancé est actif ;
- refermer la zone **« Filtres avancés »** l'efface : toutes les
  valeurs saisies dans les filtres avancés sont retirées (la liste
  n'est plus filtrée par elles) ; seule la recherche
  **« Personne… »** est conservée ;
- les filtres s'appliquent aux **dossiers** : un dossier correspond dès
  qu'un de ses événements (ou un champ de la personne) correspond —
  depuis us-176, les filtres de personnes (nom, téléphone, email,
  statut) portent sur **toutes** les personnes rattachées au dossier,
  principale comme secondaires.

### 🗑️ Supprimer un dossier

Chaque carte de la liste porte une petite **icône corbeille 🗑️** dans son
coin supérieur droit. L'écran d'un dossier porte **la même icône**, juste
à droite du nom de la personne dans son en-tête. Au survol (ou à la
navigation clavier), l'icône se surligne en **jaune** : l'action
destructive est bien distincte de l'ouverture du dossier. Cliquer dessus
n'efface rien immédiatement : une
**page de confirmation** s'ouvre d'abord, qui rappelle :

- la personne, la prestation et la date d'ouverture du dossier ;
- son état (Demande, RDV, Ghost…) ;
- le **nombre d'événements qu'il contient** : ils seront supprimés
  en même temps que le dossier.

```mermaid
flowchart LR
    A["🗑️ Icône corbeille<br/>sur la carte ou l'écran du dossier"] --> B["⚠️ Page de confirmation<br/>personne, prestation,<br/>nombre d'événements"]
    B -- "Oui, supprimer" --> C["💥 Dossier + événements supprimés<br/>retour à la liste"]
    B -- "Non" --> D["Retour d'où vous venez :<br/>la liste ou le dossier"]
```

Points importants :

- la suppression est **définitive et en cascade** : le dossier **et tous
  ses événements** disparaissent (c'est le but : nettoyer un dossier créé
  par erreur, un doublon ou un test) ;
- **la personne n'est pas supprimée** : elle reste dans vos contacts avec
  ses coordonnées, ainsi que ses autres dossiers s'il y en a ;
- après confirmation, vous revenez à la liste avec un bandeau
  « Dossier supprimé. » ;
- si vous changez d'avis, le lien « Non » vous ramène **d'où vous
  venez** : à la liste si la confirmation a été ouverte depuis une
  carte, au dossier si elle a été ouverte depuis son écran ;
- les indicateurs (KPI) sont recalculés sur les données restantes : les
  événements supprimés ne comptent plus.

> 💡 Pour supprimer **un seul événement** d'un dossier (sans toucher au
> reste), ouvrez l'écran du dossier et utilisez l'**icône 🗑️** au début
> de la ligne de cet événement. Attention : **le dernier événement d'un
> dossier ne peut pas être supprimé** (voir ci-dessous).

La page de confirmation de suppression d'un événement rappelle sa date et
sa personne. Deux choix s'offrent à vous :

- « **Oui, supprimer** » : l'événement disparaît définitivement (la
  suppression est irréversible) et vous revenez à l'écran du dossier ;
- « **Non, revenir aux événements du dossier** » : rien n'est supprimé et
  vous revenez à la **liste des événements du dossier**, d'où vous veniez.

> 💡 Si l'événement n'est rattaché à aucun dossier, le lien de refus se
> lit « Non, revenir à la saisie » et ramène à la liste des dossiers.

```mermaid
flowchart LR
    A["🗑️ Icône de suppression<br/>d'un événement"] --> B["⚠️ Page de confirmation<br/>date et personne"]
    B -- "Oui, supprimer" --> C["💥 Événement supprimé<br/>retour à l'écran du dossier"]
    B -- "Non, revenir aux événements du dossier" --> D["📂 Liste des événements<br/>du dossier"]
```

### 🔀 Fusionner deux dossiers

Quand le même client a été suivi dans **deux dossiers** (saisie en
double, par exemple), la fusion les regroupe. Depuis l'écran du dossier
que vous voulez **conserver** (le **dossier cible**), cliquez sur le
lien « **Fusionner** » de son en-tête :

1. un écran liste **les autres dossiers** (n°, personne, prestation) :
   choisissez celui à **fusionner** (le **dossier source**) ;
2. une **page de confirmation** rappelle la fusion demandée :
   « Fusionner le dossier n° X dans le dossier n° Y ? » ;
3. après confirmation, les **personnes rattachées** et les
   **événements** du dossier source rejoignent le dossier cible, et le
   dossier source **disparaît**.

```mermaid
flowchart LR
    A["🔀 Lien Fusionner<br/>sur l'écran du dossier cible"] --> B["📋 Choix du dossier source<br/>dans la liste des autres dossiers"]
    B --> C["⚠️ Confirmation<br/>« Fusionner n° X dans n° Y ? »"]
    C -- "Oui, fusionner" --> D["✅ Personnes + événements<br/>transférés, dossier source supprimé<br/>retour à l'écran du dossier cible"]
    C -- "Non, revenir au dossier" --> E["📂 Écran du dossier cible,<br/>rien n'a changé"]
```

Points importants :

- la fusion est **définitive** : le dossier source n'existe plus après
  coup (ses événements, en revanche, sont **conservés** — ils appartiennent
  désormais au dossier cible) ;
- une personne déjà rattachée aux **deux** dossiers ne compte qu'**une
  fois** sur le dossier cible ;
- le **contact principal** du dossier cible est conservé ; si la cible
  n'en a pas, celui du source le devient ;
- aucun événement n'est perdu : seul le **rattachement** change.

> 📝 **Exemple** — Léa a un dossier « Mariage » et un doublon créé par
> erreur. Ouvrez le dossier « Mariage » (cible), cliquez « **Fusionner** »,
> choisissez le doublon dans la liste, confirmez : le doublon disparaît,
> et tous ses événements et personnes se retrouvent dans le dossier
> « Mariage ».

### 🔒 Le dernier événement d'un dossier ne peut pas être supprimé

Un dossier représente une relation suivie avec une personne : il doit
toujours contenir **au moins un événement**. Si vous ouvrez la
confirmation de suppression du **seul** événement d'un dossier, la page
n'offre pas de bouton « Oui, supprimer » : elle vous explique la règle
et vous propose seulement de revenir aux événements du dossier.

**Exemple** : le dossier de Alice Martin ne contient que la demande du
14/01/2025. L'icône 🗑️ de la ligne de cet événement ouvre la
confirmation, qui affiche « l'événement […] est le seul de son dossier :
il ne peut pas être supprimé ». Alice garde donc sa trace ; dès qu'un
second événement est enregistré, la suppression redevient possible.

> 💡 Pour faire disparaître **toute** la trace d'une relation, supprimez
> le **dossier entier** depuis son écran (bouton 🗑️) : le dossier et
> tous ses événements disparaissent ensemble, après confirmation.

```mermaid
flowchart LR
    A["🗑️ Supprimer le dernier<br/>événement d'un dossier"] --> B["🔒 Confirmation sans bouton<br/>« il ne peut pas être supprimé »"]
    B --> C["📂 Retour aux événements<br/>du dossier"]
    B -. "Pour tout effacer" .-> D["🗑️ Supprimer le dossier entier<br/>(confirmation, cascade)"]
```

## 🎛️ Paramétrer les listes

La page « Listes » (lien « Listes » dans la barre de navigation en haut de page)
permet de maintenir les valeurs des listes déroulantes : statuts, prestations,
actions, canaux, provenances.

📑 **Ordre des listes** : partout dans l'application (+Dossier, Modifier le
dossier, Modifier un événement), les listes déroulantes sont triées par
**ordre alphabétique** — sans tenir compte de la casse ni des accents.
« Échantillon » est ainsi rangé avec les « E… » et « Instagram » avec les
« I… », quel que soit le mode de saisie d'origine. Les valeurs s'affichent
toujours telles qu'enregistrées.

La section **« Prestations »** affiche **une ligne par prestation**, en
colonnes décomposées : **Nom** (ex. Mariage, Séance), **Détails**
(ex. Famille, Nouveau-né — « **non défini** » quand la prestation
n'a pas de détail) et **Utilisée par** (événements et dossiers) :

- **Ajouter** : l'ajout se fait en **deux champs** — un nom
  (obligatoire) et un détail (facultatif) : « Séance » + « Grossesse »
  crée la prestation « Séance — Grossesse », un champ détail vide crée
  la prestation sans détail. Le séparateur « — » est refusé dans les
  deux champs, pour garder les valeurs décomposées ;
- **Corriger ✏️** : l'icône en bout de ligne, surlignée au survol
  comme le crayon des dossiers, ouvre **un écran de correction** pour
  le **nom et le détail** de la prestation sélectionnée, cette ligne
  seulement — les autres prestations ne changent pas. « Fermer » et
  « Annuler » ramènent à la page « Listes ». **Laisser la zone
  « Détail » vide** (ou y saisir « non défini ») supprime le détail.
  Si la prestation cible existe déjà — par exemple le même nom sans
  détail, même retiré —, la correction **fusionne** : ses dossiers et
  événements migrent vers la cible, la cible est réactivée si besoin
  et l'ancienne ligne disparaît ;
- **Retirer** : la prestation disparaît des listes — **sauf si des
  événements ou des dossiers l'utilisent encore** : dans ce cas le
  retrait est refusé et un message indique le nombre d'utilisations.
  Ré-ajouter plus tard la même prestation la remet dans la liste.

Le détail « **non défini** » — l'absence de détail — est toujours
affiché dans la colonne Détails des prestations sans détail : voir
les valeurs obligatoires ci-dessous.

Chaque prestation affiche son nombre d'utilisations (événements et
dossiers), pour décider en connaissance de cause.

### 🔒 Les valeurs obligatoires

Certaines valeurs portent l'étiquette **« obligatoire »** et leur bouton
« Retirer » est grisé :

| Liste | Valeurs obligatoires |
|---|---|
| Statuts | client, prospect |
| Prestations | prestation non définie |
| Actions du contact | Demande |
| Actions de la photographe | Réponse |
| Canaux | canal non défini |
| Provenances | provenance non définie |

Le détail « **non défini** » des prestations est obligatoire lui
aussi, à sa façon : il représente l'absence de détail, affiché dans
la colonne Détails des prestations sans détail.

Ces valeurs sont indispensables au bon fonctionnement de l'application
(suivi des prospects, calcul des indicateurs, choix « sans renseignement »
des formulaires) :

- elles sont **toujours présentes** dans leurs listes, même sur une base
  toute neuve, et ne peuvent pas être retirées — même si aucun événement
  ne les utilise ;
- quand une liste ne porte qu'une seule valeur obligatoire, elle est
  **présélectionnée par défaut** dans les formulaires (création et
  modification de dossier, création et modification d'événement) à la
  place du tiret « — », qui disparaît de ces listes. L'**Action du
  contact** présente « Demande » et l'**Action de la photographe**
  « Réponse » : enregistrer sans y toucher consigne le geste le plus
  courant. Le **Statut** présente **« prospect »** par défaut à la
  création d'un dossier comme dans le formulaire de modification —
  aucune liste ne propose plus de tiret « — » ;
- à la première ouverture de la base après cette mise à jour, la
  liste des actions est **séparée en deux** : « Actions du contact »
  et « Actions de la photographe ». Chaque valeur rejoint la liste de
  la colonne où vos événements l'utilisent (et les deux si aucun
  événement ne l'utilise) ; les valeurs obligatoires deviennent
  « Demande » (contact) et « Réponse » (photographe), l'ancien tiret
  « - » fusionne vers elles selon sa colonne, et l'ancienne valeur
  « action non définie » est renommée « Demande ». Les autres
  anciens noms (« non définie », « non défini ») restent renommés
  automatiquement (« prestation non définie », « canal non défini »,
  « provenance non définie »). Un renommage que vous avez fait
  vous-même reste en place ;
- vous pouvez **les renommer** librement : les indicateurs, le passage
  client et les étiquettes colorées continuent de fonctionner avec le
  nouveau nom. Seule exception : le détail « **non défini** », qui
  représente l'absence de détail — il ne se renomme pas et ne se
  retire jamais, et le choisir à la correction d'une prestation
  supprime son détail.

```mermaid
flowchart LR
    A["🔐 Valeur obligatoire<br/>ex. « client »"] -- "Renommer" --> B["✏️ « cliente »"]
    B --> C["📊 Indicateurs inchangés<br/>étiquette verte conservée"]
    A --> D["🚫 Bouton « Retirer »<br/>désactivé"]
```

## 🔒 Garanties et sécurité

- les données sont enregistrées dans le fichier `clarke-kpi.sqlite3` au moment même de
  l'enregistrement : une coupure de courant ne perd pas une saisie validée ;
- les textes saisis (commentaires, noms) sont affichés tels quels sans jamais être
  interprétés comme du code ;
- une adresse d'événement inexistante (lien périmé) affiche une page « non trouvé »
  plutôt qu'une erreur brute.
