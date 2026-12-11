# 🔌 Connecteur Google Analytics 4 (GA4)

Le connecteur récupère les relevés Google Analytics — visiteurs mensuels,
répartition par canal, requêtes de recherche — directement depuis l'API
GA4, sans saisie manuelle. Il complète l'import initial du classeur
(voir [import-initial.md](import-initial.md)) : les mêmes tables sont
alimentées, avec `origine = "api"` au lieu de `"manuel"`.

## 🧭 Vue d'ensemble

```mermaid
flowchart LR
    A["🖱️ Page /ga4\n(period + Property ID)"] --> B["POST /ga4/recuperer"]
    B --> C["kpi.ga4.recuperer_periode\n(client GA4, compte de service)"]
    C --> D["GoogleAnalyticsRepository\n(origine='api', idempotent)"]
    D --> E[("SQLite\nga_visiteurs / ga_canaux / ga_requetes")]
```

Le module `src/kpi/ga4.py` isole toute la logique d'appel à l'API : le
reste de l'application ne manipule jamais la bibliothèque
`google-analytics-data` directement (les tests injectent un faux client
GA4, aucune requête réseau n'est émise).

## 🔑 Créer le compte de service (une seule fois)

1. Ouvrir [Google Cloud Console](https://console.cloud.google.com/) et
   créer un projet (ou réutiliser un projet existant) ;
2. Activer l'API **Google Analytics Data API v1** (menu « APIs et
   services → Bibliothèque ») ;
3. Menu « IAM et administration → Comptes de service → Créer un compte
   de service » (nom libre, ex. `kpi-lecture`) ;
4. Sur le compte de service créé : onglet « Clés → Ajouter une clé →
   Créer une clé **JSON** » : le fichier est téléchargé ;
5. Renommer le fichier téléchargé en `ga4-credentials.json` et le placer
   à la racine du projet (à côté de `kpi.sqlite3`) — le fichier est
   exclu du dépôt par `.gitignore` (`ga4-credentials.json`,
   `*-credentials.json`) : **il ne quitte jamais la machine** ;
6. Dans [GA4](https://analytics.google.com/) : « Admin → Gestion des
   accès à la propriété → + » puis ajouter l'adresse email du compte de
   service (visible dans Cloud Console, forme
   `kpi-lecture@projet.iam.gserviceaccount.com`) avec le rôle
   **Lecteur** ;
7. Noter le **Property ID** : numéro affiché dans « Admin → Propriété →
   Détails de la propriété » (par ex. `123456789`).

## ⚙️ Configuration

| Variable d'environnement | Rôle | Défaut |
|---|---|---|
| `KPI_GA4_PROPERTY_ID` | pré-remplit le champ « Property ID » de la page `/ga4` | — (saisi dans le formulaire) |
| `KPI_GA4_CREDENTIALS` | chemin du fichier de clé JSON | `ga4-credentials.json` |

Les deux sont facultatives : sans rien configurer, le Property ID se
saisit dans la page et la clé est cherchée à la racine du projet.

## 🖥️ Utilisation

Onglet **GA4** de l'application :

1. Saisir le Property ID et la période (mois/année de début et de fin) ;
2. « Récupérer les données GA4 » : chaque mois de la période fait
   l'objet d'une requête (visiteurs totaux, canaux, requêtes de
   recherche) puis est enregistré ;
3. La page confirme le nombre de mois récupérés et affiche la date du
   dernier relevé en base.

Erreurs courantes, affichées en clair sur la page :

| Symptôme | Cause |
|---|---|
| « Clé du compte de service introuvable » | le fichier JSON est absent du chemin attendu |
| « Clé du compte de service invalide » | le fichier JSON n'est pas une clé de compte de service |
| « Propriété GA4 … inaccessible » | Property ID erroné, compte de service sans accès Lecteur, quota dépassé ou réseau coupé |

Aucune donnée n'est écrite en cas d'erreur : l'enregistrement ne
commence qu'après la récupération complète de la période.

## 🗄️ Stockage et idempotence

Les trois tables existantes sont réutilisées sans modification du
schéma :

| Table | Contenu |
|---|---|
| `ga_visiteurs` | visiteurs uniques du mois (métrique GA4 `totalUsers`, agrégée sur le mois) |
| `ga_canaux` | visiteurs du mois par canal (dimension `sessionDefaultChannelGroup`) |
| `ga_requetes` | requêtes de recherche du mois (dimension `searchTerm`, vide si le site n'expose pas de recherche interne) |

Chaque écriture passe par `GoogleAnalyticsRepository` avec
`origine="api"` : les méthodes `enregistrer_*` sont idempotentes
(`ON CONFLICT DO UPDATE`) — relancer la même période remplace les
valeurs, sans jamais dupliquer de lignes.

## 🧪 Tests

`tests/test_ga4.py` — le client GA4 est remplacé par un faux objet
retournant des réponses enregistrées (12 visiteurs témoins, canaux
180 + 132 = 312, requête « photographe versailles » 12) :

- valeurs retournées par `ConnecteurGA4` (visiteurs, canaux, requêtes) ;
- boucle de `recuperer_periode` sur une période à cheval sur deux
  années (2026-11 → 2027-01 = 3 mois) ;
- page `GET /ga4` (formulaire, lien de navigation) ;
- `POST /ga4/recuperer` : enregistrement en base, message d'erreur sans
  clé, Property ID invalide, idempotence (double récupération sans
  doublon), refus 403 d'une origine externe.
