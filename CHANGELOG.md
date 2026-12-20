# 📜 CHANGELOG - Clarke KPI

*Outil de saisie d'activité et de restitution des KPI pour entrepreneurs individuels*

Ce fichier retrace les évolutions du projet **Clarke KPI** de manière claire et accessible.
Chaque version est documentée avec ses principales fonctionnalités, corrections et améliorations.

---

## 🎉 **v1.3.0** *(20 décembre 2026)*

### ✨ Nouvelles fonctionnalités

- **Fusion de dossiers** : deux dossiers dupliqués (saisie en double) se regroupent désormais en un seul. Depuis l'écran du dossier à conserver (le **dossier cible**), le lien « **Fusionner** » de l'en-tête ouvre le choix du **dossier source** dans la liste des autres dossiers, une page de confirmation rappelle la fusion demandée, puis les personnes rattachées et les événements du source rejoignent le dossier cible et le dossier source est supprimé. Une personne déjà rattachée aux deux dossiers ne compte qu'une fois, et le contact principal de la cible est conservé.
  *Dans l'écran d'un dossier, lien « Fusionner » à côté de la corbeille 🗑️ ; la fusion est définitive, mais aucun événement n'est perdu : seul le rattachement change*
  *Dans `src/clarke_kpi/bdd/modeles.py` (`DossierRepository.fusionner()`), `src/clarke_kpi/web/routes.py` (`GET/POST /dossier/{id}/fusionner`), `src/clarke_kpi/web/gabarits/` (`fusion_dossier.html` nouveau, `dossier_detail.html`, `base.html`), `tests/test_bdd.py`, `tests/test_web.py`, `documentation/technique/architecture.md`, `documentation/utilisateur/saisie-suivi.md`*

#### :file_folder: Fichiers impactés

- `src/clarke_kpi/bdd/modeles.py`
- `src/clarke_kpi/web/routes.py`, `src/clarke_kpi/web/gabarits/` (`fusion_dossier.html` nouveau, `dossier_detail.html`, `base.html`)
- `tests/test_bdd.py`, `tests/test_web.py`
- `documentation/technique/architecture.md`, `documentation/utilisateur/saisie-suivi.md`, `documentation/utilisateur/README.md`
- `openspec/specs/fusion-dossiers/spec.md`, `openspec/changes/archive/2026-12-20-us-177-fusion-dossier/`

#### :ticket: US concernées

- us-177

- **Rattachement de plusieurs personnes à un dossier** : un dossier peut désormais concerner plusieurs personnes (couple, famille), l'une d'elles étant le contact principal — son nom (à défaut téléphone, email, Instagram) apparaît sur la carte du dossier. Les personnes se gèrent depuis l'écran du dossier : lien « Ajouter une personne », 🗑️ pour détacher, ⭐ pour désigner le contact principal, clic sur la ligne pour modifier la fiche. La modification d'un dossier ne porte plus que la prestation. *Table `dossier_personne` (migration idempotente au démarrage, sauvegarde préalable)*
  *Dans l'écran d'un dossier, section « Personnes du dossier » ; les filtres de personnes (nom, téléphone, email, statut) portent sur toutes les personnes rattachées*
  *Dans `src/clarke_kpi/bdd/connexion.py` (table `dossier_personne`), `src/clarke_kpi/bdd/modeles.py`, `src/clarke_kpi/web/routes.py`, `src/clarke_kpi/web/gabarits/` (`dossier_detail.html`, `formulaire_personne_dossier.html`, `confirmation_detachement_personne.html`, `base.html`, `modifier_dossier.html`), `tests/test_bdd.py`, `tests/test_web.py`, `documentation/technique/architecture.md`, `documentation/utilisateur/saisie-suivi.md`*

- **Modification de la gestion des personnes** : chaque personne peut désormais porter plusieurs numéros de téléphone, plusieurs adresses email et plusieurs comptes Instagram 📇
  *Dans « + Dossier » et « ✏️ Modifier un dossier », les coordonnées se gèrent en lignes : le bouton « + » à droite du libellé (« Téléphone », « Email », « Instagram ») ajoute une ligne, l'icône 🗑️ à gauche supprime celle-ci, et la modification se fait directement dans la zone de saisie. Pour une personne connue, toutes ses coordonnées remontent automatiquement, une par ligne. Une coordonnée (numéro, email ou compte Instagram) ne peut être portée que par une seule personne : le dédoublonnage reste fiable, et une coordonnée déjà prise est refusée avec un message nommant la ligne en cause. Une personne doit posséder au moins une coordonnée pour être créée — et ne peut plus s'en retrouver dépourvue à la modification. Les filtres avancés « Téléphone » et « Email » de la liste des dossiers cherchent désormais parmi toutes les coordonnées de la personne. Au premier lancement qui suit la mise à jour, les téléphones et emails déjà enregistrés sont repris automatiquement (sauvegarde de la base créée avant la migration)*

#### :file_folder: Fichiers impactés

- `src/clarke_kpi/bdd/connexion.py` (nouvelles tables + migration), `src/clarke_kpi/bdd/modeles.py`
- `src/clarke_kpi/web/routes.py`, `src/clarke_kpi/web/gabarits/` (`_coordonnees.html` nouveau, `base.html`, `nouveau_dossier.html`, `modifier_dossier.html`, `dossier_detail.html`)
- `tests/test_bdd.py`, `tests/test_web.py`, `tests/test_sauvegarde_bdd.py`
- `documentation/technique/architecture.md`, `documentation/utilisateur/saisie-suivi.md`
- `openspec/specs/contacts-dossiers/spec.md`, `openspec/changes/archive/2026-12-20-feat-175-modif-gestion-personnes-jplessis/`

#### :ticket: US concernées

- us-175

## 🎉 **1.2.2** *(19 décembre 2026)*

### ✨ Nouvelles fonctionnalités

- **Tri alphabétique des listes** : Dans tous les formulaires (« +Dossier », « Modifier un dossier », « Ajouter / Modifier un événement »), les listes déroulantes (Statut, Prestation, Action du contact, Canal du contact, Provenance, Action de la photographe, Canal de réponse) sont désormais triées par ordre alphabétique 🔤
  *Le tri ignore la casse et les accents : « Échantillon » est rangé avec les « E… » et « Instagram » avec les « I… », quel que soit le mode de saisie d'origine. Les valeurs s'affichent toujours telles qu'enregistrées, et les prestations « Nom — Détails » sont triées par nom puis par détail*

#### :file_folder: Fichiers impactés

- `src/clarke_kpi/bdd/modeles.py`
- `tests/test_bdd.py`
- `documentation/utilisateur/saisie-suivi.md`
- `openspec/specs/tri-listes/spec.md`, `openspec/changes/archive/2026-12-19-feat-155-tri-listes-alphabetique-jplessis/`

#### :ticket: US concernées

- us-155

### 🐛 Corrections de bugs

- **Statut du dossier sans option vide** : Dans le formulaire « ✏️ Modifier un dossier », la liste « Statut » ne propose plus la valeur vide « — », absente de l'onglet « Listes » 🧹
  *La liste n'offre plus que les statuts existants (« prospect », « client ») : la valeur affichée existe toujours dans vos listes. Pour une personne sans statut enregistré, « prospect » est présélectionné — comme à la création d'un dossier — et une cliente garde toujours son statut « client », que le formulaire ne peut plus effacer par inadvertance. Le défaut suit vos renommages : si vous renommez « prospect » dans l'onglet « Listes », le formulaire présente automatiquement le nouveau nom*

#### :file_folder: Fichiers impactés

- `src/clarke_kpi/web/gabarits/modifier_dossier.html`, `src/clarke_kpi/web/routes.py`
- `tests/test_web.py`
- `documentation/technique/valeurs-obligatoires.md`, `documentation/utilisateur/saisie-suivi.md`
- `openspec/specs/valeurs-obligatoires/spec.md`, `openspec/changes/archive/2026-12-19-modif-dossier-statut-personne/`

#### :ticket: US concernées

- (aucune US : demande et branche sans numéro d'US)

- **Renommage de l'application en clarke-kpi** : L'application s'appelle désormais **Clarke KPI** 🏷️
  *Le paquet, la commande, le lanceur (`Clarke-KPI.command`), la base de données (`clarke-kpi.sqlite3`) et toutes les fenêtres de l'application portent le nouveau nom. Au premier lancement qui suit la mise à jour, votre base de données existante `kpi.sqlite3` est renommée automatiquement en `clarke-kpi.sqlite3` : aucune manipulation, aucune perte de données, aucun doublon. Le dépôt GitHub devient `clarke-kpi` (redirection automatique de l'ancienne adresse)*

#### :file_folder: Fichiers impactés

- `Clarke-KPI.command` (ex `KPI.command`)
- `pyproject.toml`, `uv.lock`, `.gitignore`
- `src/clarke_kpi/` (ex `src/kpi/`), en particulier `bdd/connexion.py` (migration de la base), `web/routes.py` et les gabarits (libellés « Clarke KPI »)
- `outils/import_initial.py`, `outils/rattacher_dossiers.py`
- `tests/` (`test_lanceur.py`, `test_bdd.py`, `test_web.py`, `test_version.py`…)
- `README.md`, `AGENTS.md`
- `documentation/technique/`, `documentation/utilisateur/`, `documentation/html/`

#### :ticket: US concernées

- us-137

---

## 🎉 **1.2.1** *(18 décembre 2026)*

### ✨ Nouvelles fonctionnalités

- **État du dossier** : Sur l'écran « Dossiers », l'indicateur d'état de chaque dossier affiche désormais la dernière « Action du contact » enregistrée — Demande, Réponse, Relance, RDV… — telle qu'elle figure dans vos listes 📇
  *Les actions purement côté photographe (Devis, Lien de réservation…) ne changent plus l'état affiché : un événement sans action du contact est ignoré, l'état reste la dernière action réelle du contact. Un dossier dont aucun événement ne porte d'action du contact affiche « Demande », et un dossier fermé garde toujours son motif (Refus, Confirmation, Ghost). Le filtre avancé « État » retrouve les dossiers avec ces nouvelles valeurs, sur la liste comme sur la fiche d'un dossier*

- **Valeurs non définies à l'ajout d'événement** : Dans l'écran « Ajouter un événement », les listes « Canal du contact », « Provenance » et « Canal de réponse » démarrent désormais toujours sur leurs valeurs « canal non défini » / « provenance non définie », comme lors de la création du premier événement d'un dossier 🔎
  *Fin de la reprise automatique des valeurs du dernier événement de la personne, qui pouvaient dater d'un autre dossier et être enregistrées sans y faire attention : chaque événement démarre sur une base saine et son canal, sa provenance et son canal de réponse se choisissent consciemment. La correction d'un événement existant affiche toujours ses valeurs enregistrées, et les autres valeurs par défaut ne changent pas — date du jour, action du contact « Demande », action de la photographe « Réponse »*

---

## 🎉 **1.2.0** *(18 décembre 2026)*

### ✨ Nouveautés

- **Connecteur Google Analytics 4** : Un onglet « GA4 » dans l'application récupère les visiteurs, les canaux d'arrivée et les requêtes de recherche de votre site directement depuis Google Analytics, sur la période de votre choix 📊
  *Après une préparation faite une seule fois — création d'un compte de service Google et de sa clé `ga4-credentials.json` à la racine du projet, guide pas à pas dans la documentation technique —, saisissez le Property ID de la propriété GA4 puis le premier et le dernier mois à relever : chaque mois déjà présent dans la base est remplacé, jamais dupliqué, et les relevés importés du classeur Excel restent distincts (origine « api » contre « manuel »). Les erreurs sont expliquées en clair : clé manquante ou invalide, ID de mesure « G-… » du flux confondu avec le Property ID (le nombre), propriété inaccessible. Un site sans moteur de recherche interne suivi ne remonte aucune requête — les termes vides renvoyés par l'API dans ce cas sont ignorés — et les tables `ga_visiteurs`, `ga_canaux` et `ga_requetes` de la base se remplissent automatiquement, prêtes pour les indicateurs reportés à venir (étape 7 de la feuille de route)*

---

## 🎉 **1.1.1** *(13 décembre 2026)*

### 🐛 Corrections de bugs

- **Retrait de la saisie directe dans toutes les listes** : Les listes Prestation, Action du contact, Canal du contact, Provenance, Action de la photographe et Canal de réponse redeviennent des listes déroulantes fermées : une valeur absente est refusée à l'enregistrement, avec un message qui invite à choisir dans la liste ou à passer par l'écran « Listes » 🔒
  *Comme avant la version 1.1.0, une valeur inconnue n'est plus créée au vol depuis un formulaire, une valeur retirée de la page « Listes » n'est plus réactivée par une saisie, et le couple « Nom — Détail » d'une prestation ne se crée plus que depuis l'écran « Listes ». Le champ « Personne - Nom » garde son comportement (reconnaissance d'une personne connue, création d'une nouvelle fiche), l'import du classeur Excel continue de créer les valeurs inconnues, et les évolutions conservées de la version 1.1.0 restent en place : valeurs obligatoires sélectionnées d'office (133) et listes d'actions du contact et de la photographe séparées (142)*

---

## 🎉 **1.1.0** *(10 décembre 2026)*

### ✨ Nouveautés

- **Valeurs obligatoires par défaut dans les listes de saisie** : Les listes des formulaires de dossier et d'événement présentent leur valeur obligatoire sélectionnée d'office, à la place du tiret « — » qui disparaît ✨
  *Prestation « prestation non définie », canaux « canal non défini », provenance « provenance non définie » : enregistrez sans y toucher, l'absence de renseignement est déjà la bonne valeur. L'action du contact présente « Demande » et l'action de la photographe « Réponse » par défaut, et le statut d'un nouveau dossier présente « prospect » d'office. « Tout effacer » réinitialise les listes à ces valeurs. Dans les tableaux KPI, les événements sans canal sont regroupés avec ceux portant « canal non défini » (plus d'étiquette « (vide) »). À la première ouverture de la base, les anciennes valeurs « non définie » / « non défini » sont renommées automatiquement et l'ancien tiret « - » des actions est fusionné vers la valeur obligatoire de sa colonne (« Demande » ou « Réponse », voir la séparation des listes d'actions ci-dessous) ; un renommage que vous avez fait vous-même reste en place. Enfin, corriger une prestation vers un couple déjà existant — par exemple en vidant la zone Détail — fusionne ses dossiers et événements au lieu d'être refusé*

- **Modification d'un événement par clic sur la ligne** : Sur l'écran d'un dossier, un simple clic n'importe où sur la ligne d'un événement ouvre son formulaire de correction — le bouton « Modifier » en toutes lettres disparaît 🖱️
  *La ligne se surligne au survol (et au passage au clavier, touche Tab) pour signaler qu'elle est cliquable ; la touche Entrée ouvre aussi la correction, et « Fermer » ramène à l'écran du dossier comme avant. La suppression d'un événement se fait désormais par une icône 🗑️ au début de la ligne — même pastille jaune au survol que la corbeille d'un dossier — qui ouvre la confirmation habituelle, sans jamais déclencher la modification*

- **Interdire la suppression du dernier événement d'un dossier** : un dossier conserve toujours au moins un événement, gage d'une trace complète de la relation 🔒
  *Si vous ouvrez la confirmation de suppression du seul événement d'un dossier, la page n'offre plus de bouton « Oui, supprimer » : elle explique la règle et vous ramène aux événements du dossier. Une demande de suppression forgée (hors interface) est elle aussi refusée, avec un bandeau d'erreur explicite sur l'écran du dossier. La suppression redevient possible dès qu'un second événement existe, et les événements sans dossier restent supprimables ; pour effacer toute la trace d'une relation, supprimez le dossier entier depuis son écran*

- **Valeurs obligatoires des listes déroulantes** : Les valeurs indispensables au bon fonctionnement de l'application — « client », « prospect » et la valeur obligatoire de chaque liste (« prestation non définie », « Demande », « Réponse », « canal non défini », « provenance non définie ») — sont désormais garanties présentes à tout moment 🔒
  *Elles sont créées automatiquement à l'ouverture de la base (même toute neuve) et réactivées si elles avaient été retirées. Sur la page « Listes », elles portent un badge « obligatoire » et leur bouton « Retirer » est grisé : impossible de les supprimer, même quand aucun événement ne les utilise. Vous pouvez toujours les renommer — les indicateurs, le passage client définitif et les étiquettes colorées des cartes continuent de fonctionner avec le nouveau nom*

- **Documentation et CHANGELOG en HTML local** : Les liens « changements » et « documentation » de l'en-tête ouvrent désormais des pages HTML joliment mises en forme, servies par l'application elle-même — plus besoin de GitHub ni de connexion internet 📄
  *Chaque page reprend la charte graphique (couleurs, motif papier millimétré, polices Fraunces et Red Hat Display embarquées), les schémas des guides se dessinent en vrais diagrammes et la navigation entre documents fonctionne hors ligne, dans un nouvel onglet comme avant. Toute la documentation du projet — README, guides utilisateur et technique, CHANGELOG — est doublée en pages HTML générées automatiquement à chaque évolution du logiciel*

- **Surlignage des boutons modifier et supprimer au survol** : Les icônes ✏️ et 🗑️ d'un dossier se surlignent désormais nettement quand vous les survolez 🎨
  *Sur chaque carte de la liste des dossiers comme dans l'écran d'un dossier, l'icône s'agrandit légèrement et prend une pastille de couleur de la charte graphique — jaune pour la suppression, bleu pour la modification — identique au passage au clavier (touche Tab). Le lien principal de la carte, son liseré de statut et ses badges ne changent pas : le surlignage appartient au seul bouton visé, et tout revient à l'état initial dès que le pointeur s'éloigne*

- **Sauvegarde horodatée de la base de données** : Avant chaque modification automatique de votre base — mise à jour du schéma ou correction de données au lancement — une copie horodatée est créée à côté du fichier `kpi.sqlite3` 💾
  *Une seule photo par lancement, prise juste avant la première modification : elle reflète l'état de vos données avant la mise à jour, même si l'application enchaîne plusieurs corrections d'un coup. Au maximum 7 copies sont conservées — au-delà, la plus ancienne est supprimée automatiquement — et rien n'apparaît quand la base est déjà à jour. Chaque sauvegarde est une base complète et autonome : pour revenir en arrière, remplacez `kpi.sqlite3` par la copie choisie, application fermée (le guide « Sauvegardes automatiques » de la documentation explique la manipulation pas à pas)*

- **Couleur des demandes distincte de l'étiquette client** : Les dossiers en cours — les demandes — s'affichent désormais en nuances de vert de la charte graphique, différents de l'étiquette « client » 🎨
  *Les cartes des demandes de la liste et le liseré de l'en-tête d'un dossier adoptent un fond vert clair et un liseré vert foncé, tandis que l'étiquette « client » conserve ses nuances de vert clair d'origine : elle ressort maintenant d'un coup d'œil sur les demandes, ce qui améliore la lisibilité de l'écran. Les autres statuts (sans mouvement, candidat au ghosting, ghosté, fermé) ne changent pas*

- **Lien vers la documentation utilisateurice dans l'en-tête** : Chaque page de l'application gagne un lien « documentation » à côté du lien « changements », en haut de l'écran 📚
  *Un clic ouvre la table des matières de la documentation utilisateur (guides de saisie du suivi et de consultation des KPI) dans un nouvel onglet, sans quitter l'application. Le lien pointe vers la version publiée en ligne de la documentation, toujours à jour avec le logiciel, et reste discret dans l'en-tête, héritant du style du lien « changements »*

- **Modification des informations d'un dossier** : Une icône ✏️ — à côté de la corbeille 🗑️ dans l'écran d'un dossier et sur chaque carte de la liste — permet de corriger les informations d'un dossier sans toucher à ses événements ✏️
  *Le formulaire se pré-remplit avec les valeurs actuelles en deux blocs — Personne (téléphone, email, statut ; le nom est figé, un dossier ne change pas de personne) et Prestation (nom, détail ; un nom ou un détail absent des listes est créé automatiquement). Un téléphone déjà porté par un autre contact est refusé, et une cliente ne peut pas redevenir « prospect » (définitif 🟢). « Enregistrer » comme « Annuler » ramènent d'où vous venez : l'écran du dossier, ou la liste des dossiers si le formulaire a été ouvert par l'icône ✏️ d'une carte — avec le bandeau « Dossier modifié. » à l'enregistrement, même après un enregistrement refusé*

- **Navigation entre les pages de dossiers** : La barre de pagination de la liste des dossiers apparaît désormais en haut **et** en bas de la liste, avec des boutons fléchés dans l'esprit d'un lecteur multimédia 🎬
  *Plus besoin de faire défiler toute la liste pour changer de page : les boutons « première page », « page précédente », « page suivante » et « dernière page » sont toujours visibles — grisés et inactifs quand ils n'auraient pas d'effet — et conservent les filtres actifs. Une infobulle rappelle le rôle de chaque bouton, et la barre disparaît quand la liste tient sur une seule page*

- **Remontée automatique des informations d'une personne connue** : Dans le formulaire « + Dossier », dès que le nom saisi correspond à une personne connue — même sans les majuscules ni les accents — son téléphone, son email et son statut (prospect ou client) remontent automatiquement à l'écran 🔄
  *Les champs restent modifiables : un téléphone ou un email corrigé met à jour la fiche du contact à l'enregistrement, un champ laissé vide ne change rien, et un téléphone déjà porté par un autre contact est refusé avec un message clair. Auparavant, les coordonnées saisies pour une personne existante étaient ignorées en silence : elles sont désormais prises en compte*

- **Cycle de vie prospect → client automatique** : Dès qu'un dossier aboutit à une prestation — fermé avec une action photographe « Confirmation » ou « Paiement » — la personne passe toute seule en statut « client » 🟢
  *Plus besoin d'y penser : l'étiquette passe du jaune 🟡 au vert 🟢, la date de passage client est inscrite (celle de la fermeture du dossier) et le changement est définitif — un événement ultérieur saisi « prospect » ou la réouverture du dossier ne reviennent pas dessus. L'action photographe « Paiement » ferme désormais aussi le dossier, comme « Confirmation ». Vos données existantes sont reprises au lancement : les dossiers déjà payés ou confirmés encore ouverts sont fermés et leurs personnes deviennent clientes. En revanche, un refus ou un ghost sans paiement ni confirmation ne transforme personne en client*

- **Suppression d'un dossier** : Une icône corbeille 🗑️ sur chaque carte de la liste (et dans l'écran du dossier, à droite du nom) permet de supprimer un dossier créé par erreur
  *Une page de confirmation rappelle la personne, la prestation et le nombre d'événements concernés avant toute suppression. Le dossier et ses événements disparaissent définitivement, mais la personne reste dans vos contacts. Le lien « Non » vous ramène d'où vous venez : la liste ou le dossier*

- **Onglet « Dossiers »** : L'onglet principal de l'application, anciennement « Evénements », s'appelle désormais « Dossiers » 🏷️
  *Un libellé fidèle au contenu de la page : la liste de vos dossiers de suivi. Rien d'autre ne change — mêmes adresses, mêmes favoris*

- **Code couleur des dossiers** : Chaque carte de la liste porte un liseré de couleur qui révèle d'un coup d'œil où elle en est, dans la palette de la charte graphique 🎨
  *Vert clair = en cours 🟢, bleu = sans mouvement 🔵, jaune = candidat au ghosting ou ghosté 🟡, gris discret = fermé (Confirmation ou Refus) ⚪. L'écran d'un dossier reprend le même liseré dans son en-tête*

- **Étiquettes colorées pour le type de contact** : Le statut « prospect » ou « client » s'affiche désormais en étiquette visible, dans la couleur de la charte graphique 🏷️
  *Dans la liste des dossiers comme dans l'écran d'un dossier : vert pour un client 🟢, jaune pour un prospect à transformer 🟡, gris « statut inconnu » si aucun statut n'a encore été saisi. Un seul regard suffit pour repérer qui reste à convertir*

- **Dossiers de suivi** : Les événements d'une même demande sont désormais regroupés dans un « dossier », du premier contact jusqu'au refus ou à la confirmation 📇
  *Chaque dossier a son écran dédié : coordonnées de la personne, état, événements dans l'ordre de saisie, et bouton « Ghost » pour classer un contact injoignable. Un nouvel événement ajouté à un dossier fermé le réouvre automatiquement*

- **Coordonnées des contacts** : Le téléphone et l'email sont mémorisés pour chaque personne 👥
  *Un numéro déjà connu refuse la création d'un doublon, avec un message clair. L'historique importé du classeur est rattaché aux dossiers automatiquement au premier lancement*

- **Écran « Evénements » repensé** : Les dossiers s'affichent en cartes groupées par date, avec pagination et filtres avancés (action, canal, provenance, photographe, commentaire, état) 🌐
  *Cliquer sur une carte ouvre l'écran du dossier ; les filtres secondaires se déploient via « Filtres avancés »*

- **Nouveau dossier en un seul formulaire** : Le bouton « + Dossier » crée la personne, la prestation et le premier événement d'un seul geste 🆕
  *Une personne existante est reconnue par son nom ou son téléphone ; une prestation inédite peut être créée au passage*

- **Alertes d'inactivité** : Un bandeau en tête de l'écran « Evénements » signale les dossiers au repos ⏰
  *« Sans mouvement » après 7 jours sans événement, « candidat au ghosting » après 30 jours. Chaque alerte ouvre en un clic la liste des dossiers concernée, et les deux délais sont paramétrables depuis l'écran « Listes »*

### 🐛 Corrections de bugs

- **Séparation des listes d'actions contact et photographe** : La liste unique « Actions (contact et photographe) » devient deux listes indépendantes — « Actions du contact » avec « Demande » obligatoire, « Actions de la photographe » avec « Réponse » — chacune présélectionnée d'office dans les formulaires 🎯
  *Chaque colonne du suivi choisit dans sa propre liste : une même valeur (ex. « Devis ») peut exister dans les deux et être retirée de l'une sans toucher l'autre. « Demande » et « Réponse » sont garanties présentes et actives (badge « obligatoire », bouton « Retirer » grisé sur la page « Listes ») ; « Tout effacer » les restaure dans les formulaires. À la première ouverture de la base, chaque valeur rejoint la liste de la colonne où vos événements l'utilisent — les deux si aucun —, l'ancienne valeur « action non définie » devient « Demande », le tiret « - » fusionne vers « Demande » ou « Réponse » selon sa colonne et un éventuel doublon « Demande » est fondu. Dans les indicateurs, vos événements passés portant « action non définie » en action du contact comptent désormais comme des demandes ; une « Réponse » de la photographe n'entre dans aucun comptage*

- **Décomposition du nom et du détail d'une prestation** : La page « Listes » remplace les sections « Noms de prestation » et « Détails de prestation » par une seule section « Prestations », et les formulaires de dossier proposent une seule déroulante 📋
  *Chaque ligne de la section affiche le nom, le détail (« non défini » quand il n'y en a pas), le nombre d'événements et de dossiers qui l'utilisent, et une icône ✏️ — surlignée au survol, à côté du bouton « Retirer » — qui ouvre un écran de correction du nom et du détail, pour cette ligne seulement : les autres prestations qui portent le même nom ou le même détail ne changent pas. Un nom ou un détail contenant « — » est refusé ; une correction vers une prestation déjà existante fusionne ses usages (dossiers et événements) au lieu d'être refusée ; le bouton « Retirer » est grisé si la prestation est utilisée ou obligatoire ; l'ajout se fait en deux champs — nom requis, détail optionnel —, et une prestation retirée est réactivée plutôt que doublée. Les formulaires « + Dossier » et de modification affichent chaque prestation « Nom — Détails » (ou « Nom » seul sans détail) dans une déroulante unique. Le léger zoom des icônes ✏️ et 🗑️ de l'en-tête d'un dossier est par ailleurs rétabli*

- **Événement : retrait des champs personne et prestation** : L'écran d'ajout ou de modification d'un événement ne demande plus la personne, le téléphone, l'email ni la prestation : ces informations sont portées par le dossier 🗂️
  *Le formulaire se réduit à la date et au parcours (action, canal, provenance, réponse de la photographe, commentaire). L'ajout d'un événement n'est possible que depuis l'écran d'un dossier, et l'événement enregistré porte automatiquement la personne et la prestation de ce dossier ; la correction ne peut plus les changer par erreur — pour cela, corrigez le dossier avec l'icône ✏️. « Tout effacer » vide toujours les six champs du parcours sans quitter l'écran, et la personne, les coordonnées et la prestation se gèrent toujours sur les formulaires « + Dossier » et modification de dossier*

- **Retour contextuel du refus de suppression d'un événement** : Le lien « Non » de la page de confirmation de suppression d'un événement ramène désormais à la liste des événements du dossier, d'où la suppression avait été ouverte 🧭
  *Auparavant il ramenait à la liste des dossiers, perdant le fil du dossier consulté. Le libellé du lien indique désormais sa destination — « Non, revenir aux événements du dossier » — ; si l'événement n'est rattaché à aucun dossier, le refus revient à la liste des dossiers comme avant*

- **Tout effacer de l'écran Événement** : Le bouton « Tout effacer » du formulaire d'événement vide désormais les champs sans quitter l'écran 🧹
  *D'un clic, les champs « Action du contact », « Canal du contact », « Provenance », « Action de la photographe », « Canal de réponse » et « Commentaire » se vident, à l'ajout comme en modification. Auparavant le lien ramenait à la liste des événements (à l'ajout depuis un dossier) ou à la liste des dossiers (en modification), perdant le fil sans prévenir. La date, la personne, le téléphone, l'email, la prestation et le détail restent en place, le rattachement au dossier est conservé, et le lien « Fermer » ramène toujours d'où vous venez*

- **Retour à la liste des événements depuis la modification d'un événement** : Le lien « Fermer » du formulaire de correction d'un événement ramène désormais à la liste des événements du dossier, d'où la correction avait été ouverte 🧭
  *Auparavant il ramenait à la liste des dossiers, perdant le fil du dossier consulté. Le lien « Tout effacer » suit le même retour, qui est conservé après un enregistrement refusé ; si l'événement n'est rattaché à aucun dossier, l'abandon revient à la liste des dossiers comme avant*

- **Retrait du dossier du formulaire d'événement** : Le formulaire d'ajout ou de correction d'un événement n'affiche plus la liste déroulante « Dossier » 📇
  *Un événement est déjà lié au dossier qui le contient : cette information ne se choisit plus et ne peut plus être changée par erreur. Depuis l'écran d'un dossier, le nouvel événement rejoint son dossier automatiquement — même pour une demande — ; depuis la liste, une demande ou une réservation ouvre un dossier et les autres actions complètent le dossier en cours. La correction d'un événement ne déplace jamais son rattachement*

- **Formulaire en pleine largeur** : l'écran d'ajout ou de modification d'un événement occupe désormais toute la largeur de la fenêtre 🌐
  *Auparavant le formulaire restait coincé dans une colonne étroite sur le côté de l'écran, héritage de l'ancienne présentation en deux colonnes. Les champs s'affichent maintenant côte à côte sur plusieurs colonnes : la date à côté de la personne, les listes déroulantes alignées — plus de place pour tout lire et corriger confortablement*

- **Liseré de l'en-tête d'un dossier** : Le filet de couleur signalant un dossier « sans mouvement » ou « candidat au ghosting » s'affiche désormais dans l'écran du dossier 🐞
  *Auparavant il n'apparaissait jamais : le signal d'inactivité n'était pas calculé sur cet écran*

- **Alertes sans doublon** : Un dossier silencieux depuis plus de 30 jours ne compte plus dans les « sans mouvement » 🐞
  *Il n'apparaît que comme « candidat au ghosting » : les deux alertes sont désormais disjointes — dans le bandeau, les listes filtrées et la surbrillance des cartes*

- **Visibilité des filtres avancés** : Lancer la recherche avec « Filtrer » ne referme plus la zone des filtres avancés 🎯
  *La zone dépliée reste visible après « Filtrer » — et reste refermée si elle l'était — ; elle s'ouvre d'elle-même dès qu'au moins un filtre avancé est actif, et la refermer efface toutes les valeurs saisies dans ces filtres (la recherche « Personne » est conservée)*

- **Version rapportée par pip et uv** : le numéro de version affiché par `pip show kpi` ou `uv pip list` correspond désormais à la version réelle de l'application (ex. `1.0.0.post23`), dérivée des tags git 🏷️
  *Auparavant il affichait « 0.0.0 », sans lien avec la version présentée dans l'en-tête de l'application. La version affichée à l'écran reste inchangée, et les deux sources sont désormais toujours cohérentes*

### 📚 Documentation

- **Guides mis à jour** : le guide « Saisie du suivi » (dossiers, remontée automatique des informations d'une personne connue, onglet « Dossiers », code couleur des statuts — demandes en vert, distinctes de l'étiquette « client » —, alertes, étiquettes prospect/client, suppression d'un dossier, navigation entre les pages, visibilité des filtres avancés, formulaire d'événement sans champ dossier, retour de « Fermer » vers la liste des événements, « Tout effacer » qui vide les champs sans quitter le formulaire, refus de la suppression d'un événement ramenant à la liste des événements de son dossier, formulaire d'événement réduit à la date et au parcours — personne et prestation portées par le dossier —, surlignage au survol des icônes supprimer et modifier, section « Prestations » de la page « Listes » — nom et détail décomposés, correction par écran dédié, ajout en deux champs —, déroulante unique de prestation des formulaires de dossier) et la documentation technique (architecture, remontée automatique, fermeture des dossiers, rattachement des événements hors formulaire, paramètres, paginateur de la liste des dossiers, retour contextuel de l'abandon du formulaire d'événement, effacement local de « Tout effacer », formulaire d'événement réduit, détail « non défini » des prestations dans les valeurs obligatoires) 📖

- **Versionnement du package** : nouvelle fiche technique « Versionnement du package » expliquant comment la version est dérivée des tags git jusqu'à l'affichage dans l'interface 📖
  *À destination des personnes qui maintiennent l'application : schémas de version, chaîne de résolution et piège du tiret à éviter*

- **Conformité RFC 2119 des spécifications** : les 15 spécifications OpenSpec passent désormais la validation stricte — chaque exigence porte le mot-clé MUST et tient en une phrase, le détail étant déplacé dans des scénarios WHEN/THEN 📖
  *127 avertissements résorbés sans aucun changement de comportement : les 119 exigences sont conservées, 40 nouveaux scénarios reprennent mot pour mot le détail retiré des descriptions, et aucune information n'est perdue*

---

## 🎉 **1.0.0** *(05 décembre 2026)*

### 🎊 Première version majeure !

Après de nombreuses versions d'affinage, **KPI** atteint la version **1.0.0** : l'application est désormais considérée comme stable et complète pour le suivi de votre activité au quotidien. Cette version consolide la saisie, les indicateurs, le lancement et la documentation.

### ✨ Nouveautés

- **Hygiène de la saisie du suivi** : Quatre améliorations pour des données plus fiables et des KPI plus justes 🌐
  - **Liste fermée des actions** : Les actions du contact et de la photographe se choisissent uniquement dans la liste déroulante ; une valeur inconnue est refusée avec un message clair (l'import Excel conserve la création automatique des valeurs historiques) 🚫
  - **Pré-remplissage intelligent** : Quand vous enchaînez une nouvelle ligne pour la même personne, le statut, la prestation, le détail, le canal et la provenance de son dernier événement sont pré-remplis automatiquement 📋
  - **Fin des doublons de personnes** : « justine têtu » et « Justine Têtu » sont reconnus comme la même personne (casse, accents et espaces ignorés) ; aucun doublon n'est créé et un message vous informe de la réutilisation 👥
  - **Calculs KPI accélérés** : Des index sur les colonnes de filtre de la table de suivi rendent les indicateurs plus rapides 🚀

- **Retrait des valeurs de listes protégé** : Une valeur de liste déroulante utilisée par au moins un événement ne peut plus être retirée 🛡️
  *Sur l'écran « Listes », le bouton « Retirer » est désactivé pour ces valeurs, avec une infobulle explicative. Si le retrait est tenté malgré tout, un bandeau rouge indique combien d'événements utilisent encore la valeur. Les valeurs non utilisées restent retirables normalement*

### 🛠️ Améliorations

- **Installation automatique de uv** : Le lanceur installe tout seul l'outil uv s'il manque sur votre Mac, sans aucune manipulation 🔧
  *La première fois, `KPI.command` télécharge et installe uv (quelques secondes), puis prépare l'application. Si la connexion est coupée, un message vous indique qu'un simple relancement une fois en ligne suffira*
- **Environnement préparé plus vite** : L'installation initiale de l'application est nettement plus rapide grâce à uv 🚀

### 🐛 Corrections de bugs

- **Déplacer le dossier ne casse plus le lancement** : Vous pouvez désormais déplacer ou renommer le dossier du projet, `KPI.command` continue de fonctionner 🍎
  *Auparavant, le déplacement cassait le lancement (l'environnement interne pointait vers l'ancien emplacement) et il fallait reconstruire celui-ci à la main. Désormais, l'environnement est vérifié et réparé automatiquement à chaque lancement, en quelques secondes*

### 📚 Documentation

- **Documentation réorganisée en deux volets** : Le dossier `documentation/` est désormais structuré en `technique/` (pour les personnes qui développent ou maintiennent l'application) et `utilisateur/` (pour vous, au quotidien), chacun avec son propre sommaire 📂
  *Chaque guide porte un nom explicite (`saisie-suivi.md`, `consultation-kpi.md`…), les documents sont illustrés de schémas et le guide de saisie a été simplifié : plus besoin de copier de script, un double-clic sur `KPI.command` suffit. Le guide de consultation détaille désormais les 6 indicateurs, avec ce que chacun mesure concrètement*

- **Guide du lancement** : Nouvelle fiche technique « Lancement de l'application » expliquant le rôle de `KPI.command`, l'installation automatique de uv et les garde-fous (fonctionnement hors ligne, dossier déplacé) 📖
  *Le README décrit également la nouvelle mise en route simplifiée*

---

## 🎉 **0.0.13** *(30 novembre 2026)*

### 🛠️ Améliorations

- **Filtres de période par défaut sur toute la plage des données** : Quand vous ouvrez l'écran KPI sans choisir de période, les filtres couvrent désormais toutes vos données, du premier au dernier événement enregistré 🗓️
  *Auparavant, la période par défaut était limitée aux 12 derniers mois. Désormais, « Toutes les années » et « Tous les mois » sont sélectionnés d'office des deux côtés, et tous vos indicateurs reflètent l'intégralité de votre historique. Le lien « Effacer les filtres » retombe lui aussi sur cette vue complète*

### 🐛 Corrections de bugs

- **« Tous les mois » avec une année sélectionnée enfin correct** : Quand vous choisissez une année précise (ex. 2026) avec « Tous les mois » en début et en fin de période, tous les mois de l'année sont désormais affichés 🐞
  *Auparavant, seuls les mois présents aux bornes de vos données apparaissaient (ex. mois 2 à 5 manquants). Désormais, « Tous les mois » couvre bien janvier à décembre de l'année choisie, comme si vous aviez sélectionné « 1 » à « 12 »*

---

## 🎉 **0.0.12** *(29 novembre 2026)*

### ✨ Nouveautés

- **Nombre de conversions en camemberts** : Sur l'écran KPI, l'indicateur « Nombre de conversions » s'affiche désormais sous forme de camemberts (un par année) au lieu de barres empilées 📊
  *Chaque camembert montre la répartition des conversions par combinaison « statut — canal » (ex. « client — mail »), avec la même couleur par canal que les camemberts « RDV par canal ». La ligne « Tous » reste visible dans le tableau dépliable mais est exclue des camemberts. Passez la souris sur une part pour voir « statut — canal : nombre de conversions »*

- **Taux de conversion regroupé par année** : Sur l'écran KPI, l'indicateur « Taux de conversion » affiche désormais les taux regroupés par année, puis par statut (« Tous », « client », « prospect »), puis par canal 📅
  *Le taux se calcule sur la période choisie : confirmations de la période au numérateur, demandes non ghostées (ouverte ≤ fin de période, ayant reçu une réponse) au dénominateur — une demande payée compte quand même. Le graphique dédié affiche une barre par couple « Année - Statut » (hors « Tous »), ordonnée en pourcentage de 0 à 100 % ; seules les catégories dont le taux est non nul apparaissent, comme dans le tableau*

---

## 🎉 **0.0.11** *(29 novembre 2026)*

### ✨ Nouveautés

- **RDV par canal en camemberts** : Sur l'écran KPI, l'indicateur « RDV par canal » s'affiche désormais sous forme de camemberts (un par année) au lieu de barres groupées 📊
  *Chaque camembert montre la répartition des rendez-vous entre les canaux pour une année donnée, avec une couleur identique pour un même canal d'une année à l'autre. Passez la souris sur une part pour voir « canal : nombre de RDV »*

- **Nombre de conversions regroupé par année** : Sur l'écran KPI, l'indicateur « Nombre de conversions » affiche désormais les conversions regroupées par année, puis par statut (« Tous », « client », « prospect »), puis par canal 📅
  *Auparavant, les conversions de toutes les années étaient mélangées. Désormais, chaque année forme un bloc dépliable : en dépliant une année, on voit « Tous » (cumul par canal, sans valeur affichée) et les vrais statuts, et en dépliant un statut, le détail par canal. Le total de l'année n'est pas doublé par la ligne « Tous ». Le graphique en barres, lui, n'affiche que les vrais statuts pour éviter un total visuel doublé*

### 🛠️ Améliorations

- **Nombre de prospects en histogramme** : Le graphique de l'indicateur « Nombre de prospects » s'affiche désormais en barres 📊
  *Auparavant en courbe, l'histogramme facilite la comparaison mois par mois des valeurs discrètes. « Nombre de demandes » suit le même affichage, les totaux restent identiques*

- **Histogramme détaillé par canal** : Chaque barre mensuelle des indicateurs « Nombre de prospects » et « Nombre de demandes » est désormais empilée par canal 🎨
  *Auparavant, chaque barre affichait le total tous canaux confondus. Désormais, un segment coloré par canal (mail, instagram, formulaire de contact…) apparaît dans chaque barre, avec la légende et un tooltip « canal : valeur ». La hauteur totale de la barre reste identique à l'ancien total*

---

## 🎉 **0.0.10** *(28 novembre 2026)*

### ✨ Nouveautés

- **Taux de ghosting en histogramme jaune** : Sur l'écran KPI, le graphique du taux de ghosting s'affiche désormais en barres verticales jaunes (#DAB941) au lieu d'une courbe 🧮
  *L'histogramme facilite la comparaison directe entre les mois, et le jaune, couleur de la charte graphique, est identique à celle utilisée pour le taux sur la page de détail « Taux de ghosting — Détail mensuel ». L'axe vertical reste gradué de 0 à 100 %*

### 🐛 Corrections de bugs

- **Libellés de mois enfin corrects sur les graphiques** : Les étiquettes de l'axe horizontal affichaient « 2026/010 » ou « 2026/0101 » au lieu de « 2026/10 » et « 2026/11 » 🐞
  *Un enchaînement de remplacements de texte transformait le mois 10 en « 010 », 11 en « 0101 », 12 en « 0102 ». Les mois s'affichent désormais toujours sur deux chiffres (01 à 12), sur l'écran KPI comme sur la page de détail du taux de ghosting*

- **Filtres « Toutes les années » / « Tous les mois » enfin pris en compte** : Sur l'écran KPI, les sélectionner puis cliquer sur « Appliquer les filtres » affichait toute la plage de vos données 🐞
  *Auparavant, ce clic ramenait à la période par défaut des 12 derniers mois, comme si aucun filtre n'avait été choisi. Désormais, seuls un écran ouvert sans filtre ou le lien « Effacer les filtres » appliquent ces 12 derniers mois ; « Toutes les années » / « Tous les mois » couvrent bien du mois le plus ancien au mois le plus récent de votre suivi, et les indicateurs sont recalculés sur cette période complète*

- **Appliquer une période sans choisir d'indicateur enfin possible** : Sur l'écran KPI, changer la période (ex. 2025/01 → 2026/12) puis cliquer sur « Appliquer les filtres » recalcule les indicateurs miniatures sur cette période 🐞
  *Auparavant, le navigateur bloquait le clic avec « veuillez sélectionner un élément dans la liste » tant qu'aucun indicateur n'était choisi, empêchant de filtrer le tableau de bord seul. Désormais, laisser « — Choisir un indicateur — » affiche le tableau de bord recalculé sur la période demandée, et sélectionner un indicateur continue d'ouvrir sa page détaillée avec la même période*

---

## 🎉 **0.0.9** *(26 novembre 2026)*

### ✨ Nouveautés

- **Lien vers l'historique des changements** : Le mot « changements », affiché après le numéro de version dans l'en-tête (ex. « v0.0.8 - changements »), ouvre le fichier `CHANGELOG.md` de la branche en cours sur GitHub dans un nouvel onglet 🌐
  *Exemple : `https://github.com/jeremyplessis/kpi/blob/main/CHANGELOG.md`. Un clic suffit pour savoir ce qui a changé dans la version que vous utilisez, sans quitter l'application*

### 🛠️ Améliorations techniques

- **Ordre de saisie enregistré pour chaque ligne** : Chaque événement du suivi mémorise désormais son rang de saisie (`ordre_saisie`), incrémenté à chaque nouvel enregistrement 💾
  *Ce rang permet de reconstituer l'ordre chronologique exact des saisies, même quand plusieurs événements partagent la même date. Il sert de dernier critère de tri (décroissant) dans le tableau des résultats de l'écran de saisie, sans y apparaître. Les données existantes sont reprises automatiquement : à l'import, l'ordre des lignes du classeur fait foi, et les bases déjà constituées sont migrées à l'ouverture*

---

## 🎉 **0.0.8** *(26 novembre 2026)*

### 🐛 Corrections de bugs

- **Taux de conversion regroupé par statut enfin juste** : Sur l'écran KPI, les lignes « Tous », « client » et « prospect » du tableau dépliable affichaient la somme des taux par canal — jusqu'à 517,9 %, un chiffre sans aucun sens pour un pourcentage 🐞
  *Le taux de chaque regroupement est désormais recalculé depuis les compteurs : confirmations ÷ demandes ouvertes. Exemple avec les données actuelles : prospect à 39,8 % (39 confirmations sur 98 demandes), client à 100 % (7/7), « Tous » à 43,8 % (46/105). La carte de synthèse du tableau de bord affiche elle aussi ce vrai taux global, et non plus une moyenne des taux par canal*

---

## 🎉 **0.0.7** *(25 novembre 2026)*

### 🐛 Corrections de bugs

- **Tableau du taux de ghosting enfin rempli** : Sur l'écran KPI, l'indicateur « Taux de ghosting » affichait un tableau vide alors que son graphique, lui, fonctionnait 🐞
  *Une variable JavaScript manquait dans le script qui construit le tableau : celui-ci ne se remplissait jamais. Le détail mensuel (année, mois, demandes, réponses, taux) s'affiche à nouveau, repliable par année*

- **Taux de ghosting annuel corrigé** : La ligne de l'année n'est plus la somme des taux mensuels, mais le vrai taux calculé sur toute l'année 🧮
  *Exemple : janvier à 50 % et février à 0 % donnent une année à 33,3 % ((3 demandes − 2 réponses) / 3), et non 50 %. Et une année sans aucune demande restée sans réponse affiche désormais « 0,0 % » au lieu de « NaN% »*

---

## 🎉 **0.0.6** *(24 novembre 2026)*

### ✨ Nouveautés

- **Indicateurs de conversion** : Deux nouveaux indicateurs sur l'écran KPI mesurent la conversion des demandes en séances 🧮
  *« Nombre de conversions » compte les confirmations du photographe ; « Taux de conversion » affiche le pourcentage de demandes ouvertes converties, avec détail par statut (client/prospect) et par canal (mail, téléphone, formulaire…) — les canaux à 0 % sont masqués*

- **Filtres par défaut sur 12 mois glissants** : À l'ouverture de l'écran KPI, la période est automatiquement pré-remplie sur les 12 derniers mois 🌐
  *Fini d'avoir à régler les dates à chaque visite : l'écran affiche directement l'année en cours. Le lien « Effacer les filtres » revient à ces 12 derniers mois*

### 🐛 Corrections de bugs

- **Plantage du taux de conversion sur année seule** : Filtrer sur une année sans préciser de mois ne fait plus planter l'application 🐞
  *Le mois par défaut est désormais janvier pour le début et décembre pour la fin de période*

---

## 🎉 **0.0.5** *(22 novembre 2026)*

### 🛠️ Améliorations techniques

- **Mise à jour automatique du lanceur macOS** : `KPI.command` met à jour tout seul le code et les dépendances au lancement 🍎
  *Si le projet a évolué sur GitHub, un `git pull` est effectué automatiquement ; si `pyproject.toml` a changé, les dépendances sont réinstallées dans l'environnement virtuel. En cas de souci (hors ligne, modifications locales), un message s'affiche mais l'application se lance quand même avec le code actuel — désactivable avec `KPI_SANS_MISE_A_JOUR=1`*

---

## 🎉 **0.0.4** *(19 novembre 2026)*

### ✨ Nouveautés

- **Charte graphique de Cécile Plessis Photographe** : L'application adopte l'identité visuelle officielle 🌐
  *Palette beige/sapin, titres en serif expressif, pictogramme en favicon et logo en pied de page, graphiques KPI dans les couleurs de la marque, motif papier millimétré en arrière-plan subtil*

### 🛠️ Améliorations

- **Graphiques en courbe pour prospects et demandes** : Les indicateurs « Nombre de prospects » et « Nombre de demandes » s'affichent désormais en courbe 📈
  *En abscisse les couples année/mois, en ordonnée le total tous canaux confondus — la tendance se lit d'un coup d'œil, comme pour le taux de ghosting*

### 🐛 Corrections de bugs

- **Visualisation graphique vide** : La section « Visualisation graphique » ne s'affichait plus pour les indicateurs à plusieurs dimensions 🐞
  *Une erreur JavaScript (variables redéclarées dans la boucle de génération) empêchait le graphique de se dessiner ; le tableau, lui, restait correct*

---

## 🎉 **0.0.3** *(16 novembre 2026)*

### ✨ Nouveautés

- **Écran de consultation des KPI** : Un nouveau tableau de bord accessible depuis le menu « KPI » 🧮
  *Tous vos indicateurs réunis au même endroit : cartes de synthèse avec évolution mensuelle, filtres par période (année et mois), et page détaillée par indicateur avec graphiques interactifs*

### 🛠️ Améliorations

- **Commentaire complet dans la liste** : La colonne commentaire n'est plus tronquée 📝
  *Le texte revient à la ligne automatiquement (mots longs compris) et une infobulle affiche le commentaire intégral au survol de la souris*
- **Liste paginée** : Les derniers événements s'affichent par pages de 10 📄
  *Liens « Précédent » / « Suivant » en dessous du tableau ; les filtres et le tri actifs sont conservés entre les pages*
- **Formulaire repliable** : Le volet « Nouvel événement » est masqué par défaut 🌐
  *Toute la largeur est consacrée à la liste ; cliquez sur « + Ajouter un événement » pour afficher le formulaire, sur « Fermer » (à côté du titre) pour le replier*

### 📚 Documentation

- **Guide de l'écran de saisie** : Mis à jour pour décrire la pagination, le formulaire repliable et l'infobulle de commentaire 📖

---

## 🎉 **0.0.2** *(15 novembre 2026)*

### ✨ Nouveautés

- **Lanceur macOS** : Ajout d'un script **`KPI.command`** pour lancer l'application directement depuis le Finder 🍎
  *Double-cliquez, l'environnement virtuel est créé automatiquement si nécessaire, et l'application démarre dans Terminal*

- **Affichage de la version** : Ajout de l'option `-v` / `--version` pour connaître la version exacte de l'application en cours d'exécution 📋
  *Exemple : `kpi version 0.0.2` ou `kpi version 0.0.2.post1+dirty` selon votre position dans le dépôt*

- **Gestion automatique des versions** : La version est désormais déterminée automatiquement depuis les tags Git 🏷️
  *Plus besoin de mettre à jour manuellement le numéro de version !*

### 🛠️ Améliorations techniques

- Ajout de **setuptools-scm** comme dépendance pour une gestion robuste des versions à partir des tags Git 🔧
- Configuration des schémas de version (`post-release`, `dirty-tag`) pour un affichage clair et informatif 📊

---

## 🎉 **0.0.1** *(28 octobre 2026)*

### ✨ Premier lancement !

Bienvenue à la première version stable de **KPI** ! Cette version pose les bases de votre outil de suivi d'activité.

### 🏗️ Fonctionnalités de base

- **Base de données SQLite** : Stockage local de toutes vos données dans un simple fichier `kpi.sqlite3` 💾
  *Sauvegardez, copiez, partagez votre fichier : c'est votre base de données complète !*

- **Import du classeur existant** : Récupération de toutes vos données depuis le classeur Excel d'origine 📥
  *Plus besoin de ressaisir vos historiques !*

- **Moteur de calcul des KPI** : Calcul automatique des indicateurs clés selon vos règles métiers 🧮
  - Nombre de prospects
  - Nombre de demandes  
  - Taux de ghosting
  - RDV par canal

- **Écran de saisie web** : Interface conviviale accessible depuis votre navigateur 🌐
  *Saisie rapide, pré-remplissage intelligent, gestion des listes déroulantes*

### 📊 Indicateurs disponibles

| Indicateur | Description | Utilité |
|------------|-------------|---------|
| 📈 Nombre de prospects | Contacts suivis par mois et canal | Suivre votre pipeline |
| 📞 Nombre de demandes | Demandes reçues (dédoublonnées) | Mesurer l'intérêt |
| 👻 Taux de ghosting | Demandes sans réponse | Optimiser votre suivi |
| 📅 RDV par canal | Rendez-vous obtenus | Évaluer vos canaux |

### 🔧 Configuration requise

- Python 3.13 ou plus récent
- Environnement virtuel recommandé

---

## 📖 **Guide de lecture**

### 🏷️ Format des versions

Les versions de KPI suivent le format **`X.Y.Z`** où :
- **X** : Version majeure (changements importants, incompatibilités)
- **Y** : Version mineure (nouvelles fonctionnalités)
- **Z** : Version de correction (bug fixes)

En mode développement, vous verrez des versions comme :
- `0.0.1` → Version exacte du tag
- `0.0.1.post7` → 7 commits après le tag 0.0.1
- `0.0.1.post7+dirty` → 7 commits après + modifications non commitées

### 💡 Symboles utilisés

| Symbole | Signification |
|--------|---------------|
| ✨ | Nouvelle fonctionnalité |
| 🛠️ | Amélioration technique |
| 🐛 | Correction de bug |
| 📚 | Documentation |
| 🔧 | Configuration/Outils |
| 🎉 | Version majeure/Release |

---

## 📌 **Feuille de route**

| Étape | Fonctionnalité | Statut | Version prévue |
|-------|---------------|--------|----------------|
| 1 | Base SQLite + Import | ✅ Terminé | 0.0.1 |
| 2 | Moteur de calcul KPI | ✅ Terminé | 0.0.1 |
| 3 | Écran de saisie | ✅ Terminé | 0.0.1 |
| 4 | Lanceur macOS + gestion des versions | ✅ Terminé | 0.0.2 |
| 5 | Écrans de consultation + Export PDF | 🚧 Consultation livrée en 0.0.3, PDF à venir | 0.0.3 |
| 6 | Connecteur Google Analytics 4 | ✅ Terminé | 1.2.0 |
| 7 | Indicateurs reportés (visiteurs GA, conversions) | ⏳ À venir | À définir |

---

*💬 Besoin d'aide ou d'éclaircissements ? Consultez la [documentation](documentation/) ou le [README](README.md).*
