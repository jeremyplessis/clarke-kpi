# Proposal

## Why

L'écran « Ajouter un événement » pré-remplit aujourd'hui les listes
« Canal du contact », « Provenance » et « Canal de réponse » depuis le
dernier événement de la personne du dossier. Ces valeurs héritées
peuvent être anciennes ou relever d'un autre dossier de la même
personne : l'utilisatrice enregistre alors sans s'en rendre compte un
événement neuf avec des valeurs obsolètes, ce qui fausse les
indicateurs par canal et par provenance.

## What Changes

- Le formulaire « Nouvel événement » (`/evenements/nouveau`) n'hérite
  plus des valeurs du dernier événement de la personne : les listes
  « Canal du contact », « Provenance » et « Canal de réponse » sont
  **toujours** initialisées sur leur valeur obligatoire « non
  définie » (« canal non défini », « provenance non définie »), comme
  c'est déjà le cas pour la création du premier événement d'un dossier.
- Les autres défauts sont inchangés : date à aujourd'hui, commentaire
  vide, « Demande » pour l'action du contact, « Réponse » pour l'action
  de la photographe.
- Le pré-remplissage reste inchangé partout ailleurs : l'écran
  « Modifier un événement » affiche toujours les valeurs stockées de
  l'événement, le ré-affichage après erreur conserve les valeurs
  saisies.
- La méthode `SuiviRepository.dernier_evenement_personne`, qui ne
  servait qu'à ce pré-remplissage, est retirée.

## Capabilities

### New Capabilities

*(aucune)*

### Modified Capabilities

- `saisie-suivi` : l'exigence « Pré-remplissage du formulaire pour une
  personne existante » disparaît — les champs canal, provenance et
  canal de réponse ne sont plus repris du dernier événement de la
  personne et démarrent sur les valeurs obligatoires « non définies ».

## Impact

- `src/kpi/web/routes.py` : suppression du bloc de pré-remplissage
  contextuel dans `page_saisie` (méthode
  `dernier_evenement_personne` et repli associés).
- `src/kpi/bdd/modeles.py` : retrait de la méthode devenue morte
  `SuiviRepository.dernier_evenement_personne`.
- `tests/test_web.py` : le test du pré-remplissage
  (`test_pre_remplissage_depuis_dernier_evenement`) est réécrit pour
  vérifier les valeurs « non définies ».
- `tests/test_bdd.py` : retrait des tests de
  `dernier_evenement_personne`.
- Documentation utilisateur (`saisie-suivi.md`) à ajuster.
