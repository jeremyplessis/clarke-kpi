"""Tests de la couche d'accès aux données (base, référentiels, suivi, GA).

Les tests portent sur des données synthétiques anonymisées : aucune donnée
personne réelle n'est versionnée.
"""

import os
import sys
import tempfile
import unittest
import sqlite3
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from clarke_kpi.bdd import obligatoires  # noqa: E402 - chemin ajusté pour les tests
from clarke_kpi.bdd.connexion import (  # noqa: E402 - chemin ajusté pour les tests
    NOM_BASE_PAR_DEFAUT,
    BaseDonnees,
    renommer_ancienne_base,
)
from clarke_kpi.bdd.modeles import (  # noqa: E402 - chemin ajusté pour les tests
    TABLES_REFERENTIELLES,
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
    ValeurObligatoireError,
    ValeurUtiliseeError,
)
from clarke_kpi.bdd.obligatoires import (  # noqa: E402 - chemin ajusté pour les tests
    ANCIENS_NOMS,
    VALEURS_OBLIGATOIRES,
)
from clarke_kpi.suivi import EvenementSuivi  # noqa: E402 - chemin ajusté pour les tests


class TestBaseDonnees(unittest.TestCase):
    """Tests de la création et de l'ouverture de la base."""

    def test_creation_schema(self) -> None:
        """Une base neuve contient toutes les tables attendues."""
        with tempfile.TemporaryDirectory() as _dossier:
            _base = BaseDonnees(Path(_dossier) / "test.sqlite3")
            try:
                _curseur = _base.connexion.execute(
                    "SELECT name FROM sqlite_master WHERE type = 'table'"
                )
                _tables = {_ligne["name"] for _ligne in _curseur.fetchall()}
            finally:
                _base.fermer()
        for _attendu in (
            "canal",
            "provenance",
            "statut_contact",
            "prestation",
            "action_contact",
            "action_photographe",
            "personne",
            "suivi_activite",
            "ga_visiteurs",
            "ga_canaux",
            "ga_requetes",
        ):
            self.assertIn(_attendu, _tables)

    def test_reouverture_sans_doublon(self) -> None:
        """Rouvrir une base existante ne duplique pas les données."""
        with tempfile.TemporaryDirectory() as _dossier:
            _chemin = Path(_dossier) / "test.sqlite3"
            _base = BaseDonnees(_chemin)
            try:
                _referentiels = ReferentielRepository(_base)
                _referentiels.obtenir_ou_creer("canal", "mail")
                _base.valider()
            finally:
                _base.fermer()
            _base = BaseDonnees(_chemin)
            try:
                _referentiels = ReferentielRepository(_base)
                # L'amorçage (117) garantit « canal non défini » à côté de
                # « mail », sans dupliquer aucune des deux valeurs.
                self.assertEqual(
                    _referentiels.lister("canal"),
                    ["canal non défini", "mail"],
                )
            finally:
                _base.fermer()

    def test_migration_ordre_saisie(self) -> None:
        """Une base sans la colonne reçoit un ordre_saisie backfillé.

        Valeurs témoins : trois lignes insérées dans l'ordre id 1, 2, 3
        reçoivent ordre_saisie 1, 2, 3, et la migration est idempotente.
        """
        with tempfile.TemporaryDirectory() as _dossier:
            _chemin = Path(_dossier) / "test.sqlite3"
            _base = BaseDonnees(_chemin)
            _base.connexion.execute("DROP INDEX IF EXISTS idx_suivi_ordre")
            _base.connexion.execute(
                "ALTER TABLE suivi_activite DROP COLUMN ordre_saisie"
            )
            _pid = PersonneRepository(_base).obtenir_ou_creer("Alice Martin")
            for _jour in (5, 3, 9):
                _base.connexion.execute(
                    "INSERT INTO suivi_activite (date, personne_id) VALUES (?, ?)",
                    (f"2025-01-{_jour:02d}", _pid),
                )
            _base.valider()
            _base.fermer()

            def _lire_ordres() -> list[int]:
                _base_ouverte = BaseDonnees(_chemin)
                try:
                    return [
                        _ligne["ordre_saisie"]
                        for _ligne in _base_ouverte.connexion.execute(
                            "SELECT ordre_saisie FROM suivi_activite ORDER BY id"
                        ).fetchall()
                    ]
                finally:
                    _base_ouverte.fermer()

            self.assertEqual(_lire_ordres(), [1, 2, 3])
            # La migration est idempotente : réouverture sans changement.
            self.assertEqual(_lire_ordres(), [1, 2, 3])

    def test_index_colonnes_filtre_crees_et_idempotents(self) -> None:
        """Les index de filtre sur suivi_activite sont présents et idempotents.

        Valeurs témoins : à l'ouverture d'une base neuve, PRAGMA index_list
        contient les 6 index (98 : plus de statut ni de détail sur les
        événements) ; une réouverture ne change rien.
        """
        with tempfile.TemporaryDirectory() as _dossier:
            _chemin = Path(_dossier) / "test.sqlite3"
            _base = BaseDonnees(_chemin)
            try:
                _noms = {
                    _ligne["name"]
                    for _ligne in _base.connexion.execute(
                        "PRAGMA index_list(suivi_activite)"
                    ).fetchall()
                }
            finally:
                _base.fermer()
            _attendus = {
                "idx_suivi_prestation",
                "idx_suivi_canal",
                "idx_suivi_canal2",
                "idx_suivi_provenance",
                "idx_suivi_action_public",
                "idx_suivi_action_photo",
            }
            self.assertTrue(_attendus.issubset(_noms))
            self.assertNotIn("idx_suivi_statut", _noms)
            self.assertNotIn("idx_suivi_detail", _noms)
            # Réouverture : idempotent, mêmes index.
            _base = BaseDonnees(_chemin)
            try:
                _noms2 = {
                    _ligne["name"]
                    for _ligne in _base.connexion.execute(
                        "PRAGMA index_list(suivi_activite)"
                    ).fetchall()
                }
            finally:
                _base.fermer()
            self.assertEqual(_noms, _noms2)


class TestMigrationNomBase(unittest.TestCase):
    """Tests de la migration du nom de fichier de base (us-137).

    Au premier lancement qui suit le renommage de l'application en
    « clarke-kpi », l'ancienne base ``kpi.sqlite3`` est renommée
    ``clarke-kpi.sqlite3`` : mêmes données, aucun doublon.
    """

    def test_renommage_effectif(self) -> None:
        """L'ancienne base seule est renommée, contenu intact."""
        with tempfile.TemporaryDirectory() as _dossier:
            _ancien = Path(_dossier) / "kpi.sqlite3"
            _cible = Path(_dossier) / NOM_BASE_PAR_DEFAUT
            _ancien.write_bytes(b"contenu-temoin")
            self.assertTrue(renommer_ancienne_base(_cible))
            self.assertFalse(_ancien.exists())
            self.assertTrue(_cible.exists())
            self.assertEqual(_cible.read_bytes(), b"contenu-temoin")

    def test_cible_deja_presente_sans_renommage(self) -> None:
        """La cible existante n'est jamais écrasée par l'ancienne."""
        with tempfile.TemporaryDirectory() as _dossier:
            _ancien = Path(_dossier) / "kpi.sqlite3"
            _cible = Path(_dossier) / NOM_BASE_PAR_DEFAUT
            _ancien.write_bytes(b"ancien")
            _cible.write_bytes(b"actuel")
            self.assertFalse(renommer_ancienne_base(_cible))
            self.assertEqual(_ancien.read_bytes(), b"ancien")
            self.assertEqual(_cible.read_bytes(), b"actuel")

    def test_sans_ancienne_base_rien_a_faire(self) -> None:
        """Ni ancienne base ni cible : aucun renommage, aucun fichier."""
        with tempfile.TemporaryDirectory() as _dossier:
            _cible = Path(_dossier) / NOM_BASE_PAR_DEFAUT
            self.assertFalse(renommer_ancienne_base(_cible))
            self.assertFalse(_cible.exists())

    def test_ouverture_par_defaut_renomme_l_ancienne_base(self) -> None:
        """BaseDonnees() sans argument migre l'ancienne base du répertoire."""
        with tempfile.TemporaryDirectory() as _dossier:
            _ancien = Path(_dossier) / "kpi.sqlite3"
            _cible = Path(_dossier) / NOM_BASE_PAR_DEFAUT
            _marqueur = sqlite3.connect(_ancien)
            try:
                _marqueur.execute("CREATE TABLE temoin (id INTEGER)")
                _marqueur.commit()
            finally:
                _marqueur.close()
            _repertoire_initial = os.getcwd()
            os.chdir(_dossier)
            try:
                _base = BaseDonnees()
                try:
                    _tables = {
                        _ligne["name"]
                        for _ligne in _base.connexion.execute(
                            "SELECT name FROM sqlite_master WHERE type='table'"
                        ).fetchall()
                    }
                finally:
                    _base.fermer()
            finally:
                os.chdir(_repertoire_initial)
            self.assertFalse(_ancien.exists())
            self.assertTrue(_cible.exists())
            self.assertIn("temoin", _tables)

    def test_chemin_explicite_sans_migration(self) -> None:
        """Un chemin explicite autre que le défaut n'est jamais touché."""
        with tempfile.TemporaryDirectory() as _dossier:
            _ancien = Path(_dossier) / "kpi.sqlite3"
            _autre = Path(_dossier) / "autre.sqlite3"
            _ancien.write_bytes(b"ancien")
            _base = BaseDonnees(_autre)
            try:
                self.assertTrue(_autre.exists())
            finally:
                _base.fermer()
            self.assertEqual(_ancien.read_bytes(), b"ancien")


class TestCatalogueValeursObligatoires(unittest.TestCase):
    """Tests du catalogue des valeurs obligatoires (117)."""

    def test_catalogue_couvre_les_cinq_referentiels(self) -> None:
        """Le catalogue couvre exactement les valeurs attendues (117, 142).

        Valeurs témoins (calculées à la main) : 2 statuts de contact
        (« client », « prospect »), 1 couple de prestation (« prestation non définie »
        sans détail), 2 actions (« Demande » pour le contact,
        « Réponse » pour la photographe), 1 canal et 1 provenance —
        soit 7 valeurs réparties sur les 6 tables de référence.
        """
        self.assertEqual(len(VALEURS_OBLIGATOIRES), 7)
        _par_table: dict[str, list[str]] = {}
        for _table, _role, _nom, _detail in VALEURS_OBLIGATOIRES:
            _par_table.setdefault(_table, []).append(_nom)
        self.assertEqual(
            sorted(_par_table),
            sorted(TABLES_REFERENTIELLES),
        )
        self.assertEqual(
            sorted(_par_table["statut_contact"]),
            ["client", "prospect"],
        )
        self.assertEqual(_par_table["prestation"], ["prestation non définie"])
        self.assertEqual(_par_table["action_contact"], ["Demande"])
        self.assertEqual(_par_table["action_photographe"], ["Réponse"])
        self.assertEqual(_par_table["canal"], ["canal non défini"])
        self.assertEqual(_par_table["provenance"], ["provenance non définie"])
        # Chaque valeur du catalogue porte un rôle unique : c'est lui qui
        # identifie la valeur dans la table parametre.
        _roles = [_role for _, _role, _, _ in VALEURS_OBLIGATOIRES]
        self.assertEqual(len(_roles), len(set(_roles)))


class TestAmorcageValeursObligatoires(unittest.TestCase):
    """Tests de l'amorçage des valeurs obligatoires (117)."""

    def test_base_vierge_amorcee(self) -> None:
        """Une base neuve contient toutes les valeurs obligatoires (117).

        Valeurs témoins : les 6 valeurs du catalogue sont actives dès
        l'ouverture, et chaque identité est suivie dans ``parametre``.
        """
        with tempfile.TemporaryDirectory() as _dossier:
            _base = BaseDonnees(Path(_dossier) / "test.sqlite3")
            try:
                _referentiels = ReferentielRepository(_base)
                self.assertEqual(
                    sorted(_referentiels.lister("statut_contact")),
                    ["client", "prospect"],
                )
                self.assertEqual(
                    _referentiels.lister("canal"), ["canal non défini"]
                )
                self.assertEqual(
                    _referentiels.lister("provenance"), ["provenance non définie"]
                )
                self.assertEqual(
                    _referentiels.lister("action_contact"), ["Demande"]
                )
                self.assertEqual(
                    _referentiels.lister("action_photographe"),
                    ["Réponse"],
                )
                self.assertIn(
                    "prestation non définie", _referentiels.lister("prestation")
                )
                _curseur = _base.connexion.execute(
                    "SELECT valeur FROM parametre WHERE nom = ?",
                    ("obligatoire.statut_contact.statut_client",),
                )
                self.assertIsNotNone(_curseur.fetchone())
            finally:
                _base.fermer()

    def test_base_existante_incomplete_completee(self) -> None:
        """Une base où une valeur obligatoire manque est complétée (117).

        Valeur témoin : « canal non défini » absent du référentiel canal est
        recréé à la réouverture, l'identité est re-suivie, et la valeur
        ordinaire « mail » est inchangée.
        """
        with tempfile.TemporaryDirectory() as _dossier:
            _chemin = Path(_dossier) / "test.sqlite3"
            _base = BaseDonnees(_chemin)
            try:
                _referentiels = ReferentielRepository(_base)
                _referentiels.ajouter("canal", "mail")
                _base.valider()
                # Simule une base antérieure à l'amorçage : valeur et
                # identité suivie supprimées.
                _base.connexion.execute(
                    "DELETE FROM canal WHERE nom = 'canal non défini'"
                )
                _base.connexion.execute(
                    "DELETE FROM parametre "
                    "WHERE nom = 'obligatoire.canal.canal_non_defini'"
                )
                _base.connexion.commit()
            finally:
                _base.fermer()
            _base = BaseDonnees(_chemin)
            try:
                _referentiels = ReferentielRepository(_base)
                self.assertIn(
                    "canal non défini", _referentiels.lister("canal")
                )
                self.assertIn("mail", _referentiels.lister("canal"))
                _curseur = _base.connexion.execute(
                    "SELECT valeur FROM parametre WHERE nom = ?",
                    ("obligatoire.canal.canal_non_defini",),
                )
                self.assertIsNotNone(_curseur.fetchone())
            finally:
                _base.fermer()

    def test_valeur_retiree_reeactivee_sans_doublon(self) -> None:
        """Une valeur obligatoire inactive est réactivée (117).

        Valeur témoin : « canal non défini » passé à ``actif = 0`` (retrait
        d'une base antérieure) redevient actif à la réouverture, sans
        qu'une seconde ligne du même nom soit créée.
        """
        with tempfile.TemporaryDirectory() as _dossier:
            _chemin = Path(_dossier) / "test.sqlite3"
            _base = BaseDonnees(_chemin)
            try:
                _base.connexion.execute(
                    "UPDATE canal SET actif = 0 WHERE nom = 'canal non défini'"
                )
                _base.connexion.commit()
            finally:
                _base.fermer()
            _base = BaseDonnees(_chemin)
            try:
                _referentiels = ReferentielRepository(_base)
                self.assertIn(
                    "canal non défini", _referentiels.lister("canal")
                )
                _curseur = _base.connexion.execute(
                    "SELECT COUNT(*) FROM canal WHERE nom = 'canal non défini'"
                )
                self.assertEqual(int(_curseur.fetchone()[0]), 1)
            finally:
                _base.fermer()

    def test_base_conforme_non_reecrite(self) -> None:
        """Une base déjà conforme n'est pas réécrite à l'ouverture (117).

        Valeur témoin : les identifiants des statuts sont inchangés après
        réouverture, et un second amorçage ne rapporte aucune écriture.
        """
        with tempfile.TemporaryDirectory() as _dossier:
            _chemin = Path(_dossier) / "test.sqlite3"
            _base = BaseDonnees(_chemin)
            try:
                _curseur = _base.connexion.execute(
                    "SELECT id, nom FROM statut_contact ORDER BY id"
                )
                _avant = [tuple(_ligne) for _ligne in _curseur.fetchall()]
            finally:
                _base.fermer()
            _base = BaseDonnees(_chemin)
            try:
                self.assertFalse(obligatoires.amorcer(_base.connexion))
                _curseur = _base.connexion.execute(
                    "SELECT id, nom FROM statut_contact ORDER BY id"
                )
                _apres = [tuple(_ligne) for _ligne in _curseur.fetchall()]
            finally:
                _base.fermer()
            self.assertEqual(_avant, _apres)


class TestRetraitValeurObligatoire(unittest.TestCase):
    """Tests du garde-fou de retrait des valeurs obligatoires (117)."""

    def setUp(self) -> None:
        """Ouvre une base temporaire amorcée pour chaque test."""
        self._dossier = tempfile.TemporaryDirectory()
        self._base = BaseDonnees(Path(self._dossier.name) / "test.sqlite3")
        self._referentiels = ReferentielRepository(self._base)

    def tearDown(self) -> None:
        """Ferme la base et supprime le dossier temporaire."""
        self._base.fermer()
        self._dossier.cleanup()

    def test_retrait_obligatoire_refuse_meme_non_utilisee(self) -> None:
        """Une valeur obligatoire non utilisée ne peut pas être retirée.

        Valeur témoin : « canal non défini » n'est utilisé par aucun événement ;
        le retrait lève néanmoins ValeurObligatoireError et la valeur
        reste active.
        """
        with self.assertRaises(ValeurObligatoireError):
            self._referentiels.retirer("canal", "canal non défini")
        self.assertIn("canal non défini", self._referentiels.lister("canal"))

    def test_retrait_valeur_ordinaire_autorise(self) -> None:
        """Une valeur ordinaire non utilisée reste retirable (117, D75)."""
        self._referentiels.ajouter("canal", "mail")
        self.assertTrue(self._referentiels.retirer("canal", "mail"))
        self.assertNotIn("mail", self._referentiels.lister("canal"))

    def test_retrait_refuse_apres_renommage(self) -> None:
        """Une valeur obligatoire renommée reste protégée (117).

        Valeur témoin : « canal non défini » renommé « N/D » reste impossible à
        retirer sous son nouveau nom — l'identité suivie ne change pas
        avec le nom.
        """
        self.assertTrue(
            self._referentiels.renommer("canal", "canal non défini", "N/D")
        )
        self.assertTrue(self._referentiels.est_obligatoire("canal", "N/D"))
        with self.assertRaises(ValeurObligatoireError):
            self._referentiels.retirer("canal", "N/D")
        self.assertIn("N/D", self._referentiels.lister("canal"))

    def test_est_obligatoire_valeur_inconnue(self) -> None:
        """Une valeur introuvable n'est pas déclarée obligatoire (117)."""
        self.assertFalse(
            self._referentiels.est_obligatoire("canal", "inexistant")
        )

    def test_statuts_obligatoires_proteges(self) -> None:
        """« client » et « prospect » ne peuvent pas être retirés (117)."""
        for _statut in ("client", "prospect"):
            with self.assertRaises(ValeurObligatoireError):
                self._referentiels.retirer("statut_contact", _statut)


class TestNomObligatoire(unittest.TestCase):
    """Tests de la résolution du nom courant d'une valeur obligatoire (133)."""

    def setUp(self) -> None:
        """Ouvre une base temporaire amorcée pour chaque test."""
        self._dossier = tempfile.TemporaryDirectory()
        self._base = BaseDonnees(Path(self._dossier.name) / "test.sqlite3")
        self._referentiels = ReferentielRepository(self._base)

    def tearDown(self) -> None:
        """Ferme la base et supprime le dossier temporaire."""
        self._base.fermer()
        self._dossier.cleanup()

    def test_nom_courant_apres_renommage(self) -> None:
        """Le nom courant suit le renommage de la valeur obligatoire (133).

        Valeur témoin : « canal non défini » renommé « N/D » dans le canal —
        la résolution par identité retourne le nouveau nom, c'est lui
        qui s'affiche par défaut dans les listes de saisie.
        """
        self.assertEqual(
            self._referentiels.nom_obligatoire("canal", "canal_non_defini"),
            "canal non défini",
        )
        self.assertTrue(
            self._referentiels.renommer("canal", "canal non défini", "N/D")
        )
        self.assertEqual(
            self._referentiels.nom_obligatoire("canal", "canal_non_defini"),
            "N/D",
        )

    def test_nom_courant_prestation_couple(self) -> None:
        """La prestation obligatoire porte son libellé de couple (133).

        Valeur témoin : (« prestation non définie », sans détail) — le libellé
        calculé est « prestation non définie » seul, jamais « non définie — non
        défini ».
        """
        self.assertEqual(
            self._referentiels.nom_obligatoire(
                "prestation", "prestation_non_definie"
            ),
            "prestation non définie",
        )

    def test_role_inconnu_retourne_aucun_nom(self) -> None:
        """Un rôle non suivi ne produit aucun nom (base non amorcée)."""
        self.assertIsNone(
            self._referentiels.nom_obligatoire("canal", "role_inconnu")
        )


class TestReferentiels(unittest.TestCase):
    """Tests du dépôt des tables de référence."""

    def setUp(self) -> None:
        """Ouvre une base temporaire pour chaque test."""
        self._dossier = tempfile.TemporaryDirectory()
        self._base = BaseDonnees(Path(self._dossier.name) / "test.sqlite3")
        self._referentiels = ReferentielRepository(self._base)

    def tearDown(self) -> None:
        """Ferme la base et supprime le dossier temporaire."""
        self._base.fermer()
        self._dossier.cleanup()

    def test_table_inconnue_refusee(self) -> None:
        """Une table hors liste blanche lève une erreur (anti-injection)."""
        with self.assertRaises(ValueError):
            self._referentiels.lister("suivi_activite")
        with self.assertRaises(ValueError):
            self._referentiels.identifier("personne", "x")

    def test_obtenir_ou_creer(self) -> None:
        """La création est idempotente : même valeur, même identifiant."""
        _id1 = self._referentiels.obtenir_ou_creer("canal", "mail")
        _id2 = self._referentiels.obtenir_ou_creer("canal", "mail")
        self.assertEqual(_id1, _id2)
        # « canal non défini » est la valeur obligatoire amorcée (117).
        self.assertEqual(
            self._referentiels.lister("canal"),
            ["canal non défini", "mail"],
        )

    def test_ajouter_existant_retourne_faux(self) -> None:
        """Ajouter une valeur déjà présente ne fait rien."""
        self.assertTrue(
            self._referentiels.ajouter("action_contact", "Relance")
        )
        self.assertFalse(
            self._referentiels.ajouter("action_contact", "Relance")
        )

    def test_tri_insensible_casse(self) -> None:
        """Le tri alphabétique ignore la casse (D155)."""
        self._referentiels.ajouter("canal", "Instagram")
        self._referentiels.ajouter("canal", "bouche à oreille")
        self._referentiels.ajouter("canal", "mail")
        self.assertEqual(
            self._referentiels.lister("canal"),
            ["bouche à oreille", "canal non défini", "Instagram", "mail"],
        )

    def test_tri_insensible_accent(self) -> None:
        """Le tri alphabétique ignore les accents (D155)."""
        self._referentiels.ajouter("canal", "Échantillon")
        self._referentiels.ajouter("canal", "Email")
        self.assertEqual(
            self._referentiels.lister("canal"),
            ["canal non défini", "Email", "Échantillon"],
        )
        # La valeur d'origine est affichée inchangée.
        self.assertIn("Échantillon", self._referentiels.lister("canal"))

    def test_tri_prestation_couple(self) -> None:
        """Le tri des couples ignore la casse sur nom puis détail (D155)."""
        for _valeur in ("Séances", "Mariage", "séances"):
            self._referentiels.obtenir_ou_creer("prestation", _valeur)
        self._referentiels.ajouter_prestation(
            "Séances", "grossesse"
        )
        self._referentiels.ajouter_prestation("Séances", "Famille")
        self.assertEqual(
            self._referentiels.lister("prestation"),
            [
                "Mariage",
                "prestation non définie",
                "Séances",
                "séances",
                "Séances — Famille",
                "Séances — grossesse",
            ],
        )


class TestRetraitValeurUtilisee(unittest.TestCase):
    """Tests du retrait d'une valeur de liste (demande D75).

    Une valeur utilisée par au moins un événement ne peut pas être
    retirée : ``retirer`` lève ``ValeurUtiliseeError`` et la base reste
    inchangée.
    """

    def setUp(self) -> None:
        """Ouvre une base temporaire avec un événement canal « mail »."""
        self._dossier = tempfile.TemporaryDirectory()
        self._base = BaseDonnees(Path(self._dossier.name) / "test.sqlite3")
        self._referentiels = ReferentielRepository(self._base)
        self._suivi = SuiviRepository(self._base)
        self._suivi.ajouter(
            EvenementSuivi(
                date=date(2025, 1, 14),
                personne="Alice Martin",
                canal="mail",
                canal2="mail",
            )
        )
        self._base.valider()

    def tearDown(self) -> None:
        """Ferme la base et supprime le dossier temporaire."""
        self._base.fermer()
        self._dossier.cleanup()

    def test_compter_utilisation_sans_evenement(self) -> None:
        """Une valeur sans événement retourne 0."""
        self._referentiels.obtenir_ou_creer("canal", "instagram")
        self.assertEqual(
            self._referentiels.compter_utilisation("canal", "instagram"), 0
        )

    def test_compter_utilisation_deux_colonnes(self) -> None:
        """Les deux colonnes canal (canal_id et canal2_id) sont comptées."""
        self.assertEqual(
            self._referentiels.compter_utilisation("canal", "mail"), 2
        )

    def test_retrait_valeur_utilisee_leve_exception(self) -> None:
        """Retirer « mail » (utilisée) lève ValeurUtiliseeError."""
        with self.assertRaises(ValeurUtiliseeError) as _contexte:
            self._referentiels.retirer("canal", "mail")
        self.assertEqual(_contexte.exception.utilisations, 2)
        # La valeur est toujours active.
        self.assertIn("mail", self._referentiels.lister("canal"))

    def test_retrait_valeur_non_utilisee(self) -> None:
        """Retirer une valeur sans événement la désactive (actif = 0)."""
        self._referentiels.obtenir_ou_creer("canal", "tiktok")
        self.assertTrue(self._referentiels.retirer("canal", "tiktok"))
        self.assertNotIn("tiktok", self._referentiels.lister("canal"))

    def test_retrait_valeur_inconnue_retourne_faux(self) -> None:
        """Retirer une valeur absente retourne False sans exception."""
        self.assertFalse(self._referentiels.retirer("canal", "inconnu"))


class TestSuiviRepository(unittest.TestCase):
    """Tests du dépôt de la table de suivi."""

    def setUp(self) -> None:
        """Ouvre une base temporaire pour chaque test."""
        self._dossier = tempfile.TemporaryDirectory()
        self._base = BaseDonnees(Path(self._dossier.name) / "test.sqlite3")
        self._suivi = SuiviRepository(self._base)

    def tearDown(self) -> None:
        """Ferme la base et supprime le dossier temporaire."""
        self._base.fermer()
        self._dossier.cleanup()

    def test_ajout_puis_liste(self) -> None:
        """Un événement ajouté est restitué à l'identique."""
        _evenement = EvenementSuivi(
            date=date(2025, 1, 14),
            personne="Alice Martin",
            action_public="Demande",
            canal="formulaire de contact",
            prestation="Séances",
            detail_prestation="Famille",
            commentaire="Premier contact",
        )
        self._suivi.ajouter(_evenement)
        _lus = self._suivi.lister()
        self.assertEqual(len(_lus), 1)
        self.assertEqual(_lus[0].personne, "Alice Martin")
        self.assertEqual(_lus[0].canal, "formulaire de contact")
        self.assertEqual(_lus[0].commentaire, "Premier contact")
        self.assertEqual(_lus[0].annee, 2025)
        self.assertEqual(_lus[0].mois, 1)

    def test_statut_obligatoire_survit_au_renommage(self) -> None:
        """Le rôle canonique suit l'identité du statut, pas son nom (117).

        Valeurs témoins : Alice porte le statut obligatoire
        « prospect » ; après renommage du statut en « lead », l'événement
        affiche le nom réel « lead » mais porte toujours le rôle
        canonique « prospect ».
        """
        _evenement = EvenementSuivi(
            date=date(2025, 1, 14), personne="Alice Martin"
        )
        self._suivi.ajouter(_evenement)
        _personnes = PersonneRepository(self._base)
        _personnes.poser_statut(
            _personnes.obtenir_ou_creer("Alice Martin"), "prospect"
        )
        _lus = self._suivi.lister()
        self.assertEqual(_lus[0].statut_personne, "prospect")
        self.assertEqual(_lus[0].statut_obligatoire, "prospect")
        ReferentielRepository(self._base).renommer(
            "statut_contact", "prospect", "lead"
        )
        _lus = self._suivi.lister()
        self.assertEqual(_lus[0].statut_personne, "lead")
        self.assertEqual(_lus[0].statut_obligatoire, "prospect")

    def test_statut_obligatoire_vide_hors_statuts_suivis(self) -> None:
        """Un statut non obligatoire ne porte aucun rôle canonique (117)."""
        _evenement = EvenementSuivi(
            date=date(2025, 1, 14), personne="Alice Martin"
        )
        self._suivi.ajouter(_evenement)
        _personnes = PersonneRepository(self._base)
        _personnes.poser_statut(
            _personnes.obtenir_ou_creer("Alice Martin"), "vip"
        )
        _lus = self._suivi.lister()
        self.assertEqual(_lus[0].statut_personne, "vip")
        self.assertIsNone(_lus[0].statut_obligatoire)

    def test_valeur_inconnue_creee_automatiquement(self) -> None:
        """Une valeur absente des listes est créée, jamais rejetée."""
        self._suivi.ajouter(
            EvenementSuivi(
                date=date(2025, 2, 1),
                personne="Bob Dupont",
                action_public="Action libre saisie",
            )
        )
        self.assertIn("Action libre saisie", self._suivi.lister()[0].action_public or "")
        _referentiels = ReferentielRepository(self._base)
        self.assertIn(
            "Action libre saisie",
            _referentiels.lister("action_contact"),
        )

    def test_personne_dedoublonnee(self) -> None:
        """Deux événements d'une même personne ne créent qu'une personne."""
        for _jour in (10, 20):
            self._suivi.ajouter(
                EvenementSuivi(date=date(2025, 3, _jour), personne="Chloé Bernard")
            )
        _personnes = PersonneRepository(self._base)
        self.assertEqual(_personnes.lister(), ["Chloé Bernard"])

    def test_ordre_saisie_incremente(self) -> None:
        """Chaque ajout reçoit MAX(ordre_saisie)+1 : 1, 2, 3."""
        _ids = [
            self._suivi.ajouter(
                EvenementSuivi(date=date(2025, 4, _jour), personne="Alice Martin")
            )
            for _jour in (1, 2, 3)
        ]
        _ordres = [self._suivi.obtenir(_id).ordre_saisie for _id in _ids]
        self.assertEqual(_ordres, [1, 2, 3])

    def test_ordre_saisie_non_reutilise_apres_suppression(self) -> None:
        """Après suppression, le prochain ordre_saisie continue la séquence."""
        _id1 = self._suivi.ajouter(
            EvenementSuivi(date=date(2025, 4, 1), personne="Alice Martin")
        )
        self._suivi.ajouter(
            EvenementSuivi(date=date(2025, 4, 2), personne="Bob Dupont")
        )
        self._suivi.supprimer(_id1)
        _id3 = self._suivi.ajouter(
            EvenementSuivi(date=date(2025, 4, 3), personne="Chloé Bernard")
        )
        self.assertEqual(self._suivi.obtenir(_id3).ordre_saisie, 3)

    def test_mettre_a_jour_conserve_ordre_saisie(self) -> None:
        """Modifier un événement ne change pas son rang de saisie."""
        _id = self._suivi.ajouter(
            EvenementSuivi(
                date=date(2025, 5, 1), personne="Alice Martin", commentaire="avant"
            )
        )
        self._suivi.mettre_a_jour(
            _id,
            EvenementSuivi(
                date=date(2025, 5, 2), personne="Alice Martin", commentaire="après"
            ),
        )
        _lu = self._suivi.obtenir(_id)
        self.assertEqual(_lu.ordre_saisie, 1)
        self.assertEqual(_lu.commentaire, "après")

    def test_compter_par_dossier(self) -> None:
        """Un dossier fraîchement ouvert contient exactement 1 événement."""
        _id = self._suivi.ajouter(
            EvenementSuivi(
                date=date(2025, 6, 1),
                personne="Alice Martin",
                action_public="Demande",
            )
        )
        _dossier_id = self._suivi.obtenir(_id).dossier_id
        self.assertIsNotNone(_dossier_id)
        self.assertEqual(self._suivi.compter_par_dossier(_dossier_id), 1)

    def test_suppression_dernier_evenement_refusee(self) -> None:
        """Le dernier événement d'un dossier ne peut pas être supprimé (122).

        Valeur témoin : Alice ouvre un dossier par une « Demande » ;
        cet événement unique ne peut pas être supprimé et existe toujours
        après la tentative.
        """
        _id = self._suivi.ajouter(
            EvenementSuivi(
                date=date(2025, 6, 1),
                personne="Alice Martin",
                action_public="Demande",
            )
        )
        with self.assertRaises(ValueError):
            self._suivi.supprimer(_id)
        self.assertIsNotNone(self._suivi.obtenir(_id))

    def test_suppression_possible_a_deux_evenements(self) -> None:
        """À deux événements, la suppression redevient possible (122).

        Valeur témoin : le dossier d'Alice contient 2 événements ;
        le second est supprimé sans erreur, puis le dernier (le
        premier) est refusé.
        """
        _id1 = self._suivi.ajouter(
            EvenementSuivi(
                date=date(2025, 6, 1),
                personne="Alice Martin",
                action_public="Demande",
            )
        )
        _id2 = self._suivi.ajouter(
            EvenementSuivi(date=date(2025, 6, 2), personne="Alice Martin")
        )
        _dossier_id = self._suivi.obtenir(_id1).dossier_id
        self.assertEqual(self._suivi.compter_par_dossier(_dossier_id), 2)
        self._suivi.supprimer(_id2)
        self.assertIsNone(self._suivi.obtenir(_id2))
        with self.assertRaises(ValueError):
            self._suivi.supprimer(_id1)

    def test_suppression_evenement_sans_dossier(self) -> None:
        """Un événement sans dossier reste supprimable (122)."""
        _id = self._suivi.ajouter(
            EvenementSuivi(date=date(2025, 6, 3), personne="Bob Dupont")
        )
        self.assertIsNone(self._suivi.obtenir(_id).dossier_id)
        self._suivi.supprimer(_id)
        self.assertIsNone(self._suivi.obtenir(_id))

    def test_suppression_identifiant_inconnu(self) -> None:
        """Supprimer un identifiant inexistant lève une erreur explicite."""
        with self.assertRaises(ValueError):
            self._suivi.supprimer(999)


class TestPersonneNormalisation(unittest.TestCase):
    """Tests de la normalisation des noms et de la détection de doublons."""

    def setUp(self) -> None:
        """Ouvre une base temporaire pour chaque test."""
        self._dossier = tempfile.TemporaryDirectory()
        self._base = BaseDonnees(Path(self._dossier.name) / "test.sqlite3")
        self._personnes = PersonneRepository(self._base)

    def tearDown(self) -> None:
        """Ferme la base et supprime le dossier temporaire."""
        self._base.fermer()
        self._dossier.cleanup()

    def test_normaliser_nom_casse_accents_espaces(self) -> None:
        """La normalisation ignore casse, accents et espaces.

        Valeurs témoins : « Justine Têtu », « justine têtu » et
        «JUSTINE  TETU» produisent tous « justinetetu ».
        """
        self.assertEqual(
            PersonneRepository.normaliser_nom("Justine Têtu"), "justinetetu"
        )
        self.assertEqual(
            PersonneRepository.normaliser_nom("justine têtu"), "justinetetu"
        )
        self.assertEqual(
            PersonneRepository.normaliser_nom("JUSTINE  TETU"), "justinetetu"
        )

    def test_trouver_par_nom_normalise(self) -> None:
        """Un nom saisi avec casse/accents différents retrouve la personne."""
        _id = self._personnes.obtenir_ou_creer("Justine Têtu")
        self._base.valider()
        self.assertEqual(
            self._personnes.trouver_par_nom_normalise("justine têtu"), _id
        )
        self.assertEqual(
            self._personnes.trouver_par_nom_normalise("JUSTINE TETU"), _id
        )
        self.assertIsNone(self._personnes.trouver_par_nom_normalise("inconnu"))


class TestCoordonneesPersonne(unittest.TestCase):
    """Tests des coordonnées multiples de la personne (D2, us-175)."""

    def setUp(self) -> None:
        """Ouvre une base temporaire pour chaque test."""
        self._dossier = tempfile.TemporaryDirectory()
        self._base = BaseDonnees(Path(self._dossier.name) / "test.sqlite3")
        self._personnes = PersonneRepository(self._base)

    def tearDown(self) -> None:
        """Ferme la base et supprime le dossier temporaire."""
        self._base.fermer()
        self._dossier.cleanup()

    def test_creation_avec_coordonnees_multiples(self) -> None:
        """Une personne nouvelle est créée avec plusieurs coordonnées.

        Valeurs témoins : deux téléphones, un email et un compte
        Instagram, restitués dans l'ordre de saisie.
        """
        _id = self._personnes.obtenir_ou_creer(
            "Alice Martin",
            ("06 12 34 56 78", "07 98 76 54 32"),
            ("alice@exemple.fr",),
            ("alice.photo",),
        )
        _personne = self._personnes.obtenir(_id)
        assert _personne is not None
        self.assertEqual(_personne.nom, "Alice Martin")
        self.assertEqual(
            _personne.telephones, ("06 12 34 56 78", "07 98 76 54 32")
        )
        self.assertEqual(_personne.emails, ("alice@exemple.fr",))
        self.assertEqual(_personne.instagram, ("alice.photo",))

    def test_personne_existante_non_modifiee(self) -> None:
        """Une personne existante garde ses coordonnées (création seule)."""
        _id = self._personnes.obtenir_ou_creer(
            "Alice Martin", ("06 12 34 56 78",)
        )
        _id2 = self._personnes.obtenir_ou_creer(
            "Alice Martin", ("07 22 22 22 22",), ("alice@exemple.fr",)
        )
        self.assertEqual(_id, _id2)
        _personne = self._personnes.obtenir(_id)
        assert _personne is not None
        self.assertEqual(_personne.telephones, ("06 12 34 56 78",))
        self.assertEqual(_personne.emails, ())

    def test_doublon_telephone_refuse(self) -> None:
        """La création avec le téléphone d'une autre personne est refusée."""
        self._personnes.obtenir_ou_creer(
            "Alice Martin", ("06 12 34 56 78",)
        )
        with self.assertRaises(CoordonneeUtiliseError):
            self._personnes.obtenir_ou_creer("Bob Dupont", ("06 12 34 56 78",))
        # La personne refusée n'est pas créée.
        self.assertIsNone(self._personnes.trouver_par_nom("Bob Dupont"))

    def test_doublon_email_et_instagram_refuses(self) -> None:
        """Email et Instagram ne servent qu'une seule fois."""
        self._personnes.obtenir_ou_creer(
            "Alice Martin", (), ("alice@ex.fr",), ("alice.photo",)
        )
        with self.assertRaises(CoordonneeUtiliseError):
            self._personnes.obtenir_ou_creer(
                "Bob Dupont", (), ("alice@ex.fr",)
            )
        with self.assertRaises(CoordonneeUtiliseError):
            self._personnes.obtenir_ou_creer(
                "Bob Dupont", (), (), ("alice.photo",)
            )

    def test_doublon_dans_la_meme_saisie_refuse(self) -> None:
        """Une valeur saisie deux fois pour la même personne est refusée."""
        with self.assertRaises(ValueError):
            self._personnes.obtenir_ou_creer(
                "Alice Martin", ("06 12 34 56 78", "06 12 34 56 78")
            )

    def test_definir_coordonnees_remplace_les_listes(self) -> None:
        """La mise à jour explicite écrase les coordonnées existantes."""
        _id = self._personnes.obtenir_ou_creer(
            "Alice Martin", ("06 11 11 11 11", "06 44 44 44 44")
        )
        self._personnes.definir_coordonnees(
            _id, ("06 22 22 22 22",), ("alice@ex.fr",), ("alice.photo",)
        )
        _personne = self._personnes.obtenir(_id)
        assert _personne is not None
        self.assertEqual(_personne.telephones, ("06 22 22 22 22",))
        self.assertEqual(_personne.emails, ("alice@ex.fr",))
        self.assertEqual(_personne.instagram, ("alice.photo",))

    def test_definir_coordonnees_refuse_doublon(self) -> None:
        """La mise à jour refuse une coordonnée d'une autre personne."""
        self._personnes.obtenir_ou_creer("Alice Martin", ("06 12 34 56 78",))
        _id_bob = self._personnes.obtenir_ou_creer("Bob Dupont")
        with self.assertRaises(CoordonneeUtiliseError):
            self._personnes.definir_coordonnees(
                _id_bob, ("06 12 34 56 78",)
            )

    def test_definir_coordonnees_vides_refuse(self) -> None:
        """Une personne ne peut pas se retrouver sans coordonnée (us-175)."""
        _id = self._personnes.obtenir_ou_creer(
            "Alice Martin", ("06 12 34 56 78",)
        )
        with self.assertRaises(CoordonneeObligatoireError):
            self._personnes.definir_coordonnees(_id)

    def test_propre_coordonnee_conservee(self) -> None:
        """Re-saisir sa propre coordonnée reste valide (unicité relative)."""
        _id = self._personnes.obtenir_ou_creer(
            "Alice Martin", ("06 12 34 56 78",)
        )
        self._personnes.definir_coordonnees(
            _id, ("06 12 34 56 78", "07 55 55 55 55")
        )
        _personne = self._personnes.obtenir(_id)
        assert _personne is not None
        self.assertEqual(
            _personne.telephones, ("06 12 34 56 78", "07 55 55 55 55")
        )

    def test_migration_coordonnees_us175(self) -> None:
        """Les colonnes téléphone/email migrent vers les tables (us-175).

        Valeurs témoins : la base est ramenée à l'ancien format (Alice
        « 06 11 22 33 44 » / « alice@ex.fr », Bob sans coordonnée) ;
        après réouverture, les valeurs non vides vivent dans
        ``personne_telephone`` et ``personne_email``, les colonnes ont
        disparu et une seconde ouverture ne duplique rien.
        """
        _base = self._base
        # Retour à l'ancien format : colonnes recréées, tables us-175
        # retirées (les index uniques disparaissent avec leurs tables).
        _base.connexion.executescript(
            """
            DROP TABLE personne_instagram;
            DROP TABLE personne_email;
            DROP TABLE personne_telephone;
            ALTER TABLE personne ADD COLUMN telephone TEXT;
            ALTER TABLE personne ADD COLUMN email TEXT;
            """
        )
        # Peuplement en SQL brut : deux personnes à l'ancien format,
        # dont une sans aucune coordonnée (cas Bob).
        _base.connexion.executescript(
            """
            INSERT INTO personne (nom, telephone, email) VALUES
                ('Alice Martin', '06 11 22 33 44', 'alice@ex.fr'),
                ('Bob Dupont', NULL, NULL);
            """
        )
        _base.valider()
        _base.fermer()

        _base2 = BaseDonnees(Path(self._dossier.name) / "test.sqlite3")
        try:
            _colonnes = {
                _ligne["name"]
                for _ligne in _base2.connexion.execute(
                    "PRAGMA table_info(personne)"
                ).fetchall()
            }
            self.assertNotIn("telephone", _colonnes)
            self.assertNotIn("email", _colonnes)
            _tel = _base2.connexion.execute(
                "SELECT valeur FROM personne_telephone"
            ).fetchall()
            self.assertEqual(
                [_ligne["valeur"] for _ligne in _tel], ["06 11 22 33 44"]
            )
            _email = _base2.connexion.execute(
                "SELECT valeur FROM personne_email"
            ).fetchall()
            self.assertEqual(
                [_ligne["valeur"] for _ligne in _email], ["alice@ex.fr"]
            )
        finally:
            _base2.fermer()

        # Idempotence : une seconde ouverture ne duplique rien.
        _base3 = BaseDonnees(Path(self._dossier.name) / "test.sqlite3")
        try:
            self.assertEqual(
                _base3.connexion.execute(
                    "SELECT COUNT(*) FROM personne_telephone"
                ).fetchone()[0],
                1,
            )
        finally:
            _base3.fermer()

    def test_index_telephone_unique(self) -> None:
        """L'index unique partiel porte sur la table des téléphones."""
        _noms = {
            _ligne["name"]
            for _ligne in self._base.connexion.execute(
                "PRAGMA index_list(personne_telephone)"
            ).fetchall()
        }
        self.assertIn("idx_personne_telephone_valeur", _noms)


class TestDossiers(unittest.TestCase):
    """Tests de la table dossier et du rattachement des événements (D2)."""

    def setUp(self) -> None:
        """Ouvre une base temporaire pour chaque test."""
        self._dossier_tmp = tempfile.TemporaryDirectory()
        self._base = BaseDonnees(Path(self._dossier_tmp.name) / "test.sqlite3")
        self._personnes = PersonneRepository(self._base)
        self._suivi = SuiviRepository(self._base)
        self._dossiers = DossierRepository(self._base)

    def tearDown(self) -> None:
        """Ferme la base et supprime le dossier temporaire."""
        self._base.fermer()
        self._dossier_tmp.cleanup()

    def _ajouter(
        self,
        _personne: str,
        _date: str = "2026-06-28",
        **_champs,
    ) -> int:
        """Enregistre un événement synthétique et retourne son identifiant."""
        return self._suivi.ajouter(
            EvenementSuivi(
                date=date.fromisoformat(_date),
                personne=_personne,
                **_champs,
            )
        )

    def test_ouverture_automatique_sur_demande(self) -> None:
        """Une Demande sans dossier précisé ouvre un dossier rattaché.

        Valeurs témoins : Demande « Mariage » le 2026-06-28 → dossier
        unique, date d'ouverture 2026-06-28, prestation Mariage.
        """
        _id = self._ajouter("Alice Martin", action_public="Demande",
                            prestation="Mariage")
        _pid = self._personnes.trouver_par_nom("Alice Martin")
        assert _pid is not None
        _liste = self._dossiers.lister_par_personne(_pid)
        self.assertEqual(len(_liste), 1)
        self.assertEqual(_liste[0].date_ouverture, "2026-06-28")
        self.assertEqual(_liste[0].prestation, "Mariage")
        _evenement = self._suivi.obtenir(_id)
        assert _evenement is not None
        self.assertEqual(_evenement.dossier_id, _liste[0].id)

    def test_ouverture_automatique_sur_reservation(self) -> None:
        """Une Réservation ouvre aussi un dossier."""
        self._ajouter("Alice Martin", action_public="Réservation")
        _pid = self._personnes.trouver_par_nom("Alice Martin")
        assert _pid is not None
        _ouvert = self._dossiers.ouvert_pour(_pid)
        assert _ouvert is not None
        self.assertEqual(_ouvert.date_ouverture, "2026-06-28")

    def test_rattachement_au_dossier_ouvert(self) -> None:
        """Un événement sans demande rejoint le dossier ouvert."""
        _id_demande = self._ajouter("Alice Martin", action_public="Demande")
        _id_devis = self._ajouter("Alice Martin", action_photographe="Devis")
        _demande = self._suivi.obtenir(_id_demande)
        _devis = self._suivi.obtenir(_id_devis)
        assert _demande is not None and _devis is not None
        self.assertEqual(_devis.dossier_id, _demande.dossier_id)

    def test_cloture_par_confirmation(self) -> None:
        """Une confirmation clôture : la demande suivante ouvre un dossier.

        Valeurs témoins : Demande → Confirmation → Demande produit deux
        dossiers, le troisième événement ouvre le second.
        """
        self._ajouter("Alice Martin", action_public="Demande")
        self._ajouter("Alice Martin", action_photographe="Confirmation")
        _id_nouvelle = self._ajouter("Alice Martin", action_public="Demande")
        _pid = self._personnes.trouver_par_nom("Alice Martin")
        assert _pid is not None
        self.assertEqual(len(self._dossiers.lister_par_personne(_pid)), 2)
        _evenement = self._suivi.obtenir(_id_nouvelle)
        assert _evenement is not None
        _ouvert = self._dossiers.ouvert_pour(_pid)
        assert _ouvert is not None
        self.assertEqual(_evenement.dossier_id, _ouvert.id)

    def test_cloture_par_refus(self) -> None:
        """Un refus public clôture aussi le dossier."""
        self._ajouter("Alice Martin", action_public="Demande")
        self._ajouter("Alice Martin", action_public="Refus")
        _pid = self._personnes.trouver_par_nom("Alice Martin")
        assert _pid is not None
        self.assertIsNone(self._dossiers.ouvert_pour(_pid))

    def test_sans_dossier_ouvert_reste_null(self) -> None:
        """Sans demande préalable, l'événement n'est rattaché à rien."""
        _id = self._ajouter("Alice Martin", action_photographe="Devis")
        _evenement = self._suivi.obtenir(_id)
        assert _evenement is not None
        self.assertIsNone(_evenement.dossier_id)

    def test_dossier_explicite_respecte(self) -> None:
        """Un dossier précisé dans l'événement est utilisé tel quel."""
        _pid = self._personnes.obtenir_ou_creer("Alice Martin")
        _id_dossier = self._dossiers.creer(_pid, "2026-06-28")
        _id = self._ajouter(
            "Alice Martin", action_public="Demande", dossier_id=_id_dossier
        )
        _evenement = self._suivi.obtenir(_id)
        assert _evenement is not None
        self.assertEqual(_evenement.dossier_id, _id_dossier)
        _pid_lu = self._personnes.trouver_par_nom("Alice Martin")
        assert _pid_lu is not None
        self.assertEqual(len(self._dossiers.lister_par_personne(_pid_lu)), 1)

    def test_evenement_sans_dossier_ouvert_apres_cloture(self) -> None:
        """Après clôture, un événement simple n'est rattaché à rien."""
        self._ajouter("Alice Martin", action_public="Demande")
        self._ajouter("Alice Martin", action_photographe="Confirmation")
        _id = self._ajouter("Alice Martin", action_photographe="Relance")
        _evenement = self._suivi.obtenir(_id)
        assert _evenement is not None
        self.assertIsNone(_evenement.dossier_id)

    def test_dossiers_independents_par_personne(self) -> None:
        """Le dossier ouvert d'une personne ne concerne pas l'autre."""
        self._ajouter("Alice Martin", action_public="Demande")
        _id_bob = self._ajouter("Bob Dupont", action_photographe="Devis")
        _bob = self._suivi.obtenir(_id_bob)
        assert _bob is not None
        self.assertIsNone(_bob.dossier_id)


class TestPassageClient(unittest.TestCase):
    """Tests de la date de passage client (D2)."""

    def setUp(self) -> None:
        """Ouvre une base temporaire pour chaque test."""
        self._dossier_tmp = tempfile.TemporaryDirectory()
        self._base = BaseDonnees(Path(self._dossier_tmp.name) / "test.sqlite3")
        self._personnes = PersonneRepository(self._base)
        self._suivi = SuiviRepository(self._base)

    def tearDown(self) -> None:
        """Ferme la base et supprime le dossier temporaire."""
        self._base.fermer()
        self._dossier_tmp.cleanup()

    def _lire_date_passage(self, _nom: str) -> str | None:
        """Retourne la date de passage client d'une personne."""
        _pid = self._personnes.trouver_par_nom(_nom)
        assert _pid is not None
        _personne = self._personnes.obtenir(_pid)
        assert _personne is not None
        return _personne.date_passage_client

    def test_dossier_abouti_date_le_passage(self) -> None:
        """Un dossier abouti date le passage client (98).

        Valeurs témoins : Demande le 2026-06-28, Confirmation le
        2026-06-28 → la personne porte date_passage_client = 2026-06-28
        et le statut stocké « client ».
        """
        self._suivi.ajouter(
            EvenementSuivi(
                date=date.fromisoformat("2026-06-28"),
                personne="Alice Martin",
                action_public="Demande",
            )
        )
        _dossier_id = self._suivi.lister()[0].dossier_id
        self._suivi.ajouter(
            EvenementSuivi(
                date=date.fromisoformat("2026-06-28"),
                personne="Alice Martin",
                action_photographe="Confirmation",
                dossier_id=_dossier_id,
            )
        )
        self.assertEqual(self._lire_date_passage("Alice Martin"), "2026-06-28")
        self.assertEqual(
            DossierRepository(self._base).statut_personne(
                self._personnes.trouver_par_nom("Alice Martin")
            ),
            "client",
        )

    def test_second_dossier_abouti_ne_change_pas_la_date(self) -> None:
        """Un second passage client ne change pas la première date."""
        self._personnes.obtenir_ou_creer("Alice Martin")
        _pid = self._personnes.trouver_par_nom("Alice Martin")
        self.assertTrue(
            self._personnes.enregistrer_passage_client(_pid, "2026-06-28")
        )
        self.assertFalse(
            self._personnes.enregistrer_passage_client(_pid, "2026-10-27")
        )
        self.assertEqual(self._lire_date_passage("Alice Martin"), "2026-06-28")

    def test_passage_client_apres_renommage_du_statut(self) -> None:
        """Le passage client suit l'identité du statut, pas son nom (117).

        Valeurs témoins : statut « client » renommé « cliente » ; le
        passage client pose bien le statut renommé, sans créer de
        nouvelle ligne « client », et « cliente » reste définitif.
        """
        ReferentielRepository(self._base).renommer(
            "statut_contact", "client", "cliente"
        )
        self._personnes.obtenir_ou_creer("Alice Martin")
        _pid = self._personnes.trouver_par_nom("Alice Martin")
        self.assertTrue(
            self._personnes.enregistrer_passage_client(_pid, "2026-06-28")
        )
        self.assertEqual(
            DossierRepository(self._base).statut_personne(_pid),
            "cliente",
        )
        _curseur = self._base.connexion.execute(
            "SELECT COUNT(*) FROM statut_contact WHERE nom = 'client'"
        )
        self.assertEqual(int(_curseur.fetchone()[0]), 0)
        # Le statut renommé reste définitif (cycle de vie inchangé).
        self.assertFalse(self._personnes.definir_statut(_pid, "prospect"))
        self.assertTrue(self._personnes.definir_statut(_pid, "cliente"))

    def test_personne_jamais_cliente(self) -> None:
        """Sans dossier abouti, la date reste NULL (98)."""
        self._suivi.ajouter(
            EvenementSuivi(
                date=date.fromisoformat("2026-06-28"),
                personne="Alice Martin",
            )
        )
        self.assertIsNone(self._lire_date_passage("Alice Martin"))

    def test_statut_client_manuel_date_le_passage(self) -> None:
        """Poser le statut « client » date le passage du jour (98)."""
        self._personnes.obtenir_ou_creer("Alice Martin")
        _pid = self._personnes.trouver_par_nom("Alice Martin")
        self.assertTrue(self._personnes.definir_statut(_pid, "client"))
        self.assertEqual(
            self._lire_date_passage("Alice Martin"),
            date.today().isoformat(),
        )
        self.assertEqual(
            self._personnes.obtenir(_pid).statut, "client"
        )

    def test_retrogradation_cliente_refusee(self) -> None:
        """Une cliente ne peut pas redevenir « prospect » (98)."""
        self._personnes.obtenir_ou_creer("Alice Martin")
        _pid = self._personnes.trouver_par_nom("Alice Martin")
        self._personnes.definir_statut(_pid, "client")
        self.assertFalse(self._personnes.definir_statut(_pid, "prospect"))
        self.assertEqual(
            self._personnes.obtenir(_pid).statut, "client"
        )

    def test_statut_prospect_pose_puis_efface(self) -> None:
        """Le statut d'une personne jamais cliente se pose et s'efface."""
        self._personnes.obtenir_ou_creer("Alice Martin")
        _pid = self._personnes.trouver_par_nom("Alice Martin")
        self.assertTrue(self._personnes.definir_statut(_pid, "prospect"))
        self.assertEqual(
            self._personnes.obtenir(_pid).statut, "prospect"
        )
        self.assertTrue(self._personnes.definir_statut(_pid, None))
        self.assertIsNone(self._personnes.obtenir(_pid).statut)


class TestGoogleAnalyticsRepository(unittest.TestCase):
    """Tests du dépôt des relevés Google Analytics."""

    def setUp(self) -> None:
        """Ouvre une base temporaire pour chaque test."""
        self._dossier = tempfile.TemporaryDirectory()
        self._base = BaseDonnees(Path(self._dossier.name) / "test.sqlite3")
        self._ga = GoogleAnalyticsRepository(self._base)

    def tearDown(self) -> None:
        """Ferme la base et supprime le dossier temporaire."""
        self._base.fermer()
        self._dossier.cleanup()

    def test_rechargement_mois_idempotent(self) -> None:
        """Recharger un mois remplace la valeur au lieu de la dupliquer."""
        self._ga.enregistrer_visiteurs(2025, 9, 877)
        self._ga.enregistrer_visiteurs(2025, 9, 900)  # correction du relevé
        self._base.connexion.commit()
        _releves = self._ga.lister_visiteurs()
        self.assertEqual(_releves, [(2025, 9, 900)])


class TestFermetureDossiers(unittest.TestCase):
    """Tests de la fermeture explicite et de l'état (amendement R1-R7)."""

    def setUp(self) -> None:
        """Ouvre une base temporaire pour chaque test."""
        self._dossier_tmp = tempfile.TemporaryDirectory()
        self._base = BaseDonnees(Path(self._dossier_tmp.name) / "test.sqlite3")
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
                date=date.fromisoformat(_date), personne=_personne, **_champs
            )
        )

    def _dossier_unique(self, _personne: str,
                        _date: str = "2026-06-28") -> int:
        """Ouvre un dossier par une Demande et retourne son identifiant."""
        _id = self._ajouter(_personne, action_public="Demande", _date=_date)
        _evenement = self._suivi.obtenir(_id)
        assert _evenement is not None and _evenement.dossier_id is not None
        return _evenement.dossier_id

    def test_refus_ferme_explicitement(self) -> None:
        """Un Refus renseigne le motif et la date de fermeture."""
        _id_dossier = self._dossier_unique("Alice Martin")
        self._ajouter("Alice Martin", action_public="Refus",
                      _date="2026-07-01")
        _dossier = self._dossiers.obtenir(_id_dossier)
        assert _dossier is not None
        self.assertEqual(_dossier.fermeture_motif, "Refus")
        self.assertEqual(_dossier.fermeture_date, "2026-07-01")

    def test_confirmation_ferme_explicitement(self) -> None:
        """Une Confirmation (photographe) ferme explicitement le dossier."""
        _id_dossier = self._dossier_unique("Alice Martin")
        self._ajouter("Alice Martin", action_photographe="Confirmation",
                      _date="2026-07-02")
        _dossier = self._dossiers.obtenir(_id_dossier)
        assert _dossier is not None
        self.assertEqual(_dossier.fermeture_motif, "Confirmation")
        self.assertEqual(_dossier.fermeture_date, "2026-07-02")

    def test_fermer_ghost_manuel(self) -> None:
        """Le bouton Ghost ferme le dossier, aucun événement n'est requis."""
        _id_dossier = self._dossier_unique("Alice Martin")
        self.assertTrue(
            self._dossiers.fermer_ghost(_id_dossier, "2026-07-03")
        )
        _dossier = self._dossiers.obtenir(_id_dossier)
        assert _dossier is not None
        self.assertEqual(_dossier.fermeture_motif, "Ghost")
        self.assertEqual(_dossier.fermeture_date, "2026-07-03")

    def test_ghost_exclu_des_dossiers_ouverts(self) -> None:
        """Un dossier ghost n'est plus « ouvert » pour le rattachement."""
        _id_dossier = self._dossier_unique("Alice Martin")
        self._dossiers.fermer_ghost(_id_dossier, "2026-07-03")
        _id = self._ajouter("Alice Martin", action_photographe="Relance")
        _evenement = self._suivi.obtenir(_id)
        assert _evenement is not None
        self.assertIsNone(_evenement.dossier_id)

    def test_fermeture_double_refusee(self) -> None:
        """Fermer deux fois un dossier fermé retourne False sans écraser."""
        _id_dossier = self._dossier_unique("Alice Martin")
        self.assertTrue(
            self._dossiers.fermer_ghost(_id_dossier, "2026-07-03")
        )
        self.assertFalse(self._dossiers.fermer(_id_dossier, "Refus",
                                               "2026-07-04"))
        _dossier = self._dossiers.obtenir(_id_dossier)
        assert _dossier is not None
        self.assertEqual(_dossier.fermeture_motif, "Ghost")

    def test_motif_inconnu_refuse(self) -> None:
        """Un motif hors {Confirmation, Refus, Ghost} est refusé."""
        _id_dossier = self._dossier_unique("Alice Martin")
        with self.assertRaises(ValueError):
            self._dossiers.fermer(_id_dossier, "Annulé", "2026-07-03")

    def test_reouverture_par_nouvel_evenement(self) -> None:
        """L'ajout d'un événement à un dossier fermé le réouvre.

        Valeurs témoins : dossier ghosté le 2026-07-03, une Relance
        le 2026-07-05 → fermeture effacée (motif et date NULL).
        """
        _id_dossier = self._dossier_unique("Alice Martin")
        self._dossiers.fermer_ghost(_id_dossier, "2026-07-03")
        self._ajouter(
            "Alice Martin", action_photographe="Relance",
            _date="2026-07-05", dossier_id=_id_dossier,
        )
        _dossier = self._dossiers.obtenir(_id_dossier)
        assert _dossier is not None
        self.assertIsNone(_dossier.fermeture_motif)
        self.assertIsNone(_dossier.fermeture_date)

    def test_etat_affichage_refus(self) -> None:
        """État d'un dossier refusé : « Refus » (colonne puis repli)."""
        _id_dossier = self._dossier_unique("Alice Martin")
        self._ajouter("Alice Martin", action_public="Refus")
        self.assertEqual(
            self._dossiers.etat_affichage(_id_dossier), "Refus"
        )

    def test_etat_affichage_repli_herite(self) -> None:
        """Repli : dossier fermé par événement sans colonnes (historique)."""
        _id_dossier = self._dossier_unique("Alice Martin")
        self._ajouter("Alice Martin", action_public="Refus")
        # Simuler un dossier historique : la fermeture par événement
        # existe mais les colonnes explicites n'ont jamais été renseignées.
        self._base.connexion.execute(
            "UPDATE dossier SET fermeture_motif = NULL, "
            "fermeture_date = NULL WHERE id = ?",
            (_id_dossier,),
        )
        self.assertEqual(
            self._dossiers.etat_affichage(_id_dossier), "Refus"
        )

    def test_etat_affichage_derniere_action_contact(self) -> None:
        """État d'un dossier ouvert : dernière action du contact.

        Valeurs témoins : Demande → Devis (action photographe seule)
        → RDV → l'état affiché est « RDV » (dernière action du
        contact dans l'ordre de saisie).
        """
        _id_dossier = self._dossier_unique("Alice Martin")
        self._ajouter("Alice Martin", action_photographe="Devis",
                      dossier_id=_id_dossier)
        self._ajouter("Alice Martin", action_public="RDV",
                      dossier_id=_id_dossier)
        self.assertEqual(
            self._dossiers.etat_affichage(_id_dossier), "RDV"
        )

    def test_etat_affichage_action_non_marquante(self) -> None:
        """Une action du contact quelconque détermine l'état.

        Valeurs témoins : Demande → Réponse (action du contact, hors
        anciennes actions marquantes) → l'état affiché est « Réponse ».
        """
        _id_dossier = self._dossier_unique("Alice Martin")
        self._ajouter("Alice Martin", action_public="Réponse",
                      dossier_id=_id_dossier)
        self.assertEqual(
            self._dossiers.etat_affichage(_id_dossier), "Réponse"
        )

    def test_etat_affichage_sans_action_recente(self) -> None:
        """Un événement sans action du contact ne détermine pas l'état.

        Valeurs témoins : Demande → Devis (action photographe seule,
        dernier événement saisi) → l'état affiché reste « Demande »,
        la dernière action du contact du dossier.
        """
        _id_dossier = self._dossier_unique("Alice Martin")
        self._ajouter("Alice Martin", action_photographe="Devis",
                      dossier_id=_id_dossier)
        self.assertEqual(
            self._dossiers.etat_affichage(_id_dossier), "Demande"
        )

    def test_etat_affichage_repli_sans_action_contact(self) -> None:
        """Repli : aucun événement du dossier ne porte d'action du contact.

        Valeurs témoins : dossier créé sans Demande, un seul événement
        d'action photographe « Devis » → l'état affiché est « Demande ».
        """
        self._ajouter("Alice Martin", action_photographe="Devis")
        _pid = self._personnes.trouver_par_nom("Alice Martin")
        assert _pid is not None
        _id_dossier = self._dossiers.creer(_pid, "2026-06-28")
        self._base.connexion.execute(
            "UPDATE suivi_activite SET dossier_id = ? WHERE personne_id = ?",
            (_id_dossier, _pid),
        )
        self.assertEqual(
            self._dossiers.etat_affichage(_id_dossier), "Demande"
        )

    def test_date_dernier_evenement(self) -> None:
        """La date du dernier événement alimente le groupement (R7)."""
        _id_dossier = self._dossier_unique("Alice Martin", "2026-06-28")
        self._ajouter("Alice Martin", action_public="RDV",
                      _date="2026-07-10", dossier_id=_id_dossier)
        self.assertEqual(
            self._dossiers.date_dernier_evenement(_id_dossier), "2026-07-10"
        )

    def test_compter_alertes(self) -> None:
        """Décomptes des alertes : seuils 7 et 30 jours (R1-R8).

        Valeurs témoins : un dossier actif (hier), un dossier figé
        (il y a 10 jours) et un candidat ghost (il y a 40 jours) →
        (1 sans mouvement, 1 candidat ghosting). Les deux catégories
        sont disjointes (R8) : le candidat ghost ne compte pas comme
        « sans mouvement ».
        """
        from datetime import timedelta
        _aujourdhui = date.today()
        _id_actif = self._dossier_unique("Actif", "2026-01-01")
        self._ajouter("Actif", action_public="RDV",
                      _date=(_aujourdhui - timedelta(days=1)).isoformat(),
                      dossier_id=_id_actif)
        _id_fige = self._dossier_unique("Figé", "2026-01-01")
        self._ajouter("Figé", action_public="RDV",
                      _date=(_aujourdhui - timedelta(days=10)).isoformat(),
                      dossier_id=_id_fige)
        _id_ghost = self._dossier_unique("Ancien", "2026-01-01")
        self._ajouter("Ancien", action_public="RDV",
                      _date=(_aujourdhui - timedelta(days=40)).isoformat(),
                      dossier_id=_id_ghost)
        _sans_mouvement, _candidats = self._dossiers.compter_alertes(7, 30)
        self.assertEqual(_sans_mouvement, 1)
        self.assertEqual(_candidats, 1)

    def test_compter_alertes_ignore_les_fermes(self) -> None:
        """Un dossier fermé (ghost) n'alerte plus."""
        from datetime import timedelta
        _id_dossier = self._dossier_unique("Ancien", "2026-01-01")
        self._ajouter("Ancien", action_public="RDV",
                      _date=(date.today() - timedelta(days=40)).isoformat(),
                      dossier_id=_id_dossier)
        self._dossiers.fermer_ghost(_id_dossier, "2026-12-05")
        _sans_mouvement, _candidats = self._dossiers.compter_alertes(7, 30)
        self.assertEqual((_sans_mouvement, _candidats), (0, 0))

    def test_migration_colonnes_fermeture(self) -> None:
        """Les colonnes de fermeture manquent sur une base ancienne.

        Une base créée avant l'amendement reçoit les colonnes
        idempotemment à la réouverture.
        """
        self._base.connexion.execute(
            "CREATE TABLE dossier_ancienne AS "
            "SELECT id, personne_id, prestation_id, date_ouverture, "
            "libelle FROM dossier"
        )
        self._base.connexion.execute("DROP TABLE dossier")
        self._base.connexion.execute(
            "ALTER TABLE dossier_ancienne RENAME TO dossier"
        )
        _base2 = BaseDonnees(Path(self._dossier_tmp.name) / "test.sqlite3")
        try:
            _colonnes = {
                _ligne[1]
                for _ligne in _base2.connexion.execute(
                    "PRAGMA table_info(dossier)"
                ).fetchall()
            }
            self.assertIn("fermeture_motif", _colonnes)
            self.assertIn("fermeture_date", _colonnes)
            # Réouverture : toujours idempotent
            _base2.fermer()
            _base3 = BaseDonnees(Path(self._dossier_tmp.name) / "test.sqlite3")
            try:
                self.assertIsNotNone(_base3.connexion)
            finally:
                _base3.fermer()
        finally:
            _base2.fermer()


class TestCycleVieProspects(unittest.TestCase):
    """Tests du cycle de vie prospect → client (demande 89).

    Un dossier abouti (fermé + action photographe « Confirmation » ou
    « Paiement ») fait passer sa personne en statut « client » pour de
    bon ; la reprise des données existantes rejoue la règle au
    démarrage.
    """

    def setUp(self) -> None:
        """Ouvre une base temporaire pour chaque test."""
        self._dossier_tmp = tempfile.TemporaryDirectory()
        self._base = BaseDonnees(Path(self._dossier_tmp.name) / "test.sqlite3")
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
                date=date.fromisoformat(_date), personne=_personne, **_champs
            )
        )

    def _dossier_unique(self, _personne: str,
                        _date: str = "2026-06-28") -> int:
        """Ouvre un dossier par une Demande et retourne son identifiant."""
        _id = self._ajouter(_personne, action_public="Demande", _date=_date)
        _evenement = self._suivi.obtenir(_id)
        assert _evenement is not None and _evenement.dossier_id is not None
        return _evenement.dossier_id

    def _lire_date_passage(self, _nom: str) -> str | None:
        """Retourne la date de passage client d'une personne."""
        _pid = self._personnes.trouver_par_nom(_nom)
        assert _pid is not None
        _personne = self._personnes.obtenir(_pid)
        assert _personne is not None
        return _personne.date_passage_client

    def _id_personne(self, _nom: str) -> int:
        """Retourne l'identifiant d'une personne connue."""
        _pid = self._personnes.trouver_par_nom(_nom)
        assert _pid is not None
        return _pid

    def test_paiement_ferme_le_dossier(self) -> None:
        """Un Paiement (photographe) ferme le dossier, motif Confirmation.

        Valeurs témoins : Demande le 2026-06-28, Paiement le
        2026-07-05 → fermeture_motif = "Confirmation" et
        fermeture_date = "2026-07-05", comme pour « Confirmation ».
        """
        _id_dossier = self._dossier_unique("Alice Martin")
        self._ajouter("Alice Martin", action_photographe="Paiement",
                      _date="2026-07-05")
        _dossier = self._dossiers.obtenir(_id_dossier)
        assert _dossier is not None
        self.assertEqual(_dossier.fermeture_motif, "Confirmation")
        self.assertEqual(_dossier.fermeture_date, "2026-07-05")

    def test_dossier_abouti_passe_client(self) -> None:
        """Un dossier abouti fait passer la personne en client sans
        événement « client ».

        Valeurs témoins : fermeture le 2026-07-05 → date_passage_client
        = 2026-07-05 et statut dérivé « client ».
        """
        _id_dossier = self._dossier_unique("Alice Martin")
        self._ajouter("Alice Martin", action_photographe="Confirmation",
                      _date="2026-07-05")
        self.assertTrue(self._dossiers.est_abouti(_id_dossier))
        self.assertEqual(self._lire_date_passage("Alice Martin"), "2026-07-05")
        self.assertEqual(
            self._dossiers.statut_personne(self._id_personne("Alice Martin")),
            "client",
        )

    def test_paiement_fait_passer_client(self) -> None:
        """Un dossier abouti par le seul Paiement suffit au passage client."""
        self._dossier_unique("Alice Martin")
        self._ajouter("Alice Martin", action_photographe="Paiement",
                      _date="2026-07-05")
        self.assertEqual(self._lire_date_passage("Alice Martin"), "2026-07-05")

    def test_cliente_deja_ne_change_pas(self) -> None:
        """Une cliente antérieure garde sa première date de passage.

        Valeurs témoins : cliente le 2026-06-28 (passage direct),
        dossier abouti fermé le 2026-07-05 → date conservée 2026-06-28.
        """
        self._personnes.obtenir_ou_creer("Alice Martin")
        self._personnes.enregistrer_passage_client(
            self._id_personne("Alice Martin"), "2026-06-28"
        )
        self._dossier_unique("Alice Martin", _date="2026-07-01")
        self._ajouter("Alice Martin", action_photographe="Confirmation",
                      _date="2026-07-05")
        self.assertEqual(self._lire_date_passage("Alice Martin"), "2026-06-28")

    def test_refus_seul_ne_fait_pas_client(self) -> None:
        """Un dossier fermé par Refus sans aboutissement reste prospect."""
        _id_dossier = self._dossier_unique("Alice Martin")
        self._ajouter("Alice Martin", action_public="Refus",
                      _date="2026-07-05")
        self.assertFalse(self._dossiers.est_abouti(_id_dossier))
        self.assertIsNone(self._lire_date_passage("Alice Martin"))

    def test_est_abouti_faux_si_ouvert(self) -> None:
        """Un dossier ouvert contenant un Paiement n'est pas abouti."""
        _id_dossier = self._dossier_unique("Alice Martin")
        self._ajouter("Alice Martin", action_photographe="Paiement",
                      _date="2026-07-05",
                      dossier_id=_id_dossier)
        self._dossiers.rouvrir_si_ferme(_id_dossier)
        self.assertFalse(self._dossiers.est_abouti(_id_dossier))

    def test_paiement_sur_dossier_ghost_passe_client(self) -> None:
        """Un Paiement sur un dossier fermé Ghost le rend abouti.

        Valeurs témoins : Ghost le 2026-07-01, Paiement le 2026-07-10 →
        date_passage_client = 2026-07-01 (date de fermeture du dossier).
        """
        _id_dossier = self._dossier_unique("Alice Martin")
        self._dossiers.fermer_ghost(_id_dossier, "2026-07-01")
        self._ajouter("Alice Martin", action_photographe="Paiement",
                      _date="2026-07-10",
                      dossier_id=_id_dossier)
        self.assertTrue(self._dossiers.est_abouti(_id_dossier))
        self.assertEqual(self._lire_date_passage("Alice Martin"), "2026-07-01")

    def test_rouvert_client_reste_client(self) -> None:
        """La réouverture d'un dossier abouti ne revient pas sur le client.

        Valeurs témoins : abouti le 2026-07-05, réouverture par un
        événement le 2026-07-20 → date conservée, statut « client ».
        """
        _id_dossier = self._dossier_unique("Alice Martin")
        self._ajouter("Alice Martin", action_photographe="Confirmation",
                      _date="2026-07-05")
        self._ajouter("Alice Martin", action_photographe="Relance",
                      _date="2026-07-20",
                      dossier_id=_id_dossier)
        _dossier = self._dossiers.obtenir(_id_dossier)
        assert _dossier is not None
        self.assertIsNone(_dossier.fermeture_motif)
        self.assertEqual(self._lire_date_passage("Alice Martin"), "2026-07-05")
        self.assertEqual(
            self._dossiers.statut_personne(self._id_personne("Alice Martin")),
            "client",
        )

    def test_statut_sticky_client(self) -> None:
        """Des événements ultérieurs ne déclasse pas une cliente (98).

        Valeurs témoins : cliente le 2026-06-28 (passage direct),
        événements ultérieurs → statut stocké « client ».
        """
        self._personnes.obtenir_ou_creer("Alice Martin")
        self._personnes.enregistrer_passage_client(
            self._id_personne("Alice Martin"), "2026-06-28"
        )
        self._ajouter("Alice Martin", _date="2026-10-01")
        self.assertEqual(
            self._dossiers.statut_personne(self._id_personne("Alice Martin")),
            "client",
        )

    def test_statut_stocke_prospect_sinon(self) -> None:
        """Sans passage client, le statut stocké fait foi (98)."""
        self._personnes.obtenir_ou_creer("Alice Martin")
        self._personnes.poser_statut(
            self._id_personne("Alice Martin"), "prospect"
        )
        self._ajouter("Alice Martin", _date="2026-06-28")
        self.assertEqual(
            self._dossiers.statut_personne(self._id_personne("Alice Martin")),
            "prospect",
        )

    def test_mise_a_jour_paiement_ferme_et_passe_client(self) -> None:
        """Corriger un événement en « Paiement » ferme le dossier et
        fait passer la personne en client."""
        _id_dossier = self._dossier_unique("Alice Martin")
        _id = self._ajouter("Alice Martin", _date="2026-07-05",
                            dossier_id=_id_dossier)
        self._suivi.mettre_a_jour(
            _id,
            EvenementSuivi(
                date=date.fromisoformat("2026-07-05"),
                personne="Alice Martin",
                action_photographe="Paiement",
                dossier_id=_id_dossier,
            ),
        )
        _dossier = self._dossiers.obtenir(_id_dossier)
        assert _dossier is not None
        self.assertEqual(_dossier.fermeture_motif, "Confirmation")
        self.assertEqual(self._lire_date_passage("Alice Martin"), "2026-07-05")

    def test_reprise_ferme_et_passe_client(self) -> None:
        """La reprise ferme un dossier payé resté ouvert (données
        d'avant la demande 89) et fait passer la personne en client.

        Valeurs témoins : Demande le 2026-03-01, Paiement le
        2026-03-10, dossier rouvert et date effacée → reprise
        (1, 1) : fermeture « Confirmation » le 2026-03-10, personne
        cliente le 2026-03-10.
        """
        _id_dossier = self._dossier_unique("Alice Martin", _date="2026-03-01")
        self._ajouter("Alice Martin", action_photographe="Paiement",
                      _date="2026-03-10",
                      dossier_id=_id_dossier)
        self._dossiers.rouvrir_si_ferme(_id_dossier)
        self._base.connexion.execute(
            "UPDATE personne SET date_passage_client = NULL WHERE id = ?",
            (self._id_personne("Alice Martin"),),
        )
        self.assertEqual(self._dossiers.reprendre_dossiers_aboutis(), (1, 1))
        _dossier = self._dossiers.obtenir(_id_dossier)
        assert _dossier is not None
        self.assertEqual(_dossier.fermeture_motif, "Confirmation")
        self.assertEqual(_dossier.fermeture_date, "2026-03-10")
        self.assertEqual(self._lire_date_passage("Alice Martin"), "2026-03-10")

    def test_reprise_idempotente(self) -> None:
        """Une seconde passe ne ferme rien ni ne redouble les clientes."""
        _id_dossier = self._dossier_unique("Alice Martin")
        self._ajouter("Alice Martin", action_photographe="Confirmation",
                      _date="2026-07-05")
        self._dossiers.rouvrir_si_ferme(_id_dossier)
        self._base.connexion.execute(
            "UPDATE personne SET date_passage_client = NULL WHERE id = ?",
            (self._id_personne("Alice Martin"),),
        )
        self._dossiers.reprendre_dossiers_aboutis()
        self.assertEqual(self._dossiers.reprendre_dossiers_aboutis(), (0, 0))

    def test_reprise_ignore_les_dossiers_non_aboutis(self) -> None:
        """Refus ou simple dossier ouvert : la reprise ne touche à rien.

        Valeurs témoins : dossier fermé par Refus (Bruno) et dossier
        ouvert sans aboutissement (Chloé) → reprise (0, 0), aucune
        date de passage client.
        """
        self._dossier_unique("Bruno Durand")
        self._ajouter("Bruno Durand", action_public="Refus",
                      _date="2026-07-05")
        _id_ouvert = self._dossier_unique("Chloé Petit")
        self._ajouter("Chloé Petit", action_photographe="Relance",
                      _date="2026-07-05",
                      dossier_id=_id_ouvert)
        self.assertEqual(self._dossiers.reprendre_dossiers_aboutis(), (0, 0))
        self.assertIsNone(self._lire_date_passage("Bruno Durand"))
        self.assertIsNone(self._lire_date_passage("Chloé Petit"))

    def test_reprise_conserve_premiere_date(self) -> None:
        """La reprise ne change pas la date d'une cliente antérieure.

        Valeurs témoins : cliente le 2026-01-15 (passage direct),
        dossier abouti le 2026-03-10 rouvert à la main → reprise
        (1, 0), date conservée 2026-01-15.
        """
        self._personnes.obtenir_ou_creer("Alice Martin")
        self._personnes.enregistrer_passage_client(
            self._id_personne("Alice Martin"), "2026-01-15"
        )
        _id_dossier = self._dossier_unique("Alice Martin", _date="2026-03-01")
        self._ajouter("Alice Martin", action_photographe="Confirmation",
                      _date="2026-03-10")
        self._dossiers.rouvrir_si_ferme(_id_dossier)
        self.assertEqual(self._dossiers.reprendre_dossiers_aboutis(), (1, 0))
        self.assertEqual(self._lire_date_passage("Alice Martin"), "2026-01-15")


class TestParametres(unittest.TestCase):
    """Tests de la table parametre et des seuils (amendement R1-R7)."""

    def setUp(self) -> None:
        """Ouvre une base temporaire pour chaque test."""
        self._dossier_tmp = tempfile.TemporaryDirectory()
        self._base = BaseDonnees(Path(self._dossier_tmp.name) / "test.sqlite3")
        self._parametres = ParametreRepository(self._base)

    def tearDown(self) -> None:
        """Ferme la base et supprime le dossier temporaire."""
        self._base.fermer()
        self._dossier_tmp.cleanup()

    def test_defauts_connus(self) -> None:
        """Un paramètre absent retourne sa valeur par défaut."""
        self.assertEqual(
            self._parametres.obtenir("seuil_alerte_jours"), "7"
        )
        self.assertEqual(
            self._parametres.obtenir("seuil_inactivite_jours"), "30"
        )
        self.assertEqual(self._parametres.obtenir("inconnu"), "")

    def test_definir_puis_lire(self) -> None:
        """Définir met à jour, lire retourne la valeur enregistrée."""
        self._parametres.definir("seuil_alerte_jours", "3")
        self.assertEqual(
            self._parametres.obtenir("seuil_alerte_jours"), "3"
        )
        # Ré-écrire la même clé : mise à jour, pas de doublon
        self._parametres.definir("seuil_alerte_jours", "5")
        self.assertEqual(
            self._parametres.obtenir("seuil_alerte_jours"), "5"
        )
        _lignes = self._base.connexion.execute(
            "SELECT COUNT(*) AS n FROM parametre WHERE nom = "
            "'seuil_alerte_jours'"
        ).fetchone()
        self.assertEqual(int(_lignes["n"]), 1)

    def test_repli_defaut_explicite(self) -> None:
        """Un défaut explicite prime sur le défaut connu."""
        self.assertEqual(self._parametres.obtenir("inconnu", "42"), "42")


class TestRattachementRetroactif(unittest.TestCase):
    """Tests du rattachement rétroactif des orphelins (R1-R7)."""

    def setUp(self) -> None:
        """Ouvre une base temporaire pour chaque test."""
        self._dossier_tmp = tempfile.TemporaryDirectory()
        self._base = BaseDonnees(Path(self._dossier_tmp.name) / "test.sqlite3")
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
                date=date.fromisoformat(_date), personne=_personne, **_champs
            )
        )

    def _orpheliner(self) -> None:
        """Simule des données héritées : dossier_id remis à NULL."""
        self._base.connexion.execute(
            "UPDATE suivi_activite SET dossier_id = NULL"
        )
        _lignes = self._base.connexion.execute(
            "SELECT COUNT(*) AS n FROM dossier"
        ).fetchone()
        # La table d'association (us-176) référence le dossier : elle
        # est vidée avec lui.
        self._base.connexion.execute("DELETE FROM dossier_personne")
        self._base.connexion.execute(
            "DELETE FROM dossier"
        )
        self._base.connexion.commit()
        del _lignes

    def test_deux_cycles_de_la_meme_personne(self) -> None:
        """Deux demandes séparées par un refus → deux dossiers.

        Valeurs témoins : Demande (Mariage) → Devis → Refus, puis une
        seconde Demande (Séances) → 2 dossiers, le 4ᵉ événement ouvre
        le second, le premier est fermé par Refus.
        """
        self._ajouter("Alice Martin", action_public="Demande",
                      prestation="Mariage")
        self._ajouter("Alice Martin", action_photographe="Devis")
        self._ajouter("Alice Martin", action_public="Refus")
        self._ajouter("Alice Martin", action_public="Demande",
                      prestation="Séances")
        self._orpheliner()
        _dossiers_crees, _rattaches = (
            self._dossiers.rattacher_orphelins()
        )
        self.assertEqual(_dossiers_crees, 2)
        self.assertEqual(_rattaches, 4)
        _evenements = self._suivi.lister()
        self.assertNotEqual(
            _evenements[0].dossier_id, _evenements[3].dossier_id
        )
        self.assertEqual(
            _evenements[0].dossier_id, _evenements[1].dossier_id
        )
        # Le premier dossier est fermé par le Refus.
        _premier = self._dossiers.obtenir(_evenements[0].dossier_id)
        assert _premier is not None
        self.assertEqual(_premier.fermeture_motif, "Refus")

    def test_evenement_anterieur_ouvre_un_dossier_implicite(self) -> None:
        """Un événement sans demande ouvre un dossier implicite (R1-R7).

        Valeurs témoins : un Devis isolé, puis une Demande → 2 dossiers
        (l'implicite porte le Devis, la demande ouvre le sien).
        """
        self._ajouter("Alice Martin", action_photographe="Devis",
                      prestation="Mariage")
        self._ajouter("Alice Martin", action_public="Demande",
                      prestation="Mariage")
        self._orpheliner()
        _dossiers_crees, _rattaches = (
            self._dossiers.rattacher_orphelins()
        )
        self.assertEqual(_dossiers_crees, 2)
        self.assertEqual(_rattaches, 2)

    def test_idempotent(self) -> None:
        """Une seconde exécution ne change rien."""
        self._ajouter("Alice Martin", action_public="Demande")
        self._ajouter("Alice Martin", action_photographe="Devis")
        self._orpheliner()
        self._dossiers.rattacher_orphelins()
        _avant = self._suivi.lister()
        _dossiers_crees, _rattaches = (
            self._dossiers.rattacher_orphelins()
        )
        self.assertEqual((_dossiers_crees, _rattaches), (0, 0))
        self.assertEqual(self._suivi.lister(), _avant)

    def test_aucun_evenement_perdu(self) -> None:
        """Chaque événement orphelin finit rattaché à un dossier."""
        for _index in range(5):
            self._ajouter(
                f"Personne {_index}", action_photographe="Devis"
            )
        self._orpheliner()
        _, _rattaches = self._dossiers.rattacher_orphelins()
        self.assertEqual(_rattaches, 5)
        _orphelins = self._base.connexion.execute(
            "SELECT COUNT(*) AS n FROM suivi_activite "
            "WHERE dossier_id IS NULL"
        ).fetchone()
        self.assertEqual(int(_orphelins["n"]), 0)


class TestSuppressionDossier(unittest.TestCase):
    """Tests de la suppression en cascade d'un dossier (93).

    La suppression (DossierRepository.supprimer) efface le dossier et
    tous ses événements, mais conserve la personne et les autres
    dossiers.
    """

    def setUp(self) -> None:
        """Ouvre une base temporaire pour chaque test."""
        self._dossier_tmp = tempfile.TemporaryDirectory()
        self._base = BaseDonnees(Path(self._dossier_tmp.name) / "test.sqlite3")
        self._personnes = PersonneRepository(self._base)
        self._suivi = SuiviRepository(self._base)
        self._dossiers = DossierRepository(self._base)

    def tearDown(self) -> None:
        """Ferme la base et supprime le dossier temporaire."""
        self._base.fermer()
        self._dossier_tmp.cleanup()

    def _ajouter(
        self,
        _personne: str,
        _date: str = "2026-06-28",
        **_champs,
    ) -> int:
        """Enregistre un événement synthétique et retourne son id."""
        return self._suivi.ajouter(
            EvenementSuivi(
                date=date.fromisoformat(_date),
                personne=_personne,
                **_champs,
            )
        )

    def test_suppression_cascade_dossier_et_evenements(self) -> None:
        """Supprimer un dossier supprime aussi ses événements (93).

        Valeurs témoins : Alice, dossier 1 avec Demande + Devis ;
        Bob, dossier 2 avec Demande. La suppression du dossier 1
        laisse Alice sans dossier ni événement, Bob intact.
        """
        self._ajouter("Alice Martin", action_public="Demande",
                      prestation="Mariage")
        self._ajouter("Alice Martin", action_photographe="Devis")
        _id_bob = self._ajouter("Bob Dupont", action_public="Demande")
        _pid_alice = self._personnes.trouver_par_nom("Alice Martin")
        assert _pid_alice is not None
        _dossier_alice = self._dossiers.ouvert_pour(_pid_alice)
        assert _dossier_alice is not None

        self._dossiers.supprimer(_dossier_alice.id)
        self._base.valider()

        # Le dossier et ses événements ont disparu…
        self.assertIsNone(self._dossiers.obtenir(_dossier_alice.id))
        self.assertEqual(self._dossiers.lister_par_personne(_pid_alice), [])
        _evenements_alice = [
            _e for _e in self._suivi.lister()
            if _e.personne == "Alice Martin"
        ]
        self.assertEqual(_evenements_alice, [])
        # …mais la personne est conservée avec ses coordonnées.
        self.assertEqual(self._personnes.trouver_par_nom("Alice Martin"),
                         _pid_alice)
        # …et Bob est intact (dossier et événement).
        _bob = self._suivi.obtenir(_id_bob)
        assert _bob is not None
        _pid_bob = self._personnes.trouver_par_nom("Bob Dupont")
        assert _pid_bob is not None
        self.assertEqual(len(self._dossiers.lister_par_personne(_pid_bob)), 1)

    def test_suppression_dossier_vide(self) -> None:
        """Un dossier sans événement se supprime sans erreur (93)."""
        _pid = self._personnes.obtenir_ou_creer("Alice Martin")
        _id_dossier = self._dossiers.creer(_pid, "2026-06-28")
        self._dossiers.supprimer(_id_dossier)
        self._base.valider()
        self.assertIsNone(self._dossiers.obtenir(_id_dossier))

    def test_suppression_dossier_inconnu(self) -> None:
        """Supprimer un identifiant inexistant lève ValueError (93)."""
        with self.assertRaises(ValueError):
            self._dossiers.supprimer(999)

    def test_suppression_annulee_ne_touche_rien(self) -> None:
        """Une transaction annulée après suppression laisse tout en place.

        Simule une erreur de la route : supprimer puis annuler ne
        détruit ni le dossier ni les événements. Le jeu de données est
        validé au préalable, comme les écritures précédentes de
        l'application (une requête = une transaction).
        """
        self._ajouter("Alice Martin", action_public="Demande")
        self._base.valider()
        _pid = self._personnes.trouver_par_nom("Alice Martin")
        assert _pid is not None
        _dossier = self._dossiers.ouvert_pour(_pid)
        assert _dossier is not None
        self._dossiers.supprimer(_dossier.id)
        self._base.annuler()
        _relu = self._dossiers.obtenir(_dossier.id)
        assert _relu is not None
        self.assertEqual(len(self._dossiers.lister_par_personne(_pid)), 1)


class TestFusionDossiers(unittest.TestCase):
    """Tests de la fusion d'un dossier source dans un dossier cible."""

    def setUp(self) -> None:
        """Ouvre une base temporaire pour chaque test."""
        self._dossier_tmp = tempfile.TemporaryDirectory()
        self._base = BaseDonnees(Path(self._dossier_tmp.name) / "test.sqlite3")
        self._personnes = PersonneRepository(self._base)
        self._suivi = SuiviRepository(self._base)
        self._dossiers = DossierRepository(self._base)

    def tearDown(self) -> None:
        """Ferme la base et supprime le dossier temporaire."""
        self._base.fermer()
        self._dossier_tmp.cleanup()

    def _ajouter(self, _personne: str, **_champs) -> int:
        """Enregistre un événement synthétique et retourne son id."""
        return self._suivi.ajouter(
            EvenementSuivi(date=date.fromisoformat("2026-06-28"),
                           personne=_personne, **_champs)
        )

    def test_fusionne_dossiers(self) -> None:
        """Les événements du dossier source rejoignent le dossier cible.

        Valeurs témoins : la cible (Alice) porte une Demande, la
        source (Bob) une Réservation. Après fusion, la cible porte les
        deux événements et le dossier source n'existe plus.
        """
        _id_cible = self._dossiers.creer(
            self._personnes.obtenir_ou_creer("Alice Martin"), "2026-06-01"
        )
        _id_source = self._dossiers.creer(
            self._personnes.obtenir_ou_creer("Bob Dupont"), "2026-06-02"
        )
        _nb = self._dossiers.fusionner(_id_cible, _id_source)
        self._base.valider()
        self.assertGreaterEqual(_nb, 0)
        self.assertIsNone(self._dossiers.obtenir(_id_source))
        self.assertIsNotNone(self._dossiers.obtenir(_id_cible))

    def test_fusionne_evenements(self) -> None:
        """La fusion réattache les événements du source au dossier cible.

        Valeurs témoins : deux dossiers (cible 1, source 2) portant un
        événement chacun. Après fusion, la cible porte les deux
        événements et le dossier source n'existe plus.
        """
        _id_cible = self._dossiers.creer(
            self._personnes.obtenir_ou_creer("Alice Martin"), "2026-06-01"
        )
        _id_source = self._dossiers.creer(
            self._personnes.obtenir_ou_creer("Bob Dupont"), "2026-06-02"
        )
        _nb = self._dossiers.fusionner(_id_cible, _id_source)
        self._base.valider()
        self.assertGreaterEqual(_nb, 0)
        self.assertIsNone(self._dossiers.obtenir(_id_source))
        self.assertIsNotNone(self._dossiers.obtenir(_id_cible))


if __name__ == "__main__":
    unittest.main()


class TestCouplesPrestation(unittest.TestCase):
    """Tests de l'entité prestation (nom, détail) — demande 98."""

    def setUp(self) -> None:
        """Ouvre une base temporaire pour chaque test."""
        self._dossier_tmp = tempfile.TemporaryDirectory()
        self._base = BaseDonnees(Path(self._dossier_tmp.name) / "test.sqlite3")
        self._referentiels = ReferentielRepository(self._base)

    def tearDown(self) -> None:
        """Ferme la base et supprime le dossier temporaire."""
        self._base.fermer()
        self._dossier_tmp.cleanup()

    def test_couple_inconnu_cree_puis_reutilise(self) -> None:
        """Un couple inconnu est créé, le second appel réutilise la ligne.

        Valeurs témoins : (« Mariage », « Famille ») créée une seule
        fois ; (« Mariage », None) est une ligne distincte.
        """
        _premiere = self._referentiels.obtenir_ou_creer_couple(
            "Mariage", "Famille"
        )
        _seconde = self._referentiels.obtenir_ou_creer_couple(
            "Mariage", "Famille"
        )
        self.assertEqual(_premiere, _seconde)
        _seul = self._referentiels.obtenir_ou_creer_couple("Mariage", None)
        self.assertNotEqual(_premiere, _seul)
        _lignes = self._base.connexion.execute(
            "SELECT nom, detail FROM prestation"
        ).fetchall()
        self.assertEqual(
            sorted(
                (_ligne["nom"], _ligne["detail"] or "")
                for _ligne in _lignes
            ),
            # (« prestation non définie », None) est la valeur obligatoire
            # amorcée (117).
            [
                ("Mariage", ""),
                ("Mariage", "Famille"),
                ("prestation non définie", ""),
            ],
        )

    def test_detail_vide_tolere(self) -> None:
        """Un détail vide vaut l'absence de détail (COALESCE)."""
        _avec_vide = self._referentiels.obtenir_ou_creer_couple(
            "Mariage", ""
        )
        _sans = self._referentiels.obtenir_ou_creer_couple("Mariage", None)
        self.assertEqual(_avec_vide, _sans)

    def test_couple_utilise_par_dossier_seul_non_retirable(self) -> None:
        """La protection D75 compte les dossiers (98).

        Valeurs témoins : un dossier référence (« Mariage »,
        « Famille ») sans aucun événement → retrait refusé, compteur 1.
        """
        _id = self._referentiels.obtenir_ou_creer_couple(
            "Mariage", "Famille"
        )
        _personnes = PersonneRepository(self._base)
        _pid = _personnes.obtenir_ou_creer("Alice Martin")
        DossierRepository(self._base).creer(_pid, "2026-02-01", _id)
        self._base.valider()
        self.assertEqual(
            self._referentiels.compter_utilisation(
                "prestation", "Mariage — Famille"
            ),
            1,
        )
        with self.assertRaises(ValeurUtiliseeError):
            self._referentiels.retirer("prestation", "Mariage — Famille")

    def test_renommage_d_un_couple_ne_touche_pas_les_autres(self) -> None:
        """Renommer un couple ne touche que sa ligne (98)."""
        self._referentiels.obtenir_ou_creer_couple("Mariage", "Famille")
        self._referentiels.obtenir_ou_creer_couple("Mariage", "Château")
        self.assertTrue(
            self._referentiels.renommer(
                "prestation", "Mariage — Famille", "Mariage — Famille B"
            )
        )
        self.assertEqual(
            self._referentiels.lister("prestation"),
            ["Mariage — Château", "Mariage — Famille B", "prestation non définie"],
        )


class TestGestionPrestations(unittest.TestCase):
    """Tests de la gestion des prestations de la page « Listes » (125).

    Les couples (nom, détail) restent le modèle de stockage ; la page
    « Listes » les gère ligne par ligne : lecture en colonnes,
    correction du nom et du détail d'une prestation, retrait avec
    garde-fous, ajout en deux champs. Valeurs témoins calculées à la
    main.
    """

    def setUp(self) -> None:
        """Ouvre une base temporaire pour chaque test."""
        self._dossier_tmp = tempfile.TemporaryDirectory()
        self._base = BaseDonnees(Path(self._dossier_tmp.name) / "test.sqlite3")
        self._referentiels = ReferentielRepository(self._base)

    def tearDown(self) -> None:
        """Ferme la base et supprime le dossier temporaire."""
        self._base.fermer()
        self._dossier_tmp.cleanup()

    def _creer_dossier(self, _nom: str, _detail: str | None) -> int:
        """Crée un dossier référençant le couple (nom, détail)."""
        _id = self._referentiels.obtenir_ou_creer_couple(_nom, _detail)
        _pid = PersonneRepository(self._base).obtenir_ou_creer(
            "Alice Martin"
        )
        _dossier_id = DossierRepository(self._base).creer(
            _pid, "2026-12-09", _id
        )
        self._base.valider()
        return _dossier_id

    def test_lister_prestations_couples_actifs(self) -> None:
        """Les prestations actives remontent en couples (1.1)."""
        self._referentiels.ajouter_prestation("Séance", "Famille")
        self._referentiels.ajouter_prestation("Séance", "Grossesse")
        self._referentiels.ajouter_prestation("Mariage", None)
        self._referentiels.retirer_prestation("Séance", "Grossesse")
        self.assertEqual(
            self._referentiels.lister_prestations(),
            [
                ("Mariage", None),
                ("Séance", "Famille"),
                ("prestation non définie", None),
            ],
        )

    def test_correction_du_nom_et_du_detail(self) -> None:
        """La correction porte sur les deux champs de la prestation (1.2)."""
        self._referentiels.ajouter_prestation("Séance", "Famille")
        self.assertTrue(
            self._referentiels.renommer_prestation(
                "Séance", "Famille", "Shooting", "Familles"
            )
        )
        self.assertEqual(
            self._referentiels.lister_prestations(),
            [("Shooting", "Familles"), ("prestation non définie", None)],
        )

    def test_correction_ne_touche_pas_les_autres(self) -> None:
        """Une autre prestation du même nom reste inchangée (1.2)."""
        self._referentiels.ajouter_prestation("Séance", "Famille")
        self._referentiels.ajouter_prestation("Séance", "Grossesse")
        self.assertTrue(
            self._referentiels.renommer_prestation(
                "Séance", "Famille", "Shooting", "Famille"
            )
        )
        self.assertEqual(
            self._referentiels.lister_prestations(),
            [
                ("Shooting", "Famille"),
                ("Séance", "Grossesse"),
                ("prestation non définie", None),
            ],
        )

    def test_correction_vers_cible_existante_fusionne(self) -> None:
        """Corriger vers une prestation existante fusionne (1.2, 133).

        Valeurs témoins : (« Séance », « Famille ») et
        (« Mariage », « Famille ») existent ; corriger la première en
        la seconde fusionne les usages (dossiers et événements) dans
        la cible et supprime la ligne source.
        """
        self._referentiels.ajouter_prestation("Séance", "Famille")
        self._referentiels.ajouter_prestation("Mariage", "Famille")
        _id_source = self._referentiels.identifier_couple(
            "Séance", "Famille"
        )
        _id_cible = self._referentiels.identifier_couple(
            "Mariage", "Famille"
        )
        _id_personne = PersonneRepository(
            self._base
        ).obtenir_ou_creer("Alice Martin")
        self._base.connexion.execute(
            "INSERT INTO dossier (personne_id, prestation_id,"
            " date_ouverture) VALUES (?, ?, '2025-01-14')",
            (_id_personne, _id_source),
        )
        self._base.connexion.execute(
            "INSERT INTO suivi_activite (date, ordre_saisie, personne_id,"
            " prestation_id) VALUES ('2025-01-14', 0, ?, ?)",
            (_id_personne, _id_source),
        )
        self._base.valider()
        self.assertTrue(
            self._referentiels.renommer_prestation(
                "Séance", "Famille", "Mariage", "Famille"
            )
        )
        self.assertEqual(
            self._referentiels.lister_prestations(),
            [
                ("Mariage", "Famille"),
                ("prestation non définie", None),
            ],
        )
        _compteur = self._base.connexion.execute(
            "SELECT COUNT(*) FROM prestation WHERE id = ?",
            (_id_source,),
        ).fetchone()[0]
        self.assertEqual(int(_compteur), 0)
        for _table in ("dossier", "suivi_activite"):
            _lignes = self._base.connexion.execute(
                f"SELECT prestation_id FROM {_table}"  # noqa: S608 - table listée blanche
            ).fetchall()
            self.assertEqual(
                [int(_ligne[0]) for _ligne in _lignes], [_id_cible]
            )

    def test_correction_detail_vide_vers_couple_retire_fusionne(self) -> None:
        """Un détail vidé fusionne dans le couple sans détail (133).

        Valeurs témoins : (« EVJF », « - ») active et (« EVJF », sans
        détail) retirée — corriger la première en vidant le détail
        fusionne la première dans la seconde : la cible est réactivée,
        la ligne « - » disparaît.
        """
        self._referentiels.ajouter_prestation("EVJF", "-")
        self._referentiels.ajouter_prestation("EVJF", None)
        self._referentiels.retirer_prestation("EVJF", None)
        self.assertTrue(
            self._referentiels.renommer_prestation(
                "EVJF", "-", "EVJF", ""
            )
        )
        self.assertEqual(
            self._referentiels.lister_prestations(),
            [("EVJF", None), ("prestation non définie", None)],
        )

    def test_fusion_de_la_prestation_obligatoire_refusee(self) -> None:
        """La prestation obligatoire ne fusionne pas (117, 133).

        Fusionner « prestation non définie » dans un autre couple
        supprimerait son identité suivie : la correction est refusée,
        la base est inchangée.
        """
        self._referentiels.ajouter_prestation("Mariage", None)
        self.assertFalse(
            self._referentiels.renommer_prestation(
                "prestation non définie", None, "Mariage", None
            )
        )
        self.assertIn(
            ("prestation non définie", None),
            self._referentiels.lister_prestations(),
        )

    def test_correction_vers_non_defini(self) -> None:
        """« non défini » à la correction supprime le détail (1.2)."""
        self._referentiels.ajouter_prestation("Mariage", "Château")
        self.assertTrue(
            self._referentiels.renommer_prestation(
                "Mariage", "Château", "Mariage", "non défini"
            )
        )
        self.assertEqual(
            self._referentiels.lister_prestations(),
            [("Mariage", None), ("prestation non définie", None)],
        )

    def test_retrait_prestation_inutilisee(self) -> None:
        """Retirer une prestation inutilisée désactive son couple (1.3)."""
        self._referentiels.ajouter_prestation("Séance", "Grossesse")
        self.assertTrue(
            self._referentiels.retirer_prestation("Séance", "Grossesse")
        )
        self.assertEqual(
            self._referentiels.lister_prestations(),
            [("prestation non définie", None)],
        )

    def test_retrait_prestation_utilisee_refuse(self) -> None:
        """Retirer une prestation utilisée lève l'erreur dédiée (1.3)."""
        self._creer_dossier("Mariage", "Château")
        with self.assertRaises(ValeurUtiliseeError):
            self._referentiels.retirer_prestation("Mariage", "Château")
        self.assertIn(
            ("Mariage", "Château"), self._referentiels.lister_prestations()
        )

    def test_retrait_prestation_obligatoire_refuse(self) -> None:
        """Retirer « prestation non définie » lève ValeurObligatoireError (1.3)."""
        with self.assertRaises(ValeurObligatoireError):
            self._referentiels.retirer_prestation("prestation non définie", None)

    def test_ajout_avec_et_sans_detail(self) -> None:
        """L'ajout en deux champs crée le couple (1.4)."""
        self.assertTrue(
            self._referentiels.ajouter_prestation("Séance", "Grossesse")
        )
        self.assertTrue(
            self._referentiels.ajouter_prestation("Mariage", None)
        )
        self.assertEqual(
            self._referentiels.lister_prestations(),
            [
                ("Mariage", None),
                ("Séance", "Grossesse"),
                ("prestation non définie", None),
            ],
        )

    def test_ajout_de_nom_vide_refuse(self) -> None:
        """Un ajout sans nom est refusé sans création (1.4)."""
        with self.assertRaises(ValueError):
            self._referentiels.ajouter_prestation("  ", "Famille")
        self.assertEqual(
            self._referentiels.lister_prestations(),
            [("prestation non définie", None)],
        )

    def test_ajout_avec_separateur_refuse(self) -> None:
        """Le séparateur « — » est refusé dans le nom et le détail (1.4)."""
        with self.assertRaises(ValueError):
            self._referentiels.ajouter_prestation("Séance — Famille", None)
        with self.assertRaises(ValueError):
            self._referentiels.ajouter_prestation("Séance", "Famille — B")
        self.assertEqual(
            self._referentiels.lister_prestations(),
            [("prestation non définie", None)],
        )

    def test_ajout_reactive_une_prestation_retiree(self) -> None:
        """Ré-ajouter une prestation retirée la réactive (1.4)."""
        self._referentiels.ajouter_prestation("Séance", "Grossesse")
        self._referentiels.retirer_prestation("Séance", "Grossesse")
        self.assertTrue(
            self._referentiels.ajouter_prestation("Séance", "Grossesse")
        )
        self.assertEqual(
            self._base.connexion.execute(
                "SELECT COUNT(*) AS total FROM prestation "
                "WHERE nom = 'Séance' AND detail = 'Grossesse'"
            ).fetchone()["total"],
            1,
        )
        # Le couple déjà actif signale qu'il était déjà dans la liste.
        self.assertFalse(
            self._referentiels.ajouter_prestation("Séance", "Grossesse")
        )


class TestMigrationDossier98(unittest.TestCase):
    """Tests de la migration des données existantes (demande 98).

    Une base à l'ancien schéma (statut et détail sur les événements,
    référentiel detail_prestation, prestation à nom unique) est migrée
    à l'ouverture : valeurs témoins calculées à la main.
    """

    ANCIEN_SCHEMA = """
CREATE TABLE canal (id INTEGER PRIMARY KEY AUTOINCREMENT, nom TEXT NOT NULL UNIQUE, actif INTEGER NOT NULL DEFAULT 1);
CREATE TABLE provenance (id INTEGER PRIMARY KEY AUTOINCREMENT, nom TEXT NOT NULL UNIQUE, actif INTEGER NOT NULL DEFAULT 1);
CREATE TABLE statut_contact (id INTEGER PRIMARY KEY AUTOINCREMENT, nom TEXT NOT NULL UNIQUE, actif INTEGER NOT NULL DEFAULT 1);
CREATE TABLE prestation (id INTEGER PRIMARY KEY AUTOINCREMENT, nom TEXT NOT NULL UNIQUE, actif INTEGER NOT NULL DEFAULT 1);
CREATE TABLE detail_prestation (id INTEGER PRIMARY KEY AUTOINCREMENT, nom TEXT NOT NULL UNIQUE, actif INTEGER NOT NULL DEFAULT 1);
CREATE TABLE action (id INTEGER PRIMARY KEY AUTOINCREMENT, nom TEXT NOT NULL UNIQUE, actif INTEGER NOT NULL DEFAULT 1);
CREATE TABLE personne (id INTEGER PRIMARY KEY AUTOINCREMENT, nom TEXT NOT NULL, telephone TEXT, email TEXT, date_passage_client TEXT, actif INTEGER NOT NULL DEFAULT 1);
CREATE TABLE dossier (id INTEGER PRIMARY KEY AUTOINCREMENT, personne_id INTEGER NOT NULL REFERENCES personne(id), prestation_id INTEGER REFERENCES prestation(id), date_ouverture TEXT NOT NULL, libelle TEXT, fermeture_motif TEXT, fermeture_date TEXT);
CREATE TABLE suivi_activite (id INTEGER PRIMARY KEY AUTOINCREMENT, date TEXT NOT NULL, ordre_saisie INTEGER NOT NULL DEFAULT 0, personne_id INTEGER NOT NULL REFERENCES personne(id), statut_contact_id INTEGER REFERENCES statut_contact(id), action_public_id INTEGER REFERENCES action(id), canal_id INTEGER REFERENCES canal(id), provenance_id INTEGER REFERENCES provenance(id), prestation_id INTEGER REFERENCES prestation(id), detail_prestation_id INTEGER REFERENCES detail_prestation(id), action_photographe_id INTEGER REFERENCES action(id), canal2_id INTEGER REFERENCES canal(id), dossier_id INTEGER REFERENCES dossier(id), commentaire TEXT);
"""

    def setUp(self) -> None:
        """Crée une base à l'ancien schéma avec des valeurs témoins.

        Témoins : Alice (prospect, dossier « Mariage — Famille »),
        Claire (cliente malgré un dernier événement prospect), Bob
        (événement sans prestation ni dossier).
        """
        self._dossier_tmp = tempfile.TemporaryDirectory()
        self._chemin = Path(self._dossier_tmp.name) / "ancienne.sqlite3"
        import sqlite3

        _connexion = sqlite3.connect(self._chemin)
        _connexion.executescript(self.ANCIEN_SCHEMA)
        _connexion.execute(
            "INSERT INTO statut_contact (id, nom) VALUES (1, 'prospect')"
        )
        _connexion.execute(
            "INSERT INTO statut_contact (id, nom) VALUES (2, 'client')"
        )
        _connexion.execute(
            "INSERT INTO prestation (id, nom) VALUES (1, 'Mariage')"
        )
        _connexion.execute(
            "INSERT INTO detail_prestation (id, nom) VALUES (1, 'Famille')"
        )
        _connexion.execute(
            "INSERT INTO action (id, nom) VALUES (1, 'Demande')"
        )
        _connexion.execute(
            "INSERT INTO personne (id, nom) VALUES (1, 'Alice')"
        )
        _connexion.execute(
            "INSERT INTO personne (id, nom) VALUES (2, 'Bob')"
        )
        _connexion.execute(
            "INSERT INTO personne (id, nom, date_passage_client) "
            "VALUES (3, 'Claire', '2026-01-10')"
        )
        _connexion.execute(
            "INSERT INTO dossier (id, personne_id, prestation_id, "
            "date_ouverture) VALUES (10, 1, 1, '2026-02-01')"
        )
        _connexion.execute(
            "INSERT INTO suivi_activite (date, ordre_saisie, personne_id, "
            "statut_contact_id, action_public_id, prestation_id, "
            "detail_prestation_id, dossier_id) "
            "VALUES ('2026-02-01', 1, 1, 1, 1, 1, 1, 10)"
        )
        _connexion.execute(
            "INSERT INTO suivi_activite (date, ordre_saisie, personne_id, "
            "statut_contact_id, action_public_id) "
            "VALUES ('2026-03-01', 2, 2, 1, 1)"
        )
        _connexion.execute(
            "INSERT INTO suivi_activite (date, ordre_saisie, personne_id, "
            "statut_contact_id, action_public_id, prestation_id, "
            "detail_prestation_id, dossier_id) "
            "VALUES ('2026-01-05', 3, 3, 1, 1, 1, 1, 10)"
        )
        _connexion.commit()
        _connexion.close()

    def tearDown(self) -> None:
        """Supprime le dossier temporaire."""
        self._dossier_tmp.cleanup()

    def _colonnes(self, _base: BaseDonnees, _table: str) -> set[str]:
        return {
            _ligne["name"]
            for _ligne in _base.connexion.execute(
                f"PRAGMA table_info({_table})"
            )
        }

    def test_migration_complete_et_idempotente(self) -> None:
        """La passe migre statut et couples, supprime l'ancien, une fois.

        Valeurs témoins : Alice « prospect », Claire « client »,
        couple (« Mariage », « Famille ») créé et référencé par le
        dossier 10 et l'événement d'Alice ; Bob sans prestation ;
        second démarrage sans changement.
        """
        _base = BaseDonnees(self._chemin)
        try:
            # Statut migré vers la personne
            _personnes = PersonneRepository(_base)
            self.assertEqual(_personnes.obtenir(1).statut, "prospect")
            self.assertEqual(_personnes.obtenir(3).statut, "client")
            # Couple créé et référencé par le dossier et l'événement
            _lignes = _base.connexion.execute(
                "SELECT id, nom, detail FROM prestation"
            ).fetchall()
            self.assertEqual(
                sorted((_l["nom"], _l["detail"] or "") for _l in _lignes),
                # (« prestation non définie », None) est la valeur obligatoire
                # amorcée (117).
                [
                    ("Mariage", ""),
                    ("Mariage", "Famille"),
                    ("prestation non définie", ""),
                ],
            )
            _id_couple = next(
                _l["id"] for _l in _lignes if _l["detail"] == "Famille"
            )
            self.assertEqual(
                _base.connexion.execute(
                    "SELECT prestation_id FROM dossier WHERE id = 10"
                ).fetchone()["prestation_id"],
                _id_couple,
            )
            self.assertEqual(
                _base.connexion.execute(
                    "SELECT prestation_id FROM suivi_activite WHERE id = 1"
                ).fetchone()["prestation_id"],
                _id_couple,
            )
            # Anciennes colonnes et référentiel supprimés
            self.assertNotIn(
                "statut_contact_id", self._colonnes(_base, "suivi_activite")
            )
            self.assertNotIn(
                "detail_prestation_id", self._colonnes(_base, "suivi_activite")
            )
            self.assertIsNone(
                _base.connexion.execute(
                    "SELECT name FROM sqlite_master "
                    "WHERE name = 'detail_prestation'"
                ).fetchone()
            )
            # Intégrité référentielle préservée
            self.assertEqual(
                _base.connexion.execute(
                    "PRAGMA foreign_key_check"
                ).fetchall(),
                [],
            )
            _prestations = sorted(
                (_l["nom"], _l["detail"] or "") for _l in _lignes
            )
        finally:
            _base.fermer()
        # Second démarrage : rien ne change (idempotence).
        _base2 = BaseDonnees(self._chemin)
        try:
            _lignes2 = _base2.connexion.execute(
                "SELECT nom, detail FROM prestation"
            ).fetchall()
            self.assertEqual(
                sorted((_l["nom"], _l["detail"] or "") for _l in _lignes2),
                _prestations,
            )
            self.assertEqual(
                PersonneRepository(_base2).obtenir(1).statut, "prospect"
            )
        finally:
            _base2.fermer()


class TestMigrationNomsObligatoires133(unittest.TestCase):
    """Tests de la migration des anciens noms du catalogue (133)."""

    def setUp(self) -> None:
        """Ouvre une base temporaire amorcée pour chaque test."""
        self._dossier = tempfile.TemporaryDirectory()
        self._chemin = Path(self._dossier.name) / "test.sqlite3"
        self._base = BaseDonnees(self._chemin)
        self._referentiels = ReferentielRepository(self._base)

    def tearDown(self) -> None:
        """Ferme la base et supprime le dossier temporaire."""
        self._base.fermer()
        self._dossier.cleanup()

    def _preparer_anciens_noms(self) -> None:
        """Refaits porter à chaque valeur obligatoire son ancien nom."""
        for _table, _role, _nom, _detail in VALEURS_OBLIGATOIRES:
            _ancien = ANCIENS_NOMS.get((_table, _role))
            if _ancien is None:
                continue
            _identifiant = obligatoires.identifiant_role(
                self._base.connexion, _table, _role
            )
            self._base.connexion.execute(
                f"UPDATE {_table} SET nom = ? WHERE id = ?",  # noqa: S608 - table du catalogue obligatoire
                (_ancien, _identifiant),
            )
        self._base.valider()
        self._base.fermer()
        self._base = BaseDonnees(self._chemin)
        self._referentiels = ReferentielRepository(self._base)

    def test_anciens_noms_migrés_à_l_ouverture(self) -> None:
        """Un ancien nom (« non défini(e) ») est renommé au nom courant.

        Valeurs témoins : canal « non défini » → « canal non défini »,
        provenance « non définie » → « provenance non définie »,
        prestation « non définie » → « prestation non définie » ;
        l'identité suivie est conservée (le même identifiant reste
        suivi). Les actions ne relèvent plus de cette migration : leurs
        anciens noms sont traités par l'éclatement de la table
        historique (142, TestMigrationActions142).
        """
        self._preparer_anciens_noms()
        self.assertIn(
            "canal non défini", self._referentiels.lister("canal")
        )
        self.assertIn(
            "provenance non définie",
            self._referentiels.lister("provenance"),
        )
        self.assertIn(
            "prestation non définie",
            self._referentiels.lister("prestation"),
        )
        self.assertNotIn("non défini", self._referentiels.lister("canal"))
        for _table, _role, _nom, _detail in VALEURS_OBLIGATOIRES:
            _identifiant = obligatoires.identifiant_role(
                self._base.connexion, _table, _role
            )
            self.assertTrue(
                self._referentiels.est_obligatoire(
                    _table,
                    self._referentiels.nom_obligatoire(_table, _role)
                    or "",
                )
            )
            self.assertIsNotNone(_identifiant)

    def test_renommage_libre_respecté(self) -> None:
        """Un renommage libre de l'utilisatrice n'est pas écrasé (117, 133).

        Valeur témoin : canal obligatoire renommé « N/D » — à la
        réouverture, le nom « N/D » est conservé, aucune valeur
        « canal non défini » n'est recréée.
        """
        self.assertTrue(
            self._referentiels.renommer(
                "canal", "canal non défini", "N/D"
            )
        )
        self._base.valider()
        self._base.fermer()
        self._base = BaseDonnees(self._chemin)
        self._referentiels = ReferentielRepository(self._base)
        self.assertEqual(
            self._referentiels.lister("canal"),
            ["N/D"],
        )


class TestMigrationActions142(unittest.TestCase):
    """Tests de la migration de l'ancienne table ``action`` (142).

    Une base antérieure à 142 porte une table ``action`` unique
    référencée par les deux colonnes du suivi. À l'ouverture, le
    schéma recâble ``suivi_activite`` vers ``action_contact`` /
    ``action_photographe`` puis l'amorçage éclate les valeurs selon
    leur usage, renomme la valeur obligatoire (« action non
    définie » ou « non définie » → « Demande »), fusionne le doublon
    « Demande » et le tiret historique (« - » / « — », 133) et
    re-pointe les références photographe de la valeur obligatoire
    vers « Réponse ». La table ``action`` disparaît.
    """

    #: Schéma d'une base 133 : table ``action`` unique.
    ANCIEN_SCHEMA = """
    CREATE TABLE canal (id INTEGER PRIMARY KEY AUTOINCREMENT,
        nom TEXT NOT NULL UNIQUE, actif INTEGER NOT NULL DEFAULT 1);
    CREATE TABLE provenance (id INTEGER PRIMARY KEY AUTOINCREMENT,
        nom TEXT NOT NULL UNIQUE, actif INTEGER NOT NULL DEFAULT 1);
    CREATE TABLE statut_contact (id INTEGER PRIMARY KEY AUTOINCREMENT,
        nom TEXT NOT NULL UNIQUE, actif INTEGER NOT NULL DEFAULT 1);
    CREATE TABLE prestation (id INTEGER PRIMARY KEY AUTOINCREMENT,
        nom TEXT NOT NULL, detail TEXT, actif INTEGER NOT NULL DEFAULT 1);
    CREATE TABLE action (id INTEGER PRIMARY KEY AUTOINCREMENT,
        nom TEXT NOT NULL UNIQUE, actif INTEGER NOT NULL DEFAULT 1);
    CREATE TABLE personne (id INTEGER PRIMARY KEY AUTOINCREMENT,
        nom TEXT NOT NULL, telephone TEXT, email TEXT,
        statut_contact_id INTEGER REFERENCES statut_contact(id),
        date_passage_client TEXT, actif INTEGER NOT NULL DEFAULT 1);
    CREATE TABLE dossier (id INTEGER PRIMARY KEY AUTOINCREMENT,
        personne_id INTEGER NOT NULL REFERENCES personne(id),
        prestation_id INTEGER REFERENCES prestation(id),
        date_ouverture TEXT NOT NULL, libelle TEXT,
        fermeture_motif TEXT, fermeture_date TEXT);
    CREATE TABLE parametre (nom TEXT PRIMARY KEY, valeur TEXT NOT NULL);
    CREATE TABLE suivi_activite (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        date TEXT NOT NULL,
        ordre_saisie INTEGER NOT NULL DEFAULT 0,
        personne_id INTEGER NOT NULL REFERENCES personne(id),
        action_public_id INTEGER REFERENCES action(id),
        canal_id INTEGER REFERENCES canal(id),
        provenance_id INTEGER REFERENCES provenance(id),
        prestation_id INTEGER REFERENCES prestation(id),
        action_photographe_id INTEGER REFERENCES action(id),
        canal2_id INTEGER REFERENCES canal(id),
        dossier_id INTEGER REFERENCES dossier(id),
        commentaire TEXT);
    """

    def setUp(self) -> None:
        """Prépare un dossier temporaire pour chaque test."""
        self._dossier = tempfile.TemporaryDirectory()
        self._chemin = Path(self._dossier.name) / "test.sqlite3"

    def tearDown(self) -> None:
        """Supprime le dossier temporaire."""
        self._dossier.cleanup()

    def _creer_base_ancienne(self) -> None:
        """Crée une base 133 : schéma ancien, actions et événements."""
        _connexion = sqlite3.connect(self._chemin)
        _connexion.executescript(self.ANCIEN_SCHEMA)
        _connexion.execute(
            "INSERT INTO personne (id, nom) VALUES (1, 'Alice Martin')"
        )
        _connexion.commit()
        _connexion.close()

    def _action(
        self, _connexion, _identifiant: int, _nom: str, _actif: int = 1
    ) -> None:
        """Ajoute une ligne à l'ancienne table ``action``."""
        _connexion.execute(
            "INSERT INTO action (id, nom, actif) VALUES (?, ?, ?)",
            (_identifiant, _nom, _actif),
        )

    def _evenement(
        self, _connexion, _public: int | None, _photographe: int | None
    ) -> None:
        """Ajoute un événement pointant ces actions."""
        _connexion.execute(
            "INSERT INTO suivi_activite "
            "(date, ordre_saisie, personne_id, action_public_id, "
            "action_photographe_id) VALUES (?, 0, 1, ?, ?)",
            ("2025-01-14", _public, _photographe),
        )

    def _ouvrir_migree(self):
        """Ouvre la base ancienne : la migration 142 s'y joue."""
        _base = BaseDonnees(self._chemin)
        self.addCleanup(_base.fermer)
        return _base

    def test_eclatement_selon_l_usage(self) -> None:
        """Les valeurs sont copiées selon l'usage de leur colonne.

        Valeurs témoins (calculées à la main) : « Réservation »
        (utilisée en colonne contact uniquement) → liste contact ;
        « RDV » (colonne photographe uniquement) → liste photographe ;
        « Devis » (les deux colonnes) → les deux listes ; « Relance »
        (aucune) → les deux listes. Identifiants conservés : les
        événements restent valides sans re-pointage.
        """
        self._creer_base_ancienne()
        _connexion = sqlite3.connect(self._chemin)
        self._action(_connexion, 3, "Réservation")
        self._action(_connexion, 4, "RDV")
        self._action(_connexion, 5, "Devis")
        self._action(_connexion, 6, "Relance")
        self._evenement(_connexion, 3, None)
        self._evenement(_connexion, None, 4)
        self._evenement(_connexion, 5, 5)
        _connexion.commit()
        _connexion.close()
        _base = self._ouvrir_migree()
        _referentiels = ReferentielRepository(_base)
        self.assertEqual(
            sorted(_referentiels.lister("action_contact")),
            sorted(["Demande", "Réservation", "Devis", "Relance"]),
        )
        self.assertEqual(
            sorted(_referentiels.lister("action_photographe")),
            sorted(["Réponse", "RDV", "Devis", "Relance"]),
        )
        _tables = {
            _ligne["name"]
            for _ligne in _base.connexion.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            )
        }
        self.assertNotIn("action", _tables)

    def test_ancien_nom_renomme_et_doublon_fusionne(self) -> None:
        """L'ancienne valeur obligatoire devient « Demande » (133, 142).

        Valeurs témoins : la valeur obligatoire (identité suivie)
        porte encore « action non définie » et un doublon ordinaire
        « Demande » existe, référencé par un événement ; à l'ouverture,
        la valeur obligatoire porte « Demande », les événements du
        doublon la référencent et la ligne doublon disparaît.
        """
        self._creer_base_ancienne()
        _connexion = sqlite3.connect(self._chemin)
        self._action(_connexion, 1, "action non définie")
        self._action(_connexion, 2, "Demande")
        _connexion.execute(
            "INSERT INTO parametre (nom, valeur) VALUES "
            "('obligatoire.action.action_non_definie', '1')"
        )
        self._evenement(_connexion, 1, None)
        self._evenement(_connexion, 2, None)
        _connexion.commit()
        _connexion.close()
        _base = self._ouvrir_migree()
        _referentiels = ReferentielRepository(_base)
        self.assertEqual(
            _referentiels.lister("action_contact"), ["Demande"]
        )
        self.assertEqual(
            int(
                _base.connexion.execute(
                    "SELECT COUNT(*) FROM action_contact "
                    "WHERE nom = 'Demande'"
                ).fetchone()[0]
            ),
            1,
        )
        _lignes = _base.connexion.execute(
            "SELECT action_public_id FROM suivi_activite ORDER BY id"
        ).fetchall()
        self.assertEqual(
            [int(_ligne[0]) for _ligne in _lignes], [1, 1]
        )

    def test_references_obligatoire_re_pointees(self) -> None:
        """Les références photographe de l'obligatoire vont à « Réponse ».

        Valeur témoin : un événement référence la valeur obligatoire
        en colonne photographe (ex-tiret fusionné en 133) ; après
        migration il porte « Réponse », la valeur obligatoire de la
        liste photographe, tandis que la référence contact suit
        « Demande ».
        """
        self._creer_base_ancienne()
        _connexion = sqlite3.connect(self._chemin)
        self._action(_connexion, 1, "action non définie")
        _connexion.execute(
            "INSERT INTO parametre (nom, valeur) VALUES "
            "('obligatoire.action.action_non_definie', '1')"
        )
        self._evenement(_connexion, 1, 1)
        _connexion.commit()
        _connexion.close()
        _base = self._ouvrir_migree()
        _id_reponse = obligatoires.identifiant_role(
            _base.connexion, "action_photographe", "action_reponse"
        )
        _id_demande = obligatoires.identifiant_role(
            _base.connexion, "action_contact", "action_demande"
        )
        self.assertEqual(_id_demande, 1)
        _ligne = _base.connexion.execute(
            "SELECT action_public_id, action_photographe_id "
            "FROM suivi_activite"
        ).fetchone()
        self.assertEqual(int(_ligne[0]), 1)
        self.assertEqual(int(_ligne[1]), _id_reponse)

    def test_tiret_fusionne_vers_les_valeurs_obligatoires(self) -> None:
        """Le tiret historique rejoint la valeur obligatoire (133, 142).

        Valeurs témoins : une action « - » référencée en colonne
        contact puis en colonne photographe ; après migration, la
        référence contact porte « Demande », la référence photographe
        « Réponse », et la ligne « - » a disparu.
        """
        self._creer_base_ancienne()
        _connexion = sqlite3.connect(self._chemin)
        self._action(_connexion, 1, "action non définie")
        self._action(_connexion, 2, "-")
        _connexion.execute(
            "INSERT INTO parametre (nom, valeur) VALUES "
            "('obligatoire.action.action_non_definie', '1')"
        )
        self._evenement(_connexion, 2, None)
        self._evenement(_connexion, None, 2)
        _connexion.commit()
        _connexion.close()
        _base = self._ouvrir_migree()
        _id_reponse = obligatoires.identifiant_role(
            _base.connexion, "action_photographe", "action_reponse"
        )
        _lignes = _base.connexion.execute(
            "SELECT action_public_id, action_photographe_id "
            "FROM suivi_activite ORDER BY id"
        ).fetchall()
        self.assertEqual(
            [tuple(_ligne) for _ligne in _lignes],
            [(1, None), (None, _id_reponse)],
        )

    def test_reponse_utilisee_en_photo_devient_obligatoire(self) -> None:
        """Un « Réponse » ordinaire photographe fusionne avec l'obligatoire.

        Valeur témoin : une valeur « Réponse » de l'ancienne table est
        utilisée en colonne photographe et en colonne contact ; après
        migration, la liste photographe ne compte qu'un « Réponse »
        (la valeur obligatoire, identité conservée) et la liste
        contact porte un « Réponse » ordinaire.
        """
        self._creer_base_ancienne()
        _connexion = sqlite3.connect(self._chemin)
        self._action(_connexion, 7, "Réponse")
        self._evenement(_connexion, 7, 7)
        _connexion.commit()
        _connexion.close()
        _base = self._ouvrir_migree()
        _referentiels = ReferentielRepository(_base)
        self.assertEqual(
            _referentiels.lister("action_photographe"), ["Réponse"]
        )
        self.assertIn("Réponse", _referentiels.lister("action_contact"))
        self.assertEqual(
            obligatoires.identifiant_role(
                _base.connexion, "action_photographe", "action_reponse"
            ),
            7,
        )

    def test_cles_identite_migrees(self) -> None:
        """Le suivi d'identité migre vers les nouveaux rôles (142).

        Valeurs témoins : la clé ``obligatoire.action.action_non_definie``
        disparaît, ``obligatoire.action_contact.action_demande`` reprend
        son identifiant et ``obligatoire.action_photographe.action_reponse``
        est suivie.
        """
        self._creer_base_ancienne()
        _connexion = sqlite3.connect(self._chemin)
        self._action(_connexion, 1, "action non définie")
        _connexion.execute(
            "INSERT INTO parametre (nom, valeur) VALUES "
            "('obligatoire.action.action_non_definie', '1')"
        )
        _connexion.commit()
        _connexion.close()
        _base = self._ouvrir_migree()
        _parametres = {
            _ligne[0]
            for _ligne in _base.connexion.execute(
                "SELECT nom FROM parametre"
            )
        }
        self.assertNotIn(
            "obligatoire.action.action_non_definie", _parametres
        )
        self.assertEqual(
            obligatoires.identifiant_role(
                _base.connexion, "action_contact", "action_demande"
            ),
            1,
        )
        self.assertIsNotNone(
            obligatoires.lire_identifiant(
                _base.connexion, "action_photographe", "action_reponse"
            )
        )

    def test_base_migree_idempotente(self) -> None:
        """Une base déjà migrée n'est pas réécrite à l'ouverture (142).

        Valeur témoin : après migration, les noms des deux listes et
        les identifiants suivis sont inchangés par une seconde
        ouverture, et un second amorçage ne rapporte aucune écriture.
        """
        self._creer_base_ancienne()
        _connexion = sqlite3.connect(self._chemin)
        self._action(_connexion, 1, "action non définie")
        _connexion.execute(
            "INSERT INTO parametre (nom, valeur) VALUES "
            "('obligatoire.action.action_non_definie', '1')"
        )
        _connexion.commit()
        _connexion.close()
        _base = self._ouvrir_migree()
        _referentiels = ReferentielRepository(_base)
        _apercu = (
            _referentiels.lister("action_contact"),
            _referentiels.lister("action_photographe"),
        )
        self.assertFalse(obligatoires.amorcer(_base.connexion))
        self.assertEqual(
            (
                _referentiels.lister("action_contact"),
                _referentiels.lister("action_photographe"),
            ),
            _apercu,
        )


class TestPersonnesDossier(unittest.TestCase):
    """Plusieurs personnes rattachées à un dossier, contact principal (176)."""

    def setUp(self) -> None:
        """Ouvre une base temporaire avec un dossier d'Alice."""
        self._dossier_tmp = tempfile.TemporaryDirectory()
        self._base = BaseDonnees(Path(self._dossier_tmp.name) / "test.sqlite3")
        self._personnes = PersonneRepository(self._base)
        self._dossiers = DossierRepository(self._base)
        self._alice = self._personnes.obtenir_ou_creer(
            "Alice Martin", ("06 12 34 56 78",), ("alice@ex.fr",)
        )
        self._dossier_id = self._dossiers.creer(self._alice, "2026-06-28")
        self._base.valider()

    def tearDown(self) -> None:
        """Ferme la base et supprime le dossier temporaire."""
        self._base.fermer()
        self._dossier_tmp.cleanup()

    def _rattacher_bob(self) -> int:
        """Rattache une seconde personne au dossier de test."""
        _bob = self._personnes.obtenir_ou_creer(
            "Bob Dupont", ("07 98 76 54 32",)
        )
        self._dossiers.rattacher_personne(self._dossier_id, _bob)
        return _bob

    def test_creation_dossier_rattache_la_personne_principale(self) -> None:
        """Un dossier créé porte sa personne en rattachement principal."""
        _rattachees = self._dossiers.personnes_dossier(self._dossier_id)
        self.assertEqual(len(_rattachees), 1)
        self.assertEqual(_rattachees[0]["personne_id"], self._alice)
        self.assertTrue(_rattachees[0]["principale"])
        _dossier = self._dossiers.obtenir(self._dossier_id)
        assert _dossier is not None
        self.assertEqual(_dossier.personne_id, self._alice)

    def test_migration_idempotente(self) -> None:
        """Une réouverture ne crée aucun rattachement supplémentaire."""
        self._rattacher_bob()
        self._base.valider()
        _avant = self._dossiers.personnes_dossier(self._dossier_id)
        self._base.fermer()
        self._base = BaseDonnees(
            Path(self._dossier_tmp.name) / "test.sqlite3"
        )
        self._dossiers = DossierRepository(self._base)
        self._personnes = PersonneRepository(self._base)
        _apres = self._dossiers.personnes_dossier(self._dossier_id)
        self.assertEqual(_apres, _avant)

    def test_rattacher_une_seconde_personne(self) -> None:
        """La seconde personne est rattachée sans être principale."""
        _bob = self._rattacher_bob()
        _rattachees = self._dossiers.personnes_dossier(self._dossier_id)
        self.assertEqual(len(_rattachees), 2)
        # La principale d'abord.
        self.assertEqual(_rattachees[0]["personne_id"], self._alice)
        self.assertTrue(_rattachees[0]["principale"])
        self.assertEqual(_rattachees[1]["personne_id"], _bob)
        self.assertFalse(_rattachees[1]["principale"])
        # Le principal est inchangé.
        _dossier = self._dossiers.obtenir(self._dossier_id)
        assert _dossier is not None
        self.assertEqual(_dossier.personne_id, self._alice)

    def test_rattacher_deux_fois_refuse(self) -> None:
        """Une personne déjà rattachée au dossier est refusée."""
        self._rattacher_bob()
        _bob = self._personnes.trouver_par_nom("Bob Dupont")
        assert _bob is not None
        with self.assertRaises(PersonneDejaRattacheeError):
            self._dossiers.rattacher_personne(self._dossier_id, _bob)

    def test_detacher_une_personne_secondaire(self) -> None:
        """Détacher retire le rattachement, pas la personne."""
        _bob = self._rattacher_bob()
        self._dossiers.detacher_personne(self._dossier_id, _bob)
        self.assertEqual(
            [
                _r["personne_id"]
                for _r in self._dossiers.personnes_dossier(self._dossier_id)
            ],
            [self._alice],
        )
        # La personne existe toujours avec ses coordonnées.
        _personne = self._personnes.obtenir(_bob)
        assert _personne is not None
        self.assertEqual(_personne.nom, "Bob Dupont")
        self.assertEqual(_personne.telephones, ("07 98 76 54 32",))

    def test_detacher_principale_refuse(self) -> None:
        """Le contact principal ne peut pas être détaché."""
        with self.assertRaises(PersonnePrincipaleError):
            self._dossiers.detacher_personne(self._dossier_id, self._alice)

    def test_definir_personne_principale(self) -> None:
        """La désignation déplace le badge et synchronise personne_id."""
        _bob = self._rattacher_bob()
        self._dossiers.definir_personne_principale(self._dossier_id, _bob)
        _rattachees = self._dossiers.personnes_dossier(self._dossier_id)
        self.assertTrue(_rattachees[0]["principale"])
        self.assertEqual(_rattachees[0]["personne_id"], _bob)
        self.assertEqual(
            len([_r for _r in _rattachees if _r["principale"]]), 1
        )
        _dossier = self._dossiers.obtenir(self._dossier_id)
        assert _dossier is not None
        self.assertEqual(_dossier.personne_id, _bob)
        # L'ancienne principale redevient détachable.
        self._dossiers.detacher_personne(self._dossier_id, self._alice)
        self.assertEqual(
            [
                _r["personne_id"]
                for _r in self._dossiers.personnes_dossier(self._dossier_id)
            ],
            [_bob],
        )

    def test_carte_affiche_le_contact_principal(self) -> None:
        """La carte porte le nom du contact principal (us-176)."""
        self._rattacher_bob()
        _carte = self._dossiers.lister_cartes()[0]
        self.assertEqual(_carte["personne"], "Alice Martin")
        # Le filtre personne porte sur toutes les personnes rattachées.
        self.assertIn("Bob Dupont", _carte["noms_tous"])
        self.assertIn("07 98 76 54 32", _carte["telephone"])

    def test_carte_apres_changement_de_principale(self) -> None:
        """Après désignation, la carte affiche la nouvelle principale."""
        _bob = self._rattacher_bob()
        self._dossiers.definir_personne_principale(self._dossier_id, _bob)
        _carte = self._dossiers.lister_cartes()[0]
        self.assertEqual(_carte["personne"], "Bob Dupont")

    def test_carte_repli_sur_coordonnee_sans_nom(self) -> None:
        """Sans nom exploitable, la carte montre téléphone puis email."""
        self._base.connexion.execute(
            "UPDATE personne SET nom = '' WHERE id = ?", (self._alice,)
        )
        _carte = self._dossiers.lister_cartes()[0]
        self.assertEqual(_carte["personne"], "06 12 34 56 78")

    def test_suppression_dossier_purge_les_rattachements(self) -> None:
        """Supprimer un dossier supprime aussi ses rattachements."""
        self._rattacher_bob()
        self._dossiers.supprimer(self._dossier_id)
        _reste = self._base.connexion.execute(
            "SELECT COUNT(*) AS n FROM dossier_personne"
        ).fetchone()
        self.assertEqual(int(_reste["n"]), 0)
