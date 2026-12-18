# Design

## Context

L'état affiché d'un dossier est calculé par
`DossierRepository.etat_affichage()` (`src/kpi/bdd/modeles.py`) : motif de
fermeture si le dossier est fermé, sinon dernier événement « marquant »
(`ACTIONS_MARQUANTES = ("Réservation", "RDV", "Devis", "Paiement")`) dans
l'ordre de saisie, sinon « Demande ». Cette méthode alimente les cartes de
l'écran « Dossiers » (`lister_cartes`), la fiche dossier et l'écran de
suppression (`routes.py`), et sert de valeur comparée au filtre avancé
« État ». Voir `proposal.md` pour la motivation.

Le référentiel `action_contact` est éditable par l'utilisateurice : la
nouvelle règle doit donc fonctionner pour n'importe quel nom d'action, sans
liste figée dans le code. La valeur « - » (identité `action_non_definie`)
signale l'absence d'action du contact.

## Goals / Non-Goals

**Goals:**

- L'état d'un dossier ouvert reflète la dernière « Action du contact »
  réelle (hors « - ») de ses événements, la plus récente par ordre de saisie.
- Conserver le motif de fermeture pour les dossiers fermés (comportement
  inchangé).
- Supprimer la notion d'« événement marquant » du code (`ACTIONS_MARQUANTES`).

**Non-Goals:**

- Ne pas modifier les règles de fermeture/réouverture des dossiers
  (Confirmation, Refus, Ghost), ni les signaux d'inactivité.
- Ne pas modifier le filtre avancé « État » : il compare déjà la valeur
  calculée, il hérite donc de la nouvelle règle sans changement de code.
- Ne pas toucher au schéma de la base ni aux données stockées : l'état reste
  déduit à la lecture, jamais persisté.

## Decisions

1. **Modifier `etat_affichage()` en place** — même signature, même point
   d'appel. La branche « dossier fermé » et le repli hérité (dossiers importés
   sans colonnes de fermeture) restent inchangés.
   *Alternative rejetée* : calculer l'état dans les routes ou dans le
   gabarit ; cela dupliquerait la règle et violerait le pattern Repository
   (règle 2 de l'AGENTS.md).

2. **Requête SQL en un seul passage** : lire les `action_contact` des
   événements du dossier ordonnés par `ordre_saisie DESC` (même ordre que
   la règle actuelle), en excluant l'identité « pas d'action » (`nom = '-'`)
   ou `NULL`, et retourner la première ligne trouvée.
   *Alternative rejetée* : conserver la boucle Python en filtrant « - » ;
   la requête SQL est plus simple et déjà le style du fichier (requêtes
   paramétrées, listes blanches).

3. **Repli « Demande » conservé** si aucun événement ne porte d'action du
   contact : tout dossier ouvert est normalement créé par un événement
   « Demande » ou « Réservation » (`ACTIONS_OUVERTURE`), mais les données
   importées peuvent déroger ; le repli garantit un état lisible en toutes
   circonstances.

4. **Exclusion de « - » par nom, « pas d'action » par jointure** : la
   valeur « - » est une simple entrée du référentiel éditable
   (`action_contact`), sans identité obligatoire protégée ; le code la
   compare déjà par son nom ailleurs (`ACTIONS_SANS_REPONSE` dans
   `src/kpi/kpi/indicateurs.py`). La requête exclut donc les événements
   dont l'action du contact se nomme « - » (`ap.nom <> '-'`), et
   l'absence d'action (`action_public_id` NULL) l'est par jointure
   interne (`JOIN action_contact`). *Alternative rejetée* : exclusion par
   identité de catalogue obligatoire — aucune identité `action_non_definie`
   n'existe pour le « - » actuel (c'est un rôle de migration historique,
   `ANCIEN_ROLE_ACTION`).

## Risks / Trade-offs

- [Les cartes affichent des états plus variés (Réponse, Relance,
  Signature…), y compris des actions renommées par l'utilisateurice] →
  comportement voulu : l'état reflète le référentiel éditable ; aucun
  contrôle de liste dans le code.
- [Le filtre avancé « État » voit son vocabulaire s'élargir] → il filtre
  par sous-chaîne sur la même valeur calculée ; aucune migration
  nécessaire, l'aide à la saisie éventuelle reste libre.
- [Des tests existants attendent l'ancienne règle (`test_etat_affichage_*`,
  cartes de `test_web.py`)] → à adapter intentionnellement dans les tâches ;
  les valeurs témoins se recalculent à la main et se documentent dans les
  docstrings (convention des tests du projet).

## Migration Plan

Aucune migration : l'état est calculé à la lecture, aucune donnée stockée
n'évolue. Le déploiement se réduit au remplacement du code ; retour arrière
idem (revert du commit).
