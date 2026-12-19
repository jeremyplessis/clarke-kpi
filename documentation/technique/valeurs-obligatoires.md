# 🔒 Valeurs obligatoires des listes déroulantes

Certains choix des listes déroulantes ne sont pas de simples préférences de
saisie : l'application s'appuie dessus pour fonctionner. La demande 117 les
transforme en **valeurs obligatoires** — garanties présentes, actives et
impossibles à retirer.

## 📇 Le catalogue

Il est défini une seule fois, dans `src/clarke_kpi/bdd/obligatoires.py`
(`VALEURS_OBLIGATOIRES`), sous la forme `(table, rôle, nom, détail)` :

| Table | Rôle | Valeur |
|---|---|---|
| `statut_contact` | `statut_client` | client |
| `statut_contact` | `statut_prospect` | prospect |
| `prestation` | `prestation_non_definie` | prestation non définie (couple sans détail) |
| `action_contact` | `action_demande` | Demande |
| `action_photographe` | `action_reponse` | Réponse |
| `canal` | `canal_non_defini` | canal non défini |
| `provenance` | `provenance_non_definie` | provenance non définie |

- « client » et « prospect » sont attendus par le cycle de vie des
  prospects (passage client définitif) et par le moteur de calcul des KPI
  (nombre de prospects, taux de conversion).
- Les valeurs préfixées « prestation non définie », « canal non
  défini » et « provenance non définie » expriment l'absence de
  renseignement dans chaque liste ; le préfixe du référentiel les
  distingue à l'œil dans les listes déroulantes (133). Les bases
  existantes sont migrées à l'ouverture : seules les valeurs portant
  encore l'ancien nom (« non défini(e) ») sont renommées, un
  renommage libre reste en place.
- Depuis la demande 142, les actions vivent dans **deux
  référentiels** : « Demande » (`action_contact`, colonne « Action du
  contact » du suivi) et « Réponse » (`action_photographe`, colonne
  « Action de la photographe »). Le contact demande, la photographe
  répond : ce ne sont plus des valeurs d'absence, mais des actions
  pleines, comptées comme telles par le moteur KPI.

### 🧩 Le cas particulier du détail « non défini » (125)

Depuis la demande 125, le détail « non défini » accompagne les
prestations — mais il n'est **pas une ligne du catalogue** : il dénote
l'**absence de détail** des couples `(nom, détail)` de la table
`prestation`. C'est une pseudo-valeur :

| Aspect | Détail « non défini » |
|---|---|
| Stockage | aucune ligne : il représente `detail IS NULL` (ou vide) |
| Amorçage | inutile — l'absence de détail existe par construction |
| Affichage | colonne « Détails » de la section « Prestations » de la page « Listes », pour chaque prestation sans détail |
| Correction | proposé comme valeur du champ détail de l'écran ✏️ (`GET /listes/prestation/modifier`) : le choisir supprime le détail (`normaliser_detail` le convertit en `None`) |
| Retrait | aucun sens : il n'y a pas de ligne à retirer — le retrait porte sur une prestation (couple), protégée par `retirer_prestation` |
| Renommage | refusé : il n'y a pas de ligne à renommer, le libellé est pure présentation |
| Sélection (dossiers) | jamais affiché : les prestations sans détail y portent leur nom seul (`libelle_couple`) |

```mermaid
flowchart LR
    A["Couple prestation<br/>(« Mariage », détail absent)"] --> B["« non défini »<br/>affiché dans la colonne Détails"]
    B --> C["Correction ✏️ : choisir<br/>« non défini » = supprime le détail"]
    B --> D["Sélection d'un dossier :<br/>la prestation affiche « Mariage » seul"]
```

## 🌱 Amorçage à l'ouverture de la base

`BaseDonnees.__init__` appelle `obligatoires.amorcer()` après la création
et la migration du schéma. Pour chaque valeur du catalogue :

1. **résoudre l'identité** depuis la table `parametre`
   (clé `obligatoire.<table>.<rôle>`) ;
2. à défaut, **retrouver la ligne par son nom** (même retirée :
   `actif = 0`) ;
3. sinon, **créer la ligne** ;
4. **réactiver** la ligne si elle avait été retirée ;
5. **enregistrer l'identité** dans `parametre` si elle n'était pas
   suivie.

Une base déjà conforme n'est écrite en rien : l'amorçage reste en lecture
seule (aucune transaction d'écriture ouverte pour les requêtes qui
suivent) et ne déclenche pas la sauvegarde horodatée (110), car il ne
modifie pas le schéma. Aucune migration n'est nécessaire : la table
`parametre` existante porte les identités.

```mermaid
flowchart TD
    A["Ouverture de la base<br/>(BaseDonnees.__init__)"] --> B["Schéma créé / migré"]
    B --> C["amorcer() : pour chaque valeur du catalogue"]
    C --> D{"Identité suivie<br/>dans parametre ?"}
    D -- non --> E{"Ligne trouvée<br/>par son nom ?"}
    E -- oui --> F["Réactiver si actif = 0"]
    E -- non --> G["Créer la ligne"]
    F --> H["Enregistrer l'identité<br/>dans parametre"]
    G --> H
    D -- oui --> I{"Ligne active ?"}
    I -- non --> F
    I -- oui --> J["Rien à écrire"]
    H --> J
    J --> K["Base garantie conforme<br/>(commit seulement si écriture)"]
```

## 🔀 Migration des actions vers deux listes (142)

Avant la demande 142, une table `action` unique alimentait les deux
colonnes du suivi. À l'ouverture d'une base ancienne, deux niveaux
coopèrent :

1. **Schéma** (`connexion._migrer_actions_deux_listes`) : la table
   `suivi_activite` est reconstruite (procédure officielle SQLite,
   identifiants conservés, index recréés) pour référencer
   `action_contact` et `action_photographe`. La sauvegarde horodatée
   (110) précède toujours cette modification ;
2. **Données** (`obligatoires.amorcer`, passes dédiées jouées hors
   contrainte d'intégrité) :
   - `_migrer_action_historique` : adoption du suivi d'identité
     d'une base antérieure à 117, renommage de l'ancienne valeur
     obligatoire (« non définie » ou « action non définie ») vers
     « Demande », fusion d'un doublon « Demande » ordinaire, fusion
     du tiret historique (« — » / « - », 133) ;
   - `_eclater_action` : copie de chaque ligne selon l'usage de sa
     colonne — utilisée en colonne contact → `action_contact`,
     en colonne photographe → `action_photographe`, inutilisée →
     les deux — identifiants conservés ; les références
     photographe de la valeur obligatoire rejoignent « Réponse » ;
     un « Réponse » ordinaire utilisé en photographe fournit la
     valeur obligatoire (identité conservée) ; migration des clés
     `parametre` (`action.action_non_definie` →
     `action_contact.action_demande`, suivi de
     `action_photographe.action_reponse`) ; suppression de la table
     `action`.

```mermaid
flowchart LR
    A["Table action unique<br/>(base 133)"] --> B{"Ligne utilisée<br/>en colonne…"}
    B -- contact --> C["action_contact"]
    B -- photographe --> D["action_photographe"]
    B -- aucune --> E["les deux listes"]
    A --> F["Valeur obligatoire renommée<br/>« Demande »"]
    F --> C
    F --> G["ses références photographe<br/>rejoignent « Réponse »"]
    G --> D
    A --> H["« Réponse » ordinaire<br/>utilisé en photographe"]
    H --> D
```

Conséquence KPI assumée : les événements historiques portant
l'ancienne valeur obligatoire en colonne contact comptent désormais
comme des **demandes** ; en colonne photographe ils portent
« Réponse », neutre pour les indicateurs.

## 🛡️ Protection contre le retrait

Une valeur obligatoire ne peut pas être retirée, **même si aucun événement
ni dossier ne l'utilise** — là où la demande D75 ne protège que les
valeurs utilisées. La protection existe aux mêmes deux niveaux :

- `ReferentielRepository.retirer()` lève `ValeurObligatoireError` avant
  même le comptage d'utilisation ;
- la route `POST /listes/retirer` refuse avec le message « valeur
  obligatoire pour le fonctionnement de l'application », sans écriture ;
- sur la page `/listes`, chaque valeur obligatoire porte un badge
  « obligatoire » et son bouton « Retirer » est désactivé.

Le **renommage reste autorisé** : c'est le choix retenu avec
l'utilisatrice. La suite explique pourquoi il est sans risque. Seule
exception : le détail « non défini » (125), pseudo-valeur d'absence
sans ligne en base — il ne se renomme pas (voir ci-dessus).

## 🧭 Résolution par identité (rôle canonique)

Renommer « client » en « cliente » changerait le nom… mais pas la ligne
de la table `statut_contact`. Toute la robustesse au renommage repose sur
cette identité, suivie dans `parametre` :

- **lecture des événements** : `SuiviRepository.lister()` calcule un
  champ `statut_obligatoire` par jointure (`CASE p.statut_contact_id
  WHEN <id client suivi> THEN 'client' WHEN <id prospect suivi> THEN
  'prospect' END`). Le dataclass `EvenementSuivi` le porte à côté du nom
  réel `statut_personne` ;
- **moteur KPI** : `NbProspects` compare `statut_obligatoire ==
  "prospect"` — le comptage survit au renommage. Les regroupements
  d'affichage (taux de conversion par statut) continuent d'utiliser le
  nom réel ;
- **passage client** : `PersonneRepository` résout l'identifiant suivi
  (`identifiant_role()`) au lieu de chercher « client » par nom — qui
  aurait recréé un doublon après renommage ;
- **cycle de vie web** : les badges (`classe_statut`) reçoivent le rôle
  canonique fourni par les cartes de dossiers, et la validation
  « statut client définitif » compare au **nom actuel** du statut
  obligatoire.

```mermaid
flowchart LR
    subgraph L["Lecture en base"]
        S["suivi_activite"] --> P["personne.statut_contact_id"]
        P -->|"CASE ... WHEN"| R["statut_obligatoire<br/>« client » / « prospect »"]
    end
    R --> K["Moteur KPI<br/>NbProspects, taux de conversion"]
    R --> W["Badges de l'interface<br/>(classe_statut)"]
    Q["parametre<br/>obligatoire.statut_contact.*"] --> R
```

Si une identité suivie manque (base incohérente), la résolution échoue
explicitement (`RoleObligatoireManquantError`) : aucune valeur n'est
substituée silencieusement. L'amorçage au prochain démarrage répare la
base.

## 🖋️ Valeur obligatoire unique : défaut des listes de saisie (133)

Quand un référentiel ne porte **qu'une seule** valeur obligatoire
(prestation, canal, provenance, `action_contact`,
`action_photographe`), elle est **présélectionnée par défaut** dans
les listes des formulaires de dossier (« + Dossier », modification)
et d'événement (ajout, modification, ré-affichage après erreur) :
l'option vide « — » disparaît de ces listes, et l'enregistrement
stocke la valeur explicitement (plus de colonne NULL silencieuse pour
ces champs). L'« Action du contact » présente « Demande » et l'«
Action de la photographe » « Réponse », chacune résolue par identité.
Le **Statut**, bien que portant deux valeurs obligatoires, présente
lui aussi le statut obligatoire « prospect » par défaut et perd son
option vide « — », sur « + Dossier » comme sur la modification d'un
dossier : le vide n'y signifie plus « ne pas toucher au statut
stocké ».

```mermaid
flowchart LR
    A["🔐 Valeur obligatoire unique<br/>résolue par identité"] --> B["📋 Défaut du formulaire<br/>_defauts_obligatoires"]
    B --> C["🖊️ Liste présélectionnée<br/>data-defaut + sans « — »"]
    C --> D["💾 Enregistrement explicite<br/>colonne renseignée"]
    B --> E["📊 KPI : NULL et « canal non défini »<br/>regroupés sous le nom courant"]
```

Points d'implémentation :

- `ReferentielRepository.nom_obligatoire(table, rôle)` lit le **nom
  courant** de la valeur obligatoire depuis son identité suivie (le
  libellé calculé du couple pour la prestation) : un renommage est
  suivi partout, y compris dans les `data-defaut` des gabarits ;
- `ApplicationWeb._defauts_obligatoires(base)` compose le dictionnaire
  champ → défaut des quatre formulaires ;
- `ApplicationWeb._normaliser_defauts(base, valeurs)` replie un POST
  vide (forgé) sur la valeur obligatoire, avant toute validation ;
- « Tout effacer » (`saisie.html`) restaure les défauts portés par
  l'attribut `data-defaut` de chaque liste ;
- `ApplicationWeb._normaliser_evenements_kpi(base, événements)`
  aligne l'absence de canal (NULL) sur le nom courant de la valeur
  obligatoire avant le calcul des indicateurs : l'étiquette
  « (vide) » n'apparaît plus pour les canaux dans les tableaux KPI.
  Les actions obligatoires (« Demande », « Réponse », 142) ne sont
  **jamais neutralisées** : une demande reste une demande, une
  réponse une réponse. Le repli « (vide) » et « - » du moteur
  reste valable pour un appel direct des indicateurs avec des
  données brutes ;
- à l'ouverture de la base, `amorcer` migre l'état historique :
  une valeur obligatoire portant encore son ancien nom
  (`ANCIENS_NOMS`, « non défini(e) ») est renommée sur le nom courant
  du catalogue — un renommage libre de l'utilisatrice est respecté —
  et la passe 142 (voir ci-dessous) traite l'ancienne table
  `action` ;
- le Statut présente « prospect » par défaut (résolu par identité)
  sur « + Dossier » comme sur la modification d'un dossier ; la
  normalisation défensive d'un POST forgé couvre la prestation et le
  statut sur la modification d'un dossier — la règle du passage
  client définitif (117) reste vérifiée après normalisation.

## 🔁 Interactions avec les autres mécanismes

| Mécanisme | Interaction |
|---|---|
| Retrait D75 | Le garde-fou 117 s'applique **avant** le comptage d'utilisation : une valeur obligatoire utilisée est doublement protégée |
| Ré-ajout | Ajouter une valeur retirée la réactive (D75) ; l'amorçage fait de même pour les valeurs obligatoires |
| Import initial | Les statuts du classeur retrouvent les lignes amorcées par leur nom ; un réimport après renommage créerait une nouvelle ligne portant l'ancien nom (risque documenté, l'import initial étant une opération unique) |
| Sauvegardes (110) | L'amorçage ne modifie pas le schéma : aucune sauvegarde horodatée n'est déclenchée |

## ✅ Tests associés

- `tests/test_bdd.py` : catalogue, amorçage (base vierge, incomplète,
  réactivation, base conforme), garde-fou de retrait (y compris après
  renommage), rôle canonique des événements, passage client après
  renommage ;
- `tests/test_calculs_kpi.py` : comptage des prospects après renommage
  du statut ;
- `tests/test_web.py` : refus de retrait côté page Listes, badge
  « obligatoire », badges de cartes après renommage ;
- `tests/test_bdd.py` (`TestNomObligatoire`,
  `TestMigrationNomsObligatoires133`, `TestMigrationActions142`) et
  `tests/test_web.py` (`TestDefautsObligatoiresSaisie`) : nom courant
  après renommage, migration des anciens noms, migration de
  l'ancienne table `action` (éclatement selon l'usage, renommage vers
  « Demande », fusion du doublon et du tiret, re-pointage photographe
  vers « Réponse », clés d'identité, idempotence), renommage
  libre respecté, défauts affichés sur les quatre écrans, valeur
  stockée prime, stockage explicite, protection du retrait de
  « Demande », normalisation KPI des canaux (les actions
  obligatoires ne sont jamais neutralisées).
