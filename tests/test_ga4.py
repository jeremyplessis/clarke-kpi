"""Tests du connecteur Google Analytics 4 (client et page web).

Les tests n'appellent jamais la vraie API GA4 : le client de la
bibliothèque Google est remplacé par un faux objet retournant des
réponses enregistrées (données synthétiques anonymes). Les valeurs
témoins sont calculées à la main et rappelées dans chaque docstring.
"""

import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.parse import unquote

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from fastapi.testclient import TestClient  # noqa: E402 - chemin ajusté

from clarke_kpi.bdd.connexion import BaseDonnees  # noqa: E402 - chemin ajusté
from clarke_kpi.bdd.modeles import (  # noqa: E402 - chemin ajusté
    GoogleAnalyticsRepository,
)
from clarke_kpi.ga4 import ConnecteurGA4, ErreurGA4  # noqa: E402 - chemin ajusté
from clarke_kpi.web.routes import ApplicationWeb  # noqa: E402 - chemin ajusté


class Valeur:
    """Valeur de dimension ou de métrique d'une ligne de rapport GA4."""

    def __init__(self, _valeur: str) -> None:
        """Mémorise la valeur brute (chaîne, comme l'API)."""
        self.value = _valeur


class Ligne:
    """Ligne de rapport GA4 : une dimension et une métrique."""

    def __init__(self, _dimension: str, _total: str) -> None:
        """Construit la ligne à partir des valeurs brutes."""
        self.dimension_values = [Valeur(_dimension)]
        self.metric_values = [Valeur(_total)]


class LigneTotal:
    """Ligne de rapport GA4 sans dimension : une métrique seule."""

    def __init__(self, _total: str) -> None:
        """Construit la ligne à partir de la valeur brute."""
        self.dimension_values = []
        self.metric_values = [Valeur(_total)]


class Reponse:
    """Réponse d'un rapport GA4 : un ensemble de lignes."""

    def __init__(self, _lignes: list) -> None:
        """Mémorise les lignes retournées par l'API."""
        self.rows = _lignes


class FauxClientGA4:
    """Faux client GA4 : une réponse par dimension demandée.

    Le rapport sans dimension retourne 312 visiteurs ; la dimension
    ``sessionDefaultChannelGroup`` retourne « Organic Search » 180 et
    « Direct » 132 (témoin : 180 + 132 = 312) ; la dimension
    ``searchTerm`` retourne « photographe versailles » 12 et, comme le
    fait l'API réelle quand le site ne suit pas la recherche interne,
    un terme vide portant tous les visiteurs (312) — ce terme vide doit
    être filtré.
    """

    def __init__(self) -> None:
        """Prépare le suivi des requêtes reçues."""
        self.requetes = []

    def run_report(self, _requete) -> Reponse:
        """Retourne la réponse enregistrée pour la requête reçue."""
        _dimensions = [_d.name for _d in _requete.dimensions]
        self.requetes.append(_requete)
        if not _dimensions:
            return Reponse([LigneTotal("312")])
        if _dimensions == ["sessionDefaultChannelGroup"]:
            return Reponse(
                [
                    Ligne("Organic Search", "180"),
                    Ligne("Direct", "132"),
                ]
            )
        if _dimensions == ["searchTerm"]:
            return Reponse(
                [
                    Ligne("photographe versailles", "12"),
                    Ligne("", "312"),
                ]
            )
        raise AssertionError(f"Dimension inattendue : {_dimensions}")


class TestConnecteurGA4(unittest.TestCase):
    """Tests du module ``kpi.ga4`` avec l'API mockée."""

    def setUp(self) -> None:
        """Prépare un connecteur branché sur le faux client GA4."""
        self._faux_client = FauxClientGA4()
        self._connecteur = ConnecteurGA4(
            "cle-inutile.json", _client=self._faux_client
        )

    def test_recuperer_visiteurs_mock(self) -> None:
        """Le visiteurs du mois : témoin 312 (réponse sans dimension)."""
        self.assertEqual(
            self._connecteur.recuperer_visiteurs("123456789", 2026, 11),
            312,
        )

    def test_recuperer_canaux(self) -> None:
        """Canaux du mois : témoin Organic Search 180, Direct 132."""
        _canaux = self._connecteur.recuperer_canaux("123456789", 2026, 11)
        self.assertEqual(
            _canaux, {"Organic Search": 180, "Direct": 132}
        )

    def test_recuperer_requetes(self) -> None:
        """Requêtes du mois : témoin « photographe versailles » 12.

        Le terme vide renvoyé par l'API (site sans recherche interne
        suivie, comportement constaté en production) est filtré.
        """
        _requetes = self._connecteur.recuperer_requetes(
            "123456789", 2026, 11
        )
        self.assertEqual(_requetes, {"photographe versailles": 12})

    def test_recuperer_periode(self) -> None:
        """La période boucle sur chaque mois : 2026-11 à 2027-01 = 3 mois.

        Témoins : 3 mois, dans l'ordre, chacun avec 312 visiteurs,
        2 canaux et 1 requête. Une année se franchit correctement.
        """
        _rapport = self._connecteur.recuperer_periode(
            "123456789", 2026, 11, 2027, 1
        )
        self.assertEqual(_rapport["nb_mois"], 3)
        self.assertEqual(
            [(_mois["annee"], _mois["mois"]) for _mois in _rapport["mois"]],
            [(2026, 11), (2026, 12), (2027, 1)],
        )
        for _mois in _rapport["mois"]:
            self.assertEqual(_mois["visiteurs"], 312)
            self.assertEqual(len(_mois["canaux"]), 2)
            self.assertEqual(len(_mois["requetes"]), 1)

    def test_periode_invalide(self) -> None:
        """Une fin avant le début ou un mois hors 1-12 est refusé."""
        with self.assertRaises(ErreurGA4):
            self._connecteur.recuperer_periode(
                "123456789", 2026, 11, 2026, 10
            )
        with self.assertRaises(ErreurGA4):
            self._connecteur.recuperer_periode(
                "123456789", 2026, 0, 2026, 10
            )

    def test_cle_absente(self) -> None:
        """Sans fichier de clé, le message explique la configuration."""
        with tempfile.TemporaryDirectory() as _dossier:
            with self.assertRaises(ErreurGA4) as _contexte:
                ConnecteurGA4(Path(_dossier) / "absente.json")
            self.assertIn("introuvable", str(_contexte.exception))


class TestPageGA4(unittest.TestCase):
    """Tests de la page web ``/ga4`` et de sa route de récupération."""

    def setUp(self) -> None:
        """Prépare une base temporaire et le client de test."""
        self._dossier = tempfile.TemporaryDirectory()
        self._chemin_base = Path(self._dossier.name) / "test.sqlite3"
        _base = BaseDonnees(self._chemin_base)
        _base.fermer()
        self._application = ApplicationWeb(self._chemin_base)
        self._client = TestClient(self._application.application)

    def tearDown(self) -> None:
        """Supprime le dossier temporaire."""
        self._dossier.cleanup()

    def _lignes_ga(self) -> tuple[int, int, int]:
        """Compte les lignes des trois tables GA, connexion indépendante."""
        _base = BaseDonnees(self._chemin_base)
        try:
            _curseur = _base.connexion
            _visiteurs = _curseur.execute(
                "SELECT COUNT(*) FROM ga_visiteurs"
            ).fetchone()[0]
            _canaux = _curseur.execute(
                "SELECT COUNT(*) FROM ga_canaux"
            ).fetchone()[0]
            _requetes = _curseur.execute(
                "SELECT COUNT(*) FROM ga_requetes"
            ).fetchone()[0]
            return (_visiteurs, _canaux, _requetes)
        finally:
            _base.fermer()

    def _relever(self, _nb_mois: int):
        """POST de récupération avec le connecteur mocké."""
        with patch(
            "clarke_kpi.ga4.recuperer_periode",
            return_value=self._rapport_temoins(_nb_mois),
        ) as _mock:
            _reponse = self._client.post(
                "/ga4/recuperer",
                data={
                    "property_id": "123456789",
                    "annee_debut": "2026",
                    "mois_debut": "1",
                    "annee_fin": "2026",
                    "mois_fin": "2",
                },
                follow_redirects=False,
            )
        return _reponse, _mock

    @staticmethod
    def _rapport_temoins(_nb_mois: int) -> dict:
        """Rapport factice : ``_nb_mois`` mois, valeurs témoins."""
        return {
            "nb_mois": _nb_mois,
            "mois": [
                {
                    "annee": 2026,
                    "mois": _numero,
                    "visiteurs": 312,
                    "canaux": {"Organic Search": 180, "Direct": 132},
                    "requetes": {"photographe versailles": 12},
                }
                for _numero in range(1, _nb_mois + 1)
            ],
        }

    def test_page_ga4(self) -> None:
        """La page affiche le formulaire et le lien de navigation."""
        _reponse = self._client.get("/ga4")
        self.assertEqual(_reponse.status_code, 200)
        self.assertIn("Récupérer les données GA4", _reponse.text)
        self.assertIn('action="/ga4/recuperer"', _reponse.text)
        self.assertIn('name="property_id"', _reponse.text)
        self.assertIn("Aucun relevé", _reponse.text)
        _accueil = self._client.get("/")
        self.assertIn('href="/ga4"', _accueil.text)

    def test_recuperer_enregistre(self) -> None:
        """Le POST enregistre visiteurs, canaux et requêtes en base.

        Témoins : 2 mois, 1 ligne de visiteurs par mois, 2 canaux par
        mois, 1 requête par mois — soit (2, 4, 2) lignes — avec
        ``origine='api'``, puis redirection vers /ga4.
        """
        _reponse, _mock = self._relever(2)
        self.assertEqual(_reponse.status_code, 303)
        self.assertTrue(_reponse.headers["location"].startswith("/ga4?"))
        self.assertIn("message_info", _reponse.headers["location"])
        self.assertEqual(self._lignes_ga(), (2, 4, 2))
        _base = BaseDonnees(self._chemin_base)
        try:
            _curseur = _base.connexion.execute(
                "SELECT origine FROM ga_visiteurs"
            )
            self.assertEqual(
                [_ligne["origine"] for _ligne in _curseur.fetchall()],
                ["api", "api"],
            )
        finally:
            _base.fermer()

    def test_recuperer_sans_cle(self) -> None:
        """Clé absente : message clair, rien n'est écrit en base."""
        with patch(
            "clarke_kpi.ga4.recuperer_periode",
            side_effect=ErreurGA4("Clé du compte de service introuvable."),
        ):
            _reponse = self._client.post(
                "/ga4/recuperer",
                data={
                    "property_id": "123456789",
                    "annee_debut": "2026",
                    "mois_debut": "1",
                    "annee_fin": "2026",
                    "mois_fin": "2",
                },
                follow_redirects=False,
            )
        self.assertEqual(_reponse.status_code, 303)
        self.assertIn("erreur=", _reponse.headers["location"])
        self.assertEqual(self._lignes_ga(), (0, 0, 0))

    def test_recuperer_property_invalide(self) -> None:
        """Property ID non numérique : refusée, rien en base."""
        _reponse = self._client.post(
            "/ga4/recuperer",
            data={
                "property_id": "abc",
                "annee_debut": "2026",
                "mois_debut": "1",
                "annee_fin": "2026",
                "mois_fin": "2",
            },
            follow_redirects=False,
        )
        self.assertEqual(_reponse.status_code, 303)
        self.assertIn("erreur=", _reponse.headers["location"])
        self.assertEqual(self._lignes_ga(), (0, 0, 0))

    def test_recuperer_id_mesure_g(self) -> None:
        """Un ID de mesure « G-… » est refusé avec un message dédié.

        L'ID de mesure du flux de données (ex. « G-X6GB9P8WHX ») est
        souvent confondu avec le Property ID numérique : le message
        explique la différence, et rien n'est écrit en base.
        """
        _reponse = self._client.post(
            "/ga4/recuperer",
            data={
                "property_id": "G-X6GB9P8WHX",
                "annee_debut": "2026",
                "mois_debut": "1",
                "annee_fin": "2026",
                "mois_fin": "2",
            },
            follow_redirects=False,
        )
        self.assertEqual(_reponse.status_code, 303)
        _location = _reponse.headers["location"]
        self.assertIn("erreur=", _location)
        self.assertIn("ID de mesure", unquote(_location))
        self.assertEqual(self._lignes_ga(), (0, 0, 0))

    def test_recuperer_idempotent(self) -> None:
        """Deux récupérations de la même période ne dupliquent rien.

        Témoin : la table ga_visiteurs garde 2 lignes (une par mois)
        après le second POST, et les valeurs sont remplacées.
        """
        self._relever(2)
        _base = BaseDonnees(self._chemin_base)
        try:
            _depot = GoogleAnalyticsRepository(_base)
            _depot.enregistrer_visiteurs(2026, 1, 999, _origine="api")
            _base.valider()
        finally:
            _base.fermer()
        self._relever(2)
        self.assertEqual(self._lignes_ga()[0], 2)
        _base = BaseDonnees(self._chemin_base)
        try:
            _depot = GoogleAnalyticsRepository(_base)
            _ligne = _depot.lister_visiteurs()
            self.assertEqual(_ligne[0], (2026, 1, 312))
        finally:
            _base.fermer()

    def test_ga4_origine_externe(self) -> None:
        """Un POST depuis un autre site est refusé (403)."""
        _reponse = self._client.post(
            "/ga4/recuperer",
            data={
                "property_id": "123456789",
                "annee_debut": "2026",
                "mois_debut": "1",
                "annee_fin": "2026",
                "mois_fin": "2",
            },
            headers={
                "origin": "http://exemple-mechant.fr",
                "host": "testserver",
            },
        )
        self.assertEqual(_reponse.status_code, 403)
        self.assertEqual(self._lignes_ga(), (0, 0, 0))


if __name__ == "__main__":
    unittest.main()
