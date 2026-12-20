"""Écran web local de saisie du suivi d'activité.

L'application n'écoute que sur ``127.0.0.1`` (usage personnel, sans
authentification) et les écritures sont refusées si elles proviennent d'un
autre site (contrôle de l'en-tête ``Origin``).

Chaque requête ouvre sa propre connexion SQLite puis la referme : le
serveur peut ainsi traiter plusieurs requêtes successives sans conflit,
et chaque écriture est validée (ou annulée) dans la foulée, avant la
redirection.
"""

import os

from dataclasses import replace
from datetime import date
from pathlib import Path
from urllib.parse import quote, urlencode

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from clarke_kpi import __version__
from clarke_kpi import ga4
from clarke_kpi.bdd.connexion import NOM_BASE_PAR_DEFAUT, BaseDonnees
from clarke_kpi.bdd.modeles import (
    DETAIL_NON_DEFINI,
    SEPARATEUR_COUPLE,
    DossierRepository,
    GoogleAnalyticsRepository,
    ParametreRepository,
    PersonneRepository,
    ReferentielRepository,
    SuiviRepository,
    CoordonneeObligatoireError,
    CoordonneeUtiliseError,
    PersonneDejaRattacheeError,
    PersonnePrincipaleError,
    TABLES_COORDONNEES,
    analyser_libelle_couple,
    libelle_couple,
    normaliser_detail,
)
from clarke_kpi.ga4 import ErreurGA4
from clarke_kpi.kpi.indicateurs import (
    REGISTRE_INDICATEURS,
    TauxGhosting,
)
from clarke_kpi.suivi import EvenementSuivi

#: Routes locales des pages HTML servies par l'application (115) :
#: CHANGELOG et table des matières du volet utilisateur, générées par
#: ``outils/generer_html.py`` dans ``documentation/html/``.
URL_CHANGELOG_HTML = "/documentation/changelog.html"
URL_DOCUMENTATION_HTML = "/documentation/utilisateur/README.html"

#: Tables de référence simples proposées sur la page « Listes » (125 :
#: les prestations sont gérées en deux listes décomposées — noms et
#: détails — et non plus en couples fusionnés ; les actions vivent
#: dans deux listes distinctes depuis 142).
TABLES_FORMULAIRE = (
    "statut_contact",
    "action_contact",
    "action_photographe",
    "canal",
    "provenance",
)

#: Listes acceptées par les routes de gestion des listes (ajout,
#: renommage, retrait) : les tables simples, plus les prestations,
#: gérées ligne par ligne (125).
TABLES_GESTION = TABLES_FORMULAIRE + ("prestation",)

#: Libellés conviviaux des listes sur la page de paramétrage.
LIBELLES_LISTES = {
    "statut_contact": "Statut du contact",
    "prestation": "Prestations",
    "action_contact": "Actions du contact",
    "action_photographe": "Actions de la photographe",
    "canal": "Canaux",
    "provenance": "Provenances",
}

#: Champs attendus dans le formulaire d'événement (98 : plus de statut,
#: porté par la personne ; 111 : plus de personne, téléphone, email ni
#: prestation, portées par le dossier — jamais lues dans le POST).
CHAMPS_FORMULAIRE = (
    "date",
    "dossier",
    "action_public",
    "canal",
    "provenance",
    "action_photographe",
    "canal2",
    "commentaire",
)

#: Filtre toujours visible de la liste des dossiers (R2).
FILTRES_BASE = ("filtre_personne",)

#: Filtres masqués derrière « Filtres avancés » (R5-R6) : le premier
#: élément de chaque couple est le paramètre d'URL, le second la clé de
#: la carte de dossier (ou « evenement » pour une recherche sur les
#: événements du dossier).
FILTRES_AVANCES = (
    ("filtre_statut", "statut"),
    ("filtre_telephone", "telephone"),
    ("filtre_email", "email"),
    ("filtre_prestation", "prestation"),
    ("filtre_detail", "detail"),
    ("filtre_etat", "etat"),
    ("filtre_action", "evenement.action_public"),
    ("filtre_canal", "evenement.canal"),
    ("filtre_provenance", "evenement.provenance"),
    ("filtre_photographe", "evenement.action_photographe"),
    ("filtre_commentaire", "evenement.commentaire"),
)

#: Vues d'alerte présélectionnées (R1-R7, bandeau d'alertes).
ALERTES = ("sans_mouvement", "candidat_ghost")

#: Nombre de dates distinctes affichées par page de la liste (R7).
DATES_PAR_PAGE = 5

#: Champs du formulaire « + Dossier » (R1). La prestation se choisit
#: dans une déroulante unique de libellés « Nom — Détails » (125).
#: Les coordonnées vivent dans :data:`CHAMPS_COORDONNEES` (us-175).
CHAMPS_FORMULAIRE_DOSSIER = (
    "personne",
    "statut_contact",
    "prestation",
    "date",
    "action_public",
    "canal",
    "provenance",
    "action_photographe",
    "canal2",
    "commentaire",
)

#: Champs de coordonnées des formulaires de dossier (us-175) : chaque
#: type est saisi sous forme d'une liste de zones dynamiques, envoyée
#: en POST sous la clé « <champ>[] ».
CHAMPS_COORDONNEES = ("telephone", "email", "instagram")

#: Champs du formulaire de modification d'un dossier (98, us-176) :
#: la prestation seule — les personnes du dossier se gèrent depuis
#: l'écran du dossier (lignes de « Personnes du dossier »).
CHAMPS_FORMULAIRE_MODIFICATION = (
    "prestation",
)


def _saisies_coordonnees(
    _valeurs: dict[str, tuple[str, ...]],
) -> tuple[tuple[str, ...], ...]:
    """Coordonnées saisies, nettoyées des valeurs vides (us-175).

    :returns: un tuple de valeurs par type, dans l'ordre de
        :data:`TABLES_COORDONNEES` (déballable directement dans
        ``PersonneRepository.definir_coordonnees``).
    """
    return tuple(
        tuple(
            _valeur.strip()
            for _valeur in _valeurs[_champ]
            if _valeur.strip()
        )
        for _champ in CHAMPS_COORDONNEES
    )


def champ_coordonnee(_type: str) -> str:
    """Clé de formulaire d'un type de coordonnée (us-175).

    ``personne_telephone`` → ``telephone`` : la table porteuse et le
    champ POST partagent le même suffixe.
    """
    return _type.replace("personne_", "")


#: Clés d'URL des filtres de période sur la page KPI.
CLES_PERIODE = ("annee_debut", "mois_debut", "annee_fin", "mois_fin")


def formater_date_fr(_valeur: date | str | None) -> str:
    """Formate une date en français court (jj/mm/aaaa), vide si absente.

    Accepte une date, une chaîne ISO (dates stockées en base) ou None.
    """
    if _valeur is None or _valeur == "":
        return ""
    if isinstance(_valeur, str):
        try:
            _valeur = date.fromisoformat(_valeur)
        except ValueError:
            return _valeur
    return f"{_valeur.day:02d}/{_valeur.month:02d}/{_valeur.year}"


def formater_mois_02d(_mois: int) -> str:
    """Formate un numéro de mois sur 2 chiffres (01 à 12)."""
    return f"{_mois:02d}"


def classe_statut(_statut: str | None) -> str:
    """Classe CSS de l'étiquette du type de la personne.

    L'entrée est le **rôle canonique** du statut obligatoire (117) :
    « client » reçoit les nuances de vert de la charte, « prospect »
    les nuances de jaune ; tout autre rôle (inconnu, vide, statut non
    obligatoire) reçoit l'étiquette neutre. Le rôle étant résolu par
    identité en base, un renommage du statut ne change pas le badge.
    La comparaison ignore la casse et les espaces.
    """
    _normalise = (_statut or "").strip().lower()
    if _normalise == "client":
        return "badge badge-client"
    if _normalise == "prospect":
        return "badge badge-prospect"
    return "badge"


def classe_etat_dossier(_carte: dict | None) -> str:
    """Classe CSS du code couleur du statut d'un dossier (92).

    Priorité : ghosté (fermé avec le motif Ghost) > fermé
    (Confirmation ou Refus) > candidat au ghosting > sans mouvement >
    en cours. Les clés absentes d'une carte replient sur « en cours »
    (robustesse pour les gabarits partiels).
    """
    if not _carte:
        return "carte-en-cours"
    if _carte.get("ferme"):
        if str(_carte.get("etat") or "").strip().lower() == "ghost":
            return "carte-ghoste"
        return "carte-ferme"
    if _carte.get("candidat_ghost"):
        return "carte-candidat-ghost"
    if _carte.get("sans_mouvement"):
        return "carte-sans-mouvement"
    return "carte-en-cours"


def _bornes_annees_mois(
    _evenements: list[EvenementSuivi],
) -> tuple[tuple[int, int], tuple[int, int]] | None:
    """Retourne les couples (année, mois) minimum et maximum des événements.

    :param _evenements: événements du suivi (peut être vide).
    :returns: ``((année_min, mois_min), (année_max, mois_max))``, ou ``None``
        si la liste est vide.
    """
    if not _evenements:
        return None
    _cles = [(_ev.annee, _ev.mois) for _ev in _evenements]
    return min(_cles), max(_cles)


class ApplicationWeb:
    """Application web locale de saisie et de consultation du suivi.

    :param _chemin_base: chemin du fichier SQLite, partagé avec l'outil
        d'import (même fichier, même dossier de lancement).
    """

    def __init__(
        self, _chemin_base: str | Path = NOM_BASE_PAR_DEFAUT
    ) -> None:
        """Prépare le serveur, les gabarits et les routes."""
        self.chemin_base = Path(_chemin_base)
        _dossier_gabarits = Path(__file__).parent / "gabarits"
        self.modeles = Jinja2Templates(directory=str(_dossier_gabarits))
        self.modeles.env.filters["date_fr"] = formater_date_fr
        self.modeles.env.filters["mois02"] = formater_mois_02d
        self.modeles.env.filters["classe_statut"] = classe_statut
        self.modeles.env.filters["classe_etat_dossier"] = classe_etat_dossier
        self.modeles.env.globals["version"] = __version__
        self.modeles.env.globals["url_changelog"] = URL_CHANGELOG_HTML
        self.modeles.env.globals["url_documentation"] = URL_DOCUMENTATION_HTML
        self.application = FastAPI(title="Clarke KPI")
        _dossier_statique = Path(__file__).parent / "static"
        self.application.mount(
            "/static", StaticFiles(directory=str(_dossier_statique)), name="static"
        )
        # Pages HTML locales de la documentation et du CHANGELOG (115) :
        # générées par ``outils/generer_html.py`` et servies telles quelles.
        # Le dossier est résolu depuis la racine du dépôt (installation
        # éditaire, usage local) ; s'il est absent, le montage répond 404.
        _dossier_html = (
            Path(__file__).resolve().parents[3] / "documentation" / "html"
        )
        self.application.mount(
            "/documentation",
            StaticFiles(
                directory=str(_dossier_html), html=True, check_dir=False
            ),
            name="documentation",
        )
        self._rattacher_orphelins()
        self._reprendre_cycle_vie()
        self._configurer_routes()

    def _rattacher_orphelins(self) -> None:
        """Rattache les événements orphelins au démarrage (R1-R7).

        La migration rétroactive est intégrée : l'utilisatrice n'a pas
        de commande à lancer. Le rejeu est idempotent et rapide (les
        orphelins sont trouvés via l'index ``idx_suivi_dossier``), seuls
        les événements sans dossier sont traités — les événements
        hérités du classeur comme les événements récents sans dossier
        ouvert. Si la passe va écrire, une sauvegarde horodatée de la
        base est prise au préalable (110). L'outil
        ``outils/rattacher_dossiers.py`` reste disponible pour un
        rapport sans écriture (``--dry-run``).
        """
        _base = self._ouvrir_base()
        try:
            _depot = DossierRepository(_base)
            if _depot.compter_orphelins() > 0:
                _base.sauvegarder_une_fois()
                _depot.rattacher_orphelins()
                _base.valider()
        finally:
            _base.fermer()

    def _reprendre_cycle_vie(self) -> None:
        """Reprend le cycle de vie prospect → client au démarrage (89).

        La migration rétroactive est intégrée : les dossiers existants
        contenant une action photographe « Confirmation » ou « Paiement »
        sont fermés s'ils ne le sont pas, et leurs personnes passent en
        statut « client » (date de fermeture du dossier). La passe est
        idempotente et rapide, rejouée à chaque démarrage sans effet
        sur les données déjà traitées. Si la passe va écrire, une
        sauvegarde horodatée de la base est prise au préalable (110).
        """
        _base = self._ouvrir_base()
        try:
            _depot = DossierRepository(_base)
            if _depot.compter_reprises_cycle_vie() > 0:
                _base.sauvegarder_une_fois()
                _depot.reprendre_dossiers_aboutis()
                _base.valider()
        finally:
            _base.fermer()

    # ------------------------------------------------------------------
    # Routes
    # ------------------------------------------------------------------

    def _configurer_routes(self) -> None:
        """Déclare les pages de l'application."""
        _app = self.application
        _app.get("/")(self.page_evenements)
        _app.get("/nouveau-dossier")(self.page_nouveau_dossier)
        _app.post("/dossier")(self.creer_dossier)
        _app.get("/dossier/{_identifiant}")(self.page_dossier)
        _app.post("/dossier/{_identifiant}/ghost")(self.fermer_dossier_ghost)
        _app.get("/dossier/{_identifiant}/supprimer")(
            self.page_supprimer_dossier
        )
        _app.post("/dossier/{_identifiant}/supprimer")(
            self.supprimer_dossier
        )
        _app.get("/dossier/{_identifiant}/fusionner")(
            self.page_fusionner_dossier
        )
        _app.post("/dossier/{_identifiant}/fusionner")(self.fusionner_dossier)
        _app.get("/dossier/{_identifiant}/modifier")(
            self.page_modifier_dossier
        )
        _app.post("/dossier/{_identifiant}/modifier")(
            self.modifier_dossier
        )
        # Personnes rattachées au dossier (us-176) : la route « ajouter »
        # est déclarée avant les routes paramétrées « <pid> ».
        _app.get("/dossier/{_identifiant}/personne/ajouter")(
            self.page_ajouter_personne
        )
        _app.post("/dossier/{_identifiant}/personne/ajouter")(
            self.ajouter_personne
        )
        _app.get("/dossier/{_identifiant}/personne/{_personne_id}/detacher")(
            self.page_detacher_personne
        )
        _app.post(
            "/dossier/{_identifiant}/personne/{_personne_id}/detacher"
        )(self.detacher_personne)
        _app.get("/dossier/{_identifiant}/personne/{_personne_id}/modifier")(
            self.page_modifier_personne
        )
        _app.post(
            "/dossier/{_identifiant}/personne/{_personne_id}/modifier"
        )(self.modifier_personne)
        _app.post(
            "/dossier/{_identifiant}/personne/{_personne_id}/principale"
        )(self.definir_personne_principale)
        _app.get("/evenements/nouveau")(self.page_saisie)
        _app.post("/evenements")(self.enregistrer_evenement)
        _app.get("/evenements/{_identifiant}/modifier")(self.page_modifier)
        _app.post("/evenements/{_identifiant}/modifier")(self.modifier_evenement)
        _app.get("/evenements/{_identifiant}/supprimer")(self.page_supprimer)
        _app.post("/evenements/{_identifiant}/supprimer")(self.supprimer_evenement)
        _app.get("/listes")(self.page_listes)
        _app.get("/listes/prestation/modifier")(
            self.page_modifier_prestation
        )
        _app.post("/listes/ajouter")(self.ajouter_valeur_liste)
        _app.post("/listes/renommer")(self.renommer_valeur_liste)
        _app.post("/listes/retirer")(self.retirer_valeur_liste)
        _app.post("/listes/parametres")(self.enregistrer_parametres)
        # Routes pour la consultation des KPI
        _app.get("/kpi")(self.page_kpi)
        _app.get("/kpi/{_indicateur}")(self.page_kpi_indicateur)
        # Page du connecteur Google Analytics 4 (GA4)
        _app.get("/ga4")(self.page_ga4)
        _app.post("/ga4/recuperer")(self.recuperer_donnees_ga4)

    def _ouvrir_base(self) -> BaseDonnees:
        """Ouvre une connexion vers la base (le schéma est créé au besoin)."""
        return BaseDonnees(self.chemin_base)

    # ------------------------------------------------------------------
    # Écran « Evénements » : liste des dossiers (R7)
    # ------------------------------------------------------------------

    def page_evenements(self, _requete: Request):
        """Affiche la liste des dossiers, groupée par date (R7).

        Les dossiers sont regroupés par date de dernier événement en
        ordre décroissant ; chaque groupe affiche la date, une ligne
        horizontale puis ses cartes (4 à 5 par ligne selon la largeur de
        la fenêtre). La
        pagination limite l'affichage à 5 dates distinctes par page.
        Le bandeau d'alertes compte les dossiers sans mouvement (hors
        candidats au ghosting, R8) et les candidats au ghosting,
        indépendamment des filtres.
        """
        _enregistre = _requete.query_params.get("enregistre", "") == "1"
        _message_info = _requete.query_params.get("message_info", "")
        _base = self._ouvrir_base()
        try:
            _parametres = ParametreRepository(_base)
            _seuil_alerte = self._lire_seuil(
                _parametres.obtenir("seuil_alerte_jours"), 7
            )
            _seuil_ghost = self._lire_seuil(
                _parametres.obtenir("seuil_inactivite_jours"), 30
            )
            _dossiers = DossierRepository(_base)
            _cartes = _dossiers.lister_cartes()
            self._marquer_signaux(_cartes, _seuil_alerte, _seuil_ghost)
            _filtres = self._lire_filtres_dossiers(_requete)
            # Zone dépliée si l'URL le demande ou si un filtre avancé
            # est actif : l'utilisateurice ne perd jamais de vue les
            # filtres qui produisent le résultat affiché (US 102).
            _filtres_avances = (
                _requete.query_params.get("filtres_avances", "") == "1"
                or any(
                    _filtres.get(_champ, "")
                    for _champ, _ in FILTRES_AVANCES
                )
            )
            _evenements = SuiviRepository(_base).lister()
            _cartes = self._filtrer_cartes(
                _cartes, _filtres, _evenements, _seuil_alerte, _seuil_ghost
            )
            # Groupement par date de dernier événement, ordre décroissant.
            _dates = sorted(
                {
                    _carte["date_dernier"] or _carte["date_ouverture"]
                    for _carte in _cartes
                },
                reverse=True,
            )
            _total_pages = max(
                1, -(-len(_dates) // DATES_PAR_PAGE)
            )
            _page = self._lire_page(_requete, _total_pages)
            _debut = (_page - 1) * DATES_PAR_PAGE
            _groupes = []
            for _date in _dates[_debut:_debut + DATES_PAR_PAGE]:
                _cartes_date = [
                    _carte
                    for _carte in _cartes
                    if (_carte["date_dernier"]
                        or _carte["date_ouverture"]) == _date
                ]
                _cartes_date.sort(key=lambda _c: _c["id"], reverse=True)
                _groupes.append({"date": _date, "cartes": _cartes_date})
            _sans_mouvement, _candidats = _dossiers.compter_alertes(
                _seuil_alerte, _seuil_ghost
            )
            _contexte = {
                "requete": _requete,
                "groupes": _groupes,
                "page": _page,
                "total_pages": _total_pages,
                "url_page_precedente": self._url_page(_requete, _page - 1),
                "url_page_suivante": self._url_page(_requete, _page + 1),
                "url_page_premiere": self._url_page(_requete, 1),
                "url_page_derniere": self._url_page(_requete, _total_pages),
                "filtres": _filtres,
                "filtres_avances": _filtres_avances,
                "alerte_active": _filtres.get("alerte", ""),
                "alertes": {
                    "sans_mouvement": _sans_mouvement,
                    "candidat_ghost": _candidats,
                },
                "seuil_alerte": _seuil_alerte,
                "seuil_ghost": _seuil_ghost,
                "message_enregistrement": _enregistre,
                "message_info": _message_info,
            }
        finally:
            _base.fermer()
        return self.modeles.TemplateResponse(
            _requete, "evenements.html", _contexte
        )

    @staticmethod
    def _lire_seuil(_valeur: str, _defaut: int) -> int:
        """Lit un seuil numérique, avec repli sur le défaut si invalide."""
        try:
            _seuil = int(str(_valeur).strip())
        except (TypeError, ValueError):
            return _defaut
        return _seuil if _seuil > 0 else _defaut

    @staticmethod
    def _marquer_signaux(
        _cartes: list[dict], _seuil_alerte: int, _seuil_ghost: int
    ) -> None:
        """Marque chaque carte avec ses signaux d'inactivité (R1-R8).

        Les deux signaux sont disjoints (R8) : un dossier inactif
        depuis au moins le seuil de ghosting porte uniquement le
        signal « candidat au ghosting ».
        """
        for _carte in _cartes:
            _jours = _carte["jours_sans_mouvement"]
            _ouvert = not _carte["ferme"]
            _carte["sans_mouvement"] = (
                _ouvert
                and _jours is not None
                and _seuil_alerte <= _jours < _seuil_ghost
            )
            _carte["candidat_ghost"] = (
                _ouvert and _jours is not None and _jours >= _seuil_ghost
            )

    def _lire_filtres_dossiers(self, _requete: Request) -> dict[str, str]:
        """Lit les filtres de la liste des dossiers (R2-R6) et l'alerte."""
        _parametres = _requete.query_params
        _filtres = {
            _champ: _parametres.get(_champ, "").strip()
            for _champ in FILTRES_BASE
        }
        for _champ, _ in FILTRES_AVANCES:
            _filtres[_champ] = _parametres.get(_champ, "").strip()
        _alerte = _parametres.get("alerte", "").strip()
        if _alerte in ALERTES:
            _filtres["alerte"] = _alerte
        else:
            _filtres["alerte"] = ""
        return _filtres

    def _filtrer_cartes(
        self,
        _cartes: list[dict],
        _filtres: dict[str, str],
        _evenements: list[EvenementSuivi],
        _seuil_alerte: int,
        _seuil_ghost: int,
    ) -> list[dict]:
        """Ne garde que les dossiers qui remplissent tous les filtres.

        La recherche est insensible à la casse ; les filtres d'événement
        (action, canal, provenance, photographe, commentaire) trouvent
        le dossier dès qu'un de ses événements correspond.
        """
        _evenements_dossier: dict[int, list[EvenementSuivi]] = {}
        for _evenement in _evenements:
            if _evenement.dossier_id is not None:
                _evenements_dossier.setdefault(
                    _evenement.dossier_id, []
                ).append(_evenement)
        _resultats = _cartes
        # Filtre personne (us-176) : la recherche porte sur toutes les
        # personnes rattachées au dossier, principale ou non.
        _recherche = _filtres.get("filtre_personne", "").lower()
        if _recherche:
            _resultats = [
                _carte for _carte in _resultats
                if _recherche in str(_carte.get("noms_tous") or "").lower()
            ]
        for _champ, _cle in FILTRES_AVANCES:
            _recherche = _filtres.get(_champ, "").lower()
            if not _recherche:
                continue
            if _cle == "evenement.action_public":
                _resultats = [
                    _carte for _carte in _resultats
                    if any(
                        _recherche in str(_ev.action_public or "").lower()
                        for _ev in _evenements_dossier.get(_carte["id"], [])
                    )
                ]
            elif _cle == "evenement.canal":
                _resultats = [
                    _carte for _carte in _resultats
                    if any(
                        _recherche in str(_ev.canal or "").lower()
                        or _recherche in str(_ev.canal2 or "").lower()
                        for _ev in _evenements_dossier.get(_carte["id"], [])
                    )
                ]
            elif _cle == "evenement.provenance":
                _resultats = [
                    _carte for _carte in _resultats
                    if any(
                        _recherche in str(_ev.provenance or "").lower()
                        for _ev in _evenements_dossier.get(_carte["id"], [])
                    )
                ]
            elif _cle == "evenement.action_photographe":
                _resultats = [
                    _carte for _carte in _resultats
                    if any(
                        _recherche in str(
                            _ev.action_photographe or ""
                        ).lower()
                        for _ev in _evenements_dossier.get(_carte["id"], [])
                    )
                ]
            elif _cle == "evenement.commentaire":
                _resultats = [
                    _carte for _carte in _resultats
                    if any(
                        _recherche in str(_ev.commentaire or "").lower()
                        for _ev in _evenements_dossier.get(_carte["id"], [])
                    )
                ]
            elif _cle == "statut":
                # Filtre statut (us-176) : le dossier passe si l'une de
                # ses personnes rattachées porte le statut recherché.
                _resultats = [
                    _carte for _carte in _resultats
                    if any(
                        _recherche in str(_statut or "").lower()
                        for _statut in _carte.get("statuts", ())
                    )
                ]
            elif _cle == "etat":
                _resultats = [
                    _carte for _carte in _resultats
                    if self._etat_correspond(_carte, _recherche)
                ]
            else:
                _resultats = [
                    _carte for _carte in _resultats
                    if _recherche in str(_carte.get(_cle) or "").lower()
                ]
        _alerte = _filtres.get("alerte", "")
        if _alerte == "sans_mouvement":
            _resultats = [_c for _c in _resultats if _c["sans_mouvement"]]
        elif _alerte == "candidat_ghost":
            _resultats = [_c for _c in _resultats if _c["candidat_ghost"]]
        del _seuil_alerte, _seuil_ghost
        return _resultats

    @staticmethod
    def _etat_correspond(_carte: dict, _recherche: str) -> bool:
        """Filtre d'état : valeur exacte, ou ouvert/fermé en pseudo-valeurs."""
        if _recherche in ("ouvert", "ouverts", "ouverte"):
            return not _carte["ferme"]
        if _recherche in ("ferme", "fermes", "fermé", "fermés"):
            return _carte["ferme"]
        return _recherche in str(_carte["etat"]).lower()

    # ------------------------------------------------------------------
    # Bouton « + Dossier » (R1)
    # ------------------------------------------------------------------

    def page_nouveau_dossier(self, _requete: Request):
        """Affiche le formulaire composite « + Dossier » (R1).

        Trois blocs : personne (coordonnées et statut), prestation
        (nom et détail), premier événement obligatoire.
        """
        _base = self._ouvrir_base()
        try:
            _contexte = self._contexte_formulaire(_requete, _base)
            _contexte["personnes_connues"] = self._personnes_connues(_base)
            _defauts = self._defauts_obligatoires(_base)
            _contexte["valeurs"] = self._valeurs_nouveau_dossier(_defauts)
            _contexte["defauts"] = _defauts
            _contexte["erreurs"] = {}
        finally:
            _base.fermer()
        return self.modeles.TemplateResponse(
            _requete, "nouveau_dossier.html", _contexte
        )

    @staticmethod
    def _valeurs_nouveau_dossier(_defauts: dict[str, str]) -> dict[str, str]:
        """Valeurs par défaut du formulaire « + Dossier » (R1, 133).

        Les listes à valeur obligatoire unique présentent leur valeur
        obligatoire ; le statut (deux valeurs obligatoires) reste vide.
        """
        return {
            "personne": "",
            # Une seule zone vide par type de coordonnée à l'ouverture
            # (us-175) : les lignes supplémentaires s'ajoutent au clic.
            "telephone": ("",),
            "email": ("",),
            "instagram": ("",),
            "statut_contact": _defauts["statut_contact"],
            "prestation": _defauts["prestation"],
            "date": date.today().isoformat(),
            "action_public": _defauts["action_public"],
            "canal": _defauts["canal"],
            "provenance": _defauts["provenance"],
            "action_photographe": _defauts["action_photographe"],
            "canal2": _defauts["canal2"],
            "commentaire": "",
        }

    async def creer_dossier(self, _requete: Request):
        """Crée un dossier : personne, prestation et premier événement.

        Les validations du formulaire d'événement s'appliquent
        (listes fermées, origine vérifiée) ; la prestation et le
        premier événement sont obligatoires. L'utilisateurice est
        redirigée vers l'écran du dossier créé.
        """
        self._verifier_origine(_requete)
        _formulaire = await _requete.form()
        _valeurs = {
            _champ: str(_formulaire.get(_champ) or "")
            for _champ in CHAMPS_FORMULAIRE_DOSSIER
        }
        _valeurs.update(self._lire_coordonnees(_formulaire))
        _base = self._ouvrir_base()
        try:
            # Les listes concernées n'offrent plus de choix vide : un
            # champ vide (POST forgé) retombe sur la valeur
            # obligatoire par défaut (133).
            self._normaliser_defauts(_base, _valeurs)
            _erreurs = self._verifier_saisie_dossier(_valeurs)
            _erreurs.update(self._verifier_actions_actives(_base, _valeurs))
            _erreurs.update(
                self._verifier_coordonnees(
                    _base, _valeurs, _personne_existante=True
                )
            )
        finally:
            _base.fermer()
        if _erreurs:
            return self._reafficher_nouveau_dossier(
                _requete, _valeurs, _erreurs
            )

        _base = self._ouvrir_base()
        try:
            _referentiels = ReferentielRepository(_base)
            _personnes = PersonneRepository(_base)
            # Coordonnées saisies (us-175) : valeurs vides ignorées, le
            # nettoyage et le contrôle d'unicité relèvent du dépôt.
            _saisies = {
                _champ: tuple(
                    _valeur.strip()
                    for _valeur in _valeurs[_champ]
                    if _valeur.strip()
                )
                for _champ in CHAMPS_COORDONNEES
            }
            _nom = _valeurs["personne"].strip()
            _pid = _personnes.trouver_par_nom_normalise(_nom)
            if _pid is not None:
                _ligne = _base.connexion.execute(
                    "SELECT nom FROM personne WHERE id = ?", (_pid,)
                ).fetchone()
                if _ligne and _ligne["nom"] != _nom:
                    _nom = str(_ligne["nom"])
                # Coordonnées : une saisie non vide remplace les
                # coordonnées portées par la personne ; une saisie vide
                # les laisse inchangées (94, us-175).
                if any(_saisies.values()):
                    _personnes.definir_coordonnees(
                        _pid,
                        _saisies["telephone"],
                        _saisies["email"],
                        _saisies["instagram"],
                    )
            else:
                _personnes.obtenir_ou_creer(
                    _nom,
                    _saisies["telephone"],
                    _saisies["email"],
                    _saisies["instagram"],
                )
            # Statut : alimente la personne, plus le premier événement
            # (98) ; « client » est définitif (date de passage client).
            _pid = _personnes.trouver_par_nom_normalise(_nom)
            _statut = _optionnel(_valeurs["statut_contact"])
            if _pid is not None and _statut:
                _personnes.definir_statut(_pid, _statut)
            # Prestation du dossier : la déroulante porte le libellé
            # calculé du couple, décomposé ici (125).
            _nom_prestation, _detail_prestation = analyser_libelle_couple(
                _valeurs["prestation"].strip()
            )
            _prestation_id = _referentiels.obtenir_ou_creer_couple(
                _nom_prestation, _detail_prestation
            )
            _evenement = EvenementSuivi(
                date=date.fromisoformat(_valeurs["date"]),
                personne=_nom,
                action_public=_optionnel(_valeurs["action_public"]),
                canal=_optionnel(_valeurs["canal"]),
                provenance=_optionnel(_valeurs["provenance"]),
                prestation=_nom_prestation,
                detail_prestation=_detail_prestation,
                action_photographe=_optionnel(
                    _valeurs["action_photographe"]
                ),
                canal2=_optionnel(_valeurs["canal2"]),
                commentaire=_optionnel(_valeurs["commentaire"]),
            )
            _dossier_id = DossierRepository(_base).creer(
                _personnes.trouver_par_nom(_nom)
                or _personnes.obtenir_ou_creer(_nom),
                _evenement.date.isoformat(),
                _prestation_id,
            )
            _evenement.dossier_id = _dossier_id
            SuiviRepository(_base).ajouter(_evenement)
            _base.valider()
        except (CoordonneeUtiliseError, ValueError) as _erreur:
            _base.annuler()
            return self._reafficher_nouveau_dossier(
                _requete, _valeurs, {"telephone": str(_erreur)}
            )
        except Exception:
            _base.annuler()
            raise
        finally:
            _base.fermer()
        return RedirectResponse(
            f"/dossier/{_dossier_id}", status_code=303
        )

    def _verifier_saisie_dossier(self, _valeurs: dict) -> dict[str, str]:
        """Vérifie le formulaire « + Dossier » : champs obligatoires (R1).

        :returns: dictionnaire champ -> message d'erreur (vide si tout
            va bien).
        """
        _erreurs: dict[str, str] = {}
        if not _valeurs["personne"].strip():
            _erreurs["personne"] = "Le nom de la personne est obligatoire."
        if not _valeurs["prestation"].strip():
            _erreurs["prestation"] = "La prestation est obligatoire."
        try:
            date.fromisoformat(_valeurs["date"])
        except ValueError:
            _erreurs["date"] = "La date saisie n'est pas valide (jj/mm/aaaa)."
        return _erreurs

    def _reafficher_nouveau_dossier(
        self, _requete: Request, _valeurs: dict, _erreurs: dict[str, str]
    ):
        """Réaffiche « + Dossier » avec les valeurs saisies et les erreurs."""
        _base = self._ouvrir_base()
        try:
            _contexte = self._contexte_formulaire(_requete, _base)
            _contexte["personnes_connues"] = self._personnes_connues(_base)
            _contexte["defauts"] = self._defauts_obligatoires(_base)
            _contexte["valeurs"] = _valeurs
            _contexte["erreurs"] = _erreurs
        finally:
            _base.fermer()
        return self.modeles.TemplateResponse(
            _requete, "nouveau_dossier.html", _contexte, status_code=400
        )

    # ------------------------------------------------------------------
    # Écran d'un dossier (R7)
    # ------------------------------------------------------------------

    def page_dossier(self, _requete: Request, _identifiant: int):
        """Affiche le détail d'un dossier et ses événements (R7).

        L'en-tête rappelle la personne, sa prestation et l'état du
        dossier ; les événements se modifient ou se suppriment comme
        dans la saisie. Le bouton « Ghost » ferme manuellement le
        dossier ouvert.
        """
        _enregistre = _requete.query_params.get("enregistre", "") == "1"
        _message_info = _requete.query_params.get("message_info", "")
        _message_erreur = _requete.query_params.get("erreur", "")
        _base = self._ouvrir_base()
        try:
            _dossiers = DossierRepository(_base)
            _dossier = _dossiers.obtenir(_identifiant)
            if _dossier is None:
                raise HTTPException(
                    status_code=404, detail="Dossier inconnu"
                )
            _personne = PersonneRepository(_base).obtenir(
                _dossier.personne_id
            )
            _parametres = ParametreRepository(_base)
            _seuil_alerte = self._lire_seuil(
                _parametres.obtenir("seuil_alerte_jours"), 7
            )
            _seuil_ghost = self._lire_seuil(
                _parametres.obtenir("seuil_inactivite_jours"), 30
            )
            _cartes = _dossiers.lister_cartes()
            _carte = next(
                (_c for _c in _cartes if _c["id"] == _identifiant), None
            )
            if _carte is not None:
                # L'en-tête du dossier suit le même code couleur que la
                # liste : les signaux d'inactivité y sont donc marqués
                # (92).
                self._marquer_signaux(
                    [_carte], _seuil_alerte, _seuil_ghost
                )
            _contexte = {
                "requete": _requete,
                "dossier": _dossier,
                "personne": _personne,
                # Personnes rattachées au dossier (us-176), principale
                # d'abord : la section « Personnes du dossier ».
                "personnes_dossier": _dossiers.personnes_dossier(
                    _identifiant
                ),
                "carte": _carte,
                "etat": _dossiers.etat_affichage(_identifiant),
                "evenements": SuiviRepository(_base).lister_par_dossier(
                    _identifiant
                ),
                "url_ajouter_evenement":
                    f"/evenements/nouveau?dossier={_identifiant}",
                "message_enregistrement": _enregistre,
                "message_info": _message_info,
                "message_erreur": _message_erreur,
            }
        finally:
            _base.fermer()
        return self.modeles.TemplateResponse(
            _requete, "dossier_detail.html", _contexte
        )

    async def fermer_dossier_ghost(
        self, _requete: Request, _identifiant: int
    ) -> RedirectResponse:
        """Ferme manuellement un dossier ouvert avec le motif Ghost."""
        self._verifier_origine(_requete)
        _base = self._ouvrir_base()
        try:
            _dossiers = DossierRepository(_base)
            if _dossiers.obtenir(_identifiant) is None:
                raise HTTPException(
                    status_code=404, detail="Dossier inconnu"
                )
            _dossiers.fermer_ghost(
                _identifiant, date.today().isoformat()
            )
            _base.valider()
        except HTTPException:
            raise
        except Exception:
            _base.annuler()
            raise
        finally:
            _base.fermer()
        return RedirectResponse(
            f"/dossier/{_identifiant}", status_code=303
        )

    def page_supprimer_dossier(self, _requete: Request, _identifiant: int):
        """Affiche la confirmation avant suppression d'un dossier (93).

        La page rappelle la personne, la prestation, la date
        d'ouverture et le nombre d'événements qui seront supprimés :
        la suppression ne se fait jamais en un clic depuis la liste.
        """
        _base = self._ouvrir_base()
        try:
            _dossiers = DossierRepository(_base)
            _dossier = _dossiers.obtenir(_identifiant)
            if _dossier is None:
                raise HTTPException(
                    status_code=404, detail="Dossier inconnu"
                )
            _personne = PersonneRepository(_base).obtenir(
                _dossier.personne_id
            )
            _evenements = SuiviRepository(_base).lister_par_dossier(
                _identifiant
            )
            _etat = _dossiers.etat_affichage(_identifiant)
            _nb_evenements = len(_evenements)
            # Retour contextuel (93) : depuis l'écran du dossier, le
            # lien « Non » ramène au dossier ; depuis la liste, à « / ».
            _retour_dossier = (
                _requete.query_params.get("retour", "") == "dossier"
            )
        finally:
            _base.fermer()
        return self.modeles.TemplateResponse(
            _requete,
            "confirmation_suppression_dossier.html",
            {
                "requete": _requete,
                "dossier": _dossier,
                "personne": _personne,
                "etat": _etat,
                "nb_evenements": _nb_evenements,
                "identifiant": _identifiant,
                "retour_dossier": _retour_dossier,
            },
        )

    async def supprimer_dossier(
        self, _requete: Request, _identifiant: int
    ) -> RedirectResponse:
        """Supprime définitivement un dossier et ses événements (93).

        Après confirmation : cascade complète (dossier + événements),
        la personne est conservée. Retour à la liste avec un bandeau.
        """
        self._verifier_origine(_requete)
        _base = self._ouvrir_base()
        try:
            DossierRepository(_base).supprimer(_identifiant)
            _base.valider()
        except HTTPException:
            raise
        except ValueError as _erreur:
            raise HTTPException(
                status_code=404, detail=str(_erreur)
            ) from _erreur
        except Exception:
            _base.annuler()
            raise
        finally:
            _base.fermer()
        return RedirectResponse(
            "/?message_info=Dossier%20supprim%C3%A9.", status_code=303
        )

    def page_fusionner_dossier(self, _requete: Request, _identifiant: int):
        """Affiche la sélection du dossier source à fusionner (177).

        Le dossier affiché est le dossier cible : l'utilisatrice
        choisit dans la liste des autres dossiers celui dont les
        personnes et les événements seront rattachés au dossier cible,
        puis le dossier source sera supprimé.
        """
        _base = self._ouvrir_base()
        try:
            _dossiers = DossierRepository(_base)
            _cible = _dossiers.obtenir(_identifiant)
            if _cible is None:
                raise HTTPException(
                    status_code=404, detail="Dossier inconnu"
                )
            _autres = [
                _carte
                for _carte in _dossiers.lister_cartes()
                if _carte["id"] != _identifiant
            ]
        finally:
            _base.fermer()
        return self.modeles.TemplateResponse(
            _requete,
            "fusion_dossier.html",
            {
                "requete": _requete,
                "cible": _cible,
                "autres_dossiers": _autres,
                "identifiant": _identifiant,
            },
        )

    async def fusionner_dossier(
        self, _requete: Request, _identifiant: int
    ) -> RedirectResponse:
        """Fusionne le dossier source (choisi) dans le dossier affiché."""
        self._verifier_origine(_requete)
        _donnees = await _requete.form()
        _source_id = int(_donnees.get("source_id", 0))
        if _source_id == _identifiant:
            raise HTTPException(
                status_code=400,
                detail="Un dossier ne peut pas être fusionné avec lui-même",
            )
        if _donnees.get("confirmer") != "oui":
            # Étape intermédiaire : la page de confirmation raffiche le
            # formulaire avec un champ caché ``confirmer=oui``.
            _base = self._ouvrir_base()
            try:
                _dossiers = DossierRepository(_base)
                _cible = _dossiers.obtenir(_identifiant)
                if _cible is None:
                    raise HTTPException(
                        status_code=404, detail="Dossier inconnu"
                    )
                _autres = [
                    _carte
                    for _carte in _dossiers.lister_cartes()
                    if _carte["id"] != _identifiant
                ]
            finally:
                _base.fermer()
            return self.modeles.TemplateResponse(
                _requete,
                "fusion_dossier.html",
                {
                    "requete": _requete,
                    "cible": _cible,
                    "autres_dossiers": _autres,
                    "confirmation": True,
                    "source_id": _source_id,
                    "identifiant": _identifiant,
                },
            )
        _base = self._ouvrir_base()
        try:
            _dossiers = DossierRepository(_base)
            _dossiers.fusionner(_identifiant, _source_id)
            _base.valider()
        except ValueError as _erreur:
            raise HTTPException(
                status_code=404, detail=str(_erreur)
            ) from _erreur
        finally:
            _base.fermer()
        return RedirectResponse(
            f"/dossier/{_identifiant}", status_code=303
        )

    # ------------------------------------------------------------------
    # Modification des informations d'un dossier (98)
    # ------------------------------------------------------------------

    def page_modifier_dossier(self, _requete: Request, _identifiant: int):
        """Affiche le formulaire de modification d'un dossier (98).

        Deux blocs, sans événement : personne (nom figé, téléphone,
        email, statut) et prestation (nom, détail), pré-remplis avec
        les valeurs actuelles. L'abandon (« Annuler », « Fermer »)
        ramène à l'écran du dossier, sauf quand l'icône ✏️ de la
        liste portait ``retour=liste`` : il ramène alors à la liste.
        """
        _base = self._ouvrir_base()
        try:
            _dossier = self._dossier_ou_404(_base, _identifiant)
            _personne = PersonneRepository(_base).obtenir(
                _dossier.personne_id
            )
            _contexte = self._contexte_formulaire(_requete, _base)
            _defauts = self._defauts_obligatoires(_base)
            _contexte.update(
                {
                    "dossier": _dossier,
                    "personne": _personne,
                    "identifiant": _identifiant,
                    "defauts": _defauts,
                    "valeurs": self._valeurs_modification(
                        _dossier, _personne, _defauts
                    ),
                    "erreurs": {},
                    "retour_liste": self._est_retour_liste(
                        _requete.query_params.get("retour", "")
                    ),
                }
            )
        finally:
            _base.fermer()
        return self.modeles.TemplateResponse(
            _requete, "modifier_dossier.html", _contexte
        )

    @staticmethod
    def _valeurs_modification(
        _dossier, _personne, _defauts: dict[str, str]
    ) -> dict[str, str]:
        """Valeurs actuelles du formulaire de modification d'un dossier.

        Depuis us-176, le formulaire ne porte que la prestation : un
        dossier sans prestation stockée présente la valeur obligatoire
        « non définie » par défaut (133). Les personnes du dossier se
        modifient depuis l'écran du dossier.
        """
        return {
            "prestation": libelle_couple(
                _dossier.prestation, _dossier.prestation_detail
            )
            if _dossier.prestation
            else _defauts["prestation"],
        }

    @staticmethod
    def _est_retour_liste(_valeur: str) -> bool:
        """L'abandon du formulaire ramène-t-il à la liste des dossiers ?

        Seule la valeur « liste » (portée par l'icône ✏️ d'une carte)
        vaut retour à la liste ; toute autre valeur, et notamment
        l'absence de paramètre (accès par le bouton « Modifier » du
        dossier), ramène à l'écran du dossier.
        """
        return _valeur.strip() == "liste"

    async def modifier_dossier(
        self, _requete: Request, _identifiant: int
    ) -> RedirectResponse:
        """Enregistre la modification des informations d'un dossier (98).

        Depuis us-176, le formulaire ne porte que la prestation : elle
        est obligatoire et devient le couple (nom, détail). Les
        personnes du dossier se modifient depuis l'écran du dossier
        (lignes de « Personnes du dossier »). Les événements ne sont
        jamais touchés.

        La redirection de succès est contextuelle : vers la liste des
        dossiers quand le formulaire portait ``retour=liste`` (icône
        ✏️ d'une carte), sinon vers l'écran du dossier ; le bandeau
        « Dossier modifié. » accompagne les deux retours.
        """
        self._verifier_origine(_requete)
        _formulaire = await _requete.form()
        _retour_liste = self._est_retour_liste(
            str(_formulaire.get("retour") or "")
        )
        _valeurs = {
            _champ: str(_formulaire.get(_champ) or "")
            for _champ in CHAMPS_FORMULAIRE_MODIFICATION
        }
        _base = self._ouvrir_base()
        try:
            _dossier = self._dossier_ou_404(_base, _identifiant)
            _personnes = PersonneRepository(_base)
            _personne = _personnes.obtenir(_dossier.personne_id)
            # Un champ vide (POST forgé, 133) retombe sur la valeur
            # obligatoire par défaut : les listes n'offrent plus de
            # choix vide.
            self._normaliser_defauts(_base, _valeurs, ("prestation",))
            _erreurs = self._verifier_modification(
                _base, _dossier, _personne, _valeurs
            )
            if not _erreurs:
                try:
                    DossierRepository(_base).definir_prestation(
                        _identifiant,
                        ReferentielRepository(_base).obtenir_ou_creer(
                            "prestation", _valeurs["prestation"].strip()
                        ),
                    )
                    _base.valider()
                except Exception:
                    _base.annuler()
                    raise
            if _erreurs:
                _contexte = self._contexte_formulaire(_requete, _base)
                _contexte.update(
                    {
                        "dossier": _dossier,
                        "personne": _personne,
                        "identifiant": _identifiant,
                        "defauts": self._defauts_obligatoires(_base),
                        "valeurs": _valeurs,
                        "erreurs": _erreurs,
                        "retour_liste": _retour_liste,
                    }
                )
                return self.modeles.TemplateResponse(
                    _requete,
                    "modifier_dossier.html",
                    _contexte,
                    status_code=400,
                )
        except HTTPException:
            raise
        finally:
            _base.fermer()
        return RedirectResponse(
            (
                "/?message_info=Dossier%20modifi%C3%A9."
                if _retour_liste
                else f"/dossier/{_identifiant}"
                "?message_info=Dossier%20modifi%C3%A9."
            ),
            status_code=303,
        )

    def _verifier_modification(
        self,
        _base: BaseDonnees,
        _dossier,
        _personne,
        _valeurs: dict,
    ) -> dict[str, str]:
        """Vérifie le formulaire de modification d'un dossier (98, 176).

        Depuis us-176, la prestation seule est modifiable ici (les
        personnes du dossier se gèrent depuis l'écran du dossier).

        :returns: dictionnaire champ -> message d'erreur (vide si tout
            va bien).
        """
        _erreurs: dict[str, str] = {}
        if not _valeurs["prestation"].strip():
            _erreurs["prestation"] = "La prestation est obligatoire."
        return _erreurs

    # ------------------------------------------------------------------
    # Personnes rattachées au dossier (us-176)
    # ------------------------------------------------------------------

    def page_ajouter_personne(
        self, _requete: Request, _identifiant: int
    ):
        """Affiche le formulaire « Ajouter une personne » du dossier (176).

        Même bloc personne que « + Dossier » : nom avec remontée
        automatique des coordonnées et du statut, listes dynamiques.
        """
        _base = self._ouvrir_base()
        try:
            _dossier = self._dossier_ou_404(_base, _identifiant)
            _contexte = self._contexte_formulaire(_requete, _base)
            _contexte["personnes_connues"] = self._personnes_connues(_base)
            _defauts = self._defauts_obligatoires(_base)
            _contexte.update(
                {
                    "dossier": _dossier,
                    "identifiant": _identifiant,
                    "personne_id": None,
                    "defauts": _defauts,
                    "valeurs": {
                        "personne": "",
                        "telephone": ("",),
                        "email": ("",),
                        "instagram": ("",),
                        "statut_contact": _defauts["statut_contact"],
                    },
                    "erreurs": {},
                    "mode": "ajouter",
                }
            )
        finally:
            _base.fermer()
        return self.modeles.TemplateResponse(
            _requete, "formulaire_personne_dossier.html", _contexte
        )

    async def ajouter_personne(
        self, _requete: Request, _identifiant: int
    ):
        """Rattache une personne au dossier (us-176).

        Personne connue : rattachée telle quelle, ses coordonnées
        remplacées par la saisie non vide ; personne nouvelle : créée
        (au moins une coordonnée) puis rattachée. La personne rattachée
        ne devient jamais contact principal.
        """
        self._verifier_origine(_requete)
        _formulaire = await _requete.form()
        _valeurs = {
            "personne": str(_formulaire.get("personne") or ""),
            "statut_contact": str(_formulaire.get("statut_contact") or ""),
        }
        _valeurs.update(self._lire_coordonnees(_formulaire))
        _base = self._ouvrir_base()
        try:
            self._dossier_ou_404(_base, _identifiant)
            # Un champ vide (POST forgé, 133) retombe sur la valeur
            # obligatoire par défaut.
            self._normaliser_defauts(_base, _valeurs, ("statut_contact",))
            _erreurs: dict[str, str] = {}
            if not _valeurs["personne"].strip():
                _erreurs["personne"] = (
                    "Le nom de la personne est obligatoire."
                )
            _erreurs.update(
                self._verifier_coordonnees(
                    _base, _valeurs, _personne_existante=True
                )
            )
            if not _erreurs:
                try:
                    _personnes = PersonneRepository(_base)
                    _nom = _valeurs["personne"].strip()
                    _pid = _personnes.trouver_par_nom_normalise(_nom)
                    _saisies = _saisies_coordonnees(_valeurs)
                    if _pid is not None:
                        # Coordonnées : une saisie non vide remplace les
                        # coordonnées portées par la personne (94, 175).
                        if any(_saisies):
                            _personnes.definir_coordonnees(_pid, *_saisies)
                    else:
                        _pid = _personnes.obtenir_ou_creer(_nom, *_saisies)
                    _statut = _optionnel(_valeurs["statut_contact"])
                    if _statut:
                        _personnes.definir_statut(_pid, _statut)
                    DossierRepository(_base).rattacher_personne(
                        _identifiant, _pid
                    )
                    _base.valider()
                except CoordonneeUtiliseError as _erreur:
                    _base.annuler()
                    _erreurs[champ_coordonnee(_erreur.type)] = str(_erreur)
                except CoordonneeObligatoireError as _erreur:
                    _base.annuler()
                    _erreurs["telephone"] = str(_erreur)
                except PersonneDejaRattacheeError as _erreur:
                    _base.annuler()
                    _erreurs["personne"] = str(_erreur)
                except Exception:
                    _base.annuler()
                    raise
            if _erreurs:
                return self._reafficher_formulaire_personne(
                    _requete, _base, _identifiant, None, _valeurs, _erreurs
                )
        except HTTPException:
            raise
        finally:
            _base.fermer()
        return RedirectResponse(
            f"/dossier/{_identifiant}"
            "?message_info=Personne%20rattach%C3%A9e.",
            status_code=303,
        )

    def page_detacher_personne(
        self, _requete: Request, _identifiant: int, _personne_id: int
    ):
        """Confirmation avant détachement d'une personne du dossier (176).

        Le contact principal ne peut pas être détaché : la page
        n'offre aucun bouton de détachement et explique la règle.
        """
        _base = self._ouvrir_base()
        try:
            self._dossier_ou_404(_base, _identifiant)
            _rattachee = self._rattachee_ou_404(
                _base, _identifiant, _personne_id
            )
            _personne = PersonneRepository(_base).obtenir(_personne_id)
        finally:
            _base.fermer()
        return self.modeles.TemplateResponse(
            _requete,
            "confirmation_detachement_personne.html",
            {
                "requete": _requete,
                "identifiant": _identifiant,
                "personne": _personne,
                "personne_id": _rattachee["personne_id"],
                "nom": _rattachee["nom"],
                "principale": _rattachee["principale"],
            },
        )

    async def detacher_personne(
        self, _requete: Request, _identifiant: int, _personne_id: int
    ) -> RedirectResponse:
        """Détache une personne du dossier après confirmation (176).

        La personne reste en base avec ses coordonnées et ses autres
        dossiers ; le contact principal ne peut pas être détaché.
        """
        self._verifier_origine(_requete)
        _base = self._ouvrir_base()
        try:
            _dossiers = DossierRepository(_base)
            if _dossiers.obtenir(_identifiant) is None:
                raise HTTPException(
                    status_code=404, detail="Dossier inconnu"
                )
            try:
                _dossiers.detacher_personne(_identifiant, _personne_id)
                _base.valider()
            except PersonnePrincipaleError as _erreur:
                _base.annuler()
                return RedirectResponse(
                    f"/dossier/{_identifiant}"
                    f"?erreur={quote(str(_erreur))}",
                    status_code=303,
                )
            except ValueError as _erreur:
                _base.annuler()
                raise HTTPException(
                    status_code=404, detail=str(_erreur)
                ) from _erreur
            except Exception:
                _base.annuler()
                raise
        except HTTPException:
            raise
        finally:
            _base.fermer()
        return RedirectResponse(
            f"/dossier/{_identifiant}"
            "?message_info=Personne%20d%C3%A9tach%C3%A9e.",
            status_code=303,
        )

    def page_modifier_personne(
        self, _requete: Request, _identifiant: int, _personne_id: int
    ):
        """Affiche le formulaire de modification d'une personne (176).

        Nom, coordonnées et statut pré-remplis ; mêmes règles que le
        bloc personne de « + Dossier ».
        """
        _base = self._ouvrir_base()
        try:
            self._dossier_ou_404(_base, _identifiant)
            self._rattachee_ou_404(_base, _identifiant, _personne_id)
            _personne = PersonneRepository(_base).obtenir(_personne_id)
            _contexte = self._contexte_formulaire(_requete, _base)
            _contexte["personnes_connues"] = self._personnes_connues(_base)
            _defauts = self._defauts_obligatoires(_base)
            _contexte.update(
                {
                    "identifiant": _identifiant,
                    "personne_id": _personne_id,
                    "defauts": _defauts,
                    "valeurs": {
                        "personne": _personne.nom if _personne else "",
                        "telephone": _personne.telephones if _personne else (),
                        "email": _personne.emails if _personne else (),
                        "instagram": (
                            _personne.instagram if _personne else ()
                        ),
                        "statut_contact": (
                            _personne.statut or _defauts["statut_contact"]
                        )
                        if _personne
                        else _defauts["statut_contact"],
                    },
                    "erreurs": {},
                    "mode": "modifier",
                }
            )
        finally:
            _base.fermer()
        return self.modeles.TemplateResponse(
            _requete, "formulaire_personne_dossier.html", _contexte
        )

    async def modifier_personne(
        self, _requete: Request, _identifiant: int, _personne_id: int
    ):
        """Enregistre la modification d'une personne du dossier (176).

        Le nom est modifiable, avec la règle anti-doublon (unicité du
        nom normalisé parmi les autres personnes) ; coordonnées et
        statut suivent les règles du bloc personne de « + Dossier ».
        """
        self._verifier_origine(_requete)
        _formulaire = await _requete.form()
        _valeurs = {
            "personne": str(_formulaire.get("personne") or ""),
            "statut_contact": str(_formulaire.get("statut_contact") or ""),
        }
        _valeurs.update(self._lire_coordonnees(_formulaire))
        _base = self._ouvrir_base()
        try:
            self._dossier_ou_404(_base, _identifiant)
            self._rattachee_ou_404(_base, _identifiant, _personne_id)
            _personnes = PersonneRepository(_base)
            _personne = _personnes.obtenir(_personne_id)
            self._normaliser_defauts(_base, _valeurs, ("statut_contact",))
            _erreurs = self._verifier_personne_dossier(
                _base, _personne_id, _personne, _valeurs
            )
            if not _erreurs:
                try:
                    _personnes.renommer(
                        _personne_id, _valeurs["personne"]
                    )
                    _personnes.definir_coordonnees(
                        _personne_id, *_saisies_coordonnees(_valeurs)
                    )
                    _personnes.definir_statut(
                        _personne_id,
                        _optionnel(_valeurs["statut_contact"]),
                    )
                    _base.valider()
                except CoordonneeUtiliseError as _erreur:
                    _base.annuler()
                    _erreurs[champ_coordonnee(_erreur.type)] = str(_erreur)
                except CoordonneeObligatoireError as _erreur:
                    _base.annuler()
                    _erreurs["telephone"] = str(_erreur)
                except Exception:
                    _base.annuler()
                    raise
            if _erreurs:
                return self._reafficher_formulaire_personne(
                    _requete,
                    _base,
                    _identifiant,
                    _personne_id,
                    _valeurs,
                    _erreurs,
                )
        except HTTPException:
            raise
        finally:
            _base.fermer()
        return RedirectResponse(
            f"/dossier/{_identifiant}"
            "?message_info=Personne%20modifi%C3%A9e.",
            status_code=303,
        )

    async def definir_personne_principale(
        self, _requete: Request, _identifiant: int, _personne_id: int
    ) -> RedirectResponse:
        """Désigne le contact principal du dossier (us-176).

        La personne doit être rattachée au dossier ; le principal
        précédent redevient une personne rattachée ordinaire.
        """
        self._verifier_origine(_requete)
        _base = self._ouvrir_base()
        try:
            _dossiers = DossierRepository(_base)
            if _dossiers.obtenir(_identifiant) is None:
                raise HTTPException(
                    status_code=404, detail="Dossier inconnu"
                )
            try:
                _dossiers.definir_personne_principale(
                    _identifiant, _personne_id
                )
                _base.valider()
            except ValueError as _erreur:
                _base.annuler()
                raise HTTPException(
                    status_code=404, detail=str(_erreur)
                ) from _erreur
            except Exception:
                _base.annuler()
                raise
        except HTTPException:
            raise
        finally:
            _base.fermer()
        return RedirectResponse(
            f"/dossier/{_identifiant}"
            "?message_info=Contact%20principal%20mis%20%C3%A0%20jour.",
            status_code=303,
        )

    def _rattachee_ou_404(
        self, _base: BaseDonnees, _identifiant: int, _personne_id: int
    ) -> dict:
        """Retourne le rattachement personne/dossier, ou lève 404 (176)."""
        _rattachee = next(
            (
                _entree
                for _entree in DossierRepository(_base).personnes_dossier(
                    _identifiant
                )
                if _entree["personne_id"] == _personne_id
            ),
            None,
        )
        if _rattachee is None:
            raise HTTPException(
                status_code=404,
                detail="Personne non rattachée à ce dossier",
            )
        return _rattachee

    def _verifier_personne_dossier(
        self,
        _base: BaseDonnees,
        _personne_id: int,
        _personne,
        _valeurs: dict,
    ) -> dict[str, str]:
        """Vérifie le formulaire de modification d'une personne (176).

        Nom obligatoire et unique (nom normalisé parmi les autres
        personnes) ; coordonnées : au moins une, aucune déjà portée par
        une autre personne, aucune répétée ; le statut d'une cliente ne
        peut pas revenir à « prospect ».

        :returns: dictionnaire champ -> message d'erreur (vide si OK).
        """
        _erreurs: dict[str, str] = {}
        _personnes = PersonneRepository(_base)
        _nom = _valeurs["personne"].strip()
        if not _nom:
            _erreurs["personne"] = (
                "Le nom de la personne est obligatoire."
            )
        else:
            _collision = _personnes.trouver_par_nom_normalise(_nom)
            if _collision is not None and _collision != _personne_id:
                _autre = _personnes.obtenir(_collision)
                _erreurs["personne"] = (
                    "Ce nom est déjà porté par une autre personne "
                    f"(« {_autre.nom if _autre else '?'} ») : "
                    "la saisie est refusée."
                )
        if not any(_saisies_coordonnees(_valeurs)):
            _erreurs["telephone"] = str(CoordonneeObligatoireError())
        for _champ, _table in zip(CHAMPS_COORDONNEES, TABLES_COORDONNEES):
            _saisies: list[str] = []
            for _rang, _valeur in enumerate(_valeurs[_champ], start=1):
                _valeur = _valeur.strip()
                if not _valeur:
                    continue
                if _valeur in _saisies:
                    _erreurs[_champ] = (
                        f"« {_valeur} » figure deux fois "
                        f"(ligne {_rang}) : une coordonnée ne peut pas "
                        "être saisie deux fois."
                    )
                    continue
                _saisies.append(_valeur)
                _proprietaire = _personnes.coordonnee_utilisee_par_autre(
                    _table, _valeur, _personne_id
                )
                if _proprietaire:
                    _erreurs[_champ] = (
                        f"« {_valeur} » (ligne {_rang}) est déjà "
                        f"portée par « {_proprietaire} »."
                    )
        _statut = (_valeurs["statut_contact"] or "").strip().lower()
        _nom_client = _personnes.nom_statut_obligatoire(
            "statut_client"
        ).strip().lower()
        if (
            _personne is not None
            and _personne.date_passage_client
            and _statut != _nom_client
        ):
            _erreurs["statut_contact"] = (
                "Cette personne est cliente : le statut « client » "
                "est définitif."
            )
        return _erreurs

    def _reafficher_formulaire_personne(
        self,
        _requete: Request,
        _base: BaseDonnees,
        _identifiant: int,
        _personne_id: int | None,
        _valeurs: dict,
        _erreurs: dict[str, str],
    ):
        """Réaffiche le formulaire personne du dossier avec les erreurs."""
        _contexte = self._contexte_formulaire(_requete, _base)
        _contexte["personnes_connues"] = self._personnes_connues(_base)
        _contexte.update(
            {
                "dossier": self._dossier_ou_404(_base, _identifiant),
                "identifiant": _identifiant,
                "personne_id": _personne_id,
                "defauts": self._defauts_obligatoires(_base),
                "valeurs": _valeurs,
                "erreurs": _erreurs,
                "mode": "modifier" if _personne_id else "ajouter",
            }
        )
        return self.modeles.TemplateResponse(
            _requete,
            "formulaire_personne_dossier.html",
            _contexte,
            status_code=400,
        )

    # ------------------------------------------------------------------
    # Formulaire d'événement (ajout, modification)
    # ------------------------------------------------------------------

    def page_saisie(self, _requete: Request):
        """Affiche le formulaire d'ajout d'un événement (111).

        L'écran n'existe que dans le contexte d'un dossier
        (``?dossier=N``) : sans paramètre, retour à la liste des
        dossiers ; dossier inconnu : 404. La personne, les coordonnées
        et la prestation ne se saisissent pas : elles sont portées par
        le dossier. Canal, provenance et canal de réponse démarrent sur
        les valeurs obligatoires « non définies » (165).
        """
        _dossier_param = _requete.query_params.get("dossier", "")
        if not _dossier_param.strip():
            return RedirectResponse("/", status_code=303)
        _enregistre = _requete.query_params.get("enregistre", "") == "1"
        _message_info = _requete.query_params.get("message_info", "")
        _base = self._ouvrir_base()
        try:
            _dossier = self._dossier_ou_404(
                _base, self._entier(_dossier_param)
            )
            _contexte = self._contexte_page(_requete)
            _contexte["dossier_actif"] = _dossier
            _defauts = self._defauts_obligatoires(_base)
            _valeurs = self._valeurs_formulaire_vierges(_defauts)
            _valeurs["dossier"] = str(_dossier.id)
            # Personne et prestation portées par le dossier (111) :
            # elles voyagent dans les valeurs internes, jamais saisies.
            _personne = PersonneRepository(_base).obtenir(
                _dossier.personne_id
            )
            if _personne is not None:
                _valeurs["personne"] = _personne.nom
            _valeurs["prestation"] = _dossier.prestation or ""
            _valeurs["detail_prestation"] = _dossier.prestation_detail or ""
            # Plus de pré-remplissage contextuel depuis le dernier
            # événement de la personne : canal, provenance et canal de
            # réponse démarrent sur les valeurs obligatoires « non
            # définies » (165), comme pour le premier événement d'un
            # dossier.
            _contexte["valeurs"] = _valeurs
            _contexte["defauts"] = _defauts
            _contexte["erreurs"] = {}
            _contexte["message_enregistrement"] = _enregistre
            _contexte["message_info"] = _message_info
        finally:
            _base.fermer()
        return self.modeles.TemplateResponse(
            _requete, "saisie.html", _contexte
        )

    @staticmethod
    def _entier(_valeur: str) -> int:
        """Convertit un paramètre d'URL en entier, 0 si illisible."""
        try:
            return int(str(_valeur).strip())
        except ValueError:
            return 0

    @staticmethod
    def _dossier_ou_404(
        _base: BaseDonnees, _identifiant: int
    ) -> "object":
        """Retourne le dossier demandé ou lève une erreur 404."""
        _dossier = DossierRepository(_base).obtenir(_identifiant)
        if _dossier is None:
            raise HTTPException(status_code=404, detail="Dossier inconnu")
        return _dossier

    @staticmethod
    def _valeurs_formulaire_vierges(
        _defauts: dict[str, str]
    ) -> dict[str, str]:
        """Valeurs par défaut du formulaire d'événement (111, 133).

        Les clés ``personne``, ``prestation`` et ``detail_prestation``
        ne viennent jamais du POST : alimentées côté serveur depuis le
        dossier (à l'ajout) ou l'événement stocké (à la modification),
        elles traversent :meth:`_construire_evenement`. Les listes à
        valeur obligatoire unique présentent leur valeur obligatoire.
        """
        return {
            "date": date.today().isoformat(),
            "personne": "",
            "dossier": "",
            "action_public": _defauts["action_public"],
            "canal": _defauts["canal"],
            "provenance": _defauts["provenance"],
            "prestation": "",
            "detail_prestation": "",
            "action_photographe": _defauts["action_photographe"],
            "canal2": _defauts["canal2"],
            "commentaire": "",
        }

    def _contexte_formulaire(
        self, _requete: Request, _base: BaseDonnees
    ) -> dict:
        """Contexte commun aux formulaires : référentiels et personnes.

        La déroulante de prestation propose les libellés calculés des
        couples actifs — « Nom — Détails » ou « Nom » seul — le couple
        est décomposé à l'enregistrement (125).
        """
        _referentiels = ReferentielRepository(_base)
        return {
            "requete": _requete,
            "referentiels": {
                "statut_contact": _referentiels.lister("statut_contact"),
                "prestation": _referentiels.lister("prestation"),
                "action_contact": _referentiels.lister(
                    "action_contact"
                ),
                "action_photographe": _referentiels.lister(
                    "action_photographe"
                ),
                "canal": _referentiels.lister("canal"),
                "provenance": _referentiels.lister("provenance"),
            },
            "personnes": PersonneRepository(_base).lister(),
        }

    @staticmethod
    def _defauts_obligatoires(_base: BaseDonnees) -> dict[str, str]:
        """Valeurs par défaut des listes à valeur obligatoire unique (133).

        Chaque liste dont le référentiel porte une valeur obligatoire
        unique la présente par défaut : « Demande » pour l'action du
        contact, « Réponse » pour l'action de la photographe (142).
        La résolution passe par l'identité suivie (117) : un renommage
        ultérieur est suivi.
        """
        _referentiels = ReferentielRepository(_base)

        def _nom(_table: str, _role: str) -> str:
            return _referentiels.nom_obligatoire(_table, _role) or ""

        return {
            "prestation": _nom("prestation", "prestation_non_definie"),
            "canal": _nom("canal", "canal_non_defini"),
            "canal2": _nom("canal", "canal_non_defini"),
            "provenance": _nom("provenance", "provenance_non_definie"),
            "action_public": _nom("action_contact", "action_demande"),
            "action_photographe": _nom(
                "action_photographe", "action_reponse"
            ),
            "statut_contact": _nom("statut_contact", "statut_prospect"),
        }

    def _normaliser_defauts(
        self,
        _base: BaseDonnees,
        _valeurs: dict[str, str],
        _champs: tuple[str, ...] | None = None,
    ) -> None:
        """Repli d'un champ vide sur la valeur obligatoire par défaut (133).

        Les listes concernées n'offrent plus de choix vide : un champ
        vide ne peut plus venir du formulaire. Ce repli défensif couvre
        un POST forgé, avant toute validation ; un champ renseigné
        n'est jamais modifié. ``_champs`` restreint la passe : le
        formulaire de modification d'un dossier la limite à la
        prestation et au statut, les autres champs du formulaire
        n'étant pas des listes obligatoires.
        """
        _defauts = self._defauts_obligatoires(_base)
        for _champ, _defaut in _defauts.items():
            if _champs is not None and _champ not in _champs:
                continue
            if _champ in _valeurs and not _valeurs[_champ].strip():
                _valeurs[_champ] = _defaut

    @staticmethod
    def _personnes_connues(_base: BaseDonnees) -> list[dict]:
        """Données des personnes actives pour la remontée (94, 98, us-175).

        Chaque entrée porte le nom, sa clé normalisée (même règle que
        l'anti-doublon), toutes ses coordonnées par type et le statut
        stocké. Réservé aux écrans « + Dossier » : le formulaire
        d'événement n'embarque pas ces données.
        """
        return [
            {
                "nom": _personne.nom,
                "cle": PersonneRepository.normaliser_nom(_personne.nom),
                "telephone": list(_personne.telephones),
                "email": list(_personne.emails),
                "instagram": list(_personne.instagram),
                "statut": _personne.statut or "",
            }
            for _personne in PersonneRepository(_base).lister_actives()
        ]

    async def enregistrer_evenement(self, _requete: Request):
        """Enregistre un nouvel événement saisi depuis l'écran d'un dossier.

        Le dossier est obligatoire (111) : sans champ « dossier »
        valide, rien n'est enregistré et l'utilisateurice revient à la
        liste des dossiers. La personne et la prestation de
        l'événement viennent du dossier, jamais du formulaire. En cas
        d'erreur (date invalide, action inconnue), le formulaire est
        réaffiché avec toutes les valeurs saisies et un message à côté
        du champ concerné : rien n'est perdu.
        """
        self._verifier_origine(_requete)
        _valeurs = self._lire_formulaire(await _requete.form())
        _erreurs = self._verifier_saisie(_valeurs)
        _dossier_id = self._optionnel_entier(_valeurs["dossier"])
        if _dossier_id is None:
            return RedirectResponse("/", status_code=303)
        _base = self._ouvrir_base()
        try:
            _dossier = DossierRepository(_base).obtenir(_dossier_id)
            if _dossier is None:
                return RedirectResponse("/", status_code=303)
            # Personne et prestation portées par le dossier (111) :
            # elles voyagent dans les valeurs internes, jamais saisies.
            _personne = PersonneRepository(_base).obtenir(
                _dossier.personne_id
            )
            if _personne is not None:
                _valeurs["personne"] = _personne.nom
            _valeurs["prestation"] = _dossier.prestation or ""
            _valeurs["detail_prestation"] = _dossier.prestation_detail or ""
            # Un parcours vide (POST forgé, 133) retombe sur la
            # valeur obligatoire par défaut.
            self._normaliser_defauts(_base, _valeurs)
            _erreurs.update(self._verifier_actions_actives(_base, _valeurs))
        finally:
            _base.fermer()
        if _erreurs:
            return self._reafficher_formulaire(_requete, _valeurs, _erreurs)

        _evenement = self._construire_evenement(_valeurs)
        _base = self._ouvrir_base()
        try:
            _identifiant = SuiviRepository(_base).ajouter(_evenement)
            # L'événement est durablement enregistré avant la redirection :
            # un simple rafraîchissement de la page ne peut pas le dupliquer.
            _base.valider()
        except Exception:
            _base.annuler()
            raise
        finally:
            _base.fermer()
        return self._rediriger_evenement(_dossier_id)

    # ------------------------------------------------------------------
    # Modification
    # ------------------------------------------------------------------

    def page_modifier(self, _requete: Request, _identifiant: int):
        """Affiche le formulaire prérempli pour corriger un événement."""
        _base = self._ouvrir_base()
        try:
            _evenement = SuiviRepository(_base).obtenir(_identifiant)
            if _evenement is None:
                raise HTTPException(status_code=404, detail="Événement inconnu")
            _contexte = self._contexte_page(_requete)
            _defauts = self._defauts_obligatoires(_base)
            _valeurs = self._valeurs_depuis_evenement(_evenement, _defauts)
            # Le dossier de l'événement n'apparaît pas dans le
            # formulaire et n'est pas modifiable (105) : la correction
            # conserve le rattachement stocké. Personne et prestation
            # non plus ne se saisissent plus (111) : les clés internes
            # de ``_valeurs`` portent les valeurs stockées, pour
            # l'enregistrement uniquement.
            _contexte["valeurs"] = _valeurs
            _contexte["defauts"] = _defauts
            _contexte["identifiant"] = _identifiant
            # Retour contextuel de l'abandon (« Fermer », « Tout
            # effacer ») : le seul point d'entrée de la modification
            # est la liste des événements de l'écran d'un dossier,
            # l'abandon y ramène (106). Sans dossier rattaché, la clé
            # reste absente et le gabarit retombe sur la liste.
            if _evenement.dossier_id:
                _dossier = DossierRepository(_base).obtenir(
                    _evenement.dossier_id
                )
                if _dossier is not None:
                    _contexte["dossier_actif"] = _dossier
            # La modification exige toujours le formulaire visible.
            _contexte["afficher_formulaire"] = True
        finally:
            _base.fermer()
        return self.modeles.TemplateResponse(_requete, "saisie.html", _contexte)

    async def modifier_evenement(
        self, _requete: Request, _identifiant: int
    ):
        """Enregistre la correction d'un événement existant.

        L'identifiant ne change pas : la correction ne crée pas de nouvel
        événement. Le rattachement au dossier ne change pas non plus : le
        `dossier_id` stocké est conservé tel quel (105). La personne et
        la prestation stockées prévalent sur tout POST (111) : la
        correction ne touche que la date et le parcours. Un identifiant
        inconnu est refusé (404).
        """
        self._verifier_origine(_requete)
        _valeurs = self._lire_formulaire(await _requete.form())
        # Les valeurs stockées priment sur toute valeur postée (105,
        # 111), y compris lors du ré-affichage après erreur.
        _base = self._ouvrir_base()
        try:
            _evenement = SuiviRepository(_base).obtenir(_identifiant)
            if _evenement is None:
                raise HTTPException(status_code=404, detail="Événement inconnu")
            _valeurs["dossier"] = (
                str(_evenement.dossier_id) if _evenement.dossier_id else ""
            )
            _valeurs["personne"] = _evenement.personne
            _valeurs["prestation"] = _evenement.prestation or ""
            _valeurs["detail_prestation"] = (
                _evenement.detail_prestation or ""
            )
            # Un parcours vide (POST forgé, 133) retombe sur la
            # valeur obligatoire par défaut.
            self._normaliser_defauts(_base, _valeurs)
        finally:
            _base.fermer()
        _erreurs = self._verifier_saisie(_valeurs)
        _base = self._ouvrir_base()
        try:
            _erreurs.update(self._verifier_actions_actives(_base, _valeurs))
        finally:
            _base.fermer()
        if _erreurs:
            return self._reafficher_formulaire(
                _requete, _valeurs, _erreurs, _identifiant=_identifiant
            )

        _base = self._ouvrir_base()
        try:
            if SuiviRepository(_base).obtenir(_identifiant) is None:
                raise HTTPException(status_code=404, detail="Événement inconnu")
            SuiviRepository(_base).mettre_a_jour(
                _identifiant, self._construire_evenement(_valeurs)
            )
            _base.valider()
        except HTTPException:
            raise
        except Exception:
            _base.annuler()
            raise
        finally:
            _base.fermer()
        _dossier = self._optionnel_entier(_valeurs["dossier"])
        return self._rediriger_evenement(_dossier)

    # ------------------------------------------------------------------
    # Suppression (avec confirmation explicite)
    # ------------------------------------------------------------------

    def page_supprimer(self, _requete: Request, _identifiant: int):
        """Affiche une page de confirmation avant toute suppression.

        La page rappelle la date et la personne concernées : la suppression
        ne se fait jamais en un clic depuis la liste. Si l'événement est
        le dernier de son dossier, aucun bouton de suppression n'est
        proposé : un dossier doit toujours contenir au moins un
        événement (122).
        """
        _base = self._ouvrir_base()
        try:
            _suivi = SuiviRepository(_base)
            _evenement = _suivi.obtenir(_identifiant)
            if _evenement is None:
                raise HTTPException(status_code=404, detail="Événement inconnu")
            _dernier_du_dossier = (
                _evenement.dossier_id is not None
                and _suivi.compter_par_dossier(_evenement.dossier_id) == 1
            )
        finally:
            _base.fermer()
        return self.modeles.TemplateResponse(
            _requete,
            "confirmation_suppression.html",
            {
                "requete": _requete,
                "evenement": _evenement,
                "identifiant": _identifiant,
                "dernier_du_dossier": _dernier_du_dossier,
            },
        )

    async def supprimer_evenement(self, _requete: Request, _identifiant: int):
        """Supprime définitivement un événement, après confirmation.

        Le dernier événement d'un dossier n'est jamais supprimé (122) :
        même via un POST forgé, la demande est refusée et ramenée à
        l'écran du dossier avec un bandeau d'erreur explicite.
        """
        self._verifier_origine(_requete)
        _base = self._ouvrir_base()
        try:
            _suivi = SuiviRepository(_base)
            _evenement = _suivi.obtenir(_identifiant)
            if _evenement is None:
                raise HTTPException(
                    status_code=404, detail="Événement inconnu"
                )
            _dossier = _evenement.dossier_id
            _suivi.supprimer(_identifiant)
            _base.valider()
        except HTTPException:
            raise
        except ValueError as _erreur:
            _base.annuler()
            _suffixe = urlencode({"erreur": str(_erreur)})
            _cible = f"/dossier/{_dossier}" if _dossier else "/"
            return RedirectResponse(
                f"{_cible}?{_suffixe}", status_code=303
            )
        except Exception:
            _base.annuler()
            raise
        finally:
            _base.fermer()
        return self._rediriger_evenement(_dossier)

    # ------------------------------------------------------------------
    # Paramétrage des listes déroulantes
    # ------------------------------------------------------------------

    def page_listes(self, _requete: Request):
        """Affiche les valeurs de chaque liste, avec leur gestion.

        Chaque valeur indique combien d'événements l'utilisent. Une valeur
        utilisée par au moins un événement ne peut pas être retirée
        (demande D75) : son bouton « Retirer » est désactivé. Une valeur
        obligatoire ne peut jamais être retirée, même non utilisée
        (117) : son bouton est désactivé et porte la mention
        « obligatoire ». Les prestations forment une section en
        colonnes (nom, détails — « non défini » si absent —,
        utilisation), gérées ligne par ligne (125).
        """
        _message = _requete.query_params.get("message", "")
        _message_erreur = _requete.query_params.get("erreur", "")
        _base = self._ouvrir_base()
        try:
            _referentiels = ReferentielRepository(_base)
            _parametres = ParametreRepository(_base)
            _contexte_parametres = {
                "seuil_alerte_jours": _parametres.obtenir(
                    "seuil_alerte_jours"
                ),
                "seuil_inactivite_jours": _parametres.obtenir(
                    "seuil_inactivite_jours"
                ),
            }
            _listes = []
            for _table in TABLES_FORMULAIRE:
                _valeurs = [
                    {
                        "nom": _valeur,
                        "utilisation": _referentiels.compter_utilisation(
                            _table, _valeur
                        ),
                        "obligatoire": _referentiels.est_obligatoire(
                            _table, _valeur
                        ),
                    }
                    for _valeur in _referentiels.lister(_table)
                ]
                _listes.append(
                    {
                        "cle": _table,
                        "libelle": LIBELLES_LISTES[_table],
                        "valeurs": _valeurs,
                    }
                )
                if _table == "statut_contact":
                    # Section « Prestations » (125) : une ligne par
                    # prestation, colonnes Nom / Détails (« non
                    # défini » si absent) / Utilisée par.
                    _lignes_prestations = []
                    for _nom, _detail in (
                        _referentiels.lister_prestations()
                    ):
                        _libelle = libelle_couple(_nom, _detail)
                        _lignes_prestations.append(
                            {
                                "nom": _nom,
                                "detail": _detail,
                                "detail_affiche": (
                                    _detail or DETAIL_NON_DEFINI
                                ),
                                "libelle": _libelle,
                                "utilisation": (
                                    _referentiels.compter_utilisation(
                                        "prestation", _libelle
                                    )
                                ),
                                "obligatoire": (
                                    _referentiels.est_obligatoire(
                                        "prestation", _libelle
                                    )
                                ),
                            }
                        )
                    _listes.append(
                        {
                            "cle": "prestation",
                            "libelle": LIBELLES_LISTES["prestation"],
                            "valeurs": _lignes_prestations,
                        }
                    )
        finally:
            _base.fermer()
        return self.modeles.TemplateResponse(
            _requete,
            "listes.html",
            {
                "requete": _requete,
                "listes": _listes,
                "parametres": _contexte_parametres,
                "message": _message,
                "message_erreur": _message_erreur,
            },
        )

    def page_modifier_prestation(self, _requete: Request):
        """Écran de correction d'une prestation (125).

        L'icône ✏️ de la section « Prestations » ouvre cet écran : le
        nom et le détail de la prestation sélectionnée y sont corrigés.
        Le formulaire poste vers la route de renommage existante, qui
        redirige vers « Listes » avec son bandeau habituel.
        """
        _nom = _requete.query_params.get("nom", "").strip()
        _detail = normaliser_detail(_requete.query_params.get("detail", ""))
        _base = self._ouvrir_base()
        try:
            if (
                ReferentielRepository(_base).identifier_couple(
                    _nom, _detail
                )
                is None
            ):
                raise HTTPException(
                    status_code=404, detail="Prestation inconnue"
                )
        finally:
            _base.fermer()
        return self.modeles.TemplateResponse(
            _requete,
            "modifier_prestation.html",
            {
                "requete": _requete,
                "nom": _nom,
                "detail": _detail,
                "detail_affiche": _detail or DETAIL_NON_DEFINI,
                "libelle": libelle_couple(_nom, _detail),
            },
        )

    async def enregistrer_parametres(self, _requete: Request):
        """Enregistre les seuils d'inactivité (R1-R7).

        Les deux valeurs doivent être des entiers strictement positifs ;
        sinon la demande est refusée avec un message, sans écriture.
        """
        self._verifier_origine(_requete)
        _formulaire = await _requete.form()
        _parametres: dict[str, str] = {}
        for _nom in ("seuil_alerte_jours", "seuil_inactivite_jours"):
            _parametres[_nom] = str(_formulaire.get(_nom) or "").strip()
            if not self._seuil_valide(_parametres[_nom]):
                return self._rediriger_vers_listes(
                    "Les seuils doivent être des nombres entiers "
                    "d'au moins 1 jour.",
                    erreur=True,
                )
        _base = self._ouvrir_base()
        try:
            _depot = ParametreRepository(_base)
            for _nom, _valeur in _parametres.items():
                _depot.definir(_nom, _valeur)
            _base.valider()
        except Exception:
            _base.annuler()
            raise
        finally:
            _base.fermer()
        return self._rediriger_vers_listes(
            "Seuils d'inactivité enregistrés."
        )

    @staticmethod
    def _seuil_valide(_valeur: str) -> bool:
        """Un seuil est valide s'il est entier et strictement positif."""
        try:
            return int(_valeur) > 0
        except ValueError:
            return False

    async def ajouter_valeur_liste(self, _requete: Request):
        """Ajoute une valeur à une liste déroulante.

        Pour les prestations (125), l'ajout est décomposé en deux
        champs — nom (requis) et détail (optionnel) : le couple est
        créé, ou réactivé s'il existait retiré.
        """
        self._verifier_origine(_requete)
        _formulaire = await _requete.form()
        _table, _valeur, _message = self._lire_demande_liste(_formulaire)
        if _message:
            return self._rediriger_vers_listes(_message)
        if not _valeur.strip():
            return self._rediriger_vers_listes(
                "La valeur à ajouter ne peut pas être vide."
            )
        _base = self._ouvrir_base()
        try:
            _referentiels = ReferentielRepository(_base)
            if _table == "prestation":
                _detail = str(_formulaire.get("detail") or "").strip()
                _message = self._verifier_separateur_prestation(
                    _valeur, _detail
                )
                if _message:
                    return self._rediriger_vers_listes(
                        _message, erreur=True
                    )
                _cree = _referentiels.ajouter_prestation(
                    _valeur.strip(), _detail
                )
                _libelle = libelle_couple(_valeur.strip(), _detail)
            else:
                _cree = _referentiels.ajouter(_table, _valeur.strip())
                _libelle = _valeur.strip()
            _base.valider()
        except Exception:
            _base.annuler()
            raise
        finally:
            _base.fermer()
        return self._rediriger_vers_listes(
            f"« {_libelle} » ajouté à la liste {_table}."
            if _cree
            else f"« {_libelle} » était déjà dans la liste {_table}."
        )

    async def renommer_valeur_liste(self, _requete: Request):
        """Renomme une valeur : les événements existants suivent le changement.

        Pour une prestation (125), la correction porte sur le nom et le
        détail de la ligne sélectionnée, cette ligne seulement : « non
        défini » comme nouveau détail supprime le détail.
        """
        self._verifier_origine(_requete)
        _formulaire = await _requete.form()
        _table, _ancienne, _message = self._lire_demande_liste(
            _formulaire, champ_valeur="ancienne"
        )
        if _message:
            return self._rediriger_vers_listes(_message)
        _nouvelle = str(_formulaire.get("nouvelle") or "").strip()
        if not _ancienne.strip() or not _nouvelle:
            return self._rediriger_vers_listes(
                "Le renommage exige l'ancien et le nouveau nom."
            )
        _ancien_detail = ""
        _nouveau_detail = ""
        if _table == "prestation":
            _ancien_detail = str(_formulaire.get("ancien_detail") or "")
            _nouveau_detail = str(
                _formulaire.get("nouveau_detail") or ""
            ).strip()
            _message = self._verifier_separateur_prestation(
                _nouvelle, _nouveau_detail
            )
            if _message:
                return self._rediriger_vers_listes(_message, erreur=True)
        _base = self._ouvrir_base()
        try:
            _referentiels = ReferentielRepository(_base)
            if _table == "prestation":
                _renomme = _referentiels.renommer_prestation(
                    _ancienne.strip(),
                    _ancien_detail,
                    _nouvelle,
                    _nouveau_detail,
                )
            else:
                _renomme = _referentiels.renommer(
                    _table, _ancienne.strip(), _nouvelle
                )
            _base.valider()
        except Exception:
            _base.annuler()
            raise
        finally:
            _base.fermer()
        if _table == "prestation":
            _ancien_libelle = libelle_couple(
                _ancienne.strip(), _ancien_detail
            )
            _nouveau_libelle = libelle_couple(
                _nouvelle, normaliser_detail(_nouveau_detail)
            )
        else:
            _ancien_libelle = _ancienne.strip()
            _nouveau_libelle = _nouvelle
        if _renomme:
            return self._rediriger_vers_listes(
                f"« {_ancien_libelle} » renommé en « {_nouveau_libelle} »."
            )
        return self._rediriger_vers_listes(
            f"Impossible de renommer « {_ancien_libelle} » : "
            "valeur introuvable ou nouveau nom déjà pris."
        )

    async def retirer_valeur_liste(self, _requete: Request):
        """Retire une valeur des listes, si aucun événement ne l'utilise.

        Une valeur utilisée par au moins un événement ne peut pas être
        retirée (demande D75) : la demande est refusée avec un message
        d'erreur et la base n'est pas modifiée. Une valeur obligatoire ne
        peut jamais être retirée, même non utilisée (117).
        """
        self._verifier_origine(_requete)
        _formulaire = await _requete.form()
        _table, _valeur, _message = self._lire_demande_liste(
            _formulaire, champ_valeur="ancienne"
        )
        if _message:
            return self._rediriger_vers_listes(_message, erreur=True)
        if not _valeur.strip():
            return self._rediriger_vers_listes(
                "La valeur à retirer ne peut pas être vide.", erreur=True
            )
        _detail = str(_formulaire.get("detail") or "").strip()
        _base = self._ouvrir_base()
        try:
            _referentiels = ReferentielRepository(_base)
            if _table == "prestation":
                # Le retrait porte sur la prestation (le couple)
                # sélectionnée, avec son détail (125).
                _libelle = libelle_couple(_valeur.strip(), _detail)
            else:
                _libelle = _valeur.strip()
            _obligatoire = _referentiels.est_obligatoire(
                _table, _libelle
            )
            if _obligatoire:
                return self._rediriger_vers_listes(
                    f"Impossible de retirer « {_libelle} » : "
                    "valeur obligatoire pour le fonctionnement "
                    "de l'application.",
                    erreur=True,
                )
            _utilisations = _referentiels.compter_utilisation(
                _table, _libelle
            )
            if _utilisations:
                return self._rediriger_vers_listes(
                    f"Impossible de retirer « {_libelle} » : "
                    f"{_utilisations} événement(s) l'utilisent encore.",
                    erreur=True,
                )
            if _table == "prestation":
                _retire = _referentiels.retirer_prestation(
                    _valeur.strip(), _detail
                )
            else:
                _retire = _referentiels.retirer(_table, _libelle)
            _base.valider()
        except Exception:
            _base.annuler()
            raise
        finally:
            _base.fermer()
        if not _retire:
            return self._rediriger_vers_listes(
                f"« {_libelle} » n'est pas dans la liste {_table}.",
                erreur=True,
            )
        return self._rediriger_vers_listes(
            f"« {_libelle} » retiré de la liste {_table}."
        )

    # ------------------------------------------------------------------
    # Pages KPI
    # ------------------------------------------------------------------

    def page_kpi(self, _requete: Request):
        """Affiche la page de consultation des KPI avec filtres."""
        _base = self._ouvrir_base()
        try:
            _evenements = self._normaliser_evenements_kpi(
                _base, SuiviRepository(_base).lister()
            )
            _annees = self._obtenir_annees(_evenements)

            # Lire les paramètres de filtrage
            _indicateur_nom = _requete.query_params.get("indicateur", "")
            _annee_debut = _requete.query_params.get("annee_debut", "")
            _mois_debut = _requete.query_params.get("mois_debut", "")
            _annee_fin = _requete.query_params.get("annee_fin", "")
            _mois_fin = _requete.query_params.get("mois_fin", "")

            # Bornes effectives de la période : les composantes vides sont
            # résolues sur les couples (année, mois) min/max des événements.
            _debut, _fin = self._bornes_periode_resolues(
                _evenements, _annee_debut, _mois_debut, _annee_fin, _mois_fin
            )

            # Filtrer les événements selon la période
            _evenements_filtres = self._filtrer_par_bornes(
                _evenements, _debut, _fin
            )

            # Trouver l'indicateur sélectionné
            _indicateur_classe = None
            _lignes_indicateur = []
            _lignes_detail: list = []
            _indicateur_libelle = ""
            _indicateur_description = ""
            _indicateur_dimensions = []

            if _indicateur_nom:
                for _indic_classe in REGISTRE_INDICATEURS:
                    if _indic_classe.__name__ == _indicateur_nom:
                        _indicateur_classe = _indic_classe
                        _indicateur = _indic_classe()
                        # Les indicateurs avec calculer_periode ont besoin
                        # de tous les événements + les bornes de la période.
                        if hasattr(_indicateur, "calculer_periode"):
                            _lignes_indicateur = _indicateur.calculer_periode(
                                _evenements, _debut, _fin
                            )
                        else:
                            _lignes_indicateur = _indicateur.calculer(
                                _evenements_filtres
                            )
                        # Détail (demandes/réponses ou confirmations) quand
                        # l'indicateur le fournit : le tableau recalcule
                        # alors le taux agrégé au lieu de sommer les taux.
                        if hasattr(_indicateur, "calculer_detail"):
                            _lignes_detail = _indicateur.calculer_detail(
                                _evenements_filtres
                            )
                        elif hasattr(_indicateur, "calculer_detail_periode"):
                            _lignes_detail = (
                                _indicateur.calculer_detail_periode(
                                    _evenements, _debut, _fin
                                )
                            )
                        _indicateur_libelle = _indic_classe.libelle
                        _indicateur_description = _indic_classe.description
                        _indicateur_dimensions = list(_indic_classe.dimensions)
                        break
            
            # Tableau de bord : synthèses de tous les indicateurs quand
            # aucun n'est sélectionné.
            _tableau_de_bord = []
            if not _indicateur_nom:
                _tableau_de_bord = self._construire_tableau_de_bord(
                    _evenements,
                    _annee_debut, _mois_debut, _annee_fin, _mois_fin,
                )
            
            _contexte = {
                "requete": _requete,
                "indicateurs_disponibles": [
                    {"nom": _indic.__name__, "libelle": _indic.libelle}
                    for _indic in REGISTRE_INDICATEURS
                ],
                "annees_disponibles": sorted(_annees),
                "indicateur_selectionne": _indicateur_nom,
                "annee_debut": _annee_debut,
                "mois_debut": _mois_debut,
                "annee_fin": _annee_fin,
                "mois_fin": _mois_fin,
                "lignes_indicateur": _lignes_indicateur,
                "lignes_detail": _lignes_detail,
                "indicateur_libelle": _indicateur_libelle,
                "indicateur_description": _indicateur_description,
                "indicateur_dimensions": _indicateur_dimensions,
                "tableau_de_bord": _tableau_de_bord,
            }
        finally:
            _base.fermer()
        
        return self.modeles.TemplateResponse(_requete, "kpi.html", _contexte)

    def page_kpi_indicateur(self, _requete: Request, _indicateur: str):
        """Affiche une page dédiée pour un indicateur spécifique.
        
        Actuellement, seul le TauxGhosting a une page dédiée avec détail.
        """
        if _indicateur == "TauxGhosting":
            return self._page_ghosting_detail(_requete)
        
        # Pour les autres indicateurs, rediriger vers la page principale
        # avec l'indicateur présélectionné
        _params = dict(_requete.query_params)
        _params["indicateur"] = _indicateur
        return RedirectResponse(
            "/kpi?" + urlencode(_params), status_code=303
        )

    def _page_ghosting_detail(self, _requete: Request):
        """Affiche le détail du taux de ghosting avec demandes/réponses."""
        _base = self._ouvrir_base()
        try:
            _evenements = self._normaliser_evenements_kpi(
                _base, SuiviRepository(_base).lister()
            )
            _annees = self._obtenir_annees(_evenements)
            
            # Lire les paramètres de filtrage
            _annee_debut = _requete.query_params.get("annee_debut", "")
            _mois_debut = _requete.query_params.get("mois_debut", "")
            _annee_fin = _requete.query_params.get("annee_fin", "")
            _mois_fin = _requete.query_params.get("mois_fin", "")

            # Bornes effectives : composantes vides résolues sur min/max
            # des données (« Toutes les années » / « Tous les mois »).
            _debut, _fin = self._bornes_periode_resolues(
                _evenements, _annee_debut, _mois_debut, _annee_fin, _mois_fin
            )
            # Filtrer les événements selon la période
            _evenements_filtres = self._filtrer_par_bornes(
                _evenements, _debut, _fin
            )
            
            # Calculer le détail du ghosting
            _indicateur = TauxGhosting()
            _detail_ghosting = _indicateur.calculer_detail(_evenements_filtres)
            
            _contexte = {
                "requete": _requete,
                "annees_disponibles": sorted(_annees),
                "annee_debut": _annee_debut,
                "mois_debut": _mois_debut,
                "annee_fin": _annee_fin,
                "mois_fin": _mois_fin,
                "detail_ghosting": _detail_ghosting,
            }
        finally:
            _base.fermer()
        
        return self.modeles.TemplateResponse(
            _requete, "kpi_ghosting.html", _contexte
        )

    @staticmethod
    def _normaliser_evenements_kpi(
        _base: BaseDonnees, _evenements: list[EvenementSuivi]
    ) -> list[EvenementSuivi]:
        """Normalise les valeurs obligatoires pour les KPI (133).

        Un canal (ou canal de réponse) absent (NULL) désigne le même
        état que la valeur obligatoire du canal — regroupés sous son
        nom courant, résolu par identité. Les valeurs obligatoires
        d'action (« Demande », « Réponse », 142) sont des actions
        pleines : elles ne sont jamais neutralisées (une demande reste
        une demande, une réponse une réponse). Les événements sont
        remplacés, jamais modifiés en place, et la liste retourne
        intacte si le rôle du canal n'est pas suivi.
        """
        _defauts = ApplicationWeb._defauts_obligatoires(_base)
        _canal_defaut = _defauts["canal"]
        if not _canal_defaut:
            return _evenements

        def _normaliser(_evenement: EvenementSuivi) -> EvenementSuivi:
            return replace(
                _evenement,
                canal=_evenement.canal or _canal_defaut,
                canal2=_evenement.canal2 or _canal_defaut,
            )

        return [_normaliser(_evenement) for _evenement in _evenements]

    def _obtenir_annees(self, _evenements: list[EvenementSuivi]) -> set[int]:
        """Retourne l'ensemble des années présentes dans les événements."""
        return {_ev.annee for _ev in _evenements}

    def _bornes_periode_resolues(
        self,
        _evenements: list[EvenementSuivi],
        _annee_debut: str,
        _mois_debut: str,
        _annee_fin: str,
        _mois_fin: str,
    ) -> tuple[tuple[int, int] | None, tuple[int, int] | None]:
        """Résout les bornes (année, mois) effectives de la période demandée.

        Règles de résolution :
        - Année vide + mois vide : couple min/max des événements (toute la
          période disponible).
        - Année renseignée + mois vide (« Tous les mois ») : 1 pour le début,
          12 pour la fin (toute l'année sélectionnée).
        - Année renseignée + mois renseigné : valeurs fournies telles quelles.
        - Si la base est vide et qu'aucune année n'est fournie, les bornes
          restent ``None`` (aucun filtrage, aucune donnée).

        :returns: ``(début, fin)`` avec ``début``/``fin`` en ``(année, mois)``
            ou ``None`` quand la borne n'est pas contrainte.
        """
        _bornes = _bornes_annees_mois(_evenements)
        _a_d = int(_annee_debut) if _annee_debut else (
            _bornes[0][0] if _bornes else None
        )
        _m_d = int(_mois_debut) if _mois_debut else (
            1 if _annee_debut else (_bornes[0][1] if _bornes else None)
        )
        _a_f = int(_annee_fin) if _annee_fin else (
            _bornes[1][0] if _bornes else None
        )
        _m_f = int(_mois_fin) if _mois_fin else (
            12 if _annee_fin else (_bornes[1][1] if _bornes else None)
        )
        _debut = (_a_d, _m_d) if _a_d else None
        _fin = (_a_f, _m_f) if _a_f else None
        return _debut, _fin

    def _filtrer_par_bornes(
        self,
        _evenements: list[EvenementSuivi],
        _debut: tuple[int, int] | None,
        _fin: tuple[int, int] | None,
    ) -> list[EvenementSuivi]:
        """Filtre les événements entre les bornes (année, mois) résolues."""
        return self._filtrer_par_periode(
            _evenements,
            str(_debut[0]) if _debut else "",
            str(_debut[1]) if _debut else "",
            str(_fin[0]) if _fin else "",
            str(_fin[1]) if _fin else "",
        )

    def _filtrer_par_periode(
        self,
        _evenements: list[EvenementSuivi],
        _annee_debut: str,
        _mois_debut: str,
        _annee_fin: str,
        _mois_fin: str,
    ) -> list[EvenementSuivi]:
        """Filtre les événements selon une période.
        
        :param _annee_debut: Année de début (vide = pas de filtre)
        :param _mois_debut: Mois de début (vide = pas de filtre)
        :param _annee_fin: Année de fin (vide = pas de filtre)
        :param _mois_fin: Mois de fin (vide = pas de filtre)
        :returns: Liste filtrée des événements
        """
        _resultat = _evenements
        
        # Convertir les paramètres en entiers
        _a_debut = int(_annee_debut) if _annee_debut else None
        _m_debut = int(_mois_debut) if _mois_debut else None
        _a_fin = int(_annee_fin) if _annee_fin else None
        _m_fin = int(_mois_fin) if _mois_fin else None
        
        # Si aucune date de début n'est spécifiée, on prend la plus ancienne
        if _a_debut is None and _m_debut is None:
            _a_debut = min((_ev.annee for _ev in _resultat), default=None)
            if _a_debut is not None:
                _m_debut = 1
        
        # Si aucune date de fin n'est spécifiée, on prend la plus récente
        if _a_fin is None and _m_fin is None:
            _a_fin = max((_ev.annee for _ev in _resultat), default=None)
            if _a_fin is not None:
                _m_fin = 12
        
        # Filtrer
        if _a_debut is not None:
            _resultat = [
                _ev for _ev in _resultat
                if (_ev.annee > _a_debut) or (
                    _ev.annee == _a_debut and _ev.mois >= (_m_debut or 1)
                )
            ]
        
        if _a_fin is not None:
            _resultat = [
                _ev for _ev in _resultat
                if (_ev.annee < _a_fin) or (
                    _ev.annee == _a_fin and _ev.mois <= (_m_fin or 12)
                )
            ]
        
        return _resultat

    def _construire_tableau_de_bord(
        self,
        _tous_evenements: list[EvenementSuivi],
        _annee_debut: str,
        _mois_debut: str,
        _annee_fin: str,
        _mois_fin: str,
    ) -> list[dict]:
        """Construit les cartes de synthèse du tableau de bord.

        Pour chaque indicateur du registre, calcule le total sur la
        période filtrée et la série mensuelle pour le sparkline.

        :param _tous_evenements: tous les événements (pas filtrés), pour
            permettre aux indicateurs de conversion de voir les demandes
            antérieures.
        :returns: liste de dicts avec nom, libelle, total, pourcentage,
            serie (liste de [label, valeur]) et lien vers le détail.
        """
        _cartes = []
        _params_filtres = {
            _k: _v
            for _k, _v in {
                "annee_debut": _annee_debut,
                "mois_debut": _mois_debut,
                "annee_fin": _annee_fin,
                "mois_fin": _mois_fin,
            }.items()
            if _v
        }
        # Bornes de période résolues : composantes vides = min/max des
        # données (« Toutes les années » / « Tous les mois » explicites).
        _debut, _fin = self._bornes_periode_resolues(
            _tous_evenements, _annee_debut, _mois_debut, _annee_fin, _mois_fin
        )
        # Événements filtrés pour les indicateurs classiques
        _evenements_filtres = self._filtrer_par_bornes(
            _tous_evenements, _debut, _fin
        )
        for _classe in REGISTRE_INDICATEURS:
            _indicateur = _classe()
            if hasattr(_indicateur, "calculer_periode"):
                _lignes = _indicateur.calculer_periode(
                    _tous_evenements, _debut, _fin
                )
            else:
                _lignes = _indicateur.calculer(_evenements_filtres)
            _est_pourcentage = _classe.__name__ in ("TauxGhosting", "TauxConversion")
            # Total : somme des lignes « Tous » (indicateurs conversions),
            # sinon moyenne pour les %, sinon somme de toutes les lignes.
            _lignes_tous = [
                _l for _l in _lignes if _l.dimensions[0] == "Tous"
            ]
            if hasattr(_indicateur, "taux_global_periode"):
                # Taux recalculé depuis les compteurs (confirmations /
                # demandes ouvertes), jamais une moyenne de taux par canal.
                _total = _indicateur.taux_global_periode(
                    _tous_evenements, _debut, _fin
                )
            elif _lignes_tous:
                if _est_pourcentage:
                    # Taux : moyenne pondérée = somme conf / somme demandeurs,
                    # mais on n'a que les taux par canal ; on fait la moyenne simple
                    # des taux canal (approximation acceptable pour la carte).
                    _total = sum(_l.valeur for _l in _lignes_tous) / len(_lignes_tous)
                else:
                    _total = sum(_l.valeur for _l in _lignes_tous)
            elif _est_pourcentage and _lignes:
                _total = sum(_ligne.valeur for _ligne in _lignes) / len(_lignes)
            else:
                _total = sum(_ligne.valeur for _ligne in _lignes)
            
            # Série mensuelle pour le sparkline : regrouper par (année, mois)
            # ou (année, canal) selon les dimensions de l'indicateur.
            _serie: list[tuple[str, float]] = []
            _par_cle: dict[tuple, float] = {}
            for _ligne in _lignes:
                if _ligne.dimensions[0] == "Tous":
                    continue
                _cle = tuple(_ligne.dimensions[:2])
                _par_cle[_cle] = _par_cle.get(_cle, 0.0) + _ligne.valeur
            for _cle in sorted(_par_cle):
                if len(_cle) >= 2 and isinstance(_cle[1], int):
                    _label = f"{_cle[0]}-{_cle[1]:02d}"
                else:
                    _label = " ".join(str(_v) for _v in _cle)
                _serie.append((_label, _par_cle[_cle]))
            
            # Lien vers le détail avec filtres conservés
            _params = dict(_params_filtres)
            _params["indicateur"] = _classe.__name__
            _lien = "/kpi?" + urlencode(_params)
            
            _cartes.append({
                "nom": _classe.__name__,
                "libelle": _classe.libelle,
                "total": _total,
                "pourcentage": _est_pourcentage,
                # TauxGhosting est un ratio 0-1 (×100 pour l'affichage) ;
                # TauxConversion est déjà en pourcentage 0-100.
                "ratio": _classe.__name__ == "TauxGhosting",
                "serie": _serie,
                "lien": _lien,
            })
        return _cartes

    def _lire_demande_liste(
        self, _formulaire, champ_valeur: str = "valeur"
    ) -> tuple[str, str, str]:
        """Lit la table et la valeur d'une demande de gestion de liste.

        :returns: (table, valeur, message d'erreur éventuel). La table
            doit être l'une des listes du formulaire ; sinon la demande
            est refusée avec un message clair.
        """
        _table = str(_formulaire.get("table") or "")
        if _table not in TABLES_GESTION:
            return "", "", f"Liste inconnue : {_table or '(vide)'}."
        return _table, str(_formulaire.get(champ_valeur) or ""), ""

    @staticmethod
    def _verifier_separateur_prestation(*_champs: str) -> str:
        """Message d'erreur si un champ de prestation contient « — ».

        Le séparateur est réservé au libellé d'affichage d'un couple
        « Nom — Détail » : l'interdire dans les valeurs décomposées
        évite de recréer des prestations fusionnées (125).
        """
        for _champ in _champs:
            if SEPARATEUR_COUPLE.strip() in _champ:
                return (
                    "Le nom et le détail d'une prestation ne peuvent "
                    "pas contenir le séparateur "
                    f"« {SEPARATEUR_COUPLE.strip()} »."
                )
        return ""

    def _rediriger_vers_listes(
        self, _message: str, erreur: bool = False
    ) -> RedirectResponse:
        """Redirige vers la page des listes, avec un message affiché.

        :param erreur: True pour un message d'erreur (bandeau rouge),
            False pour un message de succès (bandeau vert).
        """
        _parametre = "erreur" if erreur else "message"
        return RedirectResponse(
            f"/listes?{_parametre}={quote(_message)}", status_code=303
        )

    # ------------------------------------------------------------------
    # Connecteur Google Analytics 4 (GA4)
    # ------------------------------------------------------------------

    def page_ga4(self, _requete: Request):
        """Affiche la page du connecteur GA4 (formulaire et relevés).

        La page propose la période à récupérer et affiche le dernier
        relevé enregistré en base (date et origine), import du classeur
        ou API.
        """
        _base = self._ouvrir_base()
        try:
            _releve = GoogleAnalyticsRepository(_base).dernier_releve()
        finally:
            _base.fermer()
        _contexte = {
            "requete": _requete,
            "property_id": os.environ.get("KPI_GA4_PROPERTY_ID", ""),
            "chemin_cle": os.environ.get(
                "KPI_GA4_CREDENTIALS", ga4.CHEMIN_CLE_DEFAUT
            ),
            "dernier_releve": _releve,
            "annee_courante": date.today().year,
            "message_info": _requete.query_params.get("message_info", ""),
            "message_erreur": _requete.query_params.get("erreur", ""),
        }
        return self.modeles.TemplateResponse(
            _requete, "ga4.html", _contexte
        )

    async def recuperer_donnees_ga4(
        self, _requete: Request
    ) -> RedirectResponse:
        """Récupère les données GA4 de la période puis les enregistre.

        Chaque mois de la période est enregistré avec
        ``origine="api"`` dans les tables GA : le remplacement des
        valeurs existantes (et non leur duplication) est garanti par
        les méthodes idempotentes du dépôt. Toute erreur (clé absente,
        propriété inaccessible, période invalide) redirige vers la page
        avec un message clair, sans rien écrire en base.
        """
        self._verifier_origine(_requete)
        _formulaire = await _requete.form()
        _property_id = str(_formulaire.get("property_id") or "").strip()
        _annee_debut = str(_formulaire.get("annee_debut") or "").strip()
        _mois_debut = str(_formulaire.get("mois_debut") or "").strip()
        _annee_fin = str(_formulaire.get("annee_fin") or "").strip()
        _mois_fin = str(_formulaire.get("mois_fin") or "").strip()
        _chemin_cle = os.environ.get(
            "KPI_GA4_CREDENTIALS", ga4.CHEMIN_CLE_DEFAUT
        )
        try:
            if not _property_id.isdigit():
                if _property_id.upper().startswith("G-"):
                    raise ErreurGA4(
                        "« G-… » est l'ID de mesure du flux de données, "
                        "pas le Property ID : saisissez le nombre "
                        "affiché dans GA4 (Admin → Propriété → Détails "
                        "de la propriété)."
                    )
                raise ErreurGA4(
                    "Identifiant de propriété GA4 manquant ou non "
                    "numérique : saisissez le « Property ID », le "
                    "nombre affiché dans GA4 (Admin → Propriété → "
                    "Détails de la propriété)."
                )
            try:
                _annees_mois = [
                    int(_valeur)
                    for _valeur in (
                        _annee_debut, _mois_debut, _annee_fin, _mois_fin
                    )
                ]
            except ValueError:
                raise ErreurGA4(
                    "Période invalide : l'année et le mois de chaque "
                    "borne doivent être des nombres."
                ) from None
            _rapport = ga4.recuperer_periode(
                _property_id, _chemin_cle, *_annees_mois
            )
            _base = self._ouvrir_base()
            try:
                _depot = GoogleAnalyticsRepository(_base)
                for _mois in _rapport["mois"]:
                    _depot.enregistrer_visiteurs(
                        _mois["annee"],
                        _mois["mois"],
                        _mois["visiteurs"],
                        _origine="api",
                    )
                    for _canal, _visiteurs in _mois["canaux"].items():
                        _depot.enregistrer_canal(
                            _mois["annee"],
                            _mois["mois"],
                            _canal,
                            _visiteurs,
                            _origine="api",
                        )
                    for _terme, _occurrences in _mois["requetes"].items():
                        _depot.enregistrer_requete(
                            _mois["annee"],
                            _mois["mois"],
                            _terme,
                            _occurrences,
                            _origine="api",
                        )
                _base.valider()
            except Exception:
                _base.annuler()
                raise
            finally:
                _base.fermer()
        except ErreurGA4 as _erreur:
            return RedirectResponse(
                f"/ga4?erreur={quote(str(_erreur))}", status_code=303
            )
        return RedirectResponse(
            "/ga4?message_info="
            + quote(f"{_rapport['nb_mois']} mois récupérés depuis GA4."),
            status_code=303,
        )

    # ------------------------------------------------------------------
    # Aides communes
    # ------------------------------------------------------------------

    def _contexte_page(self, _requete: Request) -> dict:
        """Contexte du formulaire d'événement : référentiels du parcours.

        Le formulaire travaille dans le contexte d'un dossier et ne
        saisit ni personne ni prestation (111) : seules les listes
        fermées du parcours (actions, canaux, provenances) embarquent.
        """
        _base = self._ouvrir_base()
        try:
            _referentiels = ReferentielRepository(_base)
            return {
                "requete": _requete,
                "referentiels": {
                    "action_contact": _referentiels.lister(
                        "action_contact"
                    ),
                    "action_photographe": _referentiels.lister(
                        "action_photographe"
                    ),
                    "canal": _referentiels.lister("canal"),
                    "provenance": _referentiels.lister("provenance"),
                },
            }
        finally:
            _base.fermer()

    def _lire_page(self, _requete: Request, _total_pages: int) -> int:
        """Lit le numéro de page demandé, borné entre 1 et le total."""
        try:
            _page = int(_requete.query_params.get("page", "1") or "1")
        except ValueError:
            _page = 1
        return max(1, min(_page, _total_pages))

    def _url_page(self, _requete: Request, _page: int) -> str:
        """Construit l'URL d'une page de la liste, filtres conservés."""
        _params = dict(_requete.query_params)
        _params["page"] = str(_page)
        return "/?" + urlencode(_params)

    def _lire_formulaire(self, _formulaire) -> dict[str, str]:
        """Extrait les champs du formulaire (chaîne vide si absents)."""
        return {
            _champ: str(_formulaire.get(_champ) or "")
            for _champ in CHAMPS_FORMULAIRE
        }

    def _verifier_saisie(self, _valeurs: dict) -> dict[str, str]:
        """Vérifie la validité de la date (seule saisie obligatoire, 111).

        :returns: dictionnaire champ -> message d'erreur (vide si tout va bien).
        """
        _erreurs: dict[str, str] = {}
        try:
            date.fromisoformat(_valeurs["date"])
        except ValueError:
            _erreurs["date"] = "La date saisie n'est pas valide (jj/mm/aaaa)."
        return _erreurs

    def _verifier_actions_actives(
        self, _base: BaseDonnees, _valeurs: dict
    ) -> dict[str, str]:
        """Vérifie que les actions saisies sont des valeurs actives du référentiel.

        Liste fermée côté saisie web : une action inconnue ou retirée
        (``actif = 0``) est refusée, le formulaire est réaffiché avec un
        message. L'import Excel conserve la création automatique.

        :returns: dictionnaire champ -> message d'erreur (vide si OK).
        """
        _erreurs: dict[str, str] = {}
        _referentiels = ReferentielRepository(_base)
        # Depuis 142, les actions vivent dans deux référentiels
        # distincts : chaque colonne est validée contre le sien.
        for _champ, _table in (
            ("action_public", "action_contact"),
            ("action_photographe", "action_photographe"),
        ):
            _valeur = _valeurs[_champ].strip()
            if _valeur and not _referentiels.est_active(_table, _valeur):
                _erreurs[_champ] = (
                    f"« {_valeur} » ne figure pas dans la liste des actions. "
                    "Choisissez une valeur dans la liste déroulante."
                )
        return _erreurs

    @staticmethod
    def _lire_coordonnees(_formulaire) -> dict[str, tuple[str, ...]]:
        """Lit les listes de coordonnées du POST (us-175).

        Chaque type arrive sous la clé « ``<champ>[]`` » (zones de
        saisie dynamiques) : les valeurs vides sont conservées telles
        quelles pour le réaffichage, leur nettoyage relève des
        vérifications et du dépôt.
        """
        return {
            _champ: tuple(
                str(_valeur)
                for _valeur in _formulaire.getlist(f"{_champ}[]")
            )
            for _champ in CHAMPS_COORDONNEES
        }

    def _verifier_coordonnees(
        self,
        _base: BaseDonnees,
        _valeurs: dict,
        _personne_existante: bool = False,
    ) -> dict[str, str]:
        """Vérifie les coordonnées saisies du formulaire « + Dossier ».

        Chaque coordonnée non vide doit être inutilisée hors la personne
        visée, et ne pas figurer deux fois dans la saisie (us-175). Une
        personne nouvelle doit posséder au moins une coordonnée ;
        pour une personne existante, une saisie vide laisse ses
        coordonnées enregistrées inchangées.

        :returns: dictionnaire champ -> message d'erreur (vide si OK).
        """
        _erreurs: dict[str, str] = {}
        _personnes = PersonneRepository(_base)
        _pid = _personnes.trouver_par_nom_normalise(
            _valeurs["personne"].strip()
        )
        if _pid is not None and not _personne_existante:
            return _erreurs
        if _pid is None and not any(
            _valeur.strip()
            for _champ in CHAMPS_COORDONNEES
            for _valeur in _valeurs[_champ]
        ):
            _erreurs["telephone"] = str(CoordonneeObligatoireError())
            return _erreurs
        _exclue = _pid if _personne_existante else 0
        for _champ, _table in zip(CHAMPS_COORDONNEES, TABLES_COORDONNEES):
            _saisies: list[str] = []
            for _rang, _valeur in enumerate(_valeurs[_champ], start=1):
                _valeur = _valeur.strip()
                if not _valeur:
                    continue
                if _valeur in _saisies:
                    _erreurs[_champ] = (
                        f"« {_valeur} » figure deux fois "
                        f"(ligne {_rang}) : une coordonnée ne peut pas "
                        "être saisie deux fois."
                    )
                    continue
                _saisies.append(_valeur)
                _proprietaire = _personnes.coordonnee_utilisee_par_autre(
                    _table, _valeur, _exclue
                )
                if _proprietaire:
                    _erreurs[_champ] = (
                        f"« {_valeur} » (ligne {_rang}) est déjà "
                        f"portée par « {_proprietaire} »."
                    )
        return _erreurs

    def _construire_evenement(self, _valeurs: dict) -> EvenementSuivi:
        """Construit l'événement à enregistrer depuis le formulaire.

        Les champs vides deviennent None : la date est la seule saisie
        obligatoire (111). La personne et la prestation ne viennent
        jamais du POST : les valeurs internes ont été alimentées depuis
        le dossier (à l'ajout) ou l'événement stocké (à la modification).
        Le dossier vide laisse les règles automatiques d'ouverture et
        de rattachement s'appliquer (D2).
        """
        return EvenementSuivi(
            date=date.fromisoformat(_valeurs["date"]),
            personne=_valeurs["personne"].strip(),
            action_public=_optionnel(_valeurs["action_public"]),
            canal=_optionnel(_valeurs["canal"]),
            provenance=_optionnel(_valeurs["provenance"]),
            prestation=_optionnel(_valeurs["prestation"]),
            detail_prestation=_optionnel(_valeurs["detail_prestation"]),
            action_photographe=_optionnel(_valeurs["action_photographe"]),
            canal2=_optionnel(_valeurs["canal2"]),
            dossier_id=(
                int(_valeurs["dossier"])
                if _valeurs["dossier"].isdigit()
                else None
            ),
            commentaire=_optionnel(_valeurs["commentaire"]),
        )

    def _rediriger_evenement(
        self, _dossier_id: int | None, _message: str = ""
    ) -> RedirectResponse:
        """Redirige vers l'écran du dossier touché, sinon la liste (R7).

        Un message informatif optionnel (ex. personne existante
        réutilisée) est transmis à la page de destination.
        """
        _params: dict[str, str] = {"enregistre": "1"}
        if _message:
            _params["message_info"] = _message
        _suffixe = urlencode(_params)
        if _dossier_id:
            return RedirectResponse(
                f"/dossier/{_dossier_id}?{_suffixe}", status_code=303
            )
        return RedirectResponse(f"/?{_suffixe}", status_code=303)

    @staticmethod
    def _optionnel_entier(_valeur: str) -> int | None:
        """Convertit une valeur de formulaire en entier, None si vide."""
        try:
            return int(str(_valeur).strip())
        except (TypeError, ValueError):
            return None

    def _reafficher_formulaire(
        self,
        _requete: Request,
        _valeurs: dict,
        _erreurs: dict[str, str],
        _identifiant: int | None = None,
    ):
        """Réaffiche le formulaire avec les valeurs saisies et les erreurs."""
        _base = self._ouvrir_base()
        try:
            _contexte = self._contexte_page(_requete)
            _contexte["defauts"] = self._defauts_obligatoires(_base)
            _contexte["valeurs"] = _valeurs
            _contexte["erreurs"] = _erreurs
            if _identifiant is not None:
                _contexte["identifiant"] = _identifiant
                # Le retour contextuel de l'abandon survit au
                # ré-affichage après erreur (106) : le dossier stocké
                # de l'événement a été replacé dans les valeurs par
                # ``modifier_evenement`` avant la validation.
                _dossier_id = self._optionnel_entier(
                    _valeurs.get("dossier", "")
                )
                if _dossier_id:
                    _dossier = DossierRepository(_base).obtenir(
                        _dossier_id
                    )
                    if _dossier is not None:
                        _contexte["dossier_actif"] = _dossier
            # En cas d'erreur, le formulaire reste visible.
            _contexte["afficher_formulaire"] = True
        finally:
            _base.fermer()
        return self.modeles.TemplateResponse(
            _requete, "saisie.html", _contexte, status_code=400
        )

    def _valeurs_depuis_evenement(
        self, _evenement: EvenementSuivi, _defauts: dict[str, str]
    ) -> dict[str, str]:
        """Prépare les valeurs du formulaire à partir d'un événement.

        Les clés ``personne``, ``prestation`` et ``detail_prestation``
        ne s'affichent pas (111) : elles portent les valeurs stockées
        jusqu'à :meth:`_construire_evenement`, qui les réenregistre
        telles quelles. Une valeur de parcours absente de
        l'événement stocké présente la valeur obligatoire par défaut
        (133) : la valeur stockée prime.
        """
        return {
            "date": _evenement.date.isoformat(),
            "personne": _evenement.personne,
            "dossier": (
                str(_evenement.dossier_id) if _evenement.dossier_id else ""
            ),
            "action_public": _evenement.action_public
            or _defauts["action_public"],
            "canal": _evenement.canal or _defauts["canal"],
            "provenance": _evenement.provenance or _defauts["provenance"],
            "prestation": _evenement.prestation or "",
            "detail_prestation": _evenement.detail_prestation or "",
            "action_photographe": _evenement.action_photographe
            or _defauts["action_photographe"],
            "canal2": _evenement.canal2 or _defauts["canal2"],
            "commentaire": _evenement.commentaire or "",
        }

    def _verifier_origine(self, _requete: Request) -> None:
        """Refuse les écritures venant d'un autre site (protection locale).

        Sans cette vérification, une page web malveillante consultée dans le
        même navigateur pourrait soumettre le formulaire silencieusement.
        """
        _origine = _requete.headers.get("origin")
        if _origine is None:
            return
        _hote = _requete.headers.get("host", "")
        if _origine.rsplit("//", 1)[-1] != _hote:
            raise HTTPException(
                status_code=403,
                detail="Écriture refusée : la requête vient d'un autre site.",
            )


def _optionnel(_valeur: str) -> str | None:
    """Convertit une chaîne de formulaire : vide (ou espaces) -> None."""
    _texte = _valeur.strip()
    return _texte or None
