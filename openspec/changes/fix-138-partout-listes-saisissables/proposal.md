# Proposal

## Why

Créer une nouvelle action, un canal, une provenance ou une prestation
oblige aujourd'hui à quitter le formulaire de saisie pour passer par
l'écran « Listes », puis à revenir saisir l'événement. Le champ
« Personne - Nom » prouve déjà le bon motif sur cet écran : une liste
de suggestions alimentée par la base, dans laquelle une valeur
inconnue se saisit librement et est créée à l'enregistrement.
Généraliser ce comportement aux six listes restantes fluidifie la
saisie et supprime un détour systématique.

## What Changes

- Les listes **Prestation** (formulaires « + Dossier » et modification
  d'un dossier), **Action du contact**, **Canal du contact**,
  **Provenance**, **Action de la photographe** et **Canal de réponse**
  (formulaires « + Dossier », événement — ajout, modification et
  ré-affichage après erreur) deviennent des listes **saisissables** :
  suggestions des valeurs actives du référentiel dans une liste
  déroulante, et saisie directe d'une valeur absente, sans passer par
  l'écran « Listes ».
- À l'enregistrement, une valeur saisie inconnue est **créée** dans le
  référentiel (active) et utilisée pour l'événement ou le dossier :
  la liste fermée des actions disparaît au profit de ce comportement
  (l'import Excel conserve le sien, inchangé).
- Une valeur saisie qui correspond, **sans tenir compte de la casse ni
  des accents**, à une valeur existante du référentiel est **réutilisée**
  sous son orthographe enregistrée : pas de quasi-doublon
  (« instagram » réutilise « Instagram »). Pour les prestations, le
  rapprochement s'applique au couple (nom, détail) après décomposition
  du libellé saisi (« Nom — Détail », 125).
- Une valeur saisie qui correspond à une valeur **retirée**
  (`actif = 0`) est **réactivée** (`actif = 1`) puis réutilisée —
  même logique que le ré-ajout manuel dans « Listes ».
- Les valeurs par défaut (133) sont conservées : champ vide à la
  soumission → valeur obligatoire du référentiel ; « Tout effacer »
  réaffiche toujours les défauts ; une valeur stockée prime en
  modification.
- Les nouvelles valeurs créées apparaissent immédiatement dans
  l'écran « Listes » (actives) et dans les suggestions des formulaires.

## Capabilities

### New Capabilities

(aucune — le comportement s'ajoute aux capabilities existantes)

### Modified Capabilities

- `saisie-suivi` : le requirement « Liste fermée pour le référentiel
  `action` à la saisie web » devient une saisie résolue par
  rapprochement normalisé, création ou réactivation ; ajout du
  comportement pour canaux et provenances.
- `contacts-dossiers` : le requirement « Déroulante unique des
  prestations sur les formulaires de dossier » couvre la saisie libre
  d'un libellé de couple inconnu.
- `valeurs-obligatoires` : le requirement « Valeur obligatoire unique
  sélectionnée par défaut dans les listes de saisie » s'applique aux
  listes saisissables (les défauts et l'absence d'option vide sont
  conservés).

## Impact

- `src/kpi/web/routes.py` : suppression de la validation « liste
  fermée » (`_verifier_actions_actives`), résolution des valeurs saisies
  à l'enregistrement (dossier, événement, modifications).
- `src/kpi/bdd/modeles.py` : `ReferentielRepository` gagne la
  résolution normalisée (rapprochement insensible à la casse et aux
  accents, réactivation des valeurs retirées, création sinon) pour les
  référentiels simples et les couples de prestation.
- Gabarits `saisie.html`, `nouveau_dossier.html`,
  `modifier_dossier.html` : `<select>` remplacés par champs texte +
  `<datalist>` (motif « Personne - Nom »), script « Tout effacer » et
  ré-affichage après erreur adaptés.
- Tests : `test_web.py` (soumission de valeurs inconnues, retirées,
  quasi-doublons, défauts préservés), `test_bdd.py` (résolution
  normalisée, réactivation).
- Documentation utilisateur (`saisie-suivi.md`,
  `consultation-kpi`/`gestion des listes`) et technique ;
  `CHANGELOG.md`.
