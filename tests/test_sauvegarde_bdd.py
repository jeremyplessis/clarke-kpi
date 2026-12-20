"""Tests des sauvegardes horodatées de la base (110).

Les tests portent sur des données synthétiques anonymisées : aucune
donnée personne réelle n'est versionnée. Les valeurs témoins sont
calculées à la main et documentées dans les docstrings.
"""

import sqlite3
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from clarke_kpi.bdd.connexion import (  # noqa: E402 - chemin ajusté pour les tests
    BaseDonnees,
    MAX_SAUVEGARDES,
)
from clarke_kpi.bdd.modeles import (  # noqa: E402 - chemin ajusté pour les tests
    DossierRepository,
    PersonneRepository,
    SuiviRepository,
)
from clarke_kpi.suivi import EvenementSuivi  # noqa: E402 - chemin ajusté pour les tests
from clarke_kpi.web.routes import (  # noqa: E402 - chemin ajusté pour les tests
    ApplicationWeb,
)


def _sauvegardes(_chemin: Path) -> list[str]:
    """Noms des sauvegardes de la base, triés (ordre chronologique)."""
    return sorted(
        _fichier.name
        for _fichier in _chemin.parent.glob(f"{_chemin.name}.sauvegarde-*")
        if _fichier.name != f"{_chemin.name}.sauvegarde-tmp"
    )


def _colonnes(_chemin: Path, _table: str) -> set[str]:
    """Colonnes d'une table via une connexion brute (aucune migration)."""
    _connexion = sqlite3.connect(_chemin)
    try:
        return {
            _ligne[1]
            for _ligne in _connexion.execute(
                f"PRAGMA table_info({_table})"
            ).fetchall()
        }
    finally:
        _connexion.close()


def _objets(_chemin: Path, _nom: str) -> bool:
    """Indique si un objet (table ou index) existe, sans migration."""
    _connexion = sqlite3.connect(_chemin)
    try:
        _ligne = _connexion.execute(
            "SELECT name FROM sqlite_master WHERE name = ?", (_nom,)
        ).fetchone()
    finally:
        _connexion.close()
    return _ligne is not None


class TestSauvegarde(unittest.TestCase):
    """Tests du mécanisme de sauvegarde et de la détection (110)."""

    def setUp(self) -> None:
        """Crée un dossier temporaire pour la base de chaque test."""
        self._dossier_tmp = tempfile.TemporaryDirectory()
        self._chemin = Path(self._dossier_tmp.name) / "test.sqlite3"

    def tearDown(self) -> None:
        """Supprime le dossier temporaire."""
        self._dossier_tmp.cleanup()

    def test_copie_integrale_ouverable(self) -> None:
        """La sauvegarde est une copie complète et autonome de la base."""
        _base = BaseDonnees(self._chemin)
        try:
            PersonneRepository(_base).obtenir_ou_creer("Alice Martin")
            # La copie reflète le fichier sur disque : valider d'abord.
            _base.valider()
            _cible = _base.sauvegarder()
        finally:
            _base.fermer()
        self.assertTrue(_cible.name.startswith("test.sqlite3.sauvegarde-"))
        self.assertEqual(len(_sauvegardes(self._chemin)), 1)
        _connexion = sqlite3.connect(_cible)
        try:
            _noms = [
                _ligne[0]
                for _ligne in _connexion.execute(
                    "SELECT nom FROM personne"
                ).fetchall()
            ]
        finally:
            _connexion.close()
        self.assertEqual(_noms, ["Alice Martin"])

    def test_reeouverture_a_jour_sans_sauvegarde(self) -> None:
        """Rouvrir une base à jour ne crée aucune sauvegarde."""
        for _ in range(3):
            _base = BaseDonnees(self._chemin)
            _base.fermer()
        self.assertEqual(_sauvegardes(self._chemin), [])

    def test_premiere_creation_sans_sauvegarde(self) -> None:
        """Une base créée pour la première fois n'est pas sauvegardée."""
        _base = BaseDonnees(self._chemin)
        try:
            self.assertTrue(_objets(self._chemin, "suivi_activite"))
        finally:
            _base.fermer()
        self.assertEqual(_sauvegardes(self._chemin), [])
        self.assertTrue(self._chemin.exists())

    def test_sauvegarde_avant_migration(self) -> None:
        """La sauvegarde précède la modification : elle garde l'état
        antérieur (colonne ``email`` de l'ancien format présente), la
        base est migrée (us-175 : colonne retirée)."""
        _base = BaseDonnees(self._chemin)
        try:
            PersonneRepository(_base).obtenir_ou_creer("Alice Martin")
        finally:
            _base.fermer()
        _connexion = sqlite3.connect(self._chemin)
        _connexion.execute("ALTER TABLE personne ADD COLUMN email TEXT")
        _connexion.commit()
        _connexion.close()
        self.assertIn("email", _colonnes(self._chemin, "personne"))
        _base = BaseDonnees(self._chemin)
        _base.fermer()
        _noms = _sauvegardes(self._chemin)
        self.assertEqual(len(_noms), 1)
        _sauvegarde = self._chemin.parent / _noms[0]
        self.assertIn(
            "email",
            _colonnes(_sauvegarde, "personne"),
            "la sauvegarde doit garder l'état antérieur",
        )
        self.assertNotIn("email", _colonnes(self._chemin, "personne"))

    def test_detection_index_manquant(self) -> None:
        """Un index de migration absent déclenche la sauvegarde."""
        _base = BaseDonnees(self._chemin)
        _base.fermer()
        _connexion = sqlite3.connect(self._chemin)
        _connexion.execute("DROP INDEX idx_personne_statut")
        _connexion.commit()
        _connexion.close()
        _base = BaseDonnees(self._chemin)
        _base.fermer()
        self.assertEqual(len(_sauvegardes(self._chemin)), 1)
        self.assertTrue(_objets(self._chemin, "idx_personne_statut"))

    def test_detection_table_absente(self) -> None:
        """Une table du schéma absente déclenche la sauvegarde."""
        _base = BaseDonnees(self._chemin)
        _base.fermer()
        _connexion = sqlite3.connect(self._chemin)
        _connexion.execute("DROP TABLE ga_requetes")
        _connexion.commit()
        _connexion.close()
        self.assertFalse(_objets(self._chemin, "ga_requetes"))
        _base = BaseDonnees(self._chemin)
        _base.fermer()
        self.assertEqual(len(_sauvegardes(self._chemin)), 1)
        self.assertTrue(_objets(self._chemin, "ga_requetes"))

    def test_detection_prestation_sans_detail(self) -> None:
        """Une table ``prestation`` de l'ancien modèle (sans colonne
        ``detail``) déclenche la sauvegarde puis la reconstruction."""
        _base = BaseDonnees(self._chemin)
        _base.fermer()
        _connexion = sqlite3.connect(self._chemin)
        _connexion.execute("DROP INDEX idx_prestation_couple")
        _connexion.execute("DROP TABLE prestation")
        _connexion.execute(
            "CREATE TABLE prestation ("
            "id INTEGER PRIMARY KEY AUTOINCREMENT, "
            "nom TEXT NOT NULL UNIQUE, "
            "actif INTEGER NOT NULL DEFAULT 1)"
        )
        _connexion.execute(
            "INSERT INTO prestation (nom) VALUES ('Mariage')"
        )
        _connexion.commit()
        _connexion.close()
        self.assertNotIn("detail", _colonnes(self._chemin, "prestation"))
        _base = BaseDonnees(self._chemin)
        _base.fermer()
        self.assertEqual(len(_sauvegardes(self._chemin)), 1)
        self.assertIn("detail", _colonnes(self._chemin, "prestation"))
        self.assertTrue(_objets(self._chemin, "idx_prestation_couple"))

    def test_detection_ancienne_colonne_98(self) -> None:
        """Une ancienne colonne ``statut_contact_id`` sur les événements
        déclenche la sauvegarde puis la passe de données 98."""
        _base = BaseDonnees(self._chemin)
        _base.fermer()
        _connexion = sqlite3.connect(self._chemin)
        _connexion.execute(
            "ALTER TABLE suivi_activite "
            "ADD COLUMN statut_contact_id INTEGER"
        )
        _connexion.commit()
        _connexion.close()
        _base = BaseDonnees(self._chemin)
        _base.fermer()
        self.assertEqual(len(_sauvegardes(self._chemin)), 1)
        self.assertNotIn(
            "statut_contact_id", _colonnes(self._chemin, "suivi_activite")
        )


class TestRotation(unittest.TestCase):
    """Tests de la rotation bornée à 7 sauvegardes (110)."""

    def setUp(self) -> None:
        """Crée un dossier temporaire pour la base de chaque test."""
        self._dossier_tmp = tempfile.TemporaryDirectory()
        self._chemin = Path(self._dossier_tmp.name) / "test.sqlite3"
        _base = BaseDonnees(self._chemin)
        _base.fermer()

    def tearDown(self) -> None:
        """Supprime le dossier temporaire."""
        self._dossier_tmp.cleanup()

    def test_rotation_plafonne_a_sept(self) -> None:
        """8 déclenchements : la plus ancienne est supprimée, la base
        n'est jamais touchée, il reste 7 sauvegardes."""
        for _jour in range(1, 8):
            _factice = self._chemin.parent / (
                f"test.sqlite3.sauvegarde-2020-01-0{_jour}T00-00-00"
            )
            _factice.write_bytes(b"sauvegarde factice")
        _base = BaseDonnees(self._chemin)
        try:
            _cible = _base.sauvegarder()
        finally:
            _base.fermer()
        _restantes = _sauvegardes(self._chemin)
        self.assertEqual(len(_restantes), MAX_SAUVEGARDES)
        self.assertNotIn(
            "test.sqlite3.sauvegarde-2020-01-01T00-00-00", _restantes
        )
        self.assertIn(_cible.name, _restantes)
        self.assertTrue(self._chemin.exists())

    def test_echec_de_sauvegarde_bloque_migration(self) -> None:
        """Une copie impossible empêche la migration : la colonne
        de l'ancien format reste en place, aucune sauvegarde n'existe."""
        _connexion = sqlite3.connect(self._chemin)
        _connexion.execute("ALTER TABLE personne ADD COLUMN email TEXT")
        _connexion.commit()
        _connexion.close()
        with mock.patch(
            "clarke_kpi.bdd.connexion.shutil.copy2",
            side_effect=OSError("disque plein"),
        ):
            with self.assertRaises(RuntimeError):
                BaseDonnees(self._chemin)
        self.assertEqual(_sauvegardes(self._chemin), [])
        self.assertIn("email", _colonnes(self._chemin, "personne"))

    def test_echec_de_rotation_ne_bloque_pas(self) -> None:
        """Une suppression impossible d'une ancienne sauvegarde est
        signalée sans interrompre : la nouvelle sauvegarde existe."""
        for _jour in range(1, 9):
            _factice = self._chemin.parent / (
                f"test.sqlite3.sauvegarde-2020-01-{_jour:02d}T00-00-00"
            )
            _factice.write_bytes(b"sauvegarde factice")
        with mock.patch(
            "pathlib.Path.unlink", side_effect=OSError("refus")
        ):
            _base = BaseDonnees(self._chemin)
            try:
                _cible = _base.sauvegarder()
            finally:
                _base.fermer()
        self.assertTrue(_cible.exists())
        self.assertIn(_cible.name, _sauvegardes(self._chemin))


class TestPassesDemarrage(unittest.TestCase):
    """Tests des comptages et des sauvegardes des passes (110)."""

    def setUp(self) -> None:
        """Crée un dossier temporaire et une base pour chaque test."""
        self._dossier_tmp = tempfile.TemporaryDirectory()
        self._chemin = Path(self._dossier_tmp.name) / "test.sqlite3"
        self._base = BaseDonnees(self._chemin)
        self._personnes = PersonneRepository(self._base)
        self._suivi = SuiviRepository(self._base)
        self._dossiers = DossierRepository(self._base)

    def tearDown(self) -> None:
        """Ferme la base et supprime le dossier temporaire."""
        self._base.fermer()
        self._dossier_tmp.cleanup()

    def _ajouter(self, _personne: str, _date: str = "2026-06-28",
                 **_champs) -> int:
        """Enregistre un événement synthétique et retourne son id."""
        return self._suivi.ajouter(
            EvenementSuivi(
                date=date.fromisoformat(_date), personne=_personne,
                **_champs
            )
        )

    def _orpheliner(self) -> None:
        """Simule des données héritées : événements sans dossier."""
        self._base.connexion.execute(
            "UPDATE suivi_activite SET dossier_id = NULL"
        )
        # La table d'association (us-176) référence le dossier : elle
        # est vidée avec lui.
        self._base.connexion.execute("DELETE FROM dossier_personne")
        self._base.connexion.execute("DELETE FROM dossier")
        self._base.connexion.commit()

    def test_comptage_orphelins(self) -> None:
        """Valeurs témoins : 1 orphelin avant la passe, 0 après."""
        self._ajouter("Alice Martin", action_public="Demande",
                      prestation="Mariage")
        self._base.valider()
        self._orpheliner()
        self.assertEqual(self._dossiers.compter_orphelins(), 1)
        self._dossiers.rattacher_orphelins()
        self._base.valider()
        self.assertEqual(self._dossiers.compter_orphelins(), 0)

    def test_comptage_reprises_cycle_vie(self) -> None:
        """Valeurs témoins : Alice — dossier abouti rouvert (1 fermeture
        prévue), Bob — dossier abouti fermé mais personne non datée
        (1 datation prévue) = 2 avant la passe, 0 après."""
        self._ajouter("Alice Martin", _date="2026-03-01",
                      action_public="Demande", prestation="Mariage")
        _ligne = self._base.connexion.execute(
            "SELECT id FROM dossier ORDER BY id LIMIT 1"
        ).fetchone()
        assert _ligne is not None
        _id_dossier = int(_ligne["id"])
        self._ajouter("Alice Martin", _date="2026-03-10",
                      action_photographe="Paiement",
                      dossier_id=_id_dossier)
        self._dossiers.rouvrir_si_ferme(_id_dossier)
        self._base.connexion.execute(
            "UPDATE personne SET date_passage_client = NULL"
            " WHERE id = (SELECT personne_id FROM dossier WHERE id = ?)",
            (_id_dossier,),
        )
        self._ajouter("Bob Dupont", _date="2026-04-01",
                      action_public="Demande", prestation="Mariage")
        self._ajouter("Bob Dupont", _date="2026-04-05",
                      action_photographe="Confirmation")
        self._base.connexion.execute(
            "UPDATE personne SET date_passage_client = NULL"
            " WHERE nom LIKE 'Bob%'"
        )
        self._base.connexion.commit()
        self.assertEqual(self._dossiers.compter_reprises_cycle_vie(), 2)
        self._dossiers.reprendre_dossiers_aboutis()
        self._base.valider()
        self.assertEqual(self._dossiers.compter_reprises_cycle_vie(), 0)

    def test_demarrage_orphelins_sauvegarde_prealable(self) -> None:
        """Au démarrage sur une base portant des orphelins, une
        sauvegarde précède le rattachement, une seule."""
        self._ajouter("Alice Martin", action_public="Demande",
                      prestation="Mariage")
        self._base.valider()
        self._orpheliner()
        self._base.fermer()
        ApplicationWeb(self._chemin)
        self.assertEqual(len(_sauvegardes(self._chemin)), 1)
        _base = BaseDonnees(self._chemin)
        try:
            self.assertEqual(
                DossierRepository(_base).compter_orphelins(), 0
            )
        finally:
            _base.fermer()

    def test_demarrage_propre_sans_sauvegarde(self) -> None:
        """Au démarrage sur une base propre, aucune sauvegarde."""
        self._ajouter("Alice Martin", action_public="Demande",
                      prestation="Mariage")
        self._base.fermer()
        ApplicationWeb(self._chemin)
        self.assertEqual(_sauvegardes(self._chemin), [])

    def test_demarrage_abouti_sauvegarde_prealable(self) -> None:
        """Au démarrage sur un dossier abouti resté ouvert, une
        sauvegarde précède la reprise du cycle de vie."""
        self._ajouter("Alice Martin", _date="2026-03-01",
                      action_public="Demande", prestation="Mariage")
        _ligne = self._base.connexion.execute(
            "SELECT id FROM dossier ORDER BY id LIMIT 1"
        ).fetchone()
        assert _ligne is not None
        _id_dossier = int(_ligne["id"])
        self._ajouter("Alice Martin", _date="2026-03-10",
                      action_photographe="Paiement",
                      dossier_id=_id_dossier)
        self._dossiers.rouvrir_si_ferme(_id_dossier)
        self._base.connexion.execute(
            "UPDATE personne SET date_passage_client = NULL"
            " WHERE id = (SELECT personne_id FROM dossier WHERE id = ?)",
            (_id_dossier,),
        )
        self._base.connexion.commit()
        self._base.fermer()
        ApplicationWeb(self._chemin)
        self.assertEqual(len(_sauvegardes(self._chemin)), 1)
        _base = BaseDonnees(self._chemin)
        try:
            _dossier = DossierRepository(_base).obtenir(_id_dossier)
            assert _dossier is not None
            self.assertEqual(_dossier.fermeture_motif, "Confirmation")
        finally:
            _base.fermer()

    def test_lancement_plusieurs_modifications_une_sauvegarde(self) -> None:
        """Un lancement qui enchaîne migration de schéma, rattachement
        d'orphelins et reprise du cycle de vie ne crée qu'une sauvegarde
        (amendement du test manuel : 3 témoins d'un même état)."""
        self._ajouter("Alice Martin", _date="2026-03-01",
                      action_public="Demande", prestation="Mariage")
        _ligne = self._base.connexion.execute(
            "SELECT id FROM dossier ORDER BY id LIMIT 1"
        ).fetchone()
        assert _ligne is not None
        _id_dossier = int(_ligne["id"])
        self._ajouter("Alice Martin", _date="2026-03-10",
                      action_photographe="Paiement",
                      dossier_id=_id_dossier)
        self._dossiers.rouvrir_si_ferme(_id_dossier)
        self._base.connexion.execute(
            "UPDATE personne SET date_passage_client = NULL"
            " WHERE id = (SELECT personne_id FROM dossier WHERE id = ?)",
            (_id_dossier,),
        )
        self._ajouter("Bob Dupont", _date="2026-05-01",
                      action_public="Demande", prestation="Séances")
        self._base.connexion.execute(
            "UPDATE suivi_activite SET dossier_id = NULL"
            " WHERE personne_id ="
            " (SELECT id FROM personne WHERE nom LIKE 'Bob%')"
        )
        self._base.connexion.execute(
            "DELETE FROM dossier_personne"
            " WHERE dossier_id IN (SELECT id FROM dossier"
            " WHERE personne_id ="
            " (SELECT id FROM personne WHERE nom LIKE 'Bob%'))"
        )
        self._base.connexion.execute(
            "DELETE FROM dossier"
            " WHERE personne_id ="
            " (SELECT id FROM personne WHERE nom LIKE 'Bob%')"
        )
        self._base.connexion.commit()
        self._base.fermer()
        _connexion = sqlite3.connect(self._chemin)
        _connexion.execute("ALTER TABLE personne ADD COLUMN email TEXT")
        _connexion.commit()
        _connexion.close()
        ApplicationWeb(self._chemin)
        _noms = _sauvegardes(self._chemin)
        self.assertEqual(len(_noms), 1)
        # Les trois modifications ont bien eu lieu (dont la migration
        # us-175 : la colonne email de l'ancien format a disparu).
        _base = BaseDonnees(self._chemin)
        try:
            self.assertNotIn("email", _colonnes(self._chemin, "personne"))
            self.assertEqual(
                DossierRepository(_base).compter_orphelins(), 0
            )
            _dossier = DossierRepository(_base).obtenir(_id_dossier)
            assert _dossier is not None
            self.assertEqual(_dossier.fermeture_motif, "Confirmation")
        finally:
            _base.fermer()

    def test_lancement_suivant_nouvelle_sauvegarde(self) -> None:
        """Un second lancement (registre vierge) qui modifie à nouveau
        prend une nouvelle sauvegarde : 2 témoins au total."""
        self._ajouter("Alice Martin", action_public="Demande",
                      prestation="Mariage")
        self._base.valider()
        self._base.fermer()
        BaseDonnees._SAUVEGARDES_PRIS.clear()
        ApplicationWeb(self._chemin)
        self.assertEqual(len(_sauvegardes(self._chemin)), 0)
        _base = BaseDonnees(self._chemin)
        try:
            _base.connexion.execute(
                "UPDATE suivi_activite SET dossier_id = NULL"
            )
            _base.connexion.execute("DELETE FROM dossier_personne")
            _base.connexion.execute("DELETE FROM dossier")
            _base.connexion.commit()
        finally:
            _base.fermer()
        BaseDonnees._SAUVEGARDES_PRIS.clear()
        ApplicationWeb(self._chemin)
        self.assertEqual(len(_sauvegardes(self._chemin)), 1)
        # Un troisième lancement sur une base propre n'ajoute rien.
        BaseDonnees._SAUVEGARDES_PRIS.clear()
        ApplicationWeb(self._chemin)
        self.assertEqual(len(_sauvegardes(self._chemin)), 1)


if __name__ == "__main__":
    unittest.main()
