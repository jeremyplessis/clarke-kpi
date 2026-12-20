# 🏗️ Proposition d'architecture de l'application Clarke KPI

Proposition soumise à validation avant tout développement. L'objectif : une application
autonome, simple, qui remplace le classeur `KPI.xlsx` pour l'activité
Cécile Plessis Photographe.

## ✅ Décisions actées (28 octobre 2026)

- **Interface** : application web locale (FastAPI + Jinja2 + HTMX) ;
- **Déploiement** : un seul ordinateur, lancement par icône de bureau ;
- **Google Analytics** : Cécile a un accès administrateur à la propriété GA4, le
  connecteur pourra être branché à l'étape 5 ;
- **Indicateurs en construction** (« Nombre de visiteurs GA », « Nombre de
  conversions ») : reportés à plus tard, le mode de calcul n'est pas encore défini.
  L'architecture prévoit leur ajout ultérieur sans refonte.

## 🧰 Choix techniques proposés

| Composant | Choix proposé | Pourquoi |
|---|---|---|
| Langage | Python 3.13 | Conforme au projet |
| Base de données | SQLite (fichier unique `clarke-kpi.sqlite3`) | Aucun serveur, sauvegarde = copie de fichier, embarquée dans Python |
| Interface | Application web locale (FastAPI + Jinja2 + HTMX) | Interface conviviale et moderne, aucune installation côté utilisatrice, PDF et graphiques faciles |
| PDF | WeasyPrint (rendu HTML vers PDF) | Les écrans et les PDF partagent les mêmes gabarits ; mise en page riche |
| Graphiques | Chart.js (écrans) | Interactif, léger |
| Google Analytics | API GA4 (bibliothèque `google-analytics-data`) | Standard, relevés mensuels automatisables |
| Tests | unittest (bibliothèque standard) | Conforme aux habitudes du projet |

### Pourquoi une application web locale plutôt qu'une application de bureau

Deux options étaient envisageables :

1. **Application de bureau** (PySide6/Qt ou Tkinter) : fenêtre native, mais interfaces
   moins souples pour des tableaux de bord, PDF et graphiques plus laborieux, look daté
   avec Tkinter.
2. **Application web locale** : l'application démarre un petit serveur sur l'ordinateur
   et s'utilise dans le navigateur (aucune connexion internet nécessaire). C'est le choix
   recommandé car la convivialité de la saisie et la richesse des écrans KPI
   (tableaux, graphiques, filtres, export PDF) y sont bien plus simples à obtenir.
   C'est aussi le plus évolutif si un jour l'outil doit devenir multi-entreprises ou
   accessible à distance.

Pour l'utilisatrice, le résultat concret : une icône « Clarke KPI » sur le bureau qui ouvre le
navigateur sur l'application. Un script de lancement (et éventuellement un service
système) masque totalement le serveur.

**Vue d'ensemble des composants** :

```mermaid
flowchart TB
    subgraph poste["💻 Poste de l'utilisatrice (écoute sur 127.0.0.1 uniquement)"]
        NAV["🌐 Navigateur<br/>HTMX + Chart.js"]
        SERVEUR["🐍 FastAPI + Jinja2<br/>src/clarke_kpi/web/routes.py"]
        MOTEUR["🧮 Moteur de calcul des KPI<br/>src/clarke_kpi/kpi/indicateurs.py"]
        BDD["🗄️ SQLite<br/>clarke-kpi.sqlite3"]
        PDF["📄 WeasyPrint<br/>export PDF"]
    end
    GA4["☁️ API Google Analytics 4<br/>(étape 5 : compte de service)"]
    NAV <--> SERVEUR
    SERVEUR --> MOTEUR
    MOTEUR <--> BDD
    SERVEUR --> PDF
    GA4 -. "relevés mensuels (futur connecteur)" .-> BDD
```

## 🌳 Arborescence du projet

```
clarke-kpi/
├── documentation/
│   ├── technique/               # Documentation technique (ce volet)
│   │   ├── analyse-classeur-excel.md
│   │   ├── architecture.md   # ce document
│   │   ├── import-initial.md
│   │   └── README.md         # table des matières du volet
│   └── utilisateur/             # Guides utilisateur (au fil du développement)
│       └── …
├── src/
│   └── kpi/
│       ├── __init__.py
│       ├── app.py               # Point d'entrée CLI : démarre le serveur et ouvre le navigateur
│       ├── bdd/
│       │   ├── __init__.py
│       │   ├── connexion.py     # Ouverture/initialisation de la base SQLite (schéma)
│       │   └── modeles.py       # Classes d'accès aux données (pattern repository)
│       ├── suivi.py             # Modèle métier EvenementSuivi
│       ├── kpi/
│       │   ├── __init__.py
│       │   └── indicateurs.py    # Classe de base Indicateur + les 6 indicateurs (registre)
│       └── web/
│           ├── __init__.py
│           ├── routes.py        # Toutes les routes FastAPI (saisie, listes, KPI)
│           └── gabarits/        # Templates HTML (Jinja2)
│               ├── base.html
│               ├── saisie.html
│               ├── confirmation_suppression.html
│               ├── listes.html
│               ├── kpi.html
│               └── kpi_ghosting.html
├── tests/
│   ├── test_bdd.py              # Base de données et repositories
│   ├── test_calculs_kpi.py      # Règles de calcul des indicateurs
│   ├── test_import_excel.py     # Import du classeur (jeu synthétique)
│   ├── test_web.py              # Écran de saisie et listes
│   ├── test_kpi_web.py          # Écran de consultation des KPI
│   └── test_lanceur.py          # Script de lancement Clarke-KPI.command
├── outils/
│   └── import_initial.py       # Import du classeur KPI.xlsx (une fois)
├── openspec/                    # Spécifications (propositions, changes, archives)
├── README.md
├── AGENTS.md
└── pyproject.toml
```

> La structure ci-dessus est la **structure réelle** du dépôt (les modules
> `referentiels.py`, `ga.py`, `rapports.py` prévus dans la proposition initiale
> n'ont pas été créés : les référentiels vivent dans `bdd/modeles.py`, les relevés
> GA sont de simples tables alimentées par l'import, et l'export PDF est prévu
> à l'étape 4 — voir la feuille de route ci-dessous).

## 🗄️ Modèle de données SQLite

Schéma relationnel complet (défini dans `src/clarke_kpi/bdd/connexion.py`, variable `SCHEMA`) :

```mermaid
erDiagram
    personne ||--o{ suivi_activite : "subit"
    personne ||--o{ dossier : "ouvre"
    personne ||--o{ personne_telephone : "porte (us-175)"
    personne ||--o{ personne_email : "porte (us-175)"
    personne ||--o{ personne_instagram : "porte (us-175)"
    statut_contact ||--o{ personne : "porte le statut (98)"
    prestation ||--o{ dossier : "concerne (couple nom + détail)"
    dossier ||--o{ suivi_activite : "regroupe"
    canal ||--o{ suivi_activite : "canal entrant"
    canal ||--o{ suivi_activite : "canal de réponse"
    provenance ||--o{ suivi_activite : "vient de"
    prestation ||--o{ suivi_activite : "porte sur (couple nom + détail)"
    action_contact ||--o{ suivi_activite : "action public"
    action_photographe ||--o{ suivi_activite : "action photographe"
    personne {
        int id PK
        text nom
        int statut_contact_id FK "statut stocké (98)"
        text date_passage_client
        int actif
    }
    personne_telephone {
        int id PK
        int personne_id FK
        text valeur UK "unique parmi toutes les personnes"
    }
    personne_email {
        int id PK
        int personne_id FK
        text valeur UK "unique parmi toutes les personnes"
    }
    personne_instagram {
        int id PK
        int personne_id FK
        text valeur UK "unique parmi toutes les personnes"
    }
    prestation {
        int id PK
        text nom
        text detail "NULL = nom seul"
        int actif
    }
    dossier {
        int id PK
        int personne_id FK
        int prestation_id FK "couple (nom, détail)"
        text date_ouverture
        text libelle
    }
    suivi_activite {
        int id PK
        text date
        int ordre_saisie
        int personne_id FK
        int action_public_id FK
        int canal_id FK
        int provenance_id FK
        int prestation_id FK "couple (nom, détail)"
        int action_photographe_id FK
        int canal2_id FK
        int dossier_id FK
        text commentaire
    }
    ga_visiteurs {
        int annee PK
        int mois PK
        int visiteurs
        text origine
        text date_maj
    }
    ga_canaux {
        int annee PK
        int mois PK
        text canal PK
        int visiteurs
        text origine
        text date_maj
    }
    ga_requetes {
        int annee PK
        int mois PK
        text requete PK
        int occurrences
        text origine
        text date_maj
    }
```

### Tables de référence (issues de l'onglet `Listes`)

Chaque référentiel est éditable dans l'application (écran de paramétrage), avec une
colonne `actif` pour désactiver une valeur sans perdre l'historique.

Certaines valeurs sont **obligatoires** (117) : « client » et « prospect »
pour les statuts, la valeur préfixée de chaque liste (« prestation non
définie », « canal non défini », « provenance non définie », 133) et,
depuis la séparation des actions en deux référentiels (142),
« Demande » pour `action_contact` et « Réponse » pour
`action_photographe`. Elles
sont garanties présentes et actives à l'ouverture de la base, impossible à
retirer (même non utilisées) et résolues par identité pour que leur
renommage ne casse ni le moteur KPI ni le cycle de vie — voir
[valeurs-obligatoires.md](valeurs-obligatoires.md).

| Table | Contenu |
|---|---|
| `canal` | formulaire de contact, instagram, mail, téléphone, whatsapp, sms, calendly, mariages.net, studio, réservation site, réservation en ligne, formulaire + insta, autre |
| `provenance` | Google, Instagram, FB, Bouche à oreille, Prestataires, photographe, Galerie/Expo, exposition, Crèche ?, fourmillart, autre |
| `statut_contact` | prospect, client — référencé par la **personne** (98) |
| `prestation` | entité (nom, détail) : chaque couple « Mariage — Famille », « Séances », … est une ligne unique (98) ; un nom sans détail reste une ligne valide. Depuis la 125, la page « Listes » gère les prestations **ligne par ligne** en colonnes décomposées (Nom, Détails — « non défini » si absent —, Utilisée par) : correction du couple par `renommer_prestation`, retrait par `retirer_prestation`, ajout en deux champs par `ajouter_prestation` |
| `action_contact` | Liste des actions du contact (Demande obligatoire, Réservation, Refus, Paiement, Réponse…), référencée par la colonne « Action du contact » du suivi (142) |
| `action_photographe` | Liste des actions de la photographe (Réponse obligatoire, RDV, Devis, Relance, Confirmation…), référencée par la colonne « Action de la photographe » du suivi (142) |
| `personne` | Personnes créées automatiquement à la saisie (nom, date de passage client datée automatiquement — D2) |
| `personne_telephone`, `personne_email`, `personne_instagram` | Coordonnées de la personne, **une liste par type** (us-175) : chaque valeur non vide est unique parmi toutes les personnes (index unique partiel), et une personne doit en porter au moins une |

### Table principale

`suivi_activite` : un enregistrement = un événement du parcours d'une personne.

| Colonne | Type | Remarque |
|---|---|---|
| id | INTEGER PK | |
| date | DATE | obligatoire |
| ordre_saisie | INTEGER | rang de saisie (défini par l'import), départage des égalités |
| personne_id | FK | obligatoire |
| action_public_id | FK | peut être vide |
| canal_id | FK | |
| provenance_id | FK | |
| prestation_id | FK | couple (nom, détail) de la prestation (98) |
| action_photographe_id | FK | |
| canal2_id | FK vers canal | |
| dossier_id | FK vers dossier, nullable | dossier regroupant la demande (D2) |
| commentaire | TEXT | |

`Année` et `Mois` ne sont pas stockés : déduits de `date` par des vues ou lors des
calculs. Le suivi d'une entreprise est stocké tel quel ; l'ajout d'une colonne
`entreprise_id` plus tard est envisageable si l'outil doit suivre plusieurs activités.

### 📂 Dossiers : contacts et parcours (D2)

#### 📂 Dossiers : contacts et parcours (D2)

Un **dossier** représente une demande et les événements qui en découlent. Il
est porté par la table `dossier` (`personne_id`, `prestation_id` nullable,
`date_ouverture`, `libelle` nullable) et référencé par
`suivi_activite.dossier_id`. Les règles vivent dans
`SuiviRepository._resoudre_dossier()` :

```mermaid
flowchart TD
    E["Événement enregistré"] --> D{"dossier du contexte<br/>(champ caché) ?"}
    D -- oui --> A["rattaché à ce dossier"]
    D -- non --> B{"action ∈ Demande,<br/>Réservation ?"}
    B -- oui --> C["nouveau dossier créé<br/>(date = événement, prestation reprise)"]
    B -- non --> F{"dossier ouvert<br/>pour la personne ?"}
    F -- oui --> G["rattaché au dossier ouvert<br/>le plus récent"]
    F -- non --> H["dossier_id = NULL"]
```

Un dossier est **ouvert** tant qu'aucun de ses événements n'a
`action_public = « Refus »` ni `action_photographe = « Confirmation »`
(clôture) — voir `DossierRepository.ouvert_pour()`.

À la saisie :

- les **coordonnées** (téléphones, emails, comptes Instagram) vivent dans
  les trois tables us-175, une valeur par ligne : chaque valeur non vide
  est unique parmi toutes les personnes
  (`CoordonneeUtiliseError`, index unique partiel par table) et une
  personne doit en porter **au moins une** (`CoordonneeObligatoireError`).
  Sur « + Dossier », une saisie non vide **remplace** les coordonnées de la
  personne visée (une saisie vide les laisse inchangées) ; la saisie se
  fait en lignes dynamiques (bouton « + », poubelle 🗑️) ;
- la liste déroulante **Dossier** a disparu du formulaire (105) : le
  rattachement ne se saisit pas. Depuis l'écran d'un dossier
  (`?dossier=N`), le contexte voyage en champ caché
  (`<input type="hidden" name="dossier">` dans `saisie.html`) et
  l'événement rejoint ce dossier, même pour une « Demande » ; sans
  contexte, les règles ci-dessus s'appliquent. À la modification
  (`modifier_evenement()`), le `dossier_id` stocké prime sur toute
  valeur postée : le rattachement d'un événement est immuable ;
- le premier événement au statut « client » date
  `personne.date_passage_client` (jamais écrasé).

Les colonnes D2 sont ajoutées par migration idempotente dans
`_migrer_schema()` (pattern `PRAGMA table_info` déjà utilisé pour
`ordre_saisie`) : les bases existantes gardent `dossier_id` NULL partout et
aucun événement n'est modifié.

#### 👥 Plusieurs personnes par dossier (us-176)

La table `dossier_personne` (`dossier_id`, `personne_id`, `principale`)
associe plusieurs personnes à un dossier, la personne principale
d'abord (`ORDER BY principale DESC, nom`) :

- **Création** : `DossierRepository.creer()` insère la ligne principale ;
- **Ajout** : `POST /dossier/{id}/personne/ajouter` — personne connue
  rattachée telle quelle, personne nouvelle créée ;
- **Détachement** : `POST /dossier/{id}/personne/{pid}/detacher` — refus
  pour le contact principal (`PersonnePrincipaleError`) ;
- **Désignation** : `POST /dossier/{id}/personne/{pid}/principale` ;
- **Modification** : `GET/POST /dossier/{id}/personne/{pid}/modifier`
  (nom, coordonnées, statut — nom modifiable, coordonnées conservées).

La colonne `dossier.personne_id` reste **synchronisée** avec la
personne principale (mise à jour dans la même transaction que la
désignation) : les requêtes existantes (cartes, filtres, cycle de vie)
continuent de lire `dossier → personne` sans réécriture. La migration
idempotente `_migrer_personnes_dossier()` peuple `dossier_personne`
depuis `dossier.personne_id` au démarrage (avec garde sur table
`dossier` sans clé primaire déclarée). Depuis us-176, le formulaire de
modification d'un dossier ne porte plus que la prestation : les
personnes se gèrent depuis les lignes de l'écran du dossier, et la
remontée automatique du formulaire de personne ne vide jamais les
listes saisies.

#### 🔀 Fusion de deux dossiers (us-177)

Quand deux dossiers portent le même suivi (saisie en double), la
fusion les regroupe : le dossier affiché est la **cible**, l'utilisatrice
choisit le **source** dans la liste des autres dossiers, confirme, puis
le source disparaît. Implémentation :

- **`DossierRepository.fusionner(cible_id, source_id)`** : dans une
  transaction — 1) `UPDATE suivi_activite SET dossier_id = cible WHERE
  dossier_id = source` (les événements suivent) ; 2) transfert des
  rattachements `dossier_personne` du source vers la cible avec
  `INSERT OR IGNORE` (`UNIQUE(dossier_id, personne_id)` : une personne
  déjà présente n'est pas dupliquée), tous en `principale = 0` pour ne
  pas heurter l'index partiel unique du contact principal ; le contact
  principal du source n'est promu que si la cible n'en a pas ; 3)
  suppression des lignes `dossier_personne` du source puis du dossier
  lui-même. Retourne le nombre d'événements déplacés ;
- **`GET /dossier/{id}/fusionner`** (`page_fusionner_dossier`) : écran de
  choix du source (`fusion_dossier.html`, déroulante des autres
  dossiers issue de `lister_cartes()`, hors cible) ;
- **`POST /dossier/{id}/fusionner`** (`fusionner_dossier`) : vérification
  `Origin`, refus d'une auto-fusion (400), puis — sans `confirmer=oui` —
  réaffichage du gabarit en mode **confirmation** (champ caché
  `confirmer=oui`) ; avec confirmation, exécution de la fusion et
  redirection vers l'écran du dossier cible ;
- le gabarit `dossier_detail.html` porte le lien « Fusionner » (icône
  SVG de fusion) dans l'en-tête du dossier, à côté de la corbeille.

```mermaid
flowchart LR
    A[" lien Fusionner<br/>dossier_detail.html"] --> G["GET /dossier/{id}/fusionner<br/>fusion_dossier.html : choix du source"]
    G --> P["POST source_id<br/>sans confirmer"]
    P --> C["fusion_dossier.html<br/>mode confirmation"]
    C -- "Oui, fusionner" --> P2["POST source_id + confirmer=oui<br/>vérification Origin"]
    P2 --> F["DossierRepository.fusionner()<br/>UPDATE suivi_activite<br/>transfert dossier_personne<br/>DELETE source<br/>valider()"]
    F --> R["303 → /dossier/{cible}"]
    C -- "Non" --> B["📂 /dossier/{cible}"]
```

#### 🔄 Cycle de vie et fermeture explicite (amendement R1-R7)

La fermeture d'un dossier est **explicite** : colonnes `fermeture_motif`
(`Confirmation`, `Refus` ou `Ghost`) et `fermeture_date` sur `dossier`
(migration idempotente, toujours NULL pour un dossier ouvert).

```mermaid
stateDiagram-v2
    [*] --> Ouvert : « + Dossier » ou Demande/Réservation
    Ouvert --> FermeConfirmation : événement Confirmation ou Paiement
    Ouvert --> FermeRefus : événement Refus
    Ouvert --> FermeGhost : bouton « Ghost » (manuel)
    FermeConfirmation --> Ouvert : nouvel événement (réouverture)
    FermeRefus --> Ouvert : nouvel événement (réouverture)
    FermeGhost --> Ouvert : nouvel événement (réouverture)
```

- **Confirmation / Refus / Paiement** : déduits des événements (règles D2,
  Paiement ajouté par la demande 89), les colonnes sont renseignées à
  l'enregistrement (`SuiviRepository._maj_fermeture_dossier()`).
- **Ghost** : fermeture manuelle uniquement (`POST /dossier/{id}/ghost`),
  le contact ne répond plus.
- **Réouverture** : l'ajout d'un événement à un dossier fermé efface sa
  fermeture (`DossierRepository.rouvrir_si_ferme()`).
- **État affiché** : motif de fermeture si fermé, sinon la dernière
  « Action du contact » portée par les événements du dossier (hors « - »,
  sans action), sinon « Demande »
  (`DossierRepository.etat_affichage()`, avec repli par événement pour
  les dossiers hérités sans colonnes).

#### 🔄 Cycle de vie prospect → client (89)

Un dossier est **abouti** s'il est fermé et contient au moins un événement
avec action photographe « Confirmation » ou « Paiement »
(`DossierRepository.ACTIONS_ABOUTISSANTES`, `est_abouti()`). Toute
personne d'un dossier abouti passe **automatiquement et définitivement**
en statut « client » :

- **Déclencheur en direct** : après application des règles de fermeture,
  le crochet `SuiviRepository._maj_passage_client_dossier()` inscrit
  `personne.date_passage_client = dossier.fermeture_date` si elle est
  NULL (`PersonneRepository.enregistrer_passage_client()`, retourne
  désormais un booléen d'écriture). Il couvre aussi le cas d'un Paiement
  ajouté à un dossier **déjà fermé** (Ghost ou Refus) : le dossier devient
  abouti sans être refermé.
- **Statut stocké (98)** : le statut vit sur la personne
  (`personne.statut_contact_id`, lu par
  `DossierRepository.statut_personne()`) ; les événements ne portent
  plus de statut. Il évolue par le passage client automatique (la date
  l'emporte et le statut devient « client », définitif) et par la
  modification manuelle du dossier
  (`PersonneRepository.definir_statut()`, qui refuse la rétrogradation
  d'une cliente). Les indicateurs « par statut » lisent ce statut
  stocké (jointure à la lecture, champ `statut_personne` des
  événements, défaut « prospect »).
- **Reprise des données existantes** :
  `DossierRepository.reprendre_dossiers_aboutis() -> (nb fermés, nb
  clientes)` est appelée au démarrage par
  `ApplicationWeb._reprendre_cycle_vie()`, juste après le rattachement
  des orphelins : les dossiers ouverts contenant un événement aboutissant
  sont fermés (motif « Confirmation », daté du **premier** de ces
  événements — même dateur que le déclencheur en direct), puis les
  personnes des dossiers aboutis reçoivent la date de fermeture. La passe
  est **idempotente** : `fermer()` n'écrit que si le dossier est ouvert,
  `enregistrer_passage_client()` n'écrit que si la date est NULL.

```mermaid
flowchart TD
    A[Événement ajouté / modifié] --> B["_maj_fermeture_dossier"]
    B -->|Refus public| C[fermer motif Refus]
    B -->|Confirmation ou Paiement photographe| D["fermer motif Confirmation"]
    B -->|autre| E[rouvrir_si_ferme]
    C & D & E --> F{"est_abouti ?</br>fermé + Confirmation/Paiement"}
    F -->|oui| G["date_passage_client = fermeture_date<br/>(si NULL)"]
    F -->|non| H[aucun passage client]
    G --> I["statut_derive = « client »<br/>définitif"]
```

#### 🏷️ Étiquettes du type de personne (prospect / client)

Le statut dérivé de la personne (`DossierRepository.statut_derive()` :
« client » définitif dès que `date_passage_client` est renseignée, sinon
dernier statut connu de ses événements — cycle de vie 89) s'affiche sous
forme d'étiquette colorée dans la liste des dossiers (`evenements.html`,
carte) et dans l'en-tête de l'écran du dossier (`dossier_detail.html`, à
côté de l'étiquette « État »). La classe CSS est choisie par le filtre
Jinja2 `classe_statut` (`src/clarke_kpi/web/routes.py`), ce qui centralise la
règle :

| Statut | Classe | Couleurs (palette officielle) |
|---|---|---|
| `client` | `badge badge-client` | fond #E8E6D0, bord #ABA857, texte #475836 (nuances de vert) |
| `prospect` | `badge badge-prospect` | fond #F1E3A1, bord #DAB941, texte #353F38 (nuances de jaune, texte sapin pour la lisibilité) |
| autre / absent | `badge` | étiquette neutre, libellé « statut inconnu » |

La comparaison ignore la casse et les espaces ; toutes les couleurs
proviennent de la charte graphique (spécification `charte-graphique`).

```mermaid
flowchart LR
    S[statut_derive<br/>personne] --> F["filtre classe_statut"]
    F -->|client| B1["badge-client 🟢"]
    F -->|prospect| B2["badge-prospect 🟡"]
    F -->|inconnu / vide| B3["badge neutre"]
    B1 & B2 & B3 --> L[Liste des dossiers<br/>+ écran du dossier]
```

#### 🎨 Code couleur du statut des dossiers (92)

Chaque carte de la liste porte un liseré gauche de 4 px dont la couleur,
issue exclusivement de la palette officielle, code le statut du dossier.
L'onglet de navigation vers « / » est libellé « Dossiers » (anciennement
« Evénements ») ; routes et identifiants internes sont inchangés.

La classe CSS est choisie par le filtre Jinja2 `classe_etat_dossier`
(`src/clarke_kpi/web/routes.py`, même mécanisme que `classe_statut`) à partir
des champs de la carte (`ferme`, `etat`, signaux) — aucune requête SQL
supplémentaire :

| Priorité | Statut | Classe | Liseré / fond (palette) |
|---|---|---|---|
| 1 | ghosté (fermé, motif Ghost) | `carte-ghoste` | #DAB941 / #F1EAC9 (jaune) |
| 2 | fermé (Confirmation, Refus) | `carte-ferme` | #B4B6B1 / #EAE6DC, texte #757B74 (neutre) |
| 3 | candidat au ghosting | `carte-candidat-ghost` | #DAB941 / #F1E3A1 (jaune) |
| 4 | sans mouvement | `carte-sans-mouvement` | #92AFA6 / #E3E8E3 (bleu) |
| 5 | en cours | `carte-en-cours` | #ABB59D / #D0D3C5 (vert) |

Le candidat au ghosting et le dossier ghosté partagent la famille jaune
(le candidat est en route vers le ghosting) ; les badges texte et la
nuance de fond les distinguent. Les signaux d'inactivité ne marquent que
les dossiers ouverts (R8), donc jamais en conflit avec les statuts
fermés. L'en-tête de l'écran du dossier (`dossier_detail.html`) reprend
le même liseré : `page_dossier()` marque donc aussi les signaux de sa
carte via `_marquer_signaux()`.

```mermaid
flowchart LR
    C[carte du dossier<br/>ferme / etat / signaux] --> F["filtre<br/>classe_etat_dossier"]
    F -->|fermé + Ghost| G1["carte-ghoste 🟡"]
    F -->|fermé| G2["carte-ferme ⚪"]
    F -->|candidat ghost| G3["carte-candidat-ghost 🟡"]
    F -->|sans mouvement| G4["carte-sans-mouvement 🔵"]
    F -->|ouvert| G5["carte-en-cours 🟢"]
    G1 & G2 & G3 & G4 & G5 --> L[Liste des dossiers<br/>+ en-tête du dossier]
```

#### ⏰ Signaux d'inactivité et paramètres (R1-R7)

Deux seuils indépendants, stockés dans la table `parametre`
(`nom TEXT PRIMARY KEY, valeur TEXT`) et modifiables par l'utilisatrice :

| Paramètre | Défaut | Effet |
|---|---|---|
| `seuil_alerte_jours` | 7 | surbrillance « sans mouvement » de la carte |
| `seuil_inactivite_jours` | 30 | badge « candidat au ghosting » |

Les deux signaux sont **disjoints** (R8) : au-delà du seuil de ghosting,
le badge « candidat au ghosting » remplace la surbrillance et le dossier
quitte la catégorie « sans mouvement » (décompte et vue filtrée).

Le bandeau d'alertes de l'écran « Dossiers » compte les deux listes
(`DossierRepository.compter_alertes()`), indépendamment des filtres, et
chacune s'ouvre en un clic (`/?alerte=sans_mouvement` ou
`/?alerte=candidat_ghost`) : ce sont des filtres présélectionnés de la
liste des dossiers. Un dossier fermé n'alerte plus.

#### 🔙 Rattachement rétroactif des orphelins (R1-R7)

Les événements sans dossier (données du classeur importées avant D2)
sont rattachés **automatiquement au démarrage de l'application web**
(`ApplicationWeb._rattacher_orphelins()`, idempotent — seuls les
événements encore orphelins sont traités, trouvés via l'index
`idx_suivi_dossier`). La logique vit dans
`DossierRepository.rattacher_orphelins()` : rejeu des règles
d'ouverture/rattachement par personne dans l'ordre de saisie, tout
événement antérieur à une demande ouvre un dossier implicite — aucun
événement n'est perdu. L'outil `outils/rattacher_dossiers.py` reste
disponible pour un rapport sans écriture (`--dry-run`).

#### 🗑️ Suppression d'un dossier depuis la liste (93)

Chaque carte de la liste porte une **icône corbeille** qui mène à une
page de confirmation avant toute suppression. Le flux reprend le
pattern éprouvé de la suppression d'événement (GET de confirmation,
POST soumis à `_verifier_origine()`), sans JavaScript :

```mermaid
flowchart LR
    I["icône 🗑️ de la carte<br/>ou de l'écran du dossier"] --> G["GET /dossier/{id}/supprimer<br/>confirmation_suppression_dossier.html"]
    G -- "Oui, supprimer" --> P["POST /dossier/{id}/supprimer<br/>vérification Origin"]
    P --> R["DossierRepository.supprimer()<br/>DELETE événements puis dossier<br/>valider()"]
    R --> L["303 → / <br/>bandeau Dossier supprimé."]
    G -- "Non" --> L2["retour contextuel :<br/>/ (liste) ou /dossier/{id}"]
```

Points clés :

- **Cascade complète** (`DossierRepository.supprimer()` dans
  `src/clarke_kpi/bdd/modeles.py`) : le dossier **et tous ses événements**
  sont supprimés dans la même transaction. La personne est conservée.
  Des événements détachés seraient reconstruits en dossier au
  démarrage suivant par `rattacher_orphelins()` (R1-R7) : la cascade
  est donc la seule sémantique cohérente ;
- **Icône sans lien imbriqué** : un `<a>` ne peut pas contenir un
  autre `<a>` ; chaque carte est donc enveloppée dans un
  `<article class="enveloppe-carte-dossier">` qui porte la classe de
  statut (liseré conservé), contenant le lien principal et le
  lien-icône positionné en absolu (`aria-label` explicite). Le
  code couleur de la demande 92 est inchangé. L'écran du dossier
  (`dossier_detail.html`) porte la même icône en flux, à droite du
  nom de la personne dans son en-tête (même lien, même
  `aria-label`, `position: static`) ;
- **Comptage des événements** : la page de confirmation utilise
  `SuiviRepository.lister_par_dossier()` (longueur de la liste) pour
  annoncer précisément ce qui sera supprimé ;
- **Retour contextuel** : l'icône de l'écran du dossier passe
  `?retour=dossier` ; le lien « Non » de la confirmation ramène
  alors à `/dossier/{id}` (« Non, revenir au dossier »), sinon à
  « / » (« Non, revenir aux dossiers ») ;
- **Sécurité** : 404 si dossier inconnu, 403 si `Origin` externe,
  `valider()` / `annuler()` autour de la transaction ;
- **Indicateurs** : les événements supprimés disparaissent des KPI
  (un dossier supprimé est une erreur de saisie) ; aucun indicateur
  n'est modifié.

#### 🔒 Préservation du dernier événement d'un dossier (122)

Un dossier existe par les événements qui le composent : il doit
toujours en contenir **au moins un**. L'invariant est appliqué à
trois niveaux, du dépôt à l'interface :

| Niveau | Emplacement | Effet |
|---|---|---|
| Dépôt | `SuiviRepository.supprimer()` (`src/clarke_kpi/bdd/modeles.py`) | `ValueError` si l'événement est le seul de son dossier ; garde via `SuiviRepository.compter_par_dossier()` (COUNT, index `idx_suivi_dossier`) |
| Confirmation | `page_supprimer()` + `confirmation_suppression.html` | plus de bouton « Oui, supprimer » : la page explique la règle et propose le retour contextuel (108) |
| POST | `supprimer_evenement()` (`src/clarke_kpi/web/routes.py`) | refus du POST forgé → redirection `/dossier/{id}?erreur=…`, bandeau d'erreur de `dossier_detail.html` |

```mermaid
flowchart LR
    A["🗑️ Supprimer un événement"] --> B{"Dernier événement<br/>du dossier ?"}
    B -- "Non" --> C["⚠️ Confirmation classique<br/>bouton « Oui, supprimer »"]
    B -- "Oui (page)" --> D["🔒 Page explicative<br/>sans bouton de suppression"]
    B -- "Oui (POST forgé)" --> E["⛔ ValueError du dépôt<br/>303 → /dossier/{id}?erreur=…"]
    E --> F["📂 Écran du dossier<br/>bandeau bandeau-erreur"]
    C --> G["💥 Suppression transactionnelle"]
```

Points clés :

- **Source de vérité dans le dépôt** : la garde vit dans
  `SuiviRepository.supprimer()`, pas seulement dans la route — tout
  futur appelant (script, import) hérite de l'invariant. Le 404
  « événement inconnu » est levé par la route **avant** l'appel au
  dépôt, pour ne pas confondre inexistence et refus ;
- **Événements orphelins exclus** : un événement sans dossier
  (`dossier_id` NULL, héritages de l'import) reste supprimable —
  l'invariant protège les dossiers, pas les événements isolés ;
- **Cascade inchangée (93)** : supprimer le dossier entier supprime
  tous ses événements, y compris le dernier — c'est l'issue
  documentée à l'utilisatrice pour effacer toute la trace ;
- **Pas de migration** : l'invariant est applicatif ; aucun état
  existant n'a jamais été un dossier vide légal.

#### 👆 Ligne d'événement cliquable (124)

Le tableau « Événements du dossier » de l'écran de détail
(`dossier_detail.html`) n'affiche plus de lien « Modifier » en bout de
ligne : **la ligne entière est l'accès à la modification**. Un `<tr>` ne
pouvant pas être un lien HTML, le mécanisme est réparti entre balisage,
CSS et un petit script inline :

| Élément | Emplacement | Rôle |
|---|---|---|
| Balisage | `<tr class="ligne-cliquable" tabindex="0" role="link" data-url-modification="/evenements/{id}/modifier" aria-label="Modifier l'événement du jj/mm/aaaa">` | cible, focus clavier et libellé accessibles par ligne |
| CSS | `tr.ligne-cliquable` (`base.html`) | curseur pointeur, surlignage au survol et à `:focus-visible`, retour au repos hors interaction |
| Icône 🗑️ | `<a class="supprimer-evenement">` dans la colonne d'actions (`aria-label` « Supprimer l'événement du … ») | suppression de l'événement, surlignage pastille jaune au survol/focus (même traitement que la corbeille d'un dossier, 114) |
| Script | bloc `scripts` de `dossier_detail.html` | `click` et `Entrée` (`keydown`) → `window.location.assign(data-url-modification)` |

```mermaid
flowchart LR
    A[\"🖱️ Clic sur une ligne<br/>(ou Tab + Entrée)\"] --> B{\"cible issue<br/>d'un a / button ?\"}
    B -- \"oui (ex. icône 🗑️)\" --> C[\"action du lien<br/>pas de navigation\"]
    B -- non --> D[\"window.location.assign<br/>/evenements/{id}/modifier\"]
    D --> E[\"📝 Formulaire prérempli<br/>retour Fermer = écran du dossier (106)\"]
```

Points clés :

- **L'icône de suppression 🗑️ reste un `<a href>` ordinaire** : le script
  ignore tout clic issu d'un élément interactif
  (`event.target.closest('a, button')`), donc pas de `stopPropagation`
  à injecter — la confirmation de suppression (108, 122) et le
  clic-milieu restent fonctionnels, et le surlignage au survol
  (`a.supprimer-evenement`, `base.html`) reprend la pastille jaune et
  l'agrandissement de l'icône corbeille d'un dossier (114) ;
- **Routes inchangées** : la cible reste `GET /evenements/{id}/modifier`
  et le retour contextuel de l'abandon (106) ramène à l'écran du
  dossier, comme avec l'ancien lien ;
- **Tests** : `tests/test_web.py` vérifie le balisage servi
  (`data-url-modification`, `aria-label` de modification et de
  suppression, absence des liens texte « Modifier » et
  « Supprimer ») ; le comportement JS est couvert par le test manuel.

#### 📄 Paginateur dupliqué en haut et en bas (95)

La barre de pagination de la liste des dossiers (5 dates par page,
`page_evenements` dans `src/clarke_kpi/web/routes.py`) s'affiche désormais
**en haut et en bas** de la liste. Le bloc `<nav class="pagination">`
vit dans une **macro Jinja2** (`paginateur()`) définie dans
`evenements.html` et appelée deux fois — une copie HTML dupliquée à la
main finirait par diverger :

```mermaid
flowchart LR
    C["contexte de page_evenements<br/>page, total_pages, URLs"] --> M["macro paginateur(position, …)<br/>evenements.html"]
    M -->|position = haut| N1["nav « Pagination des dossiers — haut »<br/>avant le premier groupe de dates"]
    M -->|position = bas| N2["nav « Pagination des dossiers — bas »<br/>après le dernier groupe"]
```

Points clés :

- **Deux `<nav>` distincts pour l'accessibilité** : chaque appel reçoit
  un `aria-label` différencié, sinon deux régions de navigation
  identiques se confondent au lecteur d'écran ;
- **Icônes vectorielles type lecteur multimédia (amendements du
  test manuel)** : les glyphes Unicode ⏮ ◀ ▶ ⏭ sont remplacés par
  des **SVG inline** (triangles seuls pour précédente/suivante,
  triangle + barre pour première/dernière) sur des **boutons
  ronds** — le glyphe Unicode varie selon l'OS (émojis colorés hors
  charte sur certains systèmes), le SVG est identique partout.
  Couleur par `currentColor` (`--accent`), aucune police ni
  dépendance externe. Le **texte reste le fallback
  systématique** : `aria-label` + `title` sur le `<a>`, SVG
  `aria-hidden="true"` — l'icône n'est jamais seule porteuse du
  sens. Les `<a>` gardent la sémantique de liens (navigation GET,
  pas de JavaScript) ;
- **Liens « première / dernière page » (amendement du test
  manuel)** : la route fournit `url_page_premiere`
  (`_url_page(_requete, 1)`) et `url_page_derniere`
  (`_url_page(_requete, _total_pages)`), calculées par le même
  `_url_page()` (filtres conservés) ;
- **Boutons toujours visibles, grisés et inertes sans effet
  (amendement du test manuel)** : les quatre boutons restent
  rendus sur une liste multi-pages ; sans effet, le `<a>` devient
  un `<span class="desactive" aria-disabled="true">` **sans
  `href`** — inerte naturellement (non cliquable, non focusable,
  aucun JavaScript), grisé avec la palette (bord `--bord`, icône
  `--encre-doux`), sans survol. « Première page » et « Page
  précédente » sont inertes en page 1, « Page suivante » et
  « Dernière page » sur la dernière page ;
- **Aucun changement de calcul** : pagination (clamp de la page,
  conservation des filtres dans les URLs) inchangée côté Python, la
  macro consomme les variables existantes du contexte ;
- **Toujours conditionnés par `total_pages > 1`** et par la présence
  de groupes : page unique ou liste vide ⇒ aucun paginateur.

### ✏️ Modification des informations d'un dossier (98)

Les informations d'un dossier **hors événements** se corrigent sans
toucher à l'historique : une icône ✏️ à côté de l'icône de suppression
dans l'en-tête de l'écran du dossier, et la même icône sur chaque carte
de la liste, ouvrent
le formulaire `/dossier/<id>/modifier` (gabarit
`modifier_dossier.html`) :

| Bloc | Champs | Règles |
|---|---|---|
| Personne | nom (**figé**, pas de réaffectation), téléphone, email, statut | téléphone unique hors personne courante ; une cliente ne peut pas redevenir « prospect » (passage client définitif) |
| Prestation | la prestation | une seule déroulante aux libellés calculés par `libelle_couple` — « Nom — Détails » ou « Nom » seul (125) ; la valeur postée est décomposée en couple à l'enregistrement |

L'enregistrement (`POST /dossier/<id>/modifier`, origine vérifiée)
met à jour `personne` (coordonnées, statut stocké) et
`dossier.prestation_id` (le couple), puis redirige avec un bandeau
« Dossier modifié. » ; en cas d'erreur le
formulaire est réaffiché avec les valeurs saisies (statut 400).

**Retour contextuel** : « Enregistrer » (succès), « Annuler » et
« Fermer » ramènent à l'écran
du dossier, sauf quand le formulaire a été ouvert depuis l'icône ✏️
d'une carte — son lien porte alors `retour=liste` (même convention que
le `retour=dossier` de la suppression, 93) et le retour ramène à la
liste. Le paramètre est propagé par un champ caché pour rester valable
sur le formulaire réaffiché après une erreur ; toute autre valeur est
ignorée (repli sur l'écran du dossier).

```mermaid
flowchart LR
    L["Icône ✏️ d'une carte<br/>ou de l'en-tête du dossier"] --> F["Formulaire /dossier/id/modifier"]
    F --> V{"Champs valides ?"}
    V -- non --> F
    V -- oui --> M["personne : coordonnées + statut stocké<br/>dossier : prestation = couple (nom, détail)"]
    M --> R{"Ouvert depuis<br/>une carte (retour=liste) ?"}
    R -- non --> D["Écran du dossier<br/>bandeau « Dossier modifié. »"]
    R -- oui --> T["Liste des dossiers<br/>bandeau « Dossier modifié. »"]
```

### 🔄 Migration des données existantes (98)

Trois entités — **Dossier**, **Personne** (porte le statut),
**Prestation** (porte le détail). La migration s'exécute à l'ouverture
de la base (`BaseDonnees._migrer_schema()`), idempotente :

1. `personne.statut_contact_id` est ajoutée, puis remplie : statut du
   **dernier événement porteur** de chaque personne, « client » si
   `date_passage_client` est renseignée ;
2. la table `prestation` est reconstruite en `(nom, detail)` — la
   contrainte `nom UNIQUE` est levée par la procédure officielle
   SQLite (clés étrangères désactivées, copie à identifiants
   conservés), un index unique `(nom, COALESCE(detail, ''))` garantit
   l'unicité des couples ;
3. chaque événement reçoit le couple (sa prestation, son détail) ;
   chaque dossier reçoit le couple (sa prestation, dernier détail
   connu de ses événements) ;
4. les colonnes `suivi_activite.statut_contact_id` et
   `detail_prestation_id` sont supprimées (index retirés d'abord), de
   même que la table `detail_prestation`.

Un second démarrage ne modifie rien. Le retour arrière reste la
restauration d'une copie du fichier `clarke-kpi.sqlite3` — depuis la demande
110, une sauvegarde horodatée est créée automatiquement avant toute
modification effective (voir
[sauvegarde-bdd.md](sauvegarde-bdd.md)). L'import initial
est aligné : les couples sont créés pour les événements importés, le
statut de chaque personne reçoit le **dernier statut saisi** de ses
lignes (les lignes sans statut ne l'effacent pas), la colonne
« DetailPrestation » de l'onglet `Listes` est ignorée.

### 📥 Tables Google Analytics

| Table | Clé | Contenu |
|---|---|---|
| `ga_visiteurs` | (annee, mois) | nombre de visiteurs du mois |
| `ga_canaux` | (annee, mois, canal) | visiteurs du mois par canal |
| `ga_requetes` | (annee, mois, requete) | occurrences de la requête |

Chaque relevé porte une date de mise à jour et une origine (`manuel` ou `api`), pour
recharger un mois sans créer de doublons.

### 🚫 Ce qui n'est PAS en base

Les structures de l'onglet `Données KPI` (comptages, taux de ghosting…) ne sont pas des
données : ce sont des règles de calcul, donc du code Python. Elles seront recalculées
à la demande.

## 📈 Les indicateurs (KPI)

Chaque indicateur est une classe Python dérivant d'une classe de base commune :

```python
class Indicateur:
    """Classe de base de tous les indicateurs KPI."""

    libelle: str
    description: str

    def calculer(self, _debut: date, _fin: date) -> ResultatIndicateur:
        """Calcule l'indicateur sur la période donnée."""
        raise NotImplementedError
```

Les indicateurs implémentés (registre `REGISTRE_INDICATEURS` dans
`src/clarke_kpi/kpi/indicateurs.py`) :

| Indicateur | Classe | Règle |
|---|---|---|
| Nombre de prospects | `NbProspects` | lignes de suivi avec statut `prospect`, groupées par année, mois et canal |
| Nombre de demandes | `NbDemandes` | lignes avec action public ∈ {`Demande`, `Réservation`}, dédoublonnées par (mois, personne), groupées par année, mois et canal |
| Taux de ghosting | `TauxGhosting` | par mois : (demandes − réponses) / demandes, borné à 0 (voir règle « réponse » ci-dessous) |
| RDV par canal | `RdvParCanal` | lignes avec action photographe `RDV`, groupées par année et canal de réponse |
| Nombre de conversions | `NbConversions` | événements « Confirmation » du photographe, par année, statut et canal |
| Taux de conversion | `TauxConversion` | confirmations / demandes non ghostées ouvertes à fin de période, en %, par année, statut et canal |
| Nombre de visiteurs GA | — | reporté à plus tard (connecteur GA4, étape 5) |

### 💬 Règle « réponse d'un contact » (validée le 28 octobre 2026)

L'analyse du classeur montre que la table Excel « Contacts ayant répondus »
ne suit aucun filtre simple identifiable : une règle explicite a donc été
définie puis validée avec l'utilisatrice :

> Une personne a « répondu » sur un mois donné si au moins une ligne du
> suivi de ce mois porte une action du public autre qu'une demande, un
> tiret ou une relance (c'est-à-dire : Réponse, Confirmation, Paiement,
> RDV, Refus, Échanges…). Une « Relance » est en effet une action du
> photographe, pas une réponse du contact (point à confirmer avec
> l'utilisatrice lors des tests).

Le taux de ghosting se lit comme un ratio de flux mensuels (personnes
ayant demandé ce mois-ci / personnes ayant répondu ce mois-ci), et non
comme le suivi d'une cohorte de demandes ; le taux est borné à 0.

L'ajout d'un nouvel indicateur = une nouvelle classe + un gabarit d'affichage : aucune
modification du reste de l'application. Les tests vérifieront les règles documentées
et les valeurs témoins du classeur (voir le document d'analyse), en gardant à l'esprit
que les tables Excel intermédiaires sont légèrement en retard sur les saisies.

## ✍️ Parcours de saisie proposé

L'ordre actuel des colonnes Excel est perfectible. Proposition d'un formulaire
organisé en trois groupes logiques, pré-rempli et avec valeurs mémorisées :

1. **Quand** : date (aujourd'hui par défaut) — depuis la demande 111,
   la personne et ses coordonnées ne se saisissent plus ici : elles sont
   portées par le dossier d'ouverture ;
2. **La demande** : action du public, canal entrant, provenance ;
3. **La réponse** : action du photographe, canal utilisé, commentaire.

Confort prévu : les listes déroulantes proposent les valeurs actives en premier,
et chaque liste du parcours démarre sur sa valeur obligatoire « non définie »
(canaux, provenance — plus de reprise du dernier événement de la personne,
demande 165), correction immédiate d'une ligne
récente. La prestation, elle aussi portée par le dossier, ne se saisit plus
depuis la demande 111 (elle reste saisissable sur les formulaires de dossier
« + Dossier » et modification).

### 📐 Mise en page du formulaire (90)

Le gabarit `saisie.html` sert les trois écrans du formulaire d'événement :
l'ajout (`/evenements/nouveau`), la modification
(`/evenements/{id}/modifier`) et le ré-affichage après erreur (400).
Depuis la refonte des dossiers (R1-R7) il n'affiche plus que le formulaire :
l'ancienne grille CSS à deux colonnes (`.disposition` avec
`.colonne-saisie` à gauche, `.colonne-liste` à droite) a été retirée
(demande 90) et ses habillages supprimés de `base.html`. La carte du
formulaire est donc un enfant direct du conteneur de page (largeur
maximale 1240 px) et la grille des champs (`.grille`,
`repeat(auto-fit, minmax(210px, 1fr))`) répartit les champs sur
plusieurs colonnes selon la largeur disponible.

```mermaid
flowchart LR
    A["saisie.html<br/>(ajout, modification, erreur)"] --> B["conteneur de page<br/>max 1240 px"]
    B --> C["carte du formulaire<br/>pleine largeur"]
    C --> D["grille auto-fit<br/>champs sur plusieurs colonnes"]
```

Un test web (`tests/test_web.py`, `TestEcranSaisie`) garantit
l'anti-régression : le rendu ne doit plus contenir les classes
`disposition` ni `colonne-saisie`.

**Retour contextuel de l'abandon (106)** : « Fermer » (en-tête) suit
l'URL d'abandon, dérivée de
la clé de contexte `dossier_actif` posée par les routes — à l'ajout
depuis `?dossier=N` (95), en modification depuis le `dossier_id` stocké
de l'événement (chargé par `page_modifier` et conservé par
`_reafficher_formulaire` après une erreur, 106). L'abandon ramène donc
à l'écran du dossier d'où vient le formulaire — la liste des
événements pour une correction — avec repli sur la liste des dossiers
quand aucun dossier n'est en contexte ; le gabarit n'a pas eu à
changer, seule la route alimente la clé.

**Effacement local de « Tout effacer » (107)** : « Tout effacer »
(actions) n'est plus un abandon mais un bouton
`type="button"` (`#tout-effacer`) qui, côté client et sans recharger la
page, vide exactement six champs — `action_public`, `canal`,
`provenance`, `action_photographe`, `canal2`, `commentaire`. Un
`type="reset"` ne conviendrait pas : il restaurerait les valeurs au
chargement (valeurs de l'événement en correction, préremplissages à
l'ajout) au lieu de les vider. Le champ date (bloc « Quand », 111) et
le champ caché `dossier` (105) ne sont pas visés : le script cible les
champs par `id`, ce qui rend tout nouvel champ oublié visible à la
relecture.

```mermaid
flowchart LR
    A["clic « Tout effacer »<br/>(#tout-effacer)"] --> B["script inline<br/>saisie.html"]
    B --> C["six champs vidés<br/>(demande + réponse)"]
    B --> D["date et champ caché<br/>dossier inchangés"]
```

### 🧾 Formulaire d'événement réduit : personne et prestation portées par le dossier (111)

Depuis la demande 111, l'événement ne saisit **que le parcours** : la
personne (nom, téléphone, email) et la prestation (nom, détail) sont
des informations du **dossier**, pas de l'événement. Le formulaire
(`saisie.html`) se réduit au bloc « Quand » (la seule date) et aux
blocs « La demande » / « La réponse » ; le champ caché `dossier`
(105) voyage toujours à l'ajout.

- **Ajout** : la route `/evenements/nouveau` exige un paramètre
  `?dossier=N` valide — sans paramètre, redirection vers la liste des
  dossiers (l'écran n'existe plus hors dossier) ; dossier inconnu :
  404. Le POST `/evenements` sans champ `dossier` valide n'écrit rien
  et ramène à la liste.
- **Personne et prestation à l'enregistrement** : les routes chargent
  le dossier et alimentent les valeurs internes (`personne`,
  `prestation`, `detail_prestation`) depuis `dossier.personne_id` et
  `dossier.prestation_id` — jamais depuis le POST
  (`CHAMPS_FORMULAIRE` ne contient plus ces champs). La ligne
  `suivi_activite` reste dénormalisée (`personne_id`, `prestation_id`)
  : aucun changement de schéma.
- **Modification** : l'événement stocké est rechargé avant validation
  et ses valeurs `personne` / `prestation` / `dossier` prévalent sur
  tout POST forgé ; la correction ne touche que la date et le parcours.
- **Logique retirée** : détection de doublon de nom, message « personne
  existante réutilisée », `_verifier_coordonnees` et gestion de
  `TelephoneUtiliseError` disparaissent des routes d'événement (elles
  restent la règle des formulaires « + Dossier » et modification de
  dossier) ; le contrôle « personne obligatoire » disparaît de
  `_verifier_saisie` (la date reste seule obligatoire).
- **Règles automatiques d'ouverture / rattachement** (`Demande` ou
  `Réservation` ouvre un dossier, sinon rattachement au dossier ouvert
  le plus récent) : plus jamais déclenchées par le web, elles restent la
  règle de l'import initial (`outils/import_initial.py`) et de
  l'outil de rattachement rétroactif (`outils/rattacher_dossiers.py`).
- Le contexte du formulaire d'événement (`_contexte_page`) n'embarque
  plus que les référentiels du parcours (action, canal, provenance) ;
  `_contexte_formulaire` (personnes, prestations) reste réservé aux
  formulaires de dossier.

```mermaid
flowchart TD
    A["Écran d'un dossier<br/>?dossier=N"] --> B["Formulaire d'événement<br/>date + parcours"]
    B --> C{"POST /evenements<br/>dossier valide ?"}
    C -->|non| D["aucun enregistrement<br/>retour liste des dossiers"]
    C -->|oui| E["personne ← dossier.personne_id<br/>prestation ← dossier.prestation_id"]
    E --> F["suivi_activite<br/>(dossier_id du contexte)"]
    G["import initial /<br/>rattachement rétroactif"] --> H["règles automatiques<br/>d'ouverture (D2)"]
```

### 🔎 Remontée automatique des informations d'une personne connue (94)

Le formulaire « + Dossier » (`nouveau_dossier.html`, routes
`page_nouveau_dossier` et `creer_dossier`) fait remonter sans
rechargement le téléphone, l'email et le statut d'une personne dès que
le nom saisi la reconnaît. La correspondance se fait par **nom
normalisé** (minuscules, sans accents, sans espaces), exactement la
même clé que l'anti-doublon `PersonneRepository.normaliser_nom()` :
taper « justine tetu » reconnaît « Justine Têtu ».

Le principe : **les données voyagent avec la page, pas par requête**.
L'application est locale et le référentiel des personnes tient en
quelques centaines de lignes — embarquer les données évite une route
supplémentaire et l'ajout d'une dépendance (HTMX n'est pas utilisé par
les gabarits). `ApplicationWeb._personnes_connues()` construit, pour
chaque personne active, `{nom, cle, telephone, email, statut}` où
`cle` est calculée côté serveur et `statut` est le statut dérivé
(`DossierRepository.statut_derive()` : « client » définitif dès que la
date de passage client est renseignée, sinon statut du dernier
événement). Ces données ne sont embarquées que par les écrans
« + Dossier » (pas par `_contexte_formulaire`, partagé avec le
formulaire d'événement).

```mermaid
flowchart LR
    A["page_nouveau_dossier"] --> B["_personnes_connues()<br/>nom, cle, telephone, email, statut"]
    B --> C["script application/json<br/>embarqué dans la page"]
    C --> D["JS inline : écoute 'input' du champ nom"]
    D --> E{"cle normalisée<br/>dans les données ?"}
    E -->|oui| F["remplit #telephone, #email,<br/>#statut_contact (statut dérivé)"]
    E -->|non| G["vide les trois champs<br/>(nouvelle personne)"]
```

Le script inline recalcule la clé du nom frappé (NFKD sans accents,
minuscules, sans espaces — miroir exact de `normaliser_nom()`) et ne
fait que comparer des chaînes : toute évolution de la règle reste
côté Python. Sans JavaScript, le formulaire fonctionne comme avant :
saisie manuelle, validations serveur identiques.

À l'enregistrement (`creer_dossier`), les coordonnées sont
**désormais prises en compte aussi pour une personne existante** :
un téléphone ou un email non vide met à jour la fiche
(`PersonneRepository.definir_coordonnees()`), un champ vide laisse la
coordonnée enregistrée inchangée — sans cette règle, une soumission
sans JavaScript effacerait des coordonnées légitimes. Le contrôle
d'unicité est étendu dans ce cas : `_verifier_coordonnees(...,
_personne_existante=True)` refuse un téléphone porté par une
**autre** personne (`PersonneRepository.telephone_utilise_par_autre()`,
exclusion de la personne visée : son propre téléphone resoumis reste
valide). Le formulaire d'événement garde le comportement historique
(coordonnées ignorées pour une personne existante).

Un test web (`tests/test_web.py`, `TestBoutonDossier`) couvre les
données embarquées (clés normalisées, statuts dérivés), la mise à
jour des coordonnées, l'inchangé sur champ vide et le refus du
téléphone d'une autre personne.

## 📄 Écrans de restitution et export PDF

- Un écran « Tableau de bord » : sélecteur de période (année, mois, personnalisé),
  cartes de synthèse, tableaux et graphiques, un bloc par indicateur —
  **fait** (`/kpi`, gabarits `kpi.html` et `kpi_ghosting.html`) ;
- Un bouton « Exporter en PDF » sur chaque écran : le PDF reprend la période et les
  filtres affichés, avec tableaux et graphiques (rendu serveur via WeasyPrint) —
  **à venir** (WeasyPrint n'est pas encore dans les dépendances ; voir la
  proposition OpenSpec `export-pdf-kpi`) ;
- Le PDF sera produit à partir des mêmes données que l'écran : aucune divergence
  possible entre ce qui est affiché et ce qui est exporté.

## 🌐 Récupération automatique Google Analytics

Prévu dans un second temps, l'architecture le rend simple : les tables GA étant déjà en
base, un connecteur GA4 (compte de service Google, fichier de clé local) viendra
alimenter les mêmes tables via l'API `google-analytics-data` (la disponibilité
des requêtes de recherche dans cette API reste à vérifier lors de cette
étape : les dimensions exposées par l'API pourront différer du relevé
manuel). Un écran permettra de
lancer une récupération manuelle et de voir la date du dernier relevé ; une exécution
mensuelle automatique pourra être ajoutée ensuite. La première année, l'import manuel
du classeur servira de relais.

## 🗺️ Feuille de route de développement

| Étape | Contenu | Tests associés | État |
|---|---|---|---|
| 1 | Socle : base SQLite, référentiels, import initial du classeur | import sans doublon, valeurs témoins | ✅ terminé |
| 2 | Moteur de calcul des KPI existants | fidélité aux règles documentées (prospects, demandes, ghosting, RDV, conversions) | ✅ terminé |
| 3 | Écran de saisie du suivi | validation des champs, création de personne, correction, suppression, protection des requêtes croisées | ✅ terminé |
| 4 | Écrans de consultation KPI + export PDF | `test_kpi_web.py` (tableau de bord, filtres, détail) | 🟡 tableau de bord fait, export PDF à venir |
| 5 | Connecteur GA4 | mois de test, idempotence des rechargements | ✅ terminé (`test_ga4.py`) |
| 6 | Indicateurs GA (visiteurs, conversions GA) et documentation complète | selon les règles définies alors | ⏳ à venir |

## ✅ Points à valider avant de démarrer

Tous les points de cadrage ont été actés le 28 octobre 2026 (interface,
environnement, accès GA4, indicateurs reportés, règle « réponse »). Le
parcours de saisie (étape 3) a été développé et sera validé avec Cécile
lors des tests utilisateurs ; la classification des « Relances » comme
action du photographe sera confirmée à cette occasion.
