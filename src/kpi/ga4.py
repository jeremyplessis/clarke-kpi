"""Client Google Analytics 4 (GA4) du projet KPI.

Ce module isole toute la logique d'appel à l'API GA4 : le reste de
l'application (routes web, tests) ne manipule jamais directement la
bibliothèque ``google-analytics-data``.

L'authentification se fait par un compte de service Google Cloud dont la
clé privée est un fichier JSON local (voir
``documentation/technique/connecteur-ga4.md`` pour la procédure de
création). Le fichier n'est jamais versionné (``.gitignore``).
"""

from __future__ import annotations

import calendar
from pathlib import Path

from google.api_core import exceptions as _exceptions_google
from google.analytics.data_v1beta import BetaAnalyticsDataClient
from google.analytics.data_v1beta.types import (
    DateRange,
    Dimension,
    Metric,
    RunReportRequest,
)

#: Chemin de la clé du compte de service, par défaut à la racine du projet.
CHEMIN_CLE_DEFAUT = "ga4-credentials.json"


class ErreurGA4(Exception):
    """Erreur du connecteur GA4, avec un message clair pour l'utilisatrice."""


class ConnecteurGA4:
    """Encapsule les appels à l'API Google Analytics Data (GA4).

    :param _chemin_cle: chemin du fichier JSON de clé du compte de
        service (absolu ou relatif au dossier de lancement).
    :param _client: client GA4 déjà construit, injecté par les tests ;
        ``None`` en production (le client est créé depuis la clé).
    """

    def __init__(
        self,
        _chemin_cle: str | Path = CHEMIN_CLE_DEFAUT,
        _client: BetaAnalyticsDataClient | None = None,
    ) -> None:
        """Charge la clé du compte de service (ou le client GA4 injecté)."""
        if _client is not None:
            self._client = _client
        else:
            self._client = self._charger_client(Path(_chemin_cle))

    @staticmethod
    def _charger_client(_chemin_cle: Path) -> BetaAnalyticsDataClient:
        """Construit le client GA4 depuis la clé JSON du compte de service.

        :raises ErreurGA4: si le fichier de clé est absent ou illisible.
        """
        if not _chemin_cle.is_file():
            raise ErreurGA4(
                "Clé du compte de service introuvable "
                f"({_chemin_cle}). Téléchargez la clé JSON depuis Google "
                "Cloud Console et placez-la à cet emplacement (voir la "
                "documentation « Connecteur GA4 »)."
            )
        try:
            return BetaAnalyticsDataClient.from_service_account_json(
                str(_chemin_cle)
            )
        except Exception as _erreur:  # clé malformée, format inattendu
            raise ErreurGA4(
                f"Clé du compte de service invalide ({_chemin_cle}) : "
                f"{_erreur}"
            ) from _erreur

    def _rapport(
        self,
        _property_id: str | int,
        _annee: int,
        _mois: int,
        _dimensions: list[str],
    ) -> list[dict[str, str]]:
        """Exécute un rapport GA4 sur un mois complet.

        :param _property_id: identifiant numérique de la propriété GA4.
        :param _dimensions: dimensions demandées (vide pour un total).
        :returns: liste de lignes, une par valeur de dimension,
            ``{dimension: valeur, "__total__": valeur}``.
        :raises ErreurGA4: si la propriété est inaccessible (identifiant
            inconnu, accès refusé, quota dépassé, réseau coupé...).
        """
        _debut = f"{_annee:04d}-{_mois:02d}-01"
        _dernier_jour = calendar.monthrange(_annee, _mois)[1]
        _fin = f"{_annee:04d}-{_mois:02d}-{_dernier_jour:02d}"
        _requete = RunReportRequest(
            property=f"properties/{_property_id}",
            date_ranges=[DateRange(start_date=_debut, end_date=_fin)],
            dimensions=[Dimension(name=_nom) for _nom in _dimensions],
            metrics=[Metric(name="totalUsers")],
        )
        try:
            _reponse = self._client.run_report(_requete)
        except _exceptions_google.GoogleAPIError as _erreur:
            raise ErreurGA4(
                f"Propriété GA4 {_property_id} inaccessible : "
                f"{_erreur.message}"
            ) from _erreur
        _lignes = []
        for _ligne in _reponse.rows:
            _valeurs = {
                _dimensions[_rang]: _valeur.value
                for _rang, _valeur in enumerate(_ligne.dimension_values)
            }
            _valeurs["__total__"] = _ligne.metric_values[0].value
            _lignes.append(_valeurs)
        return _lignes

    def recuperer_visiteurs(
        self, _property_id: str | int, _annee: int, _mois: int
    ) -> int:
        """Retourne le nombre total de visiteurs du mois.

        La métrique ``totalUsers`` est demandée sans dimension :
        l'API agrège alors les visiteurs uniques sur tout le mois
        (demander la dimension ``date`` puis additionner les jours
        compterait plusieurs fois un même visiteur).
        """
        _lignes = self._rapport(_property_id, _annee, _mois, [])
        if not _lignes:
            return 0
        return int(_lignes[0]["__total__"])

    def recuperer_canaux(
        self, _property_id: str | int, _annee: int, _mois: int
    ) -> dict[str, int]:
        """Retourne la répartition des visiteurs du mois par canal."""
        _lignes = self._rapport(
            _property_id, _annee, _mois, ["sessionDefaultChannelGroup"]
        )
        return {
            _ligne["sessionDefaultChannelGroup"]: int(_ligne["__total__"])
            for _ligne in _lignes
        }

    def recuperer_requetes(
        self, _property_id: str | int, _annee: int, _mois: int
    ) -> dict[str, int]:
        """Retourne les requêtes de recherche du mois et leurs occurrences.

        Retourne un dictionnaire vide si la propriété n'expose pas la
        dimension ``searchTerm`` (site sans moteur de recherche interne
        suivi). Les termes vides renvoyés par l'API dans ce cas sont
        ignorés : ils représentent l'ensemble des visiteurs, pas une
        recherche.
        """
        try:
            _lignes = self._rapport(
                _property_id, _annee, _mois, ["searchTerm"]
            )
        except ErreurGA4 as _erreur:
            if "searchTerm" in str(_erreur):
                return {}
            raise
        return {
            _ligne["searchTerm"]: int(_ligne["__total__"])
            for _ligne in _lignes
            if _ligne["searchTerm"].strip()
        }

    def recuperer_periode(
        self,
        _property_id: str | int,
        _annee_debut: int,
        _mois_debut: int,
        _annee_fin: int,
        _mois_fin: int,
    ) -> dict:
        """Boucle sur chaque mois de la période et retourne un rapport.

        :returns: rapport ``{"nb_mois": n, "mois": [...]}`` où chaque
            mois vaut ``{"annee", "mois", "visiteurs", "canaux",
            "requetes"}``.
        :raises ErreurGA4: si la période est invalide.
        """
        _periode = _numeroter_mois(
            _annee_debut, _mois_debut, _annee_fin, _mois_fin
        )
        _rapport_mois = []
        for _annee, _numero in _periode:
            _rapport_mois.append(
                {
                    "annee": _annee,
                    "mois": _numero,
                    "visiteurs": self.recuperer_visiteurs(
                        _property_id, _annee, _numero
                    ),
                    "canaux": self.recuperer_canaux(
                        _property_id, _annee, _numero
                    ),
                    "requetes": self.recuperer_requetes(
                        _property_id, _annee, _numero
                    ),
                }
            )
        return {"nb_mois": len(_rapport_mois), "mois": _rapport_mois}


def _numeroter_mois(
    _annee_debut: int, _mois_debut: int, _annee_fin: int, _mois_fin: int
) -> list[tuple[int, int]]:
    """Liste les (année, mois) de la période, dans l'ordre chronologique.

    :raises ErreurGA4: si les mois sont hors 1-12 ou si la fin précède
        le début.
    """
    for _numero in (_mois_debut, _mois_fin):
        if not 1 <= _numero <= 12:
            raise ErreurGA4(f"Mois invalide dans la période : {_numero}.")
    _debut = _annee_debut * 12 + _mois_debut
    _fin = _annee_fin * 12 + _mois_fin
    if _fin < _debut:
        raise ErreurGA4("La fin de la période précède son début.")
    return [
        ((_total - 1) // 12, (_total - 1) % 12 + 1)
        for _total in range(_debut, _fin + 1)
    ]


def recuperer_periode(
    _property_id: str | int,
    _chemin_cle: str | Path,
    _annee_debut: int,
    _mois_debut: int,
    _annee_fin: int,
    _mois_fin: int,
) -> dict:
    """Construit le connecteur depuis la clé puis récupère la période.

    Interface simple exigée par la spécification : le code web appelle
    cette fonction, jamais la bibliothèque GA4 directement.
    """
    _connecteur = ConnecteurGA4(_chemin_cle)
    return _connecteur.recuperer_periode(
        _property_id, _annee_debut, _mois_debut, _annee_fin, _mois_fin
    )
