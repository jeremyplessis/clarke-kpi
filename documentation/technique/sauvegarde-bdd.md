# 💾 Sauvegardes horodatées de la base

Ce document décrit le mécanisme de sauvegarde automatique du fichier
SQLite (`clarke-kpi.sqlite3`) mis en place par la demande 110 : **avant** toute
modification effective du schéma ou toute correction automatique de
données, une copie horodatée de l'état antérieur est créée à côté de la
base, et seules les **7 copies les plus récentes** sont conservées.

Retour à la [table des matières](README.md).

## 🎯 Pourquoi ce mécanisme

L'application modifie sa base toute seule, sans intervention de
l'utilisatrice :

- **à chaque ouverture de connexion** (`BaseDonnees.__init__`), le
  schéma manquant est recréé et les migrations idempotentes sont
  rejouées (`_creer_schema()` puis `_migrer_schema()`) ;
- **à chaque démarrage du serveur**, deux passes de correction de
  données sont rejouées : le rattachement des événements orphelins
  (R1-R7) et la reprise du cycle de vie prospect → client (89).

Ces passes sont idempotentes et testées, mais s'exécutent sans témoin :
en cas de comportement inattendu sur les données réelles, aucune copie
antérieure ne permettrait de revenir en arrière. La sauvegarde horodatée
fournit ce témoin, au coût d'une copie de fichier.

## ⚙️ Déclenchement : uniquement une modification effective

Les migrations sont rejouées **à chaque requête HTTP** (chaque requête
ouvre sa propre connexion). Une sauvegarde systématique épuiserait la
rotation de 7 en quelques clics. Le déclenchement est donc conditionné
à une **détection en lecture seule**, avant toute écriture :

```mermaid
flowchart TD
    A["Ouverture de la base<br/>sqlite3.connect (aucune écriture)"] --> B{"Le fichier existait<br/>avant l'ouverture ?"}
    B -- "non (première création)" --> S["Schéma créé normalement<br/>aucune sauvegarde"]
    B -- "oui" --> C{"Détection en lecture seule :<br/>une modification est-elle nécessaire ?"}
    C -- "non (base à jour)" --> S2["Aucune sauvegarde<br/>ouverture normale"]
    C -- "oui" --> D["📄 Sauvegarde horodatée<br/>(copie atomique)"]
    D --> E["Migrations appliquées"]
    E --> F["Rotation : 7 copies max"]
    D -. "échec de copie" .-> X["⛔ Exception explicite,<br/>la base n'est PAS modifiée"]
```

La détection (`BaseDonnees._modification_schema_necessaire()`) évalue
les **mêmes conditions** que les migrations, sans jamais écrire :

| Condition détectée | Requête (lecture seule) |
|---|---|
| Table ou index du schéma absent | `SELECT name FROM sqlite_master` |
| Colonne de migration manquante | `PRAGMA table_info(<table>)` |
| Index de migration manquant | `sqlite_master` |
| `prestation` sans colonne `detail` (98) | `PRAGMA table_info(prestation)` |
| Anciennes colonnes 98 encore présentes | `PRAGMA table_info(suivi_activite)` |

Les colonnes et index détectés proviennent des constantes
`MIGRATIONS_COLONNES` et `MIGRATIONS_INDEX` de
`src/clarke_kpi/bdd/connexion.py` : **toute future migration ajoute sa
condition au même endroit**, la détection reste synchronisée. La passe
de données 98 n'est détectée que par ses anciennes colonnes
(`statut_contact_id` / `detail_prestation_id` sur `suivi_activite`) :
c'est la condition réelle de déclenchement de la passe.

## 🤏 Une seule sauvegarde par lancement

Un lancement peut enchaîner **plusieurs modifications effectives** —
une migration de schéma à l'ouverture, puis le rattachement des
orphelins, puis la reprise du cycle de vie. Chacune réclamerait son
propre témoin, or trois photos du même état antérieur prises en
quelques secondes ne sont que du bruit pour l'utilisatrice.

`BaseDonnees.sauvegarder_une_fois()` garde donc un **registre des
chemins déjà sauvegardés du processus** (attribut de classe,
`_SAUVEGARDES_PRIS`, clé = chemin résolu) : la première modification
effective du lancement prend le témoin de l'état antérieur au
lancement, les suivantes n'en prennent plus. Un lancement
ultérieur (nouveau processus, registre vierge) qui modifie à nouveau
en prend une nouvelle.

*Sûreté* : dans un même processus, le code ne change pas — aucune
migration ne peut « apparaître » après le démarrage, et les passes de
correction de données ne s'exécutent qu'au démarrage, avant que le
serveur n'écoute. Le témoin unique reflète donc toujours l'état
antérieur au lancement. Le registre est marqué **après** une copie
réussie : un échec laisse la modification bloquée et le
déclenchement possible à nouveau.

## 📄 Les passes de données au démarrage

Les passes de correction de données (`ApplicationWeb._rattacher_orphelins`
et `_reprendre_cycle_vie`) ne modifient la base que si elles ont des
cibles. Chacune dispose d'un **comptage sans écriture** dans
`DossierRepository` (`src/clarke_kpi/bdd/modeles.py`) :

- `compter_orphelins()` : événements avec `dossier_id` NULL ;
- `compter_reprises_cycle_vie()` : dossiers aboutissants encore ouverts
  + personnes de dossiers aboutis non datées.

Au démarrage : si le compte est non nul → sauvegarde (une seule par
lancement, voir ci-dessus), puis passe. Sinon, rien (ni écriture, ni
sauvegarde). Les comptages réutilisent les mêmes critères SQL que les
passes elles-mêmes.

## 🗂️ Nom des fichiers et rotation

La sauvegarde (`BaseDonnees.sauvegarder()`) crée, dans le **même
dossier** que la base :

```
clarke-kpi.sqlite3.sauvegarde-2026-12-07T15-30-45
```

- l'horodatage ISO tronqué (`AAAA-MM-JJTHH-MM-SS`, heure locale) rend
  l'ordre lexicographique des noms identique à l'ordre chronologique,
  ce que la rotation exploite directement (tri des noms) ;
- la copie est **atomique** : écriture vers un nom temporaire
  (`clarke-kpi.sqlite3.sauvegarde-tmp`) puis `os.replace` vers le nom final —
  une sauvegarde visible est donc toujours complète ;
- deux sauvegardes dans la même seconde reçoivent un numéro de suite
  (`…-1`, `…-2`).

La rotation (`_faire_rotation()`) conserve au maximum
`MAX_SAUVEGARDES = 7` copies : au-delà, les plus anciennes sont
supprimées. Le motif de tri inclut le nom complet de la base : une
autre base dans le même dossier a sa propre rotation, et le fichier
actif ne peut jamais correspondre au motif (suffixe `.sauvegarde-`).

## 🛡️ Défaillances

| Défaillance | Comportement |
|---|---|
| Copie impossible (disque plein, permissions) | `RuntimeError` explicite ; la migration **ne s'exécute pas** — l'application ne démarre jamais en ayant modifié la base sans témoin |
| Suppression impossible d'une ancienne copie | Signalée sur la sortie d'erreur, sans interrompre : la sauvegarde fraîchement créée est saine |

## ↩️ Restauration manuelle

Une sauvegarde est une **base SQLite complète et autonome**. La
restauration est un simple remplacement de fichier, application
fermée :

```bash
# 1. Fermer l'application, puis :
mv clarke-kpi.sqlite3 clarke-kpi.sqlite3.abîmee
cp clarke-kpi.sqlite3.sauvegarde-2026-12-07T15-30-45 clarke-kpi.sqlite3
# 2. Relancer l'application : les passes idempotentes se rejouent
#    sans rien perdre de l'état restauré.
```

Aucune commande de restauration n'est fournie : le mécanisme est
volontairement minimal.

## 🧪 Tests

`tests/test_sauvegarde_bdd.py` couvre : la copie intégrale ouvrable,
l'absence de sauvegarde sur base à jour ou neuve, la sauvegarde
préalable à chaque condition de migration détectée (colonne, index,
table, `prestation`, colonnes 98), la rotation plafonnée à 7, l'échec
de copie bloquant, l'échec de rotation non bloquant, et les
sauvegardes des passes de démarrage (orphelins, cycle de vie), la
fusion à une sauvegarde par lancement et la reprise au lancement
suivant.

## 🔗 Lectures croisées

- Les migrations détectées sont décrites dans
  l'[architecture](architecture.md) (§ migrations 98 et passes de
  démarrage).
- Le guide utilisateur
  ([sauvegardes automatiques](../utilisateur/sauvegardes-automatiques.md))
  explique les fichiers vus par l'utilisatrice et la restauration.
