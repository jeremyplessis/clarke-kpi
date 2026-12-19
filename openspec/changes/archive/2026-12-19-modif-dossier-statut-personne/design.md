# Design

## Contexte

La macro `champ_select` (définie dans chaque gabarit de formulaire)
insère une option vide « — » quand aucun défaut ne lui est passé. Sur
le formulaire « + Dossier », le statut reçoit déjà
`defauts.statut_contact` (statut obligatoire « prospect », résolu par
identité 117) : l'option « — » y a disparu (US 133). Sur la
modification d'un dossier, le défaut n'est pas passé : l'option « — »
subsiste, avec la sémantique « ne pas toucher au statut stocké ».

## Décisions

1. **Passer le défaut à la macro** dans
   `src/clarke_kpi/web/gabarits/modifier_dossier.html` :
   `champ_select('statut_contact', 'Statut', referentiels.statut_contact,
   valeurs.statut_contact, defauts.statut_contact)`. L'option « — »
   disparaît ; aucune modification de la macro elle-même (elle reste
   partagée et son comportement « pas de défaut ⇒ option vide » reste
   utilisable par d'éventuels futurs champs facultatifs).

2. **Défaut dans les valeurs pré-remplies** (`_valeurs_modification`
   dans `src/clarke_kpi/web/routes.py`) :
   `(_personne.statut or _defauts["statut_contact"]) if _personne else
   _defauts["statut_contact"]`. Le défaut est résolu par identité
   (`nom_obligatoire("statut_contact", "statut_prospect")`) : un
   renommage du statut « prospect » dans l'onglet Listes est suivi.
   Une valeur stockée prime toujours sur le défaut.

3. **Repli défensif étendu** : dans
   `enregistrer_modification` (routes.py), la passe de
   `_normaliser_defauts` inclut désormais `statut_contact`
   (`("prestation", "statut_contact")`) : un POST forgé avec un statut
   vide retombe sur « prospect » au lieu de signifier « ne pas toucher
   au statut ». Le commentaire de code expliquant l'exclusion du statut
   est retiré ; la docstring de `_normaliser_defauts` est mise à jour.
   Le statut transmis atteint ensuite `definir_statut` sans
   changement ; la règle « passage client définitif » (117), vérifiée
   après normalisation, s'applique à l'identique.

## Conséquences

- L'enregistrement du formulaire écrit toujours un statut explicite
  (plus jamais un « ne pas toucher ») : conforme au requirement
  « Enregistrement explicite de la valeur par défaut ».
- Aucun changement de schéma ni de référentiel.
- Les scénarios de `tests/test_web.py` qui s'attendaient à « — » sur la
  modification d'un dossier sont adaptés.
