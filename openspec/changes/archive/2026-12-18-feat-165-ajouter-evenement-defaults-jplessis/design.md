# Design

## Context

`page_saisie` (`src/kpi/web/routes.py`) construit le formulaire
« Nouvel événement » en deux temps : `_valeurs_formulaire_vierges`
pose les valeurs obligatoires par défaut (133/142, résolues via
`_defauts_obligatoires`), puis un bloc de pré-remplissage contextuel
écrase `canal`, `provenance` et `canal2` avec les valeurs du dernier
événement de la personne (`SuiviRepository.dernier_evenement_personne`,
repli sur la valeur obligatoire si le champ est `NULL`). Le gabarit
`saisie.html` ne fait qu'afficher `valeurs` : aucun changement côté
gabarit.

Voir `proposal.md` — Why pour la motivation métier (US 165).

## Goals / Non-Goals

**Goals:**

- Le formulaire d'ajout démarre toujours sur les valeurs obligatoires
  « non définies » pour canal, provenance et canal de réponse.
- Retirer le code mort devenu inutile (`dernier_evenement_personne`).

**Non-Goals:**

- Ne touche ni à l'écran « Modifier un événement » (valeurs stockées),
  ni au ré-affichage après erreur (valeurs saisies), ni au repli
  défensif `_normaliser_defauts` (POST forgé).
- Aucun changement de schéma, de référentiel ou d'indicateur.

## Decisions

- **Supprimer le bloc de pré-remplissage dans `page_saisie`** plutôt
  que de le rendre conditionnel (paramètre, préférence) : la demande
  vire le comportement, pas sa configurabilité. La personne et la
  prestation, elles, continuent de voyager dans `_valeurs` côté
  serveur (portées par le dossier — inchangé).
- **Retirer `SuiviRepository.dernier_evenement_personne`** : elle ne
  sert plus nulle part après la suppression du bloc. Alternative
  écartée : la garder « au cas où » — le projet ne conserve pas de
  code mort. Ses tests (`tests/test_bdd.py`) partent avec elle.
- **Réécrire le test web existant** au lieu d'en ajouter un nouveau :
  `test_pre_remplissage_depuis_dernier_evenement` (tests/test_web.py)
  devient la vérification inverse — un dossier avec un dernier
  événement renseigné ouvre le formulaire sur les valeurs « non
  définies ».

## Risks / Trade-offs

- [Perte de confort de saisie pour les événements enchaînés] → assumé
  par la demande : les listes sont saisissables (142), la valeur est
  re-sélectionnable en deux clics ; l'hygiène des données prime.
- [Oubli d'une autre usage de `dernier_evenement_personne`] → vérifié
  par `grep` : plus aucune référence après suppression (routes.py
  ligne 1233 unique appelant).

## Migration Plan

Aucune migration : aucun changement de schéma ni de données. Le
déploiement est un simple redémarrage de l'application.
