# Design

## Context

Le champ « Personne - Nom » (`nouveau_dossier.html`) utilise déjà le
motif cible : `<input type="text" list="…">` + `<datalist>` alimenté
par le serveur, saisie libre acceptée. Les six listes à généraliser
sont aujourd'hui des `<select>` (macro `champ_select` dupliquée dans
`saisie.html`, `nouveau_dossier.html`, `modifier_dossier.html`).

Côté serveur, la sauvegarde crée déjà les valeurs inconnues :
`SuiviRepository._id_referentiel` appelle
`ReferentielRepository.obtenir_ou_creer` (action, canal, provenance,
canal2), et les dossiers passent par `obtenir_ou_creer_couple`
(« Nom — Détail » décomposé par `analyser_libelle_couple`, 125). La
seule barrière est `_verifier_actions_actives` (`routes.py`), qui
refuse une action inconnue ou retirée ; la validation `est_active`
existe pour ça.

`obtenir_ou_creer` rapproche par **nom exact** et ne réactive pas une
valeur retirée. `PersonneRepository.normaliser_nom` (NFKD sans
combining, minuscules, espaces retirés) fournit le motif de
rapprochement normalisé déjà éprouvé pour les personnes.

## Goals / Non-Goals

**Goals**

- Même motif que « Personne - Nom » sur les six listes, sur tous les
  écrans : « + Dossier », modification de dossier, ajout/modification
  d'événement, ré-affichages après erreur.
- Résolution à l'enregistrement : rapprochement normalisé →
  réutilisation de l'orthographe enregistrée ; réactivation si
  retirée ; création sinon.
- Conserver les comportements 133 : défauts obligatoires, « Tout
  effacer », valeur stockée prime, normalisation du vide.

**Non-Goals**

- Pas de nouveau champ de saisie sur l'écran « Listes » (ses
  formulaires d'ajout existants restent inchangés).
- Pas de changement du comportement de l'import Excel
  (`obtenir_ou_creer` historique, nom exact, sans réactivation).
- Pas de champ Statut saisissable (hors périmètre de la demande).
- Pas d'autocomplét floue côté navigateur au-delà du filtrage natif
  du `<datalist>`.

## Decisions

### D1. Résolution centralisée dans `ReferentielRepository`

Nouvelle méthode `obtenir_ou_creer_saisie(_table, _valeur)` :

1. rapprochement en Python sur **toutes** les lignes (actives et
   retirées) par clé normalisée (motif `normaliser_nom` mutualisé en
   fonction module-level) ;
2. si trouvée et retirée → `UPDATE actif = 1` puis retour de
   l'identifiant ;
3. si trouvée et active → retour de l'identifiant ;
4. sinon → `INSERT` (active).

Une méthode symétrique `obtenir_ou_creer_couple_saisie(_nom, _detail)`
applique la même résolution au couple : rapprochement normalisé sur
(nom, détail) parmi toutes les lignes de `prestation`, réactivation
d'un couple retiré, sinon création via `obtenir_ou_creer_couple`.

*Alternative rejetée* : modifier `obtenir_ou_creer` lui-même — il est
utilisé par l'import Excel, dont le comportement (nom exact, pas de
réactivation) doit rester inchangé (spec `saisie-suivi`).

*Alternative rejetée* : faire la résolution dans `routes.py` —
violerait le pattern Repository (règle 2 du projet).

### D2. Consommation par les points de sauvegarde

- `SuiviRepository._id_referentiel` et `_id_prestation` passent aux
  méthodes `…_saisie` : tous les parcours d'ajout et de modification
  d'événement en bénéficient d'un seul endroit. `SuiviRepository` est
  partagé par le web et par l'import Excel (`import_initial`) : ce
  dernier hérite donc du rapprochement normalisé et de la
  réactivation. La garantie historique de l'import — créer les
  valeurs inconnues — est conservée ; le rapprochement sans casse ni
  accents y supprime en outre les quasi-doublons entre les onglets
  « Listes » et « Suivi » du classeur.
- `creer_dossier` et `modifier_dossier` (routes) remplacent
  `obtenir_ou_creer_couple` / `obtenir_ou_creer("prestation")` par la
  variante `_saisie`.
- `_verifier_actions_actives` est **supprimée** : plus aucune valeur
  de liste n'est refusée à la saisie web. `est_active` subsiste : il
  résout le défaut « Demande » (133).

### D3. Gabarits : une seule macro `champ_saisissable`

La macro `champ_select` devient `champ_saisissable(_nom, _libelle,
_options, _valeur, _defaut)` : `<input type="text" list="{{ _nom }}s">`
prérempli avec `_valeur` ou `_defaut`, `<datalist>` des valeurs
actives, `data-defaut` conservé pour « Tout effacer » (133), message
d'erreur inchangé. Le `<select>` subsiste **seulement** pour le
Statut de la modification de dossier (l'option « — » y signifie « ne
pas toucher », hors périmètre).

*Alternative rejetée* : un composant `<select>` éditable en JS —
complexité et accessibilité inférieures au duo natif
`input` + `datalist` déjà utilisé pour « Personne - Nom ».

### D4. Pas de migration de schéma

Aucune table ni colonne ne change ; `actif` existant porte la
réactivation. Le fichier `kpi.sqlite3` local est donc utilisable tel
quel.

## Risks / Trade-offs

- [Le champ texte laisse échapper des valeurs « one-shot » dans les
  référentiels] → Accepté : c'est le comportement demandé (identique à
  « Personne - Nom ») ; l'écran « Listes » permet de les retirer, et
  une valeur retirée resaisie est réactivée volontairement.
- [Quasi-doublons malgré le rapprochement normalisé (pluriels,
  tirets)] → Le rapprochement couvre casse et accents comme pour les
  personnes ; les différences plus fines restent des valeurs
  distinctes, à nettoyer via « Listes » (renommage existant).
- [`<datalist>` non stylable de façon homogène entre navigateurs] →
  Déjà le cas pour « Personne - Nom » ; pas de régression.
- [Scan Python de toutes les lignes du référentiel à chaque
  rapprochement] → Référentiels de quelques dizaines de lignes au
  plus ; négligeable (même approche que `trouver_par_nom_normalise`).

## Migration Plan

Rien à migrer : comportement purement applicatif, activé au
redémarrage du serveur. Retour arrière = revert du commit.
