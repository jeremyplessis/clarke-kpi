"""Tests de l'écran web de saisie du suivi.

Les tests utilisent une base temporaire et des données synthétiques
anonymes. Le client de test suit les redirections comme un navigateur :
un enregistrement réussi aboutit donc à la page de saisie avec message de
confirmation, jamais à un double enregistrement lors du rafraîchissement.
"""

import re
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from urllib.parse import urlparse

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from fastapi.testclient import TestClient  # noqa: E402 - chemin ajusté pour les tests

from clarke_kpi.bdd.connexion import BaseDonnees  # noqa: E402 - chemin ajusté pour les tests
from clarke_kpi.bdd.modeles import (  # noqa: E402 - chemin ajusté pour les tests
    DossierRepository,
    ParametreRepository,
    PersonneRepository,
    ReferentielRepository,
    SuiviRepository,
    ValeurObligatoireError,
)
from clarke_kpi.suivi import EvenementSuivi  # noqa: E402 - chemin ajusté pour les tests
from clarke_kpi.web.routes import (  # noqa: E402 - chemin ajusté pour les tests
    ApplicationWeb,
    _bornes_annees_mois,
)

#: Valeurs de référence minimales pour alimenter les listes déroulantes.
#: Les deux listes d'actions (142) reçoivent le même jeu de valeurs :
#: chaque champ résout dans son propre référentiel.
ACTIONS_TEST = [
    "Demande",
    "Paiement",
    "Réponse",
    "RDV",
    "Réservation",
    "Relance",
    "Refus",
    "Devis",
    "Confirmation",
]
REFERENTIELS_TEST = {
    "statut_contact": ["prospect", "client"],
    "prestation": ["Mariage", "Séances"],
    "action_contact": ACTIONS_TEST,
    "action_photographe": ACTIONS_TEST,
    "canal": ["mail", "téléphone", "instagram"],
    "provenance": ["Google", "Instagram"],
}


def creer_dossier(
    _chemin_base,
    _personne: str = "Alice Martin",
    _prestation: str | None = None,
    _detail: str | None = None,
    _date_ouverture: str = "2025-01-14",
) -> int:
    """Crée une personne et son dossier, retourne l'id du dossier (111).

    La création d'un événement exige le contexte d'un dossier : les
    tests peuplent la base directement plutôt que de passer par le
    formulaire web d'événement.
    """
    _base = BaseDonnees(_chemin_base)
    try:
        _personne_id = PersonneRepository(_base).obtenir_ou_creer(_personne)
        _prestation_id = (
            ReferentielRepository(_base).obtenir_ou_creer_couple(
                _prestation, _detail
            )
            if _prestation
            else None
        )
        _dossier_id = DossierRepository(_base).creer(
            _personne_id, _date_ouverture, _prestation_id
        )
        _base.valider()
        return _dossier_id
    finally:
        _base.fermer()


class TestEcranSaisie(unittest.TestCase):
    """Tests des pages de saisie, de modification et de suppression."""

    def setUp(self) -> None:
        """Prépare une base temporaire et le client de test."""
        self._dossier = tempfile.TemporaryDirectory()
        self._chemin_base = Path(self._dossier.name) / "test.sqlite3"
        _base = BaseDonnees(self._chemin_base)
        try:
            _referentiels = ReferentielRepository(_base)
            for _table, _valeurs in REFERENTIELS_TEST.items():
                for _valeur in _valeurs:
                    _referentiels.obtenir_ou_creer(_table, _valeur)
            _base.valider()
        finally:
            _base.fermer()
        self._application = ApplicationWeb(self._chemin_base)
        self._client = TestClient(self._application.application)

    def tearDown(self) -> None:
        """Supprime le dossier temporaire (le client est déjà refermé)."""
        self._dossier.cleanup()

    def _compter(self) -> int:
        """Compte les événements avec une connexion indépendante."""
        _base = BaseDonnees(self._chemin_base)
        try:
            return SuiviRepository(_base).compter()
        finally:
            _base.fermer()

    def test_page_saisie(self) -> None:
        """La page « / » affiche la liste des dossiers (R7)."""
        _reponse = self._client.get("/")
        self.assertEqual(_reponse.status_code, 200)
        self.assertIn("Dossiers", _reponse.text)
        self.assertIn("+ Dossier", _reponse.text)
        self.assertIn('href="/nouveau-dossier"', _reponse.text)
        self.assertIn('placeholder="Personne…"', _reponse.text)
        self.assertIn("Aucun dossier", _reponse.text)

    def test_page_saisie_avec_formulaire(self) -> None:
        """Le formulaire d'ajout s'affiche dans le contexte d'un dossier (111)."""
        _dossier = creer_dossier(self._chemin_base)
        _reponse = self._client.get(f"/evenements/nouveau?dossier={_dossier}")
        self.assertEqual(_reponse.status_code, 200)
        self.assertIn("Quand", _reponse.text)
        self.assertIn("Nouvel événement", _reponse.text)

    def test_page_saisie_sans_dossier_retour_liste(self) -> None:
        """Sans contexte de dossier, plus de formulaire : retour à la liste (111)."""
        _reponse = self._client.get("/evenements/nouveau")
        self.assertEqual(_reponse.history[-1].status_code, 303)
        self.assertEqual(urlparse(str(_reponse.url)).path, "/")
        self.assertIn("Dossiers", _reponse.text)
        self.assertNotIn("Nouvel événement", _reponse.text)

    def test_page_saisie_dossier_inconnu_404(self) -> None:
        """Un identifiant de dossier inconnu est refusé (111)."""
        _reponse = self._client.get("/evenements/nouveau?dossier=999")
        self.assertEqual(_reponse.status_code, 404)

    def test_formulaire_sans_champs_dossier_identite(self) -> None:
        """Personne, coordonnées et prestation absentes du formulaire (111)."""
        _dossier = creer_dossier(
            self._chemin_base, "Alice Martin", "Mariage", "Samedi"
        )
        _reponse = self._client.get(f"/evenements/nouveau?dossier={_dossier}")
        self.assertEqual(_reponse.status_code, 200)
        for _champ in ("personne", "telephone", "email",
                       "prestation", "detail_prestation"):
            self.assertNotIn(f'name="{_champ}"', _reponse.text)
        self.assertNotIn("<datalist", _reponse.text)

    def test_formulaire_en_pleine_largeur(self) -> None:
        """Ajout et modification occupent toute la largeur (D90).

        L'ancienne disposition à deux colonnes (colonne de saisie
        étroite) a été retirée : le gabarit ne doit plus contenir
        les habillages ``disposition`` / ``colonne-saisie``.
        """
        # Écran d'ajout.
        _dossier = creer_dossier(self._chemin_base)
        _reponse = self._client.get(f"/evenements/nouveau?dossier={_dossier}")
        self.assertEqual(_reponse.status_code, 200)
        self.assertNotIn("disposition", _reponse.text)
        self.assertNotIn("colonne-saisie", _reponse.text)

        # Écran de modification.
        self._client.post(
            "/evenements",
            data={"date": "2025-01-14", "dossier": str(_dossier),
                  "action_public": "Demande"},
        )
        _base = BaseDonnees(self._chemin_base)
        try:
            _identifiant = SuiviRepository(_base).lister()[0].id
        finally:
            _base.fermer()
        _reponse = self._client.get(f"/evenements/{_identifiant}/modifier")
        self.assertEqual(_reponse.status_code, 200)
        self.assertIn("Modifier un événement", _reponse.text)
        self.assertNotIn("disposition", _reponse.text)
        self.assertNotIn("colonne-saisie", _reponse.text)

    def test_lien_ajouter_conserve_filtres_et_page(self) -> None:
        """« + Dossier » est toujours accessible depuis la liste (R1)."""
        _reponse = self._client.get("/?filtre_personne=alice&page=2")
        self.assertIn('href="/nouveau-dossier"', _reponse.text)

    def test_apres_enregistrement_formulaire_reste_visible(self) -> None:
        """La redirection après enregistrement ouvre l'écran du dossier (R7)."""
        _dossier = creer_dossier(self._chemin_base)
        _reponse = self._client.post(
            "/evenements",
            data={"date": "2025-01-14", "dossier": str(_dossier),
                  "action_public": "Demande"},
        )
        self.assertIn(f"/dossier/{_dossier}", str(_reponse.url))
        self.assertIn("Ajouter un événement", _reponse.text)

    def test_bouton_fermer_masque_le_formulaire(self) -> None:
        """Quand le formulaire est visible, « Fermer » est à côté du titre."""
        _dossier = creer_dossier(self._chemin_base)
        _reponse = self._client.get(f"/evenements/nouveau?dossier={_dossier}")
        # « Fermer » est dans l'en-tête du formulaire, à côté du titre.
        self.assertIn('entete-formulaire', _reponse.text)
        _m = re.search(
            r'<div class="entete-formulaire">.*?Nouvel événement.*?Fermer.*?</div>',
            _reponse.text, re.DOTALL,
        )
        self.assertIsNotNone(_m, "Le lien Fermer doit être à côté du titre")

    def test_formulaire_sans_lien_gerer_listes(self) -> None:
        """Le lien « Gérer les listes » n'est plus dans le formulaire."""
        _dossier = creer_dossier(self._chemin_base)
        _reponse = self._client.get(f"/evenements/nouveau?dossier={_dossier}")
        self.assertNotIn("Gérer les listes", _reponse.text)
        # Le lien « Listes » reste dans la barre de navigation.
        self.assertIn('href="/listes"', _reponse.text)

    def test_enregistrement_et_redirection(self) -> None:
        """Un enregistrement valide crée l'événement puis confirme.

        La personne et la prestation viennent du dossier (111) :
        l'événement enregistré porte « Alice Martin » et la prestation
        « Séances — Famille » du dossier, jamais du formulaire.
        """
        _dossier = creer_dossier(
            self._chemin_base, "Alice Martin", "Séances", "Famille"
        )
        _reponse = self._client.post(
            "/evenements",
            data={
                "date": "2025-01-14",
                "dossier": str(_dossier),
                "action_public": "Demande",
                "canal": "mail",
                "provenance": "Google",
                "action_photographe": "",
                "canal2": "",
                "commentaire": "Premier contact",
            },
        )
        self.assertEqual(_reponse.status_code, 200)
        # La redirection a bien eu lieu (303) avant l'affichage final.
        self.assertEqual(_reponse.history[-1].status_code, 303)
        self.assertIn(f"/dossier/{_dossier}", str(_reponse.url))
        self.assertIn("Événement enregistré", _reponse.text)
        self.assertIn("Alice Martin", _reponse.text)
        self.assertEqual(self._compter(), 1)

        # Un événement créé se lit depuis une connexion indépendante.
        _base = BaseDonnees(self._chemin_base)
        try:
            _evenements = SuiviRepository(_base).lister()
        finally:
            _base.fermer()
        self.assertEqual(len(_evenements), 1)
        self.assertEqual(_evenements[0].personne, "Alice Martin")
        self.assertEqual(_evenements[0].prestation, "Séances")
        self.assertEqual(_evenements[0].detail_prestation, "Famille")
        self.assertEqual(_evenements[0].commentaire, "Premier contact")

    def test_enregistrement_sans_dossier_refuse(self) -> None:
        """Un POST sans dossier valide n'écrit rien et revient à la liste (111)."""
        _reponse = self._client.post(
            "/evenements",
            data={"date": "2025-01-14", "action_public": "Demande"},
        )
        self.assertEqual(_reponse.history[-1].status_code, 303)
        self.assertEqual(urlparse(str(_reponse.url)).path, "/")
        self.assertEqual(self._compter(), 0)

    def test_enregistrement_dossier_inconnu_refuse(self) -> None:
        """Un POST visant un dossier inconnu n'écrit rien (111)."""
        _reponse = self._client.post(
            "/evenements",
            data={"date": "2025-01-14", "dossier": "999",
                  "action_public": "Demande"},
        )
        self.assertEqual(_reponse.history[-1].status_code, 303)
        self.assertEqual(urlparse(str(_reponse.url)).path, "/")
        self.assertEqual(self._compter(), 0)

    def test_personne_pre_replie_apres_enregistrement(self) -> None:
        """Après un enregistrement, l'écran du dossier montre la personne."""
        _dossier = creer_dossier(self._chemin_base, "Bob Dupont")
        _reponse = self._client.post(
            "/evenements",
            data={"date": "2025-02-01", "dossier": str(_dossier),
                  "action_public": "Demande", "commentaire": ""},
        )
        self.assertIn(f"/dossier/{_dossier}", str(_reponse.url))
        self.assertIn("Bob Dupont", _reponse.text)

    def test_date_invalide_conserve_le_formulaire(self) -> None:
        """Une date invalide est refusée sans perdre la saisie."""
        _dossier = creer_dossier(self._chemin_base)
        _reponse = self._client.post(
            "/evenements",
            data={
                "date": "pas-une-date",
                "dossier": str(_dossier),
                "commentaire": "Saisie gardée",
            },
        )
        self.assertEqual(_reponse.status_code, 400)
        self.assertIn("pas valide (jj/mm/aaaa)", _reponse.text)
        self.assertIn("Saisie gardée", _reponse.text)
        self.assertEqual(self._compter(), 0)

    def test_post_personne_ignore(self) -> None:
        """Un POST forgé avec un champ personne est ignoré (111).

        La personne de l'événement est celle du dossier : aucune valeur
        postée ne peut la changer, aucune personne n'est créée.
        """
        _dossier = creer_dossier(self._chemin_base, "Alice Martin")
        self._client.post(
            "/evenements",
            data={"date": "2025-01-14", "dossier": str(_dossier),
                  "personne": "   "},
        )
        _base = BaseDonnees(self._chemin_base)
        try:
            _evenements = SuiviRepository(_base).lister()
            _personnes = PersonneRepository(_base).lister()
        finally:
            _base.fermer()
        self.assertEqual(len(_evenements), 1)
        self.assertEqual(_evenements[0].personne, "Alice Martin")
        self.assertEqual(_personnes, ["Alice Martin"])

    def test_evenement_porte_la_personne_du_dossier(self) -> None:
        """L'événement enregistré porte la personne du dossier (111)."""
        _dossier = creer_dossier(self._chemin_base, "Chloé Bernard")
        self._client.post(
            "/evenements",
            data={"date": "2025-03-02", "dossier": str(_dossier)},
        )
        _base = BaseDonnees(self._chemin_base)
        try:
            _evenements = SuiviRepository(_base).lister()
        finally:
            _base.fermer()
        self.assertEqual(_evenements[0].personne, "Chloé Bernard")

    def test_html_echappe(self) -> None:
        """Un commentaire contenant du HTML est affiché tel quel, échappé."""
        _dossier = creer_dossier(self._chemin_base, "Dave")
        self._client.post(
            "/evenements",
            data={"date": "2025-04-01", "dossier": str(_dossier),
                  "action_public": "Demande",
                  "commentaire": "<b>gras</b>"},
        )
        _reponse = self._client.get(f"/dossier/{_dossier}")
        self.assertNotIn("<b>gras</b>", _reponse.text)
        self.assertIn("&lt;b&gt;gras&lt;/b&gt;", _reponse.text)

    def test_modification(self) -> None:
        """La correction modifie l'événement existant, sans en créer un autre."""
        _dossier = creer_dossier(self._chemin_base, "Alice Martin")
        self._client.post(
            "/evenements",
            data={"date": "2025-01-14", "dossier": str(_dossier),
                  "action_public": "Demande"},
        )
        _base = BaseDonnees(self._chemin_base)
        try:
            _identifiant = SuiviRepository(_base).lister()[0].id
        finally:
            _base.fermer()

        # Le formulaire de modification est prérempli.
        _reponse = self._client.get(f"/evenements/{_identifiant}/modifier")
        self.assertEqual(_reponse.status_code, 200)
        self.assertIn("Modifier un événement", _reponse.text)
        # La personne ne s'affiche pas dans le formulaire (111).
        self.assertNotIn('name="personne"', _reponse.text)

        # La correction remplace les valeurs, sans créer de doublon.
        _reponse = self._client.post(
            f"/evenements/{_identifiant}/modifier",
            data={"date": "2025-01-20", "action_public": "Paiement"},
        )
        self.assertEqual(_reponse.status_code, 200)
        self.assertEqual(self._compter(), 1)
        _base = BaseDonnees(self._chemin_base)
        try:
            _evenement = SuiviRepository(_base).lister()[0]
        finally:
            _base.fermer()
        self.assertEqual(_evenement.action_public, "Paiement")
        self.assertEqual(_evenement.date, date(2025, 1, 20))
        self.assertEqual(_evenement.personne, "Alice Martin")

    def _href_fermer(self, _reponse) -> str:
        """Extrait l'URL du lien « Fermer » de l'en-tête du formulaire."""
        _m = re.search(
            r'<a class="discret" href="([^"]+)">Fermer</a>',
            _reponse.text,
        )
        if _m is None:
            self.fail(
                "Le lien « Fermer » doit être présent dans l'en-tête"
            )
        return _m.group(1)

    def _evenement_attache(self) -> tuple[int, int]:
        """Crée un événement rattaché, retourne (id, dossier)."""
        _dossier = creer_dossier(self._chemin_base, "Alice Martin")
        self._client.post(
            "/evenements",
            data={"date": "2025-01-14", "dossier": str(_dossier),
                  "action_public": "Demande"},
        )
        _base = BaseDonnees(self._chemin_base)
        try:
            _evenement = SuiviRepository(_base).lister()[0]
        finally:
            _base.fermer()
        self.assertIsNotNone(_evenement.dossier_id)
        return _evenement.id, _evenement.dossier_id

    def _creer_evenement_orphelin(self, _personne: str) -> int:
        """Insère un événement sans dossier (données historiques, 111).

        La création web exige un dossier : les événements détachés ne
        proviennent plus que de l'import ou de bases existantes, insérés
        ici directement via le repository.
        """
        _base = BaseDonnees(self._chemin_base)
        try:
            _evenement = EvenementSuivi(
                date=date(2025, 1, 14), personne=_personne,
                action_photographe="Relance",
            )
            _identifiant = SuiviRepository(_base).ajouter(_evenement)
            _base.valider()
            return _identifiant
        finally:
            _base.fermer()

    def test_fermer_modification_ramene_au_dossier(self) -> None:
        """« Fermer » en modification ramène aux événements (106).

        Le seul point d'entrée de la modification est la liste des
        événements de l'écran d'un dossier : l'abandon doit y revenir.
        « Tout effacer » n'est plus un abandon : c'est un effacement
        local (107), couvert par un test dédié.
        """
        _identifiant, _dossier_id = self._evenement_attache()
        _reponse = self._client.get(f"/evenements/{_identifiant}/modifier")
        self.assertEqual(_reponse.status_code, 200)
        self.assertEqual(
            self._href_fermer(_reponse), f"/dossier/{_dossier_id}"
        )

    def test_tout_effacer_est_un_effacement_local(self) -> None:
        """« Tout effacer » vide six champs sans navigation (107).

        Valeur témoin : le contrôle est un bouton `type="button"` sans
        `href`, sur l'ajout (vierge et contextualisé par un dossier)
        comme sur la modification, et le script cible exactement les
        six champs de la demande et de la réponse (action_public,
        canal, provenance, action_photographe, canal2, commentaire).
        Le champ caché « dossier » reste intact (105).
        """
        _marqueur_bouton = (
            '<button type="button" class="discret" id="tout-effacer">'
            "Tout effacer</button>"
        )
        _cible_script = (
            '["action_public", "canal", "provenance",'
            "\n"
            '       "action_photographe", "canal2", "commentaire"]'
        )
        _identifiant, _dossier_id = self._evenement_attache()
        # L'ajout n'existe plus que contextualisé par un dossier (111).
        for _url in (
            f"/evenements/nouveau?dossier={_dossier_id}",
            f"/evenements/{_identifiant}/modifier",
        ):
            _reponse = self._client.get(_url)
            self.assertEqual(_reponse.status_code, 200)
            # Un bouton, pas un lien : aucune navigation possible.
            self.assertIn(_marqueur_bouton, _reponse.text)
            self.assertNotIn('">Tout effacer</a>', _reponse.text)
            # Le script cible les six champs, et rien d'autre.
            self.assertIn(_cible_script, _reponse.text)
        # Le rattachement au dossier voyage toujours en champ caché.
        _reponse = self._client.get(
            f"/evenements/nouveau?dossier={_dossier_id}"
        )
        self.assertIn(
            f'name="dossier" value="{_dossier_id}"', _reponse.text
        )

    def test_fermer_modification_conserve_apres_erreur(self) -> None:
        """Après une erreur, « Fermer » vise toujours le dossier.

        Valeur témoin : POST sans date → le formulaire est réaffiché
        (400) et « Fermer » pointe toujours vers l'écran du dossier.
        """
        _identifiant, _dossier_id = self._evenement_attache()
        _reponse = self._client.post(
            f"/evenements/{_identifiant}/modifier",
            data={"date": ""},
        )
        self.assertEqual(_reponse.status_code, 400)
        self.assertEqual(
            self._href_fermer(_reponse), f"/dossier/{_dossier_id}"
        )

    def test_fermer_modification_sans_dossier_repli_liste(self) -> None:
        """Événement détaché : abandon sur la liste des dossiers."""
        _identifiant = self._creer_evenement_orphelin("Alice Martin")
        _reponse = self._client.get(f"/evenements/{_identifiant}/modifier")
        self.assertEqual(_reponse.status_code, 200)
        self.assertEqual(self._href_fermer(_reponse), "/")

    def test_fermer_ajout_contextuel(self) -> None:
        """Non-régression : l'abandon de l'ajout reste contextuel (95)."""
        _, _dossier_id = self._evenement_attache()
        _reponse = self._client.get(
            f"/evenements/nouveau?dossier={_dossier_id}"
        )
        self.assertEqual(
            self._href_fermer(_reponse), f"/dossier/{_dossier_id}"
        )
        # Sans dossier, l'écran n'existe plus : retour à la liste (111).
        _reponse = self._client.get("/evenements/nouveau")
        self.assertEqual(urlparse(str(_reponse.url)).path, "/")

    def test_identifiant_inconnu_refuse(self) -> None:
        """Un identifiant inexistant renvoie 404, sans écrire en base."""
        self.assertEqual(self._client.get("/evenements/999/modifier").status_code, 404)
        _reponse = self._client.post(
            "/evenements/999/modifier",
            data={"date": "2025-01-14", "personne": "Alice"},
        )
        self.assertEqual(_reponse.status_code, 404)
        self.assertEqual(self._client.get("/evenements/999/supprimer").status_code, 404)
        self.assertEqual(self._client.post("/evenements/999/supprimer").status_code, 404)

    def test_suppression_avec_confirmation(self) -> None:
        """La suppression exige une page de confirmation explicite.

        Valeur témoin : dossier de deux événements — la page de
        confirmation rappelle la personne et la date, puis la
        suppression confirmée n'efface qu'un événement (122 : le
        dossier garde toujours au moins un événement).
        """
        _dossier = creer_dossier(self._chemin_base, "Alice Martin")
        for _jour in ("2025-01-14", "2025-01-20"):
            self._client.post(
                "/evenements",
                data={"date": _jour, "dossier": str(_dossier)},
            )
        _base = BaseDonnees(self._chemin_base)
        try:
            _identifiant = SuiviRepository(_base).lister()[0].id
        finally:
            _base.fermer()

        # La page de confirmation rappelle la personne et la date.
        _reponse = self._client.get(f"/evenements/{_identifiant}/supprimer")
        self.assertEqual(_reponse.status_code, 200)
        self.assertIn("Alice Martin", _reponse.text)
        self.assertIn("irréversible", _reponse.text)
        self.assertIn("Oui, supprimer", _reponse.text)
        self.assertEqual(self._compter(), 2)

        # La confirmation supprime effectivement l'événement.
        _reponse = self._client.post(f"/evenements/{_identifiant}/supprimer")
        self.assertEqual(_reponse.status_code, 200)
        self.assertEqual(self._compter(), 1)

    def test_confirmation_sans_bouton_pour_le_dernier_evenement(self) -> None:
        """L'unique événement d'un dossier n'est pas supprimable (122).

        Valeur témoin : dossier d'Alice avec un seul événement — la
        confirmation n'offre aucun bouton « Oui, supprimer » et
        explique la règle.
        """
        _identifiant, _dossier_id = self._evenement_attache()
        _reponse = self._client.get(f"/evenements/{_identifiant}/supprimer")
        self.assertEqual(_reponse.status_code, 200)
        self.assertNotIn("Oui, supprimer", _reponse.text)
        self.assertIn(
            "Un dossier doit toujours conserver au moins un événement",
            _reponse.text,
        )
        self.assertIn(
            f'<a class="discret" href="/dossier/{_dossier_id}">',
            _reponse.text,
        )

    def test_post_refuse_pour_le_dernier_evenement(self) -> None:
        """Le POST forgé sur l'unique événement est refusé (122).

        Valeur témoin : dossier d'Alice avec un seul événement —
        l'événement existe toujours et l'écran du dossier affiche le
        bandeau d'erreur.
        """
        _identifiant, _dossier_id = self._evenement_attache()
        _reponse = self._client.post(f"/evenements/{_identifiant}/supprimer")
        self.assertEqual(_reponse.status_code, 200)
        self.assertIn(f"/dossier/{_dossier_id}", str(_reponse.url))
        self.assertIn("bandeau-erreur", _reponse.text)
        self.assertIn(
            "Un dossier doit toujours contenir au moins un événement",
            _reponse.text,
        )
        self.assertEqual(self._compter(), 1)

    def test_suppression_evenement_sans_dossier_possible(self) -> None:
        """Un événement sans dossier reste supprimable (122)."""
        _identifiant = self._creer_evenement_orphelin("Alice Martin")
        _reponse = self._client.get(f"/evenements/{_identifiant}/supprimer")
        self.assertIn("Oui, supprimer", _reponse.text)
        _reponse = self._client.post(f"/evenements/{_identifiant}/supprimer")
        self.assertEqual(_reponse.status_code, 200)
        self.assertEqual(self._compter(), 0)

    def test_refus_suppression_ramene_au_dossier(self) -> None:
        """« Non » en confirmation ramène aux événements du dossier (108).

        Valeur témoin : événement rattaché au dossier 1 via l'action
        « Demande », avec un second événement dans le dossier pour que
        la suppression reste proposée (122) — le lien de refus vise
        ``/dossier/1``, pas « / ».
        """
        _identifiant, _dossier_id = self._evenement_attache()
        self._client.post(
            "/evenements",
            data={"date": "2025-01-20", "dossier": str(_dossier_id)},
        )
        _reponse = self._client.get(f"/evenements/{_identifiant}/supprimer")
        self.assertEqual(_reponse.status_code, 200)
        self.assertIn(
            f'<a class="discret" href="/dossier/{_dossier_id}">'
            "Non, revenir aux événements du dossier</a>",
            _reponse.text,
        )

    def test_refus_suppression_sans_dossier_repli_liste(self) -> None:
        """Événement détaché : le refus reste sur la liste des dossiers.

        Valeur témoin : événement sans dossier (action « Relance ») —
        le lien de refus vise « / ».
        """
        _identifiant = self._creer_evenement_orphelin("Alice Martin")
        _reponse = self._client.get(f"/evenements/{_identifiant}/supprimer")
        self.assertEqual(_reponse.status_code, 200)
        self.assertIn(
            '<a class="discret" href="/">Non, revenir à la saisie</a>',
            _reponse.text,
        )
        self.assertNotIn("revenir aux événements du dossier", _reponse.text)

    def test_ecriture_interdite_depuis_un_autre_site(self) -> None:
        """Une requête POST avec une origine externe est refusée (403)."""
        _reponse = self._client.post(
            "/evenements",
            data={"date": "2025-01-14", "personne": "Alice Martin"},
            headers={"origin": "http://exemple-mechant.fr", "host": "testserver"},
        )
        self.assertEqual(_reponse.status_code, 403)
        self.assertEqual(self._compter(), 0)

    def test_rafraichissement_ne_double_pas(self) -> None:
        """Recharger la page après enregistrement n'ajoute rien."""
        _dossier = creer_dossier(self._chemin_base)
        for _ in range(2):
            self._client.post(
                "/evenements",
                data={"date": "2025-01-14", "dossier": str(_dossier)},
            )
        # Deux soumissions explicites = deux événements, c'est voulu.
        self.assertEqual(self._compter(), 2)
        # Mais un simple GET de l'écran du dossier n'écrit rien.
        self._client.get(f"/dossier/{_dossier}?enregistre=1")
        self.assertEqual(self._compter(), 2)

    def test_evenements_recents_affiches(self) -> None:
        """Les dossiers enregistrés apparaissent dans la liste (R7)."""
        _dossier = creer_dossier(self._chemin_base)
        self._client.post(
            "/evenements",
            data={"date": "2025-01-14", "dossier": str(_dossier),
                  "action_public": "Demande"},
        )
        _reponse = self._client.get("/")
        self.assertIn("Alice Martin", _reponse.text)
        self.assertIn("14/01/2025", _reponse.text)

    def test_commentaire_complet_dans_liste(self) -> None:
        """Un commentaire long figure en entier dans l'écran du dossier."""
        _commentaire_long = (
            "Premier contact par Instagram, la personne souhaite un devis "
            "pour un mariage en juin 2025 avec une cinquantaine d invites, "
            "budget serre, a suivre rapidement."
        )
        _dossier = creer_dossier(self._chemin_base)
        self._client.post(
            "/evenements",
            data={"date": "2025-01-14", "dossier": str(_dossier),
                  "action_public": "Demande",
                  "commentaire": _commentaire_long},
        )
        _reponse = self._client.get(f"/dossier/{_dossier}")
        self.assertIn(_commentaire_long, _reponse.text)

    def test_commentaire_title(self) -> None:
        """La cellule commentaire a un attribut title avec le commentaire complet."""
        _commentaire = "Rendez-vous confirmé pour le 15 mars à 14h au studio."
        _dossier = creer_dossier(self._chemin_base, "Bob Dupont")
        self._client.post(
            "/evenements",
            data={"date": "2025-01-14", "dossier": str(_dossier),
                  "action_public": "Demande",
                  "commentaire": _commentaire},
        )
        _reponse = self._client.get(f"/dossier/{_dossier}")
        self.assertIn(f'title="{_commentaire}"', _reponse.text)

    def test_commentaire_sans_title_si_vide(self) -> None:
        """Pas d'attribut title quand le commentaire est vide."""
        _dossier = creer_dossier(self._chemin_base, "Chloé Bernard")
        self._client.post(
            "/evenements",
            data={"date": "2025-01-14", "dossier": str(_dossier),
                  "action_public": "Demande", "commentaire": ""},
        )
        _reponse = self._client.get(f"/dossier/{_dossier}")
        self.assertNotIn('class="commentaire" title=', _reponse.text)

    def test_commentaire_css_sans_troncature(self) -> None:
        """Le CSS du tableau garantit le retour à la ligne sans troncature."""
        _reponse = self._client.get("/")
        self.assertIn("max-width: 22rem", _reponse.text)
        self.assertIn("overflow-wrap: break-word", _reponse.text)

    def test_action_inconnue_refusee(self) -> None:
        """Une action absente du référentiel est refusée, rien n'est enregistré."""
        _dossier = creer_dossier(self._chemin_base)
        _reponse = self._client.post(
            "/evenements",
            data={
                "date": "2025-01-14",
                "dossier": str(_dossier),
                "action_public": "rdv programmé 20/02",
            },
        )
        self.assertEqual(_reponse.status_code, 400)
        self.assertIn("ne figure pas dans la liste des actions", _reponse.text)
        self.assertEqual(self._compter(), 0)
        # Aucune valeur n'a été créée dans le référentiel.
        _base = BaseDonnees(self._chemin_base)
        try:
            self.assertNotIn(
                "rdv programmé 20/02",
                ReferentielRepository(_base).lister("action_contact"),
            )
        finally:
            _base.fermer()

    def test_action_connue_acceptee(self) -> None:
        """Une action active du référentiel est acceptée normalement."""
        _dossier = creer_dossier(self._chemin_base)
        _reponse = self._client.post(
            "/evenements",
            data={
                "date": "2025-01-14",
                "dossier": str(_dossier),
                "action_public": "Demande",
            },
        )
        self.assertEqual(_reponse.status_code, 200)
        self.assertEqual(self._compter(), 1)

    def test_action_retiree_refusee(self) -> None:
        """Une action retirée (actif=0) est refusée comme inconnue."""
        # Retirer « Paiement » via l'écran Listes.
        self._client.post(
            "/listes/retirer",
            data={"table": "action_photographe", "ancienne": "Paiement"},
        )
        _dossier = creer_dossier(self._chemin_base)
        _reponse = self._client.post(
            "/evenements",
            data={
                "date": "2025-01-14",
                "dossier": str(_dossier),
                "action_photographe": "Paiement",
            },
        )
        self.assertEqual(_reponse.status_code, 400)
        self.assertIn("ne figure pas dans la liste des actions", _reponse.text)
        self.assertEqual(self._compter(), 0)

    def test_modification_action_inconnue_refusee(self) -> None:
        """La modification avec une action inconnue est refusée (400)."""
        _identifiant, _ = self._evenement_attache()
        _reponse = self._client.post(
            f"/evenements/{_identifiant}/modifier",
            data={
                "date": "2025-01-14",
                "action_public": "Ghost",
            },
        )
        self.assertEqual(_reponse.status_code, 400)
        self.assertIn("ne figure pas dans la liste des actions", _reponse.text)

    def test_valeurs_par_defaut_ajout_evenement(self) -> None:
        """Les listes de parcours démarrent « non définies » (165).

        Un événement antérieur renseigné n'est plus repris : canal,
        provenance et canal de réponse démarrent sur leurs valeurs
        obligatoires, comme pour le premier événement d'un dossier.
        La prestation ne se pré-remplit pas : le champ a disparu du
        formulaire, la prestation est portée par le dossier.
        """
        _dossier = creer_dossier(
            self._chemin_base, "Alice Martin", "Mariage", "Famille"
        )
        self._client.post(
            "/evenements",
            data={
                "date": "2025-01-14",
                "dossier": str(_dossier),
                "canal": "mail",
                "provenance": "Google",
                "canal2": "téléphone",
                "action_public": "Demande",
            },
        )
        _reponse = self._client.get(f"/evenements/nouveau?dossier={_dossier}")
        self.assertEqual(_reponse.status_code, 200)
        # Plus de champ statut ni prestation dans le formulaire (98, 111).
        self.assertNotIn('id="statut_contact"', _reponse.text)
        self.assertNotIn('name="prestation"', _reponse.text)
        # Les valeurs du dernier événement ne sont pas reprises (165).
        self.assertNotRegex(
            _reponse.text, r'<option value="mail" selected>'
        )
        self.assertNotRegex(
            _reponse.text, r'<option value="Google" selected>'
        )
        self.assertNotRegex(
            _reponse.text, r'<option value="téléphone" selected>'
        )
        # Les valeurs obligatoires « non définies » sont sélectionnées.
        self.assertRegex(
            _reponse.text,
            r'<option value="canal non défini" selected>',
        )
        self.assertRegex(
            _reponse.text,
            r'<option value="provenance non définie" selected>',
        )
        # La personne ne s'affiche pas : elle est portée par le dossier.
        self.assertNotIn('name="personne"', _reponse.text)

    def test_pre_remplissage_dossier_sans_evenement(self) -> None:
        """Un dossier sans événement antérieur : formulaire vierge."""
        _dossier = creer_dossier(self._chemin_base, "Alice Martin")
        _reponse = self._client.get(f"/evenements/nouveau?dossier={_dossier}")
        self.assertEqual(_reponse.status_code, 200)
        # Aucune valeur de parcours sélectionnée (option vide « — »).
        self.assertNotRegex(
            _reponse.text,
            r'<option value="prospect" selected>',
        )
        self.assertNotRegex(
            _reponse.text,
            r'<option value="mail" selected>',
        )

    def test_evenement_ne_cree_ni_ne_reutilise_personne(self) -> None:
        """Le formulaire d'événement ne touche pas à la table personne (111).

        L'anti-doublon et la création de personne relèvent des
        formulaires de dossier (« + Dossier », modification).
        """
        _dossier = creer_dossier(self._chemin_base, "Justine Têtu")
        self._client.post(
            "/evenements",
            data={"date": "2025-01-14", "dossier": str(_dossier),
                  "action_public": "Demande"},
        )
        _base = BaseDonnees(self._chemin_base)
        try:
            self.assertEqual(
                PersonneRepository(_base).lister(), ["Justine Têtu"]
            )
            self.assertEqual(SuiviRepository(_base).compter(), 1)
        finally:
            _base.fermer()


class TestListeDossiers(unittest.TestCase):
    """Tests du groupement, des filtres et de la pagination (R2-R7)."""

    def setUp(self) -> None:
        """Prépare une base avec trois dossiers sur des dates distinctes."""
        self._dossier = tempfile.TemporaryDirectory()
        self._chemin_base = Path(self._dossier.name) / "test.sqlite3"
        _base = BaseDonnees(self._chemin_base)
        try:
            _referentiels = ReferentielRepository(_base)
            for _table, _valeurs in REFERENTIELS_TEST.items():
                for _valeur in _valeurs:
                    _referentiels.obtenir_ou_creer(_table, _valeur)
            _base.valider()
        finally:
            _base.fermer()
        self._application = ApplicationWeb(self._chemin_base)
        self._client = TestClient(self._application.application)
        # Trois dossiers sur des dates distinctes (111 : le dossier
        # porte la personne et la prestation, l'événement le parcours).
        for _personne, _prestation, _detail, _date in (
            ("Alice Martin", "Mariage", "Famille", "2025-01-14"),
            ("Bob Dupont", "Séances", None, "2025-03-02"),
            ("Chloé Bernard", "Mariage", None, "2025-02-10"),
        ):
            _dossier_id = creer_dossier(
                self._chemin_base, _personne, _prestation, _detail, _date
            )
            self._client.post(
                "/evenements",
                data={"date": _date, "dossier": str(_dossier_id),
                      "action_public": "Demande"},
            )
        # Statuts stockés sur les personnes (98) : Alice prospect,
        # Bob client (définitif), Chloé prospect.
        _base = BaseDonnees(self._chemin_base)
        try:
            _personnes = PersonneRepository(_base)
            for _nom, _statut in (
                ("Alice Martin", "prospect"),
                ("Bob Dupont", "client"),
                ("Chloé Bernard", "prospect"),
            ):
                _pid = _personnes.trouver_par_nom(_nom)
                assert _pid is not None
                _personnes.definir_statut(_pid, _statut)
            _base.valider()
        finally:
            _base.fermer()

    def tearDown(self) -> None:
        """Supprime le dossier temporaire."""
        self._dossier.cleanup()

    def test_groupement_par_date_decroissante(self) -> None:
        """Les groupes de dates apparaissent du plus récent au plus ancien.

        Valeurs témoins : dossiers du 02/03, 10/02 et 14/01/2025 → les
        en-têtes de date (format français) se suivent dans cet ordre (R7).
        """
        _reponse = self._client.get("/")
        self.assertEqual(_reponse.status_code, 200)
        self.assertLess(
            _reponse.text.index("02/03/2025"),
            _reponse.text.index("10/02/2025"),
        )
        self.assertLess(
            _reponse.text.index("10/02/2025"),
            _reponse.text.index("14/01/2025"),
        )
        # Chaque date est suivie d'une ligne horizontale puis des cartes.
        self.assertIn('class="separation-dates"', _reponse.text)
        self.assertIn('class="grille-dossiers"', _reponse.text)

    def test_carte_complete_et_cliquable(self) -> None:
        """La carte porte personne, statut, prestation, état (R7)."""
        _reponse = self._client.get("/")
        self.assertIn("Alice Martin", _reponse.text)
        self.assertIn("prospect", _reponse.text)
        self.assertIn("Mariage — Famille", _reponse.text)
        self.assertIn("Demande", _reponse.text)
        self.assertIn('href="/dossier/1"', _reponse.text)

    def test_carte_porte_etiquette_du_type_de_personne(self) -> None:
        """Le statut de la personne s'affiche en étiquette colorée (R7).

        Valeurs témoins : Alice Martin est « prospect » (étiquette jaune
        ``badge-prospect``), Bob Dupont « client » (étiquette verte
        ``badge-client``).
        """
        _reponse = self._client.get("/")
        self.assertIn('class="badge badge-prospect">prospect<',
                      _reponse.text)
        self.assertIn('class="badge badge-client">client<',
                      _reponse.text)

    def test_etiquettes_apres_renommage_des_statuts(self) -> None:
        """Les badges suivent le rôle canonique après renommage (117).

        Valeur témoin : « prospect » renommé « lead » ; l'étiquette
        garde le jaune du rôle « prospect » tout en affichant le
        nouveau nom.
        """
        self._client.post(
            "/listes/renommer",
            data={
                "table": "statut_contact",
                "ancienne": "prospect",
                "nouvelle": "lead",
            },
        )
        _reponse = self._client.get("/")
        self.assertIn('class="badge badge-prospect">lead<',
                      _reponse.text)

    def test_carte_statut_inconnu_etiquette_neutre(self) -> None:
        """Un dossier sans statut dérivé affiche une étiquette neutre."""
        _dossier_id = creer_dossier(
            self._chemin_base, "Dave Sansstatut", "Mariage",
            _date_ouverture="2025-04-01",
        )
        self._client.post(
            "/evenements",
            data={"date": "2025-04-01", "dossier": str(_dossier_id),
                  "action_public": "Demande"},
        )
        _reponse = self._client.get("/")
        self.assertIn('class="badge">statut inconnu<', _reponse.text)

    def test_filtre_personne_insensible_a_la_casse(self) -> None:
        """Le filtre Personne ne garde que les dossiers correspondants (R2)."""
        _reponse = self._client.get("/?filtre_personne=alice")
        self.assertIn("Alice Martin", _reponse.text)
        self.assertNotIn("Bob Dupont", _reponse.text)
        self.assertNotIn("Chloé Bernard", _reponse.text)

    def test_filtre_sans_resultat(self) -> None:
        """Un filtre sans correspondance affiche un message explicite."""
        _reponse = self._client.get("/?filtre_personne=inconnu")
        self.assertIn("Aucun dossier ne correspond", _reponse.text)

    def test_filtres_avances_masques_par_defaut(self) -> None:
        """Seuls Personne, Filtrer et Effacer sont visibles (R5)."""
        _reponse = self._client.get("/")
        self.assertIn('placeholder="Personne…"', _reponse.text)
        self.assertIn(">Filtrer</button>", _reponse.text)
        self.assertIn("Effacer les filtres", _reponse.text)
        # La zone des filtres avancés est présente mais masquée.
        self.assertIn('class="filtres-avances cache"', _reponse.text)
        self.assertIn("Filtres avancés", _reponse.text)

    def test_filtres_avances_deplie_avec_parametre(self) -> None:
        """filtres_avances=1 révèle la zone (R6)."""
        _reponse = self._client.get("/?filtres_avances=1")
        self.assertNotIn('class="filtres-avances cache"', _reponse.text)
        self.assertIn('placeholder="Statut…"', _reponse.text)
        self.assertIn('placeholder="Téléphone…"', _reponse.text)
        self.assertIn('placeholder="État (ouvert, Ghost…)"', _reponse.text)

    def test_filtre_avance_actif_deploie_la_zone(self) -> None:
        """Un filtre avancé actif déploie la zone, sans paramètre de
        dépliage : la recherche ne masque pas les filtres (US 102)."""
        _reponse = self._client.get("/?filtre_statut=client")
        self.assertNotIn('class="filtres-avances cache"', _reponse.text)
        # Le filtre actif reste visible, sa valeur conservée.
        self.assertIn('name="filtre_statut"', _reponse.text)
        self.assertIn('value="client"', _reponse.text)

    def test_filtre_base_seul_laisse_zone_repliee(self) -> None:
        """Un filtre de base seul (Personne) laisse la zone repliée
        après « Filtrer » (US 102)."""
        _reponse = self._client.get("/?filtre_personne=alice")
        self.assertIn('class="filtres-avances cache"', _reponse.text)

    def test_filtre_avance_statut(self) -> None:
        """Le filtre avancé Statut s'applique aux dossiers."""
        _reponse = self._client.get(
            "/?filtres_avances=1&filtre_statut=client")
        self.assertIn("Bob Dupont", _reponse.text)
        self.assertNotIn("Alice Martin", _reponse.text)
        self.assertNotIn("Chloé Bernard", _reponse.text)

    def test_filtre_avance_etat_ouvert(self) -> None:
        """Le pseudo-état « ouvert » garde les dossiers non fermés."""
        _reponse = self._client.get(
            "/?filtres_avances=1&filtre_etat=ouvert")
        self.assertIn("Alice Martin", _reponse.text)
        self.assertIn("Bob Dupont", _reponse.text)

    def test_filtre_avance_etat_refus(self) -> None:
        """L'état « Refus » ne garde que les dossiers refusés."""
        self._client.post(
            "/evenements",
            data={"date": "2025-03-03", "personne": "Bob Dupont",
                  "action_public": "Refus", "dossier": "2"},
        )
        _reponse = self._client.get(
            "/?filtres_avances=1&filtre_etat=refus")
        self.assertIn("Bob Dupont", _reponse.text)
        self.assertNotIn("Alice Martin", _reponse.text)


class TestPaginationDossiers(unittest.TestCase):
    """Tests de la pagination par dates de la liste (5 dates par page)."""

    def setUp(self) -> None:
        """Prépare une base avec six dossiers sur des dates distinctes."""
        self._dossier = tempfile.TemporaryDirectory()
        self._chemin_base = Path(self._dossier.name) / "test.sqlite3"
        _base = BaseDonnees(self._chemin_base)
        try:
            _referentiels = ReferentielRepository(_base)
            for _table, _valeurs in REFERENTIELS_TEST.items():
                for _valeur in _valeurs:
                    _referentiels.obtenir_ou_creer(_table, _valeur)
            _base.valider()
        finally:
            _base.fermer()
        self._application = ApplicationWeb(self._chemin_base)
        self._client = TestClient(self._application.application)
        for _jour in range(1, 7):
            _dossier_id = creer_dossier(
                self._chemin_base, f"Personne {_jour}",
                _date_ouverture=f"2025-01-{_jour:02d}",
            )
            self._client.post(
                "/evenements",
                data={
                    "date": f"2025-01-{_jour:02d}",
                    "dossier": str(_dossier_id),
                    "action_public": "Demande",
                },
            )

    def tearDown(self) -> None:
        """Supprime le dossier temporaire."""
        self._dossier.cleanup()

    def _groupes(self, _reponse) -> list[str]:
        """Extrait les dates de groupe affichées dans l'ordre."""
        return re.findall(r'<h3 class="date-groupe">(.*?)</h3>',
                          _reponse.text)

    def test_page_1_affiche_5_dates_et_lien_suivant(self) -> None:
        """La première page affiche 5 dates distinctes (R7)."""
        _reponse = self._client.get("/")
        self.assertEqual(_reponse.status_code, 200)
        self.assertEqual(len(self._groupes(_reponse)), 5)
        self.assertIn('aria-label="Page suivante"', _reponse.text)

    def test_page_2_affiche_la_date_restante(self) -> None:
        """La deuxième page affiche la sixième date."""
        _reponse = self._client.get("/?page=2")
        self.assertEqual(len(self._groupes(_reponse)), 1)
        self.assertIn('aria-label="Page précédente"', _reponse.text)

    def test_page_invalide_retombe_sur_1(self) -> None:
        """Une page illisible ou nulle retombe sur la première ; une
        page au-delà du total est bornée à la dernière."""
        for _page in ("pas-un-nombre", "0"):
            _reponse = self._client.get(f"/?page={_page}")
            self.assertEqual(len(self._groupes(_reponse)), 5)
        _reponse = self._client.get("/?page=99")
        self.assertEqual(len(self._groupes(_reponse)), 1)

    def test_pagination_conserve_les_filtres(self) -> None:
        """Le lien de page suivant conserve le filtre personne actif."""
        _reponse = self._client.get("/?filtre_personne=personne&page=1")
        self.assertIn("filtre_personne=personne", _reponse.text)

    def test_paginateur_duplique_en_haut_et_en_bas(self) -> None:
        """Le paginateur apparaît en haut et en bas, à l'identique (R7).

        Valeur témoin : six dossiers sur six dates distinctes donnent
        deux pages ; chaque barre affiche « Page 1 / 2 » et un seul
        bouton « Page suivante » (ni « précédente » ni « Première »
        en page 1).
        """
        _reponse = self._client.get("/")
        self.assertEqual(_reponse.status_code, 200)
        _navs = re.findall(r'<nav class="pagination"', _reponse.text)
        self.assertEqual(len(_navs), 2)
        self.assertIn('aria-label="Pagination des dossiers — haut"',
                      _reponse.text)
        self.assertIn('aria-label="Pagination des dossiers — bas"',
                      _reponse.text)
        # Le paginateur du haut précède le premier groupe de dates.
        _premier_groupe = _reponse.text.index('<h3 class="date-groupe">')
        self.assertLess(
            _reponse.text.index('Pagination des dossiers — haut'),
            _premier_groupe,
        )
        # Les deux barres portent les mêmes boutons, tous visibles
        # (les boutons sans effet sont grisés et inertes), et le
        # même indicateur.
        self.assertEqual(_reponse.text.count("Page 1 / 2"), 2)
        for _libelle in ("Page suivante", "Dernière page"):
            self.assertEqual(
                _reponse.text.count(f'aria-label="{_libelle}"'), 2)
            self.assertEqual(
                _reponse.text.count(f'title="{_libelle}"'), 2)
        # Boutons inutilisables en page 1 : grisés, inertes, sans href.
        self.assertEqual(_reponse.text.count('aria-disabled="true"'), 4)
        self.assertNotIn('aria-label="Première page"', _reponse.text)
        self.assertNotIn('aria-label="Page précédente"', _reponse.text)
        # Chaque bouton porte une icône SVG décorative (fallback texte).
        self.assertEqual(_reponse.text.count("<svg"), 8)

    def test_liens_premiere_et_derniere_page(self) -> None:
        """Les boutons « Première » et « Dernière » sautent aux bornes.

        Valeur témoin : six dates donnent deux pages. En page 2,
        « Première page » et « Page précédente » sont actifs (×2) ;
        « Page suivante » et « Dernière page » sont grisés et
        inertes (×2, sans href).
        """
        _reponse = self._client.get("/?page=2")
        self.assertEqual(_reponse.status_code, 200)
        self.assertEqual(
            _reponse.text.count('aria-label="Première page"'), 2)
        # Boutons inutilisables en dernière page : inertes, sans href.
        self.assertEqual(_reponse.text.count('aria-disabled="true"'), 4)
        self.assertNotIn('aria-label="Dernière page"', _reponse.text)
        self.assertNotIn('aria-label="Page suivante"', _reponse.text)
        # Le bouton « Première » pointe vers la page 1 en conservant
        # les filtres actifs (valeur témoin : filtre personne + page 2).
        _reponse = self._client.get(
            "/?filtre_personne=personne&page=2"
        )
        self.assertEqual(
            re.findall(
                r'href="([^"]*page=1[^"]*)"[^>]*aria-label="Première page"',
                _reponse.text),
            ["/?filtre_personne=personne&amp;page=1",
             "/?filtre_personne=personne&amp;page=1"],
        )

    def test_liens_premiere_derniere_page_intermediaire(self) -> None:
        """En page intermédiaire, les quatre boutons sont présents.

        Valeur témoin : onze dossiers sur des dates distinctes donnent
        trois pages ; en page 2, chaque barre affiche à la fois
        « Première page » et « Dernière page » (et les adjacentes).
        """
        for _jour in range(7, 12):
            _dossier_id = creer_dossier(
                self._chemin_base, f"Personne {_jour}",
                _date_ouverture=f"2025-01-{_jour:02d}",
            )
            self._client.post(
                "/evenements",
                data={
                    "date": f"2025-01-{_jour:02d}",
                    "dossier": str(_dossier_id),
                    "action_public": "Demande",
                },
            )
        _reponse = self._client.get("/?page=2")
        for _libelle in ("Première page", "Page précédente",
                         "Page suivante", "Dernière page"):
            self.assertEqual(
                _reponse.text.count(f'aria-label="{_libelle}"'), 2)
        # En page intermédiaire, aucun bouton n'est grisé.
        self.assertNotIn('aria-disabled="true"', _reponse.text)
        # Quatre boutons par barre, chacun avec son icône SVG.
        self.assertEqual(_reponse.text.count("<svg"), 8)
        self.assertIn("Page 2 / 3", _reponse.text)

    def test_page_unique_sans_paginateur(self) -> None:
        """Une liste tenant sur une seule page n'affiche aucun paginateur.

        Valeur témoin : le filtre « Personne 1 » ne retient qu'un
        dossier, donc une seule date et une seule page.
        """
        _reponse = self._client.get(
            "/", params={"filtre_personne": "Personne 1"}
        )
        self.assertEqual(_reponse.status_code, 200)
        self.assertNotIn('<nav class="pagination"', _reponse.text)


class TestGestionListes(unittest.TestCase):
    """Tests de la page de gestion des valeurs des listes déroulantes."""

    def setUp(self) -> None:
        """Prépare une base et un événement utilisant la valeur « mail »."""
        self._dossier = tempfile.TemporaryDirectory()
        self._chemin_base = Path(self._dossier.name) / "test.sqlite3"
        _base = BaseDonnees(self._chemin_base)
        try:
            _referentiels = ReferentielRepository(_base)
            for _table, _valeurs in REFERENTIELS_TEST.items():
                for _valeur in _valeurs:
                    _referentiels.obtenir_ou_creer(_table, _valeur)
            _base.valider()
        finally:
            _base.fermer()
        self._application = ApplicationWeb(self._chemin_base)
        self._client = TestClient(self._application.application)
        _dossier_id = creer_dossier(self._chemin_base)
        self._client.post(
            "/evenements",
            data={"date": "2025-01-14", "dossier": str(_dossier_id),
                  "canal": "mail", "action_public": "Demande"},
        )

    def tearDown(self) -> None:
        """Supprime le dossier temporaire."""
        self._dossier.cleanup()

    def test_page_listes(self) -> None:
        """La page affiche chaque liste, ses valeurs et leur utilisation."""
        _reponse = self._client.get("/listes")
        self.assertEqual(_reponse.status_code, 200)
        self.assertIn("Valeurs des listes déroulantes", _reponse.text)
        self.assertIn("Canaux", _reponse.text)
        self.assertIn("mail", _reponse.text)
        self.assertIn("1 événement", _reponse.text)

    def test_ajout_de_valeur(self) -> None:
        """Une valeur ajoutée apparaît dans la liste et le formulaire."""
        _reponse = self._client.post(
            "/listes/ajouter", data={"table": "canal", "valeur": "tiktok"}
        )
        self.assertEqual(_reponse.status_code, 200)
        self.assertIn("ajouté à la liste", _reponse.text)
        _reponse = self._client.get("/listes")
        self.assertIn("tiktok", _reponse.text)
        _dossier_id = creer_dossier(self._chemin_base)
        _reponse = self._client.get(
            f"/evenements/nouveau?dossier={_dossier_id}"
        )
        self.assertIn("tiktok", _reponse.text)

    def test_ajout_de_valeur_vide_refuse(self) -> None:
        """Une valeur vide est refusée avec un message explicite."""
        _reponse = self._client.post(
            "/listes/ajouter", data={"table": "canal", "valeur": "   "}
        )
        self.assertIn("ne peut pas être vide", _reponse.text)

    def test_ajout_de_valeur_existante_signale(self) -> None:
        """Ré-ajouter une valeur existante ne crée pas de doublon."""
        _reponse = self._client.post(
            "/listes/ajouter", data={"table": "canal", "valeur": "mail"}
        )
        self.assertIn("était déjà", _reponse.text)

    def test_renommage_suivi_par_les_evenements(self) -> None:
        """Renommer une valeur met à jour l'affichage des événements."""
        _reponse = self._client.post(
            "/listes/renommer",
            data={"table": "canal", "ancienne": "mail", "nouvelle": "courriel"},
        )
        self.assertIn("renommé en « courriel »", _reponse.text)
        # La liste et l'écran du dossier affichent le nouveau nom.
        self.assertIn("courriel", self._client.get("/listes").text)
        _reponse = self._client.get("/dossier/1")
        self.assertIn("courriel", _reponse.text)
        self.assertNotIn(">mail<", _reponse.text)

    def test_renommage_vers_nom_deja_pris_refuse(self) -> None:
        """Renommer vers une valeur existante est refusé sans changement."""
        _reponse = self._client.post(
            "/listes/renommer",
            data={"table": "canal", "ancienne": "mail", "nouvelle": "instagram"},
        )
        self.assertIn("Impossible de renommer", _reponse.text)
        # L'ancienne valeur est toujours là.
        self.assertIn("mail", self._client.get("/listes").text)

    def test_retrait_de_valeur_utilisee_refuse(self) -> None:
        """Retirer une valeur utilisée est refusé (D75), base inchangée."""
        _reponse = self._client.post(
            "/listes/retirer", data={"table": "canal", "ancienne": "mail"}
        )
        self.assertIn("Impossible de retirer", _reponse.text)
        self.assertIn("1 événement", _reponse.text)
        # La valeur est toujours dans la liste…
        _reponse = self._client.get("/listes")
        self.assertIn(">mail<", _reponse.text)
        # …et l'écran du dossier de l'événement la conserve.
        _reponse = self._client.get("/dossier/1")
        self.assertIn("Alice Martin", _reponse.text)
        self.assertIn("mail", _reponse.text)

    def test_retrait_de_valeur_non_utilisee(self) -> None:
        """Retirer une valeur sans événement la retire de la liste."""
        self._client.post(
            "/listes/ajouter", data={"table": "canal", "valeur": "tiktok"}
        )
        _reponse = self._client.post(
            "/listes/retirer", data={"table": "canal", "ancienne": "tiktok"}
        )
        self.assertIn("retiré de la liste", _reponse.text)
        self.assertNotIn(">tiktok<", self._client.get("/listes").text)

    def test_bouton_retirer_desactive_si_utilisee(self) -> None:
        """Le bouton Retirer d'une valeur utilisée est désactivé (D75)."""
        _reponse = self._client.get("/listes")
        self.assertIn("disabled", _reponse.text)
        self.assertIn("retrait impossible", _reponse.text)

    def test_retrait_valeur_obligatoire_refuse(self) -> None:
        """Retirer une valeur obligatoire est refusé, base inchangée (117).

        Valeur témoin : « canal non défini » n'est utilisé par aucun
        événement ; le retrait est néanmoins refusé avec le message
        dédié et la valeur reste dans la liste.
        """
        _reponse = self._client.post(
            "/listes/retirer",
            data={"table": "canal", "ancienne": "canal non défini"},
        )
        self.assertIn(
            "valeur obligatoire pour le fonctionnement", _reponse.text
        )
        # La valeur est toujours dans la liste (champ du formulaire de
        # retrait, distinguant « canal non défini » de « prestation non
        # définie »).
        self.assertIn(
            'value="canal non défini"',
            self._client.get("/listes").text,
        )

    def test_bouton_retirer_desactive_si_obligatoire(self) -> None:
        """Le bouton Retirer d'une valeur obligatoire est désactivé (117)."""
        _reponse = self._client.get("/listes")
        self.assertIn("badge-obligatoire", _reponse.text)
        self.assertIn(
            "Valeur obligatoire pour le fonctionnement", _reponse.text
        )

    def test_rajout_reactive_une_valeur_retiree(self) -> None:
        """Ré-ajouter une valeur retirée la remet dans la liste."""
        self._client.post(
            "/listes/ajouter", data={"table": "canal", "valeur": "tiktok"}
        )
        self._client.post(
            "/listes/retirer", data={"table": "canal", "ancienne": "tiktok"}
        )
        _reponse = self._client.post(
            "/listes/ajouter", data={"table": "canal", "valeur": "tiktok"}
        )
        self.assertIn("ajouté à la liste", _reponse.text)
        self.assertIn("tiktok", self._client.get("/listes").text)

    def test_liste_inconnue_refusee(self) -> None:
        """Une table hors référentiels est refusée avec un message clair."""
        _reponse = self._client.post(
            "/listes/ajouter", data={"table": "pirate", "valeur": "x"}
        )
        self.assertIn("Liste inconnue", _reponse.text)

    def test_section_prestations_en_colonnes(self) -> None:
        """La page Listes montre une section Prestations en colonnes (125).

        Une ligne par prestation : colonnes Nom, Détails (« non défini »
        si absent) et Utilisée par ; plus de listes « Noms de
        prestation » ni « Détails de prestation ».
        """
        self._client.post(
            "/dossier",
            data={
                "personne": "Bob Dupont",
                "telephone[]": ["06 33 33 33 33"],
                "prestation": "Séances — Portrait",
                "date": "2025-02-01",
                "action_public": "Demande",
            },
        )
        _reponse = self._client.get("/listes")
        self.assertEqual(_reponse.status_code, 200)
        self.assertIn("Prestations", _reponse.text)
        self.assertIn("<th scope=\"col\">Nom</th>", _reponse.text)
        self.assertIn("<th scope=\"col\">Détails</th>", _reponse.text)
        self.assertIn("Séances", _reponse.text)
        self.assertIn("Portrait", _reponse.text)
        # « Mariage » n'a pas de détail : la colonne affiche
        # « non défini » (125).
        self.assertRegex(
            _reponse.text, r"Mariage</td>\s*<td>non défini</td>"
        )
        self.assertNotIn("Noms de prestation", _reponse.text)
        self.assertNotIn("Détails de prestation", _reponse.text)
        self.assertNotIn("Prestations (nom — détail)", _reponse.text)
        # La prestation utilisée est protégée : Retirer désactivé.
        self.assertGreaterEqual(_reponse.text.count("disabled"), 1)
        # L'icône ✏️ est un lien vers l'écran de correction, à côté du
        # bouton « Retirer » ; aucune zone dépliée n'existe (125).
        self.assertIn('class="modifier-prestation"', _reponse.text)
        self.assertIn(
            "/listes/prestation/modifier?nom=", _reponse.text
        )
        self.assertNotIn("<details", _reponse.text)

    def test_ecran_correction_prestation(self) -> None:
        """L'icône ✏️ ouvre un écran de correction dédié (125).

        Le formulaire pré-remplit le nom et le détail de la prestation
        sélectionnée et poste vers la route de renommage.
        """
        self._client.post(
            "/listes/ajouter",
            data={"table": "prestation", "valeur": "Séance",
                  "detail": "Grossesse"},
        )
        _reponse = self._client.get(
            "/listes/prestation/modifier",
            params={"nom": "Séance", "detail": "Grossesse"},
        )
        self.assertEqual(_reponse.status_code, 200)
        self.assertIn("Modifier une prestation", _reponse.text)
        self.assertIn('action="/listes/renommer"', _reponse.text)
        self.assertIn('name="ancienne" value="Séance"', _reponse.text)
        self.assertIn('name="nouvelle"', _reponse.text)
        self.assertIn('value="Séance"', _reponse.text)
        self.assertIn('name="nouveau_detail"', _reponse.text)
        self.assertIn('value="Grossesse"', _reponse.text)
        self.assertIn('href="/listes">Fermer', _reponse.text)

    def test_ecran_correction_prestation_sans_detail(self) -> None:
        """L'écran propose « non défini » pour une prestation sans détail."""
        _reponse = self._client.get(
            "/listes/prestation/modifier",
            params={"nom": "Mariage", "detail": ""},
        )
        self.assertEqual(_reponse.status_code, 200)
        self.assertIn('name="nouveau_detail"', _reponse.text)
        self.assertIn('value="non défini"', _reponse.text)

    def test_ecran_correction_prestation_inconnue(self) -> None:
        """Une prestation inconnue donne 404 (125)."""
        _reponse = self._client.get(
            "/listes/prestation/modifier",
            params={"nom": "Inconnu", "detail": ""},
        )
        self.assertEqual(_reponse.status_code, 404)

    def test_ajout_prestation_en_deux_champs(self) -> None:
        """L'ajout d'une prestation se fait en deux champs (125)."""
        _reponse = self._client.post(
            "/listes/ajouter",
            data={"table": "prestation", "valeur": "Séance",
                  "detail": "Grossesse"},
        )
        self.assertIn(
            "« Séance — Grossesse » ajouté à la liste prestation",
            _reponse.text,
        )
        _reponse = self._client.get("/listes")
        self.assertIn("Séance", _reponse.text)
        self.assertIn("Grossesse", _reponse.text)

    def test_ajout_prestation_sans_detail(self) -> None:
        """Un ajout sans détail crée la prestation sans détail (125)."""
        _reponse = self._client.post(
            "/listes/ajouter",
            data={"table": "prestation", "valeur": "Carte cadeau"},
        )
        self.assertIn(
            "« Carte cadeau » ajouté à la liste prestation", _reponse.text
        )
        _reponse = self._client.get("/listes")
        self.assertRegex(
            _reponse.text, r"Carte cadeau</td>\s*<td>non défini</td>"
        )

    def test_ajout_prestation_nom_vide_refuse(self) -> None:
        """Un ajout de prestation sans nom est refusé (125)."""
        _reponse = self._client.post(
            "/listes/ajouter",
            data={"table": "prestation", "valeur": "  ",
                  "detail": "Famille"},
        )
        self.assertIn("ne peut pas être vide", _reponse.text)
        self.assertNotIn(
            ">Famille<", self._client.get("/listes").text
        )

    def test_ajout_prestation_separateur_refuse(self) -> None:
        """Le séparateur « — » est refusé dans les champs (125)."""
        _reponse = self._client.post(
            "/listes/ajouter",
            data={"table": "prestation", "valeur": "Séance — Famille"},
        )
        self.assertIn("ne peuvent pas contenir le séparateur", _reponse.text)

    def test_correction_prestation_depuis_listes(self) -> None:
        """La correction (✏️) porte sur le nom et le détail (125)."""
        self._client.post(
            "/listes/ajouter",
            data={"table": "prestation", "valeur": "Séance",
                  "detail": "Grossesse"},
        )
        _reponse = self._client.post(
            "/listes/renommer",
            data={"table": "prestation", "ancienne": "Séance",
                  "ancien_detail": "Grossesse", "nouvelle": "Shooting",
                  "nouveau_detail": ""},
        )
        self.assertIn(
            "« Séance — Grossesse » renommé en « Shooting »", _reponse.text
        )
        _reponse = self._client.get("/listes")
        self.assertIn("Shooting", _reponse.text)
        self.assertNotIn(">Séance<", _reponse.text)

    def test_correction_vers_non_defini(self) -> None:
        """Corriger le détail en « non défini » supprime le détail (125)."""
        self._client.post(
            "/listes/ajouter",
            data={"table": "prestation", "valeur": "Séance",
                  "detail": "Château"},
        )
        _reponse = self._client.post(
            "/listes/renommer",
            data={"table": "prestation", "ancienne": "Séance",
                  "ancien_detail": "Château", "nouvelle": "Séance",
                  "nouveau_detail": "non défini"},
        )
        self.assertIn(
            "« Séance — Château » renommé en « Séance »", _reponse.text
        )
        _reponse = self._client.get("/listes")
        self.assertRegex(
            _reponse.text, r"Séance</td>\s*<td>non défini</td>"
        )

    def test_correction_vers_cible_existante_fusionne(self) -> None:
        """Corriger vers une prestation existante fusionne (133)."""
        self._client.post(
            "/listes/ajouter",
            data={"table": "prestation", "valeur": "Séance",
                  "detail": "Famille"},
        )
        self._client.post(
            "/listes/ajouter",
            data={"table": "prestation", "valeur": "Mariage",
                  "detail": "Famille"},
        )
        _reponse = self._client.post(
            "/listes/renommer",
            data={"table": "prestation", "ancienne": "Séance",
                  "ancien_detail": "Famille", "nouvelle": "Mariage",
                  "nouveau_detail": "Famille"},
        )
        self.assertIn(
            "« Séance — Famille » renommé en « Mariage — Famille »",
            _reponse.text,
        )
        _reponse = self._client.get("/listes")
        self.assertNotIn(">Séance<", _reponse.text)
        self.assertIn("Mariage — Famille", _reponse.text)

    def test_correction_detail_vide_fusionne_vers_couple_retire(self) -> None:
        """Vider le détail fusionne dans le couple sans détail (133).

        Valeur témoin : (« EVJF », « - ») active et (« EVJF », sans
        détail) retirée — la correction avec zone « Détail » vide
        fusionne : la cible est réactivée, le tiret disparaît.
        """
        self._client.post(
            "/listes/ajouter",
            data={"table": "prestation", "valeur": "EVJF",
                  "detail": "-"},
        )
        self._client.post(
            "/listes/ajouter",
            data={"table": "prestation", "valeur": "EVJF", "detail": ""},
        )
        self._client.post(
            "/listes/retirer",
            data={"table": "prestation", "ancienne": "EVJF",
                  "detail": ""},
        )
        _reponse = self._client.post(
            "/listes/renommer",
            data={"table": "prestation", "ancienne": "EVJF",
                  "ancien_detail": "-", "nouvelle": "EVJF",
                  "nouveau_detail": ""},
        )
        self.assertIn(
            "« EVJF — - » renommé en « EVJF »", _reponse.text
        )
        _reponse = self._client.get("/listes")
        self.assertRegex(
            _reponse.text, r"EVJF</td>\s*<td>non défini</td>"
        )

    def test_retrait_prestation_utilisee_refuse(self) -> None:
        """Retirer une prestation utilisée est refusé (125)."""
        self._client.post(
            "/dossier",
            data={
                "personne": "Bob Dupont",
                "telephone[]": ["06 33 33 33 33"],
                "prestation": "Séances — Portrait",
                "date": "2025-02-01",
                "action_public": "Demande",
            },
        )
        _reponse = self._client.post(
            "/listes/retirer",
            data={"table": "prestation", "ancienne": "Séances",
                  "detail": "Portrait"},
        )
        self.assertIn(
            "Impossible de retirer « Séances — Portrait »", _reponse.text
        )
        self.assertIn("Portrait", self._client.get("/listes").text)

    def test_retrait_prestation_inutilisee(self) -> None:
        """Retirer une prestation inutilisée la retire de la liste (125)."""
        self._client.post(
            "/listes/ajouter",
            data={"table": "prestation", "valeur": "Séance",
                  "detail": "Grossesse"},
        )
        _reponse = self._client.post(
            "/listes/retirer",
            data={"table": "prestation", "ancienne": "Séance",
                  "detail": "Grossesse"},
        )
        self.assertIn(
            "« Séance — Grossesse » retiré de la liste prestation",
            _reponse.text,
        )
        self.assertNotIn(
            ">Grossesse<", self._client.get("/listes").text
        )

    def test_retrait_prestation_obligatoire_refuse(self) -> None:
        """Retirer « prestation non définie » est refusé (125, forgée comprise)."""
        _reponse = self._client.post(
            "/listes/retirer",
            data={"table": "prestation",
                  "ancienne": "prestation non définie",
                  "detail": ""},
        )
        self.assertIn(
            "valeur obligatoire pour le fonctionnement", _reponse.text
        )
        _reponse = self._client.get("/listes")
        self.assertIn("prestation non définie", _reponse.text)

    def test_ecriture_listes_interdite_depuis_un_autre_site(self) -> None:
        """Une requête POST avec une origine externe est refusée (403)."""
        _reponse = self._client.post(
            "/listes/ajouter",
            data={"table": "canal", "valeur": "tiktok"},
            headers={"origin": "http://exemple-mechant.fr", "host": "testserver"},
        )
        self.assertEqual(_reponse.status_code, 403)


class TestPageKpiGhosting(unittest.TestCase):
    """Tests de la page KPI pour l'indicateur Taux de ghosting.

    Le tableau des indicateurs à 2 dimensions est généré en JavaScript :
    la page doit donc définir ``isRatio`` avant son utilisation dans
    ``formatValue`` (régression : le tableau restait vide, seul le
    graphique était alimenté).
    """

    def setUp(self) -> None:
        """Prépare une base temporaire avec des demandes et réponses."""
        self._dossier = tempfile.TemporaryDirectory()
        self._chemin_base = Path(self._dossier.name) / "test.sqlite3"
        _base = BaseDonnees(self._chemin_base)
        try:
            _referentiels = ReferentielRepository(_base)
            for _table, _valeurs in REFERENTIELS_TEST.items():
                for _valeur in _valeurs:
                    _referentiels.obtenir_ou_creer(_table, _valeur)
            _suivi = SuiviRepository(_base)
            # Décembre 2025 : 1 demande, 1 réponse -> taux 0 %
            _suivi.ajouter(EvenementSuivi(
                date=date(2025, 12, 3), personne="Chloe",
                action_public="Demande", canal="mail",
            ))
            _suivi.ajouter(EvenementSuivi(
                date=date(2025, 12, 20), personne="Chloe",
                action_public="Réponse", canal="mail",
            ))
            # Janvier 2026 : 2 demandes, 1 réponse -> taux 50 %
            _suivi.ajouter(EvenementSuivi(
                date=date(2026, 1, 5), personne="Alice",
                action_public="Demande", canal="mail",
            ))
            _suivi.ajouter(EvenementSuivi(
                date=date(2026, 1, 10), personne="Bob",
                action_public="Demande", canal="instagram",
            ))
            _suivi.ajouter(EvenementSuivi(
                date=date(2026, 1, 12), personne="Alice",
                action_public="Réponse", canal="mail",
            ))
            # Février 2026 : 1 demande, 1 réponse -> taux 0 %
            _suivi.ajouter(EvenementSuivi(
                date=date(2026, 2, 2), personne="David",
                action_public="Demande", canal="téléphone",
            ))
            _suivi.ajouter(EvenementSuivi(
                date=date(2026, 2, 9), personne="David",
                action_public="Réponse", canal="téléphone",
            ))
            _base.valider()
        finally:
            _base.fermer()
        self._application = ApplicationWeb(self._chemin_base)
        self._client = TestClient(self._application.application)

    def tearDown(self) -> None:
        """Supprime le dossier temporaire."""
        self._dossier.cleanup()

    def test_tableau_ghosting_alimente_par_js(self) -> None:
        """Le bloc JS du tableau dépliable définit isRatio et les données.

        Avant la correction, ``formatValue`` levait une ReferenceError
        (isRatio non défini) : le tableau restait vide.
        """
        _reponse = self._client.get(
            "/kpi?indicateur=TauxGhosting&annee_debut=2026&mois_debut=1"
            "&annee_fin=2026&mois_fin=12"
        )
        self.assertEqual(_reponse.status_code, 200)
        # Le tableau dépliable est bien le mode d'affichage (2 dimensions).
        self.assertIn('id="corps-tableau"', _reponse.text)
        # isRatio est déclaré avant d'être utilisé par formatValue.
        self.assertIn("const isRatio = 1;", _reponse.text)
        # Les données du tableau JS contiennent le mois de janvier 2026.
        self.assertRegex(_reponse.text, r'dimensions:\s*\[2026, 1\]')
        self.assertIn("valeur: 0.5", _reponse.text)

    def test_tableau_autre_indicateur_2d_definit_isratio_a_zero(self) -> None:
        """Pour un indicateur à 2 dimensions non ratio, isRatio vaut 0."""
        _reponse = self._client.get(
            "/kpi?indicateur=RdvParCanal&annee_debut=2026&mois_debut=1"
            "&annee_fin=2026&mois_fin=12"
        )
        self.assertEqual(_reponse.status_code, 200)
        self.assertIn('id="corps-tableau"', _reponse.text)
        self.assertIn("const isRatio = 0;", _reponse.text)

    def test_detail_demandes_reponses_serialise(self) -> None:
        """Le détail demandes/réponses par mois est transmis au JS du tableau.

        Valeurs témoins : 2025/12 = 1 demande 1 réponse (taux 0 %) ;
        2026/1 = 2 demandes 1 réponse (taux 50 %) ; 2026/2 = 1 demande
        1 réponse (taux 0 %). Agrégat 2026 attendu : (3-2)/3 = 33,3 %,
        et non la somme des taux 50 % + 0 % = 50 %.
        """
        _reponse = self._client.get(
            "/kpi?indicateur=TauxGhosting&annee_debut=2025&mois_debut=1"
            "&annee_fin=2026&mois_fin=12"
        )
        self.assertEqual(_reponse.status_code, 200)
        self.assertIn('"2025/12"', _reponse.text)
        self.assertRegex(_reponse.text, r"demandes:\s*1,\s*reponses:\s*1")
        self.assertIn('"2026/1"', _reponse.text)
        self.assertRegex(_reponse.text, r"demandes:\s*2,\s*reponses:\s*1")

    def test_tableau_recalcule_le_taux_agrege(self) -> None:
        """Le JS recalcule le taux agrégé depuis demandes/réponses.

        Ne doit plus sommer les taux : la formule (D-R)/D sur les compteurs
        agrégés par préfixe doit être présente dans le bloc du tableau.
        """
        _reponse = self._client.get("/kpi?indicateur=TauxGhosting")
        self.assertEqual(_reponse.status_code, 200)
        self.assertIn("detailAgrege", _reponse.text)
        _formule = (
            "Math.max(0, (_detailAgg.demandes - _detailAgg.reponses)"
            " / _detailAgg.demandes)"
        )
        self.assertIn(_formule, _reponse.text)

    def test_tableau_total_zero_affiche_zero_pas_nan(self) -> None:
        """Un total nul s'affiche 0 % : le `||` sur la valeur est supprimé.

        Avant la correction, `formatValue(node.total || node)` recevait
        l'objet nœud quand le total était 0 et affichait « NaN% » (cas de
        l'année 2025 du jeu de test, taux 0 % sur son seul mois).
        """
        _reponse = self._client.get("/kpi?indicateur=TauxGhosting")
        self.assertEqual(_reponse.status_code, 200)
        self.assertNotIn("node.total || node", _reponse.text)
        self.assertNotIn("total || 0", _reponse.text)

    def test_graphique_ghosting_en_histogramme(self) -> None:
        """Le graphique du taux de ghosting est un histogramme (bar).

        Change 41-tx-ghosting-histogramme : le canvas chartGhosting doit
        être instancié avec type 'bar' et non 'line'.
        """
        _reponse = self._client.get("/kpi?indicateur=TauxGhosting")
        self.assertEqual(_reponse.status_code, 200)
        # Le canvas du graphique ghosting est présent.
        self.assertIn('id="chartGhosting"', _reponse.text)
        # Le graphique est bien un histogramme (bar), pas une courbe (line).
        self.assertIn("type: 'bar'", _reponse.text)
        # Les barres sont en jaune foncé #DAB941 (charte graphique),
        # cohérent avec la page de détail /kpi/TauxGhosting.
        self.assertIn("rgba(218, 185, 65, 0.7)", _reponse.text)
        self.assertIn("rgba(218, 185, 65, 1)", _reponse.text)
        # Non-régression : le graphique de la page de détail combinée
        # (kpi_ghosting.html) n'est pas concerné par ce test.

    def test_graphique_conversion_non_regression(self) -> None:
        """Le graphique d'un autre indicateur n'est pas affecté."""
        _reponse = self._client.get("/kpi?indicateur=TauxConversion")
        self.assertEqual(_reponse.status_code, 200)
        # La page de conversion n'a pas de canvas chartGhosting dédié.
        self.assertNotIn('id="chartGhosting"', _reponse.text)

    def test_libelles_mois_sur_deux_chiffres(self) -> None:
        """Les libellés de mois sont formatés sur 2 chiffres, sans artefact.

        Change 41-tx-ghosting-histogramme : le filtre Jinja2
        ``"%02d"|format(mois)`` remplace la chaîne de ``replace`` en
        cascade qui produisait « 2025/0102 » au lieu de « 2025/12 ».
        Le jeu de test contient décembre 2025 : on vérifie le bon libellé.
        """
        _reponse = self._client.get("/kpi?indicateur=TauxGhosting")
        self.assertEqual(_reponse.status_code, 200)
        # Libellé correct pour décembre 2025 (mois 12, le pire cas de
        # l'ancien replace en cascade qui produisait « 2025/0102 »).
        self.assertIn('"2025/12"', _reponse.text)
        # Aucun artefact de l'ancien replace en cascade.
        self.assertNotIn("2025/0102", _reponse.text)
        self.assertNotIn("2026/010", _reponse.text)
        self.assertNotIn("2026/0101", _reponse.text)


class TestPageKpiConversion(unittest.TestCase):
    """Tests de la page KPI pour l'indicateur Taux de conversion.

    Le taux agrégé par statut doit être recalculé depuis les compteurs
    (confirmations / demandes ouvertes), jamais sommé depuis les taux
    par canal : avec ce jeu, « prospect » vaut 1/2 = 50 % et non 100 %.
    """

    def setUp(self) -> None:
        """Prépare une base temporaire avec demandes et confirmations."""
        self._dossier = tempfile.TemporaryDirectory()
        self._chemin_base = Path(self._dossier.name) / "test.sqlite3"
        _base = BaseDonnees(self._chemin_base)
        try:
            _referentiels = ReferentielRepository(_base)
            for _table, _valeurs in REFERENTIELS_TEST.items():
                for _valeur in _valeurs:
                    _referentiels.obtenir_ou_creer(_table, _valeur)
            _suivi = SuiviRepository(_base)
            # Alice : demande + réponse + confirmation (prospect, mail).
            # La confirmation n'a pas de Paiement en action_public : la
            # demande n'est pas conclue -> Alice reste dans le dénominateur.
            # -> 1/1 = 100 %
            _suivi.ajouter(EvenementSuivi(
                date=date(2026, 1, 5), personne="Alice",
                action_public="Demande", canal="mail",
            ))
            _suivi.ajouter(EvenementSuivi(
                date=date(2026, 1, 7), personne="Alice",
                action_public="Réponse",
            ))
            _suivi.ajouter(EvenementSuivi(
                date=date(2026, 1, 20), personne="Alice",
                action_photographe="Confirmation",
            ))
            # Bob : demande + réponse, sans confirmation (prospect, instagram)
            # -> demande non ghostée, 0/1
            _suivi.ajouter(EvenementSuivi(
                date=date(2026, 1, 10), personne="Bob",
                action_public="Demande", canal="instagram",
            ))
            _suivi.ajouter(EvenementSuivi(
                date=date(2026, 1, 12), personne="Bob",
                action_public="Réponse",
            ))
            # Chloé : demande sans aucune réponse (client, mail) -> ghostée,
            # exclue du dénominateur
            _suivi.ajouter(EvenementSuivi(
                date=date(2026, 2, 2), personne="Chloe",
                action_public="Demande", canal="mail",
            ))
            _base.valider()
        finally:
            _base.fermer()
        self._application = ApplicationWeb(self._chemin_base)
        self._client = TestClient(self._application.application)

    def tearDown(self) -> None:
        """Supprime le dossier temporaire."""
        self._dossier.cleanup()

    def test_detail_confirmations_serialise(self) -> None:
        """Le détail demandes/confirmations par (année, statut, canal) est transmis.

        Y compris la combinaison à 0 % (2026/prospect/instagram : 0
        confirmation sur 1 demande) : elle doit peser dans le
        dénominateur du statut. Alice, confirmée, est cliente (98 :
        toute Confirmation de la photographe aboutit le dossier).
        """
        _reponse = self._client.get("/kpi?indicateur=TauxConversion")
        self.assertEqual(_reponse.status_code, 200)
        self.assertIn("const isConversion = 1;", _reponse.text)
        self.assertIn('"2026/prospect/instagram"', _reponse.text)
        _regex = (
            r'"2026/prospect/instagram":\s*\{\s*demandes:\s*1,'
            r"\s*confirmations:\s*0"
        )
        self.assertRegex(_reponse.text, _regex)
        self.assertRegex(
            _reponse.text,
            r'"2026/client/mail":\s*\{\s*demandes:\s*1,\s*confirmations:\s*1',
        )

    def test_taux_conversion_graphique_dedie(self) -> None:
        """Le taux de conversion a son propre graphique (distinct du 3D générique).

        Une barre par couple « Année - Statut » (hors « Tous »), non empilée,
        ordonnée en pourcentage 0-100.
        """
        _reponse = self._client.get(
            "/kpi?indicateur=TauxConversion&annee_debut=2026&mois_debut=1"
            "&annee_fin=2026&mois_fin=12"
        )
        self.assertEqual(_reponse.status_code, 200)
        self.assertIn('id="corps-tableau"', _reponse.text)
        # Graphique dédié, pas le bloc 3D générique
        self.assertIn('id="chartTauxConversion"', _reponse.text)
        self.assertNotIn('id="chartStacked"', _reponse.text)
        _idx = _reponse.text.find('id="chartTauxConversion"')
        _bloc = _reponse.text[_idx:]
        # Couples « Année - Statut » en abscisse, hors « Tous », non empilé
        self.assertIn("parts[0] + ' - ' + parts[1]", _bloc)
        self.assertIn("parts[1] === 'Tous'", _bloc)
        self.assertIn('x: { stacked: false }', _bloc)
        self.assertIn('max: 100', _bloc)
        # Les couples affichés sont ceux présents dans l'indicateur (hors « Tous »)
        self.assertIn('couplesActifs.add(', _bloc)
        self.assertIn('if (!couplesActifs.has(label)) continue;', _bloc)

    def test_taux_conversion_graphique_un_mois(self) -> None:
        """Le graphique ne retient que les couples « Année - Statut » présents
        dans l'indicateur (catégories à 0 % masquées comme dans le tableau)."""
        _reponse = self._client.get(
            "/kpi?indicateur=TauxConversion&annee_debut=2026&mois_debut=1"
            "&annee_fin=2026&mois_fin=12"
        )
        self.assertEqual(_reponse.status_code, 200)
        self.assertIn('id="chartTauxConversion"', _reponse.text)
        # Le filtrage s'appuie sur lignesIndicateur (lignes à 0 % masquées)
        _idx = _reponse.text.find('id="chartTauxConversion"')
        _bloc = _reponse.text[_idx:]
        self.assertIn('for (const l of lignesIndicateur)', _bloc)
        self.assertIn('couplesActifs', _bloc)
        self.assertIn('if (!couplesActifs.has(label)) continue;', _bloc)

    def test_tableau_recalcule_le_taux_agrege_par_statut(self) -> None:
        """Le JS recalcule le taux d'un nœud parent (C/D × 100 agrégés).

        La formule sur les compteurs agrégés par préfixe doit être
        présente : un taux ne se somme jamais (prospect = 50 %, pas 100 %).
        """
        _reponse = self._client.get("/kpi?indicateur=TauxConversion")
        self.assertEqual(_reponse.status_code, 200)
        self.assertIn("detailAgrege", _reponse.text)
        self.assertIn(
            "_detailAgg.confirmations / _detailAgg.demandes * 100",
            _reponse.text,
        )

    def test_nb_conversions_regroupe_par_annee(self) -> None:
        """L'indicateur NbConversions affiche 3 dimensions (année, statut, canal)."""
        _reponse = self._client.get(
            "/kpi?indicateur=NbConversions&annee_debut=2026&mois_debut=1"
            "&annee_fin=2026&mois_fin=12"
        )
        self.assertEqual(_reponse.status_code, 200)
        self.assertIn('id="corps-tableau"', _reponse.text)
        # 3 dimensions → camemberts par année (un canvas pie par année)
        self.assertIn('id="pie-conv-2026"', _reponse.text)
        self.assertIn("type: 'pie'", _reponse.text)
        # isRatio = 0 (indicateur non ratio)
        self.assertIn("const isRatio = 0;", _reponse.text)
        # L'année 2026 apparaît dans les dimensions JS
        self.assertIn('"2026"', _reponse.text)

    def test_nb_conversions_graphique_exclut_tous(self) -> None:
        """Les camemberts excluent la catégorie fictive « Tous ».

        Le tableau dépliable conserve « Tous » (données JS globales), mais
        aucun camembert ne doit contenir de part « Tous — … ».
        """
        _reponse = self._client.get(
            "/kpi?indicateur=NbConversions&annee_debut=2026&mois_debut=1"
            "&annee_fin=2026&mois_fin=12"
        )
        self.assertEqual(_reponse.status_code, 200)
        # Extraire le bloc JS des camemberts
        _texte = _reponse.text
        _idx = _texte.find('id="pie-conv-2026"')
        self.assertGreater(_idx, 0)
        _bloc_graphique = _texte[_idx:_idx + 3000]
        # Dans le bloc camembert, aucun label ne doit commencer par « Tous — »
        self.assertNotIn('labels.push("Tous —', _bloc_graphique)

    def test_nb_conversions_total_tableau_exclut_tous(self) -> None:
        """calculateTotals exclut la clé « Tous » de la somme du parent (mais calcule son total)."""
        _reponse = self._client.get(
            "/kpi?indicateur=NbConversions&annee_debut=2026&mois_debut=1"
            "&annee_fin=2026&mois_fin=12"
        )
        self.assertEqual(_reponse.status_code, 200)
        # Le filtre anti-double-comptage est présent dans le JS du tableau
        self.assertIn('if (key === "Tous") continue;', _reponse.text)

    def test_nb_conversions_cellule_tous_vide(self) -> None:
        """La cellule de valeur de la ligne « Tous » est vide dans generateTableHTML."""
        _reponse = self._client.get(
            "/kpi?indicateur=NbConversions&annee_debut=2026&mois_debut=1"
            "&annee_fin=2026&mois_fin=12"
        )
        self.assertEqual(_reponse.status_code, 200)
        # La condition de cellule vide pour « Tous » est présente dans le JS
        self.assertIn('key === "Tous"', _reponse.text)
        self.assertIn('<td style="text-align: right;"></td>', _reponse.text)


class TestPageKpiRdvParCanal(unittest.TestCase):
    """Tests de la page KPI pour l'indicateur RDV par canal (camemberts).

    L'indicateur RdvParCanal doit s'afficher sous forme de camemberts
    (Chart.js ``type: 'pie'``), un par année présente dans les données.
    """

    def setUp(self) -> None:
        """Prépare une base temporaire avec des RDV sur deux années."""
        self._dossier = tempfile.TemporaryDirectory()
        self._chemin_base = Path(self._dossier.name) / "test.sqlite3"
        _base = BaseDonnees(self._chemin_base)
        try:
            _referentiels = ReferentielRepository(_base)
            for _table, _valeurs in REFERENTIELS_TEST.items():
                for _valeur in _valeurs:
                    _referentiels.obtenir_ou_creer(_table, _valeur)
            _suivi = SuiviRepository(_base)
            # 2025 : 2 RDV par mail, 1 RDV par instagram
            _suivi.ajouter(EvenementSuivi(
                date=date(2025, 6, 10), personne="Alice",
                action_public="Demande", canal="mail",
                action_photographe="RDV", canal2="mail",
            ))
            _suivi.ajouter(EvenementSuivi(
                date=date(2025, 9, 15), personne="Bob",
                action_public="Demande", canal="mail",
                action_photographe="RDV", canal2="mail",
            ))
            _suivi.ajouter(EvenementSuivi(
                date=date(2025, 11, 3), personne="Chloe",
                action_public="Demande", canal="instagram",
                action_photographe="RDV", canal2="instagram",
            ))
            # 2026 : 1 RDV par téléphone
            _suivi.ajouter(EvenementSuivi(
                date=date(2026, 2, 14), personne="David",
                action_public="Demande", canal="téléphone",
                action_photographe="RDV", canal2="téléphone",
            ))
            _base.valider()
        finally:
            _base.fermer()
        self._application = ApplicationWeb(self._chemin_base)
        self._client = TestClient(self._application.application)

    def tearDown(self) -> None:
        """Supprime le dossier temporaire."""
        self._dossier.cleanup()

    def test_camemberts_pie_par_annee(self) -> None:
        """La page contient un camembert (type: 'pie') par année.

        Avec des RDV en 2025 et 2026 (période explicite), deux canvas
        avec ``type: 'pie'`` doivent être générés, titrés chacun avec
        leur année.
        """
        _reponse = self._client.get(
            "/kpi?indicateur=RdvParCanal&annee_debut=2025&mois_debut=1"
            "&annee_fin=2026&mois_fin=12"
        )
        self.assertEqual(_reponse.status_code, 200)
        # Deux camemberts, un par année
        self.assertEqual(_reponse.text.count("type: 'pie'"), 2)
        self.assertIn('id="pie-2025"', _reponse.text)
        self.assertIn('id="pie-2026"', _reponse.text)
        # Titres des années
        self.assertIn("camembert-titre", _reponse.text)
        # Infobulle au format « <canal> : <nombre> RDV »
        self.assertIn("' RDV'", _reponse.text)

    def test_camembert_donnees_canaux(self) -> None:
        """Les canaux et valeurs apparaissent dans les données des camemberts."""
        _reponse = self._client.get(
            "/kpi?indicateur=RdvParCanal&annee_debut=2025&mois_debut=1"
            "&annee_fin=2026&mois_fin=12"
        )
        self.assertEqual(_reponse.status_code, 200)
        # Canaux présents dans les labels des camemberts
        self.assertIn('labels.push("mail")', _reponse.text)
        self.assertIn('labels.push("instagram")', _reponse.text)
        self.assertIn('labels.push("téléphone")', _reponse.text)
        # Valeurs sommées par canal
        self.assertIn("data.push(2.0)", _reponse.text)  # mail 2025
        self.assertIn("data.push(1.0)", _reponse.text)  # instagram 2025, téléphone 2026


class TestPageKpiNbConversionsCamemberts(unittest.TestCase):
    """Tests de la page KPI pour l'indicateur Nombre de conversions en camemberts.

    L'indicateur NbConversions doit s'afficher sous forme de camemberts
    (Chart.js ``type: 'pie'``), un par année, avec des parts combinant
    statut et canal (ex. « client — mail »).
    """

    def setUp(self) -> None:
        """Prépare une base temporaire avec des confirmations sur deux années."""
        self._dossier = tempfile.TemporaryDirectory()
        self._chemin_base = Path(self._dossier.name) / "test.sqlite3"
        _base = BaseDonnees(self._chemin_base)
        try:
            _referentiels = ReferentielRepository(_base)
            for _table, _valeurs in REFERENTIELS_TEST.items():
                for _valeur in _valeurs:
                    _referentiels.obtenir_ou_creer(_table, _valeur)
            _suivi = SuiviRepository(_base)
            # 2025 : Alice (prospect, mail) confirmée, Bob (client, instagram) confirmé
            _suivi.ajouter(EvenementSuivi(
                date=date(2025, 3, 10), personne="Alice",
                action_public="Demande", canal="mail",
            ))
            _suivi.ajouter(EvenementSuivi(
                date=date(2025, 3, 15), personne="Alice",
                action_photographe="Confirmation",
            ))
            _suivi.ajouter(EvenementSuivi(
                date=date(2025, 7, 20), personne="Bob",
                action_public="Demande", canal="instagram",
            ))
            _suivi.ajouter(EvenementSuivi(
                date=date(2025, 7, 25), personne="Bob",
                action_photographe="Confirmation",
            ))
            # 2026 : Chloé (client, mail) confirmée
            _suivi.ajouter(EvenementSuivi(
                date=date(2026, 2, 14), personne="Chloe",
                action_public="Demande", canal="mail",
            ))
            _suivi.ajouter(EvenementSuivi(
                date=date(2026, 2, 18), personne="Chloe",
                action_photographe="Confirmation",
            ))
            _base.valider()
        finally:
            _base.fermer()
        self._application = ApplicationWeb(self._chemin_base)
        self._client = TestClient(self._application.application)

    def tearDown(self) -> None:
        """Supprime le dossier temporaire."""
        self._dossier.cleanup()

    def test_camemberts_pie_par_annee(self) -> None:
        """Un camembert (type: 'pie') est rendu par année, titré."""
        _reponse = self._client.get(
            "/kpi?indicateur=NbConversions&annee_debut=2025&mois_debut=1"
            "&annee_fin=2026&mois_fin=12"
        )
        self.assertEqual(_reponse.status_code, 200)
        self.assertEqual(_reponse.text.count("type: 'pie'"), 2)
        self.assertIn('id="pie-conv-2025"', _reponse.text)
        self.assertIn('id="pie-conv-2026"', _reponse.text)
        self.assertIn("camembert-titre", _reponse.text)

    def test_camemberts_labels_statut_canal(self) -> None:
        """Les parts combinent statut et canal : « client — mail », etc.

        Toute conversion rend la personne cliente (98) : les parts de
        ce jeu de données combinent « client » avec chaque canal.
        """
        _reponse = self._client.get(
            "/kpi?indicateur=NbConversions&annee_debut=2025&mois_debut=1"
            "&annee_fin=2026&mois_fin=12"
        )
        self.assertEqual(_reponse.status_code, 200)
        self.assertIn('labels.push("client — instagram")', _reponse.text)
        self.assertIn('labels.push("client — mail")', _reponse.text)
        # Infobulle au format « statut — canal : n conversion(s) »
        self.assertIn("conversion(s)", _reponse.text)

    def test_camemberts_excluent_tous(self) -> None:
        """Aucune part « Tous — … » dans les camemberts."""
        _reponse = self._client.get(
            "/kpi?indicateur=NbConversions&annee_debut=2025&mois_debut=1"
            "&annee_fin=2026&mois_fin=12"
        )
        self.assertEqual(_reponse.status_code, 200)
        self.assertNotIn('labels.push("Tous —', _reponse.text)


class TestCharteGraphique(unittest.TestCase):
    """Tests du thème conforme à la charte graphique (nov. 2026)."""

    def setUp(self) -> None:
        """Prépare une base temporaire et le client de test."""
        self._dossier = tempfile.TemporaryDirectory()
        self._chemin_base = Path(self._dossier.name) / "test.sqlite3"
        _base = BaseDonnees(self._chemin_base)
        try:
            _base.valider()
        finally:
            _base.fermer()
        self._application = ApplicationWeb(self._chemin_base)
        self._client = TestClient(self._application.application)

    def tearDown(self) -> None:
        """Supprime le dossier temporaire."""
        self._dossier.cleanup()

    def test_palette_charte_dans_variables_css(self) -> None:
        """Les variables CSS utilisent les couleurs de la charte officielle."""
        _reponse = self._client.get("/")
        self.assertEqual(_reponse.status_code, 200)
        _codes = ("#F4F2ED", "#353F38", "#757B74",
                  "#D0D3C5", "#FBFBF9", "#475836")
        for _code in _codes:
            self.assertIn(_code, _reponse.text)

    def test_ancienne_palette_absente(self) -> None:
        """L'ancien accent terracotta (#b4593b) n'apparaît plus."""
        _reponse = self._client.get("/")
        self.assertNotIn("#b4593b", _reponse.text)
        self.assertNotIn("rgba(180, 89, 59", _reponse.text)

    def test_favicon_pictogramme(self) -> None:
        """Le favicon est le pictogramme de la marque, servi en local."""
        _reponse = self._client.get("/")
        self.assertIn('rel="icon"', _reponse.text)
        self.assertIn("/static/favicon.png", _reponse.text)
        _fav = self._client.get("/static/favicon.png")
        self.assertEqual(_fav.status_code, 200)
        self.assertEqual(_fav.headers["content-type"], "image/png")

    def test_pied_de_page_logo_primaire(self) -> None:
        """Toutes les pages affichent le logo primaire en pied de page."""
        for _page in ("/", "/kpi", "/listes"):
            _reponse = self._client.get(_page)
            self.assertEqual(_reponse.status_code, 200)
            self.assertIn('class="pied-de-page"', _reponse.text)
            self.assertIn("/static/logo-primaire.png", _reponse.text)
        _logo = self._client.get("/static/logo-primaire.png")
        self.assertEqual(_logo.status_code, 200)

    def test_polices_substitution_avec_replis(self) -> None:
        """Titres en substitut Laviossa (Fraunces), texte en substitut Roundo
        (Red Hat Display), avec replis système."""
        _reponse = self._client.get("/")
        self.assertIn("Fraunces", _reponse.text)
        self.assertIn("Red Hat Display", _reponse.text)
        self.assertIn("Georgia", _reponse.text)
        self.assertIn("system-ui", _reponse.text)

    def test_motif_papier_millimetre(self) -> None:
        """Le fond comporte le quadrillage subtil de la charte."""
        _reponse = self._client.get("/")
        self.assertIn("background-image", _reponse.text)
        self.assertIn("rgba(135, 150, 117, .07)", _reponse.text)


class TestBornesAnneesMois(unittest.TestCase):
    """Bornes min/max pour « Toutes les années » / « Tous les mois ».

    Valeurs témoins : événements en juin 2024, décembre 2025 et janvier 2026
    → bornes ((2024, 6), (2026, 1)). Avec les 4 paramètres de période présents
    mais vides dans l'URL, la page KPI doit couvrir toute cette plage (et non
    retomber sur les 12 mois glissants).
    """

    def setUp(self) -> None:
        """Prépare une base temporaire avec des événements sur 3 périodes."""
        self._dossier = tempfile.TemporaryDirectory()
        self._chemin_base = Path(self._dossier.name) / "test.sqlite3"
        _base = BaseDonnees(self._chemin_base)
        try:
            _referentiels = ReferentielRepository(_base)
            for _table, _valeurs in REFERENTIELS_TEST.items():
                for _valeur in _valeurs:
                    _referentiels.obtenir_ou_creer(_table, _valeur)
            _suivi = SuiviRepository(_base)
            # Juin 2024 : 1 demande
            _suivi.ajouter(EvenementSuivi(
                date=date(2024, 6, 10), personne="Alice",
                action_public="Demande", canal="mail",
            ))
            # Décembre 2025 : 1 demande, 1 réponse
            _suivi.ajouter(EvenementSuivi(
                date=date(2025, 12, 3), personne="Bob",
                action_public="Demande", canal="mail",
            ))
            _suivi.ajouter(EvenementSuivi(
                date=date(2025, 12, 20), personne="Bob",
                action_public="Réponse", canal="mail",
            ))
            # Janvier 2026 : 1 demande
            _suivi.ajouter(EvenementSuivi(
                date=date(2026, 1, 5), personne="Chloe",
                action_public="Demande", canal="instagram",
            ))
            _base.valider()
        finally:
            _base.fermer()
        self._application = ApplicationWeb(self._chemin_base)
        self._client = TestClient(self._application.application)

    def tearDown(self) -> None:
        """Supprime le dossier temporaire."""
        self._dossier.cleanup()

    def test_bornes_annees_mois_liste_vide(self) -> None:
        """Une liste vide ne produit pas de bornes (None, pas d'erreur)."""
        self.assertIsNone(_bornes_annees_mois([]))

    def test_bornes_annees_mois_min_max(self) -> None:
        """Les couples min et max sont calculés sur (année, mois)."""
        _evenements = [
            EvenementSuivi(date=date(2026, 1, 5), personne="A"),
            EvenementSuivi(date=date(2024, 6, 2), personne="B"),
            EvenementSuivi(date=date(2025, 12, 3), personne="C"),
        ]
        self.assertEqual(
            _bornes_annees_mois(_evenements), ((2024, 6), (2026, 1))
        )

    def test_bornes_periode_resolues_parametres_vides(self) -> None:
        """4 composantes vides → bornes = min/max des événements."""
        _base = BaseDonnees(self._chemin_base)
        try:
            _evenements = SuiviRepository(_base).lister()
        finally:
            _base.fermer()
        _debut, _fin = self._application._bornes_periode_resolues(
            _evenements, "", "", "", ""
        )
        self.assertEqual(_debut, (2024, 6))
        self.assertEqual(_fin, (2026, 1))

    def test_page_kpi_parametres_vides_couvrent_toute_la_plage(self) -> None:
        """4 sélecteurs vides (« Appliquer ») couvrent tout l'historique.

        Le mois le plus ancien (2024/6) et le plus récent (2026/1) doivent
        apparaître : la période par défaut des 12 mois glissants ne doit PAS
        être appliquée quand les paramètres sont présents mais vides.
        """
        _reponse = self._client.get(
            "/kpi?indicateur=TauxGhosting&annee_debut=&mois_debut="
            "&annee_fin=&mois_fin="
        )
        self.assertEqual(_reponse.status_code, 200)
        self.assertIn('"2024/6"', _reponse.text)
        self.assertIn('"2025/12"', _reponse.text)
        self.assertIn('"2026/1"', _reponse.text)

    def test_page_kpi_sans_parametre_toute_la_plage(self) -> None:
        """Sans aucun paramètre de période, toute la plage des données s'applique.

        Les sélecteurs affichent « Toutes les années » (valeur vide sélectionnée)
        et les événements vont du couple (année, mois) min au max de la base.
        """
        _reponse = self._client.get("/kpi?indicateur=TauxGhosting")
        self.assertEqual(_reponse.status_code, 200)
        # "Toutes les années" sélectionné (option vide avec selected).
        self.assertIn('<option value="" selected>Toutes les années</option>', _reponse.text)
        # Toute la plage : 2024/6 (min) et 2026/1 (max) présents.
        self.assertIn('"2024/6"', _reponse.text)
        self.assertIn('"2026/1"', _reponse.text)

    def test_page_kpi_un_seul_parametre_pas_de_defaut(self) -> None:
        """Un seul paramètre : pas de défaut, fin = max des données."""
        _reponse = self._client.get(
            "/kpi?indicateur=TauxGhosting&annee_debut=2025"
        )
        self.assertEqual(_reponse.status_code, 200)
        # 2024/6 exclu (avant 2025), 2026/1 inclus (fin = max des données).
        self.assertNotIn('"2024/6"', _reponse.text)
        self.assertIn('"2026/1"', _reponse.text)

    def test_page_ghosting_parametres_vides(self) -> None:
        """La page ghosting applique les mêmes bornes min/max."""
        _reponse = self._client.get(
            "/kpi/TauxGhosting?annee_debut=&mois_debut=&annee_fin=&mois_fin="
        )
        self.assertEqual(_reponse.status_code, 200)
        self.assertIn("2024", _reponse.text)

    def test_base_vide_parametres_vides_aucune_erreur(self) -> None:
        """Base vide + 4 paramètres vides : aucune donnée, sans erreur."""
        _dossier = tempfile.TemporaryDirectory()
        try:
            _chemin = Path(_dossier.name) / "vide.sqlite3"
            _app = ApplicationWeb(_chemin)
            _client = TestClient(_app.application)
            _reponse = _client.get(
                "/kpi?indicateur=TauxGhosting&annee_debut=&mois_debut="
                "&annee_fin=&mois_fin="
            )
            self.assertEqual(_reponse.status_code, 200)
            self.assertIn("Aucune donnée disponible", _reponse.text)
        finally:
            _dossier.cleanup()

    def test_bornes_periode_annee_renseignee_mois_debut_vide(self) -> None:
        """Année début renseignée + mois début vide → mois = 1 (janvier)."""
        _base = BaseDonnees(self._chemin_base)
        try:
            _evenements = SuiviRepository(_base).lister()
        finally:
            _base.fermer()
        _debut, _fin = self._application._bornes_periode_resolues(
            _evenements, "2026", "", "", ""
        )
        self.assertEqual(_debut, (2026, 1))

    def test_bornes_periode_annee_renseignee_mois_fin_vide(self) -> None:
        """Année fin renseignée + mois fin vide → mois = 12 (décembre)."""
        _base = BaseDonnees(self._chemin_base)
        try:
            _evenements = SuiviRepository(_base).lister()
        finally:
            _base.fermer()
        _debut, _fin = self._application._bornes_periode_resolues(
            _evenements, "", "", "2026", ""
        )
        self.assertEqual(_fin, (2026, 12))

    def test_bornes_periode_annees_renseignees_mois_vides(self) -> None:
        """2026 + Tous les mois des deux côtés → (2026, 1) → (2026, 12)."""
        _base = BaseDonnees(self._chemin_base)
        try:
            _evenements = SuiviRepository(_base).lister()
        finally:
            _base.fermer()
        _debut, _fin = self._application._bornes_periode_resolues(
            _evenements, "2026", "", "2026", ""
        )
        self.assertEqual(_debut, (2026, 1))
        self.assertEqual(_fin, (2026, 12))

    def test_page_kpi_annee_2026_tous_les_mois_couvre_annee_complete(
        self,
    ) -> None:
        """Le cas du bug : 2026 + Tous les mois couvre janvier à décembre 2026."""
        _reponse = self._client.get(
            "/kpi?indicateur=TauxGhosting&annee_debut=2026&mois_debut="
            "&annee_fin=2026&mois_fin="
        )
        self.assertEqual(_reponse.status_code, 200)
        self.assertIn('"2026/1"', _reponse.text)

    def test_page_kpi_periode_sans_indicateur_tableau_de_bord(self) -> None:
        """Période seule (sans indicateur) : le tableau de bord est recalculé.

        Le sélecteur d'indicateur n'est plus « required » : la soumission du
        formulaire avec une période et « — Choisir un indicateur — » produit
        les cartes de synthèse calculées sur la période demandée.
        """
        _reponse = self._client.get(
            "/kpi?annee_debut=2025&mois_debut=1&annee_fin=2026&mois_fin=12"
        )
        self.assertEqual(_reponse.status_code, 200)
        # Tableau de bord affiché (aucun indicateur sélectionné).
        self.assertIn("grille-cartes", _reponse.text)
        # La période demandée est répercutée dans les filtres et les liens
        # des cartes (les sparklines couvrent la période filtrée).
        self.assertIn(
            '<option value="2025" selected>2025</option>', _reponse.text
        )
        self.assertIn(
            '<option value="2026" selected>2026</option>', _reponse.text
        )
        self.assertIn("annee_debut=2025", _reponse.text)
        self.assertIn("mois_fin=12", _reponse.text)

    def test_page_kpi_sans_parametre_tableau_de_bord_toute_la_plage(self) -> None:
        """Sans aucun paramètre : tableau de bord sur toute la plage des données."""
        _reponse = self._client.get("/kpi")
        self.assertEqual(_reponse.status_code, 200)
        self.assertIn("grille-cartes", _reponse.text)
        self.assertIn('<option value="" selected>Toutes les années</option>', _reponse.text)

    def test_page_kpi_indicateur_selectionne_non_regression(self) -> None:
        """Indicateur + période : page détaillée filtrée (2025→2026)."""
        _reponse = self._client.get(
            "/kpi?indicateur=TauxGhosting&annee_debut=2025&mois_debut=1"
            "&annee_fin=2026&mois_fin=12"
        )
        self.assertEqual(_reponse.status_code, 200)
        self.assertNotIn("grille-cartes", _reponse.text)
        # 2024/6 exclu de la période, 2026/1 inclus.
        self.assertNotIn('"2024/6"', _reponse.text)
        self.assertIn('"2026/1"', _reponse.text)

    def test_selecteur_indicateur_non_required(self) -> None:
        """Le sélecteur d'indicateur ne porte plus l'attribut HTML required."""
        _reponse = self._client.get("/kpi")
        self.assertEqual(_reponse.status_code, 200)
        self.assertNotIn('name="indicateur" required', _reponse.text)
        self.assertIn('name="indicateur"', _reponse.text)


class TestLienChangelog(unittest.TestCase):
    """Tests du lien « changements » vers la page HTML locale du CHANGELOG.

    Valeur témoin : la page est servie par l'application elle-même,
    sous ``/documentation/changelog.html``, sans aucune URL github.com.
    """

    def setUp(self) -> None:
        """Prépare une base temporaire et le client de test."""
        self._dossier = tempfile.TemporaryDirectory()
        self._chemin_base = Path(self._dossier.name) / "test.sqlite3"
        _base = BaseDonnees(self._chemin_base)
        try:
            _referentiels = ReferentielRepository(_base)
            for _table, _valeurs in REFERENTIELS_TEST.items():
                for _valeur in _valeurs:
                    _referentiels.obtenir_ou_creer(_table, _valeur)
            _base.valider()
        finally:
            _base.fermer()
        self._application = ApplicationWeb(self._chemin_base)
        self._client = TestClient(self._application.application)

    def tearDown(self) -> None:
        """Supprime le dossier temporaire."""
        self._dossier.cleanup()

    def test_lien_changelog_nouvel_onglet(self) -> None:
        """L'en-tête contient un lien target=_blank vers la page locale."""
        _reponse = self._client.get("/")
        self.assertEqual(_reponse.status_code, 200)
        self.assertIn('target="_blank"', _reponse.text)
        self.assertIn('href="/documentation/changelog.html"', _reponse.text)
        self.assertNotIn("github.com", _reponse.text)

    def test_lien_changelog_attributs(self) -> None:
        """Le lien porte rel=noopener et le mot « changements »."""
        _reponse = self._client.get("/")
        self.assertIn('rel="noopener"', _reponse.text)
        self.assertIn("changements", _reponse.text)

    def test_url_changelog_locale(self) -> None:
        """L'URL globale du lien vise la page servie par l'application."""
        _url = self._application.modeles.env.globals["url_changelog"]
        self.assertEqual(_url, "/documentation/changelog.html")

    def test_page_changelog_servie(self) -> None:
        """La page HTML du CHANGELOG est servie localement (200)."""
        _reponse = self._client.get("/documentation/changelog.html")
        self.assertEqual(_reponse.status_code, 200)
        self.assertIn("CHANGELOG", _reponse.text)

    def test_chemin_documentation_inconnu(self) -> None:
        """Une page demandée inexistante répond 404."""
        _reponse = self._client.get("/documentation/inexistant.html")
        self.assertEqual(_reponse.status_code, 404)


class TestLienDocumentation(unittest.TestCase):
    """Tests du lien « documentation » vers la page HTML locale (115).

    Valeur témoin : la table des matières du volet utilisateur est
    servie par l'application sous
    ``/documentation/utilisateur/README.html``, sans github.com.
    """

    def setUp(self) -> None:
        """Prépare une base temporaire et le client de test."""
        self._dossier = tempfile.TemporaryDirectory()
        self._chemin_base = Path(self._dossier.name) / "test.sqlite3"
        _base = BaseDonnees(self._chemin_base)
        try:
            _referentiels = ReferentielRepository(_base)
            for _table, _valeurs in REFERENTIELS_TEST.items():
                for _valeur in _valeurs:
                    _referentiels.obtenir_ou_creer(_table, _valeur)
            _base.valider()
        finally:
            _base.fermer()
        self._application = ApplicationWeb(self._chemin_base)
        self._client = TestClient(self._application.application)

    def tearDown(self) -> None:
        """Supprime le dossier temporaire."""
        self._dossier.cleanup()

    def test_lien_documentation_nouvel_onglet(self) -> None:
        """L'en-tête contient le lien « documentation » vers la page locale."""
        _reponse = self._client.get("/")
        self.assertEqual(_reponse.status_code, 200)
        self.assertIn("changements", _reponse.text)
        self.assertIn("documentation", _reponse.text)
        self.assertIn(
            'href="/documentation/utilisateur/README.html"', _reponse.text
        )
        self.assertNotIn("github.com", _reponse.text)

    def test_lien_documentation_attributs(self) -> None:
        """Le lien porte target=_blank, rel=noopener, après « changements »."""
        _url = self._application.modeles.env.globals["url_documentation"]
        _attendu = (
            f'<a href="{_url}" target="_blank" rel="noopener" '
            'style="color: inherit;">documentation</a>'
        )
        _reponse = self._client.get("/")
        self.assertIn(_attendu, _reponse.text)
        self.assertLess(
            _reponse.text.find(">changements</a>"),
            _reponse.text.find(">documentation</a>"),
            "« documentation » doit suivre « changements » dans l'en-tête",
        )

    def test_url_documentation_locale(self) -> None:
        """L'URL globale du lien vise la page servie par l'application."""
        _url = self._application.modeles.env.globals["url_documentation"]
        self.assertEqual(_url, "/documentation/utilisateur/README.html")

    def test_page_documentation_servie(self) -> None:
        """La page HTML est servie localement, autonome (style embarqué)."""
        _reponse = self._client.get("/documentation/utilisateur/README.html")
        self.assertEqual(_reponse.status_code, 200)
        self.assertIn("<style>", _reponse.text)
        self.assertIn("<title>", _reponse.text)

    def test_version_absente_en_tete_nu(self) -> None:
        """Sans version, ni lien « changements » ni lien « documentation »."""
        _env = self._application.modeles.env
        _version = _env.globals.pop("version")
        try:
            _html = _env.get_template("base.html").render()
        finally:
            _env.globals["version"] = _version
        self.assertIn("Clarke KPI", _html)
        self.assertNotIn("changements", _html)
        self.assertNotIn("documentation", _html)

    def test_route_documentation_sans_index(self) -> None:
        """/documentation sans page d'index : réponse 404 explicite."""
        _reponse = self._client.get("/documentation")
        self.assertEqual(_reponse.status_code, 404)


class TestOngletActif(unittest.TestCase):
    """Tests du soulignement de l'onglet de navigation de la page courante."""

    def setUp(self) -> None:
        """Prépare une base temporaire et le client de test."""
        self._dossier = tempfile.TemporaryDirectory()
        self._chemin_base = Path(self._dossier.name) / "test.sqlite3"
        _base = BaseDonnees(self._chemin_base)
        try:
            _referentiels = ReferentielRepository(_base)
            for _table, _valeurs in REFERENTIELS_TEST.items():
                for _valeur in _valeurs:
                    _referentiels.obtenir_ou_creer(_table, _valeur)
            _base.valider()
        finally:
            _base.fermer()
        self._application = ApplicationWeb(self._chemin_base)
        self._client = TestClient(self._application.application)

    def tearDown(self) -> None:
        """Supprime le dossier temporaire."""
        self._dossier.cleanup()

    def _page(self, _chemin: str) -> str:
        """Retourne le corps HTML d'une page (statut 200 exigé)."""
        _reponse = self._client.get(_chemin)
        self.assertEqual(_reponse.status_code, 200)
        return _reponse.text

    def _nb_onglets_actifs(self, _html: str) -> int:
        """Compte les liens de navigation portant la classe active."""
        return _html.count('class="actif"')

    def test_onglet_dossiers_actif_sur_saisie(self) -> None:
        """Page « / » : l'onglet Dossiers est souligné, lui seul."""
        _html = self._page("/")
        self.assertIn(
            '<a href="/" class="actif" aria-current="page">Dossiers</a>',
            _html,
        )
        self.assertEqual(self._nb_onglets_actifs(_html), 1)
        self.assertNotIn(">Evénements</a>", _html)

    def test_onglet_kpi_actif_sur_consultation(self) -> None:
        """Page « /kpi » : l'onglet KPI est souligné, lui seul."""
        _html = self._page("/kpi")
        self.assertIn(
            '<a href="/kpi" class="actif" aria-current="page">KPI</a>',
            _html,
        )
        self.assertEqual(self._nb_onglets_actifs(_html), 1)

    def test_onglet_kpi_actif_sur_detail_ghosting(self) -> None:
        """Sous-page « /kpi/TauxGhosting » : l'onglet KPI reste souligné."""
        _html = self._page("/kpi/TauxGhosting")
        self.assertIn(
            '<a href="/kpi" class="actif" aria-current="page">KPI</a>',
            _html,
        )
        self.assertEqual(self._nb_onglets_actifs(_html), 1)

    def test_onglet_listes_actif_sur_listes(self) -> None:
        """Page « /listes » : l'onglet Listes est souligné, lui seul."""
        _html = self._page("/listes")
        self.assertIn(
            '<a href="/listes" class="actif" aria-current="page">Listes</a>',
            _html,
        )
        self.assertEqual(self._nb_onglets_actifs(_html), 1)

    def test_aucun_rappel_textuel_dans_la_navigation(self) -> None:
        """La nav ne contient que les trois liens : pas de texte parasite."""
        for _chemin in ("/", "/kpi", "/listes"):
            with self.subTest(chemin=_chemin):
                _html = self._page(_chemin)
                _nav = re.search(r"<nav>(.*?)</nav>", _html, re.S).group(1)
                _sans_liens = re.sub(r"<a [^>]*>[^<]*</a>", "", _nav)
                self.assertEqual(
                    _sans_liens.strip(),
                    "",
                    f"Texte parasite dans la nav de {_chemin} : "
                    f"{_sans_liens.strip()!r}",
                )


class TestContactsDossiersWeb(unittest.TestCase):
    """Tests web des coordonnées et des dossiers (D2)."""

    def setUp(self) -> None:
        """Prépare une base temporaire et le client de test."""
        self._dossier = tempfile.TemporaryDirectory()
        self._chemin_base = Path(self._dossier.name) / "test.sqlite3"
        _base = BaseDonnees(self._chemin_base)
        try:
            _referentiels = ReferentielRepository(_base)
            for _table, _valeurs in REFERENTIELS_TEST.items():
                for _valeur in _valeurs:
                    _referentiels.obtenir_ou_creer(_table, _valeur)
            _base.valider()
        finally:
            _base.fermer()
        self._application = ApplicationWeb(self._chemin_base)
        self._client = TestClient(self._application.application)

    def tearDown(self) -> None:
        """Supprime le dossier temporaire (le client est déjà refermé)."""
        self._dossier.cleanup()

    def _lire_personne(self, _nom: str):
        """Retourne la personne lue avec une connexion indépendante."""
        _base = BaseDonnees(self._chemin_base)
        try:
            _personnes = PersonneRepository(_base)
            _pid = _personnes.trouver_par_nom(_nom)
            return _personnes.obtenir(_pid) if _pid else None
        finally:
            _base.fermer()

    def test_formulaire_sans_champ_dossier(self) -> None:
        """Le dossier voyage en champ caché, aucune coordonnée (105, 111)."""
        _dossier_id = creer_dossier(self._chemin_base)
        _reponse = self._client.get(
            f"/evenements/nouveau?dossier={_dossier_id}"
        )
        self.assertEqual(_reponse.status_code, 200)
        self.assertNotIn('id="dossier"', _reponse.text)
        self.assertNotIn('id="telephone"', _reponse.text)
        self.assertNotIn('id="email"', _reponse.text)
        self.assertNotIn("— Automatique —", _reponse.text)
        self.assertIn(
            f'name="dossier" value="{_dossier_id}"', _reponse.text
        )

    def test_evenement_ignore_les_coordonnees_postees(self) -> None:
        """Le formulaire d'événement n'écrit aucune coordonnée (111).

        Téléphone et email se gèrent sur le dossier (« + Dossier »,
        modification du dossier) : un POST forgé les ignore.
        """
        _dossier_id = creer_dossier(self._chemin_base, "Alice Martin")
        self._client.post(
            "/evenements",
            data={
                "date": "2026-06-28",
                "dossier": str(_dossier_id),
                "telephone[]": ["06 12 34 56 78"],
                "email[]": ["alice@exemple.fr"],
            },
        )
        _personne = self._lire_personne("Alice Martin")
        assert _personne is not None
        self.assertEqual(_personne.telephones, ())
        self.assertEqual(_personne.emails, ())

    def test_contexte_dossier_en_champ_cache(self) -> None:
        """Depuis l'écran d'un dossier, le contexte voyage en champ caché.

        Valeur témoin : le formulaire ouvert avec ``?dossier=N``
        n'affiche aucun champ dossier visible, mais émet un champ
        caché qui porte le contexte.
        """
        _dossier_id = creer_dossier(self._chemin_base, "Alice Martin")
        _reponse = self._client.get(
            f"/evenements/nouveau?dossier={_dossier_id}"
        )
        self.assertEqual(_reponse.status_code, 200)
        # Aucune notion de dossier visible dans le formulaire.
        self.assertNotIn('<select id="dossier"', _reponse.text)
        self.assertNotIn("— Automatique —", _reponse.text)
        # Le contexte d'ouverture est transporté en champ caché.
        self.assertIn(
            f'<input type="hidden" name="dossier" value="{_dossier_id}">',
            _reponse.text,
        )

    def test_sans_contexte_aucun_champ_dossier(self) -> None:
        """Sans contexte de dossier, l'écran n'existe plus (111)."""
        _reponse = self._client.get("/evenements/nouveau")
        self.assertEqual(urlparse(str(_reponse.url)).path, "/")
        self.assertNotIn('name="dossier"', _reponse.text)

    def test_reaffichage_erreur_conserve_le_contexte(self) -> None:
        """Le ré-affichage après erreur n'expose pas le dossier (105).

        Valeur témoin : une soumission invalide avec un contexte de
        dossier est réaffichée (400) sans champ visible, le champ caché
        conservant le contexte.
        """
        _dossier_id = creer_dossier(self._chemin_base, "Alice Martin")
        _reponse = self._client.post(
            "/evenements",
            data={
                "date": "pas-une-date",
                "dossier": str(_dossier_id),
            },
        )
        self.assertEqual(_reponse.status_code, 400)
        self.assertNotIn('<select id="dossier"', _reponse.text)
        self.assertIn(
            f'<input type="hidden" name="dossier" value="{_dossier_id}">',
            _reponse.text,
        )

    def test_evenements_d_un_meme_dossier_relies(self) -> None:
        """Les événements successifs d'un dossier y restent rattachés (D2)."""
        _dossier_id = creer_dossier(
            self._chemin_base, "Alice Martin", "Mariage",
            _date_ouverture="2026-06-28",
        )
        self._client.post(
            "/evenements",
            data={
                "date": "2026-06-28",
                "dossier": str(_dossier_id),
                "action_public": "Demande",
            },
        )
        _reponse = self._client.post(
            "/evenements",
            data={
                "date": "2026-07-02",
                "dossier": str(_dossier_id),
                "action_photographe": "Devis",
            },
        )
        self.assertEqual(_reponse.status_code, 200)
        _base = BaseDonnees(self._chemin_base)
        try:
            _evenements = SuiviRepository(_base).lister()
        finally:
            _base.fermer()
        self.assertEqual(len(_evenements), 2)
        self.assertEqual(
            [_evenement.dossier_id for _evenement in _evenements],
            [_dossier_id, _dossier_id],
        )

    def test_modification_conserve_le_dossier(self) -> None:
        """La modification n'expose pas le dossier et le conserve (105).

        Valeurs témoins : l'événement modifié garde son dossier même si
        le POST ne porte aucun champ dossier, et une valeur forgée est
        ignorée.
        """
        _dossier_id = creer_dossier(
            self._chemin_base, "Alice Martin", "Mariage",
            _date_ouverture="2026-06-28",
        )
        self._client.post(
            "/evenements",
            data={
                "date": "2026-06-28",
                "dossier": str(_dossier_id),
                "action_public": "Demande",
            },
        )
        _base = BaseDonnees(self._chemin_base)
        try:
            _identifiant = SuiviRepository(_base).lister()[0].id
        finally:
            _base.fermer()

        _reponse = self._client.get(f"/evenements/{_identifiant}/modifier")
        self.assertEqual(_reponse.status_code, 200)
        self.assertNotIn('name="dossier"', _reponse.text)

        # La correction sans champ dossier conserve le rattachement.
        self._client.post(
            f"/evenements/{_identifiant}/modifier",
            data={
                "date": "2026-06-29",
                "action_public": "Demande",
            },
        )
        _base = BaseDonnees(self._chemin_base)
        try:
            _evenement = SuiviRepository(_base).obtenir(_identifiant)
        finally:
            _base.fermer()
        assert _evenement is not None
        self.assertEqual(_evenement.dossier_id, _dossier_id)

        # Une valeur de dossier postée (forgée) est ignorée.
        self._client.post(
            f"/evenements/{_identifiant}/modifier",
            data={
                "date": "2026-06-29",
                "action_public": "Demande",
                "dossier": "999",
            },
        )
        _base = BaseDonnees(self._chemin_base)
        try:
            _evenement = SuiviRepository(_base).obtenir(_identifiant)
        finally:
            _base.fermer()
        assert _evenement is not None
        self.assertEqual(_evenement.dossier_id, _dossier_id)

    def test_modification_evenement_detache_reste_detache(self) -> None:
        """Un événement sans dossier reste détaché après correction (105)."""
        _base = BaseDonnees(self._chemin_base)
        try:
            _identifiant = SuiviRepository(_base).ajouter(
                EvenementSuivi(
                    date=date(2026, 6, 28), personne="Alice Martin",
                    action_photographe="Relance",
                )
            )
            _base.valider()
        finally:
            _base.fermer()
        # Personne sans dossier ouvert : l'événement est détaché.
        self._client.post(
            f"/evenements/{_identifiant}/modifier",
            data={
                "date": "2026-06-29",
                "action_public": "Demande",
            },
        )
        _base = BaseDonnees(self._chemin_base)
        try:
            _evenement = SuiviRepository(_base).obtenir(_identifiant)
            _nb_dossiers = _base.connexion.execute(
                "SELECT COUNT(*) AS n FROM dossier"
            ).fetchone()["n"]
        finally:
            _base.fermer()
        assert _evenement is not None
        self.assertIsNone(_evenement.dossier_id)
        # La modification n'ouvre pas non plus de dossier.
        self.assertEqual(_nb_dossiers, 0)

    def test_passage_client_par_dossier_abouti(self) -> None:
        """Un dossier abouti date le passage client (98).

        Valeurs témoins : Demande le 2026-06-28 puis Confirmation de la
        photographe le 2026-06-28 → date_passage_client = 2026-06-28
        et statut stocké « client ».
        """
        _dossier_id = creer_dossier(
            self._chemin_base, "Alice Martin",
            _date_ouverture="2026-06-28",
        )
        self._client.post(
            "/evenements",
            data={
                "date": "2026-06-28",
                "dossier": str(_dossier_id),
                "action_public": "Demande",
            },
        )
        self._client.post(
            "/evenements",
            data={
                "date": "2026-06-28",
                "dossier": str(_dossier_id),
                "action_photographe": "Confirmation",
            },
        )
        _personne = self._lire_personne("Alice Martin")
        assert _personne is not None
        self.assertEqual(_personne.date_passage_client, "2026-06-28")
        self.assertEqual(_personne.statut, "client")


class TestBoutonDossier(unittest.TestCase):
    """Tests du bouton « + Dossier » et de sa création composite (R1)."""

    def setUp(self) -> None:
        """Prépare une base temporaire et le client de test."""
        self._dossier = tempfile.TemporaryDirectory()
        self._chemin_base = Path(self._dossier.name) / "test.sqlite3"
        _base = BaseDonnees(self._chemin_base)
        try:
            _referentiels = ReferentielRepository(_base)
            for _table, _valeurs in REFERENTIELS_TEST.items():
                for _valeur in _valeurs:
                    _referentiels.obtenir_ou_creer(_table, _valeur)
            _base.valider()
        finally:
            _base.fermer()
        self._application = ApplicationWeb(self._chemin_base)
        self._client = TestClient(self._application.application)

    def tearDown(self) -> None:
        """Supprime le dossier temporaire."""
        self._dossier.cleanup()

    def test_page_nouveau_dossier(self) -> None:
        """Le formulaire composite affiche les trois blocs (R1)."""
        _reponse = self._client.get("/nouveau-dossier")
        self.assertEqual(_reponse.status_code, 200)
        self.assertIn("Nouveau dossier", _reponse.text)
        self.assertIn("Personne", _reponse.text)
        self.assertIn("Prestation", _reponse.text)
        self.assertIn("Premier événement (obligatoire)", _reponse.text)
        # Action du contact « Demande » sélectionnée par défaut.
        self.assertRegex(
            _reponse.text,
            r'<option value="Demande" selected>Demande</option>',
        )
        self.assertIn('action="/dossier"', _reponse.text)

    def test_deroulante_prestation_unique(self) -> None:
        """Une seule déroulante Prestation, aux libellés calculés (125).

        « Nom — Détails » si les deux sont définis, « Nom » seul sinon ;
        la déroulante « Détail » a disparu.
        """
        self._client.post(
            "/listes/ajouter",
            data={"table": "prestation", "valeur": "Séance",
                  "detail": "Grossesse"},
        )
        _reponse = self._client.get("/nouveau-dossier")
        self.assertEqual(_reponse.status_code, 200)
        _bloc = re.search(
            r'<select id="prestation".*?</select>',
            _reponse.text,
            re.DOTALL,
        )
        assert _bloc is not None
        self.assertIn('<option value="Mariage" >', _bloc.group(0))
        self.assertIn(
            '<option value="Séance — Grossesse" >', _bloc.group(0)
        )
        self.assertNotIn('id="detail_prestation"', _reponse.text)

    def test_creation_prestation_sans_detail(self) -> None:
        """Choisir « Mariage » (sans détail) crée le couple sans détail (125).

        Valeurs témoins : Alice demande un Mariage sans détail → le
        couple (« Mariage », sans détail) est posé sur le dossier et
        l'écran affiche « Mariage » seul.
        """
        _reponse = self._client.post(
            "/dossier",
            data={
                "personne": "Alice Martin",
                "telephone[]": ["06 11 11 11 11"],
                "prestation": "Mariage",
                "date": "2025-01-14",
                "action_public": "Demande",
            },
        )
        self.assertEqual(_reponse.status_code, 200)
        self.assertIn("/dossier/", str(_reponse.url))
        self.assertIn("Mariage", _reponse.text)
        self.assertNotIn("Mariage — non défini", _reponse.text)
        _base = BaseDonnees(self._chemin_base)
        try:
            _ligne = _base.connexion.execute(
                """
                SELECT pe.nom, pe.detail FROM dossier d
                JOIN prestation pe ON pe.id = d.prestation_id
                ORDER BY d.id LIMIT 1
                """
            ).fetchone()
            self.assertEqual(
                (_ligne["nom"], _ligne["detail"]), ("Mariage", None)
            )
        finally:
            _base.fermer()

    def test_creation_complete_personne_nouvelle(self) -> None:
        """Personne nouvelle + prestation + événement → écran du dossier.

        Valeurs témoins : Alice (06 11 11 11 11, prospect) demande un
        Mariage — Famille le 2025-01-14 → 1 personne, 1 dossier, 1
        événement, redirection vers /dossier/1.
        """
        _reponse = self._client.post(
            "/dossier",
            data={
                "personne": "Alice Martin",
                "telephone[]": ["06 11 11 11 11"],
                "email[]": ["alice@exemple.fr"],
                "statut_contact": "prospect",
                "prestation": "Mariage — Famille",
                "date": "2025-01-14",
                "action_public": "Demande",
                "canal": "mail",
                "commentaire": "Premier contact",
            },
        )
        self.assertEqual(_reponse.status_code, 200)
        self.assertIn("/dossier/", str(_reponse.url))
        self.assertIn("Alice Martin", _reponse.text)
        self.assertIn("Mariage", _reponse.text)
        self.assertIn("Famille", _reponse.text)
        self.assertIn("Demande", _reponse.text)
        _base = BaseDonnees(self._chemin_base)
        try:
            _personne = PersonneRepository(_base).obtenir(1)
            self.assertEqual(_personne.telephones, ("06 11 11 11 11",))
            self.assertEqual(SuiviRepository(_base).compter(), 1)
        finally:
            _base.fermer()

    def test_creation_personne_existante_reutilisee(self) -> None:
        """Une personne existante est réutilisée, une seule fiche.

        Valeurs témoins : Alice (06 11 11 11 11) puis un second
        dossier avec « alice martin » (nom normalisé identique) et un
        nouveau téléphone 06 99 99 99 99 → une seule personne, son
        téléphone est mis à jour (94).
        """
        self._client.post(
            "/dossier",
            data={
                "personne": "Alice Martin",
                "telephone[]": ["06 11 11 11 11"],
                "prestation": "Mariage",
                "date": "2025-01-14",
                "action_public": "Demande",
            },
        )
        # Second dossier pour la même personne (nom normalisé) : le
        # téléphone soumis, non vide, met à jour la fiche (94).
        _reponse = self._client.post(
            "/dossier",
            data={
                "personne": "alice martin",
                "telephone[]": ["06 99 99 99 99"],
                "prestation": "Séances",
                "date": "2025-02-01",
                "action_public": "Demande",
            },
        )
        self.assertEqual(_reponse.status_code, 200)
        _base = BaseDonnees(self._chemin_base)
        try:
            self.assertEqual(
                PersonneRepository(_base).lister(), ["Alice Martin"]
            )
            _personne = PersonneRepository(_base).obtenir(1)
            self.assertEqual(_personne.telephones, ("06 99 99 99 99",))
            self.assertEqual(SuiviRepository(_base).compter(), 2)
        finally:
            _base.fermer()

    def test_creation_sans_evenement_refusee(self) -> None:
        """Sans premier événement (date), aucun dossier n'est créé."""
        _reponse = self._client.post(
            "/dossier",
            data={"personne": "Alice Martin", "prestation": "Mariage",
                  "date": ""},
        )
        self.assertEqual(_reponse.status_code, 400)
        self.assertIn("pas valide (jj/mm/aaaa)", _reponse.text)
        _base = BaseDonnees(self._chemin_base)
        try:
            self.assertEqual(SuiviRepository(_base).compter(), 0)
            self.assertEqual(PersonneRepository(_base).lister(), [])
        finally:
            _base.fermer()

    def test_creation_sans_prestation_defaut_obligatoire(self) -> None:
        """Une prestation vide retombe sur « prestation non définie » (133).

        La liste Prestation du formulaire « + Dossier » propose la
        valeur obligatoire par défaut et n'offre plus de choix vide :
        un POST sans prestation (forgé) est normalisé sur cette valeur.
        """
        _reponse = self._client.post(
            "/dossier",
            data={"personne": "Alice Martin", "prestation": "",
                  "telephone[]": ["06 11 11 11 11"],
                  "date": "2025-01-14"},
            follow_redirects=False,
        )
        self.assertEqual(_reponse.status_code, 303)
        _base = BaseDonnees(self._chemin_base)
        try:
            _cartes = DossierRepository(_base).lister_cartes()
            self.assertEqual(len(_cartes), 1)
            self.assertEqual(
                _cartes[0]["prestation"], "prestation non définie"
            )
        finally:
            _base.fermer()

    def test_creation_telephone_doublon_refuse(self) -> None:
        """Un téléphone déjà pris bloque la création du dossier."""
        self._client.post(
            "/dossier",
            data={"personne": "Alice Martin",
                  "telephone[]": ["06 11 11 11 11"],
                  "prestation": "Mariage",
                  "date": "2025-01-14"},
        )
        _reponse = self._client.post(
            "/dossier",
            data={"personne": "Bob Dupont",
                  "telephone[]": ["06 11 11 11 11"],
                  "prestation": "Mariage",
                  "date": "2025-01-15"},
        )
        self.assertEqual(_reponse.status_code, 400)
        _base = BaseDonnees(self._chemin_base)
        try:
            self.assertEqual(SuiviRepository(_base).compter(), 1)
        finally:
            _base.fermer()

    def test_creation_sans_coordonnee_refusee(self) -> None:
        """Une personne nouvelle sans coordonnée ne peut pas être créée.

        Valeur témoin : POST sans téléphone, email ni Instagram → le
        formulaire est réaffiché (400) avec le message « au moins une
        coordonnée » et rien n'est enregistré.
        """
        _reponse = self._client.post(
            "/dossier",
            data={"personne": "Alice Martin",
                  "telephone[]": [""],
                  "email[]": [""],
                  "instagram[]": [""],
                  "prestation": "Mariage",
                  "date": "2025-01-14"},
        )
        self.assertEqual(_reponse.status_code, 400)
        self.assertIn("au moins", _reponse.text)
        _base = BaseDonnees(self._chemin_base)
        try:
            self.assertEqual(SuiviRepository(_base).compter(), 0)
            self.assertIsNone(
                PersonneRepository(_base).trouver_par_nom("Alice Martin")
            )
        finally:
            _base.fermer()

    def test_creation_coordonnees_multiples(self) -> None:
        """Plusieurs coordonnées par type sont enregistrées (us-175).

        Valeurs témoins : Alice avec deux téléphones, un email et un
        compte Instagram → la fiche porte les trois listes, dans
        l'ordre de saisie.
        """
        self._client.post(
            "/dossier",
            data={"personne": "Alice Martin",
                  "telephone[]": ["06 11 11 11 11", "07 22 22 22 22"],
                  "email[]": ["alice@exemple.fr"],
                  "instagram[]": ["alice.photo"],
                  "prestation": "Mariage",
                  "date": "2025-01-14"},
        )
        _base = BaseDonnees(self._chemin_base)
        try:
            _personne = PersonneRepository(_base).obtenir(1)
            assert _personne is not None
            self.assertEqual(
                _personne.telephones, ("06 11 11 11 11", "07 22 22 22 22")
            )
            self.assertEqual(_personne.emails, ("alice@exemple.fr",))
            self.assertEqual(_personne.instagram, ("alice.photo",))
        finally:
            _base.fermer()

    def test_filtre_telephone_trouve_second_numero(self) -> None:
        """Le filtre téléphone cherche parmi tous les numéros (us-175).

        Valeur témoin : Alice porte « 06 11 11 11 11 » et
        « 07 22 22 22 22 » → le filtre sur le second numéro garde son
        dossier, un numéro inconnu l'exclut.
        """
        self._client.post(
            "/dossier",
            data={"personne": "Alice Martin",
                  "telephone[]": ["06 11 11 11 11", "07 22 22 22 22"],
                  "prestation": "Mariage",
                  "date": "2025-01-14"},
        )
        _reponse = self._client.get("/?filtre_telephone=07 22 22 22 22")
        self.assertEqual(_reponse.status_code, 200)
        self.assertIn("Alice Martin", _reponse.text)
        _reponse = self._client.get("/?filtre_telephone=06 99 99 99 99")
        self.assertNotIn(
            'class="carte-personne">Alice Martin', _reponse.text
        )

    def test_page_nouveau_dossier_embarque_les_donnees(self) -> None:
        """La page « + Dossier » embarque les données de remontée (94).

        Valeurs témoins : dossier pour Alice Martin (06 11 11 11 11,
        alice@exemple.fr, statut prospect du premier événement) puis
        dossier pour Justine Têtu (statut client) → le JSON embarqué
        porte les clés normalisées, les coordonnées et les statuts
        dérivés.
        """
        self._client.post(
            "/dossier",
            data={
                "personne": "Alice Martin",
                "telephone[]": ["06 11 11 11 11"],
                "email[]": ["alice@exemple.fr"],
                "statut_contact": "prospect",
                "prestation": "Mariage",
                "date": "2025-01-14",
                "action_public": "Demande",
            },
        )
        self._client.post(
            "/dossier",
            data={
                "personne": "Justine Têtu",
                "telephone[]": ["07 22 22 22 22"],
                "statut_contact": "client",
                "prestation": "Séances",
                "date": "2025-01-20",
                "action_public": "Demande",
            },
        )
        _reponse = self._client.get("/nouveau-dossier")
        self.assertEqual(_reponse.status_code, 200)
        self.assertIn('id="personnes-connues"', _reponse.text)
        # Clés normalisées : minuscules, sans accents ni espaces.
        self.assertIn('"cle": "alicemartin"', _reponse.text)
        self.assertIn('"cle": "justinetetu"', _reponse.text)
        # Coordonnées et statut dérivé du premier événement.
        self.assertIn('"telephone": ["06 11 11 11 11"]', _reponse.text)
        self.assertIn('"email": ["alice@exemple.fr"]', _reponse.text)
        self.assertIn('"statut": "prospect"', _reponse.text)
        # Statut dérivé « client », définitif une fois cliente.
        self.assertIn('"statut": "client"', _reponse.text)

    def test_coordonnees_personne_existante_mises_a_jour(self) -> None:
        """Téléphone et email non vides mettent à jour la fiche (94)."""
        self._client.post(
            "/dossier",
            data={
                "personne": "Alice Martin",
                "telephone[]": ["06 11 11 11 11"],
                "email[]": ["ancien@exemple.fr"],
                "prestation": "Mariage",
                "date": "2025-01-14",
                "action_public": "Demande",
            },
        )
        _reponse = self._client.post(
            "/dossier",
            data={
                "personne": "Alice Martin",
                "telephone[]": ["06 22 22 22 22"],
                "email[]": ["nouveau@exemple.fr"],
                "prestation": "Séances",
                "date": "2025-02-01",
                "action_public": "Demande",
            },
        )
        self.assertEqual(_reponse.status_code, 200)
        _base = BaseDonnees(self._chemin_base)
        try:
            _personne = PersonneRepository(_base).obtenir(1)
            self.assertEqual(_personne.telephones, ("06 22 22 22 22",))
            self.assertEqual(_personne.emails, ("nouveau@exemple.fr",))
        finally:
            _base.fermer()

    def test_coordonnees_vides_laissent_la_fiche_intacte(self) -> None:
        """Champs vides : les coordonnées enregistrées restent (94)."""
        self._client.post(
            "/dossier",
            data={
                "personne": "Alice Martin",
                "telephone[]": ["06 11 11 11 11"],
                "email[]": ["alice@exemple.fr"],
                "prestation": "Mariage",
                "date": "2025-01-14",
                "action_public": "Demande",
            },
        )
        _reponse = self._client.post(
            "/dossier",
            data={
                "personne": "Alice Martin",
                "prestation": "Séances",
                "date": "2025-02-01",
                "action_public": "Demande",
            },
        )
        self.assertEqual(_reponse.status_code, 200)
        _base = BaseDonnees(self._chemin_base)
        try:
            _personne = PersonneRepository(_base).obtenir(1)
            self.assertEqual(_personne.telephones, ("06 11 11 11 11",))
            self.assertEqual(_personne.emails, ("alice@exemple.fr",))
        finally:
            _base.fermer()

    def test_telephone_d_une_autre_personne_refuse(self) -> None:
        """Le téléphone d'une autre personne est refusé (400, 94).

        Le téléphone de la personne visée reste en revanche valide.
        """
        for _personne, _telephone in (
            ("Alice Martin", "06 11 11 11 11"),
            ("Bob Dupont", "06 22 22 22 22"),
        ):
            self._client.post(
                "/dossier",
                data={
                    "personne": _personne,
                    "telephone[]": [_telephone],
                    "prestation": "Mariage",
                    "date": "2025-01-14",
                    "action_public": "Demande",
                },
            )
        # Téléphone de Bob pour un dossier d'Alice : refus.
        _reponse = self._client.post(
            "/dossier",
            data={
                "personne": "Alice Martin",
                "telephone[]": ["06 22 22 22 22"],
                "prestation": "Séances",
                "date": "2025-02-01",
                "action_public": "Demande",
            },
        )
        self.assertEqual(_reponse.status_code, 400)
        self.assertIn("déjà portée par « Bob Dupont »", _reponse.text)
        _base = BaseDonnees(self._chemin_base)
        try:
            self.assertEqual(SuiviRepository(_base).compter(), 2)
            _personne = PersonneRepository(_base).obtenir(1)
            self.assertEqual(_personne.telephones, ("06 11 11 11 11",))
        finally:
            _base.fermer()
        # Son propre téléphone reste valide : création acceptée.
        _reponse = self._client.post(
            "/dossier",
            data={
                "personne": "Alice Martin",
                "telephone[]": ["06 11 11 11 11"],
                "prestation": "Séances",
                "date": "2025-02-02",
                "action_public": "Demande",
            },
        )
        self.assertEqual(_reponse.status_code, 200)


class TestEcranDossier(unittest.TestCase):
    """Tests de l'écran d'un dossier : événements et ghost (R7, R1-R7)."""

    def setUp(self) -> None:
        """Prépare une base avec un dossier de deux événements."""
        self._dossier = tempfile.TemporaryDirectory()
        self._chemin_base = Path(self._dossier.name) / "test.sqlite3"
        _base = BaseDonnees(self._chemin_base)
        try:
            _referentiels = ReferentielRepository(_base)
            for _table, _valeurs in REFERENTIELS_TEST.items():
                for _valeur in _valeurs:
                    _referentiels.obtenir_ou_creer(_table, _valeur)
            _base.valider()
        finally:
            _base.fermer()
        self._application = ApplicationWeb(self._chemin_base)
        self._client = TestClient(self._application.application)
        _dossier_id = creer_dossier(
            self._chemin_base, "Alice Martin", "Mariage"
        )
        self._client.post(
            "/evenements",
            data={"date": "2025-01-14", "dossier": str(_dossier_id),
                  "action_public": "Demande"},
        )
        self._client.post(
            "/evenements",
            data={"date": "2025-01-20", "dossier": str(_dossier_id),
                  "action_photographe": "Devis"},
        )

    def tearDown(self) -> None:
        """Supprime le dossier temporaire."""
        self._dossier.cleanup()

    def test_detail_affiche_les_evenements(self) -> None:
        """L'écran du dossier liste ses événements dans l'ordre de saisie."""
        _reponse = self._client.get("/dossier/1")
        self.assertEqual(_reponse.status_code, 200)
        self.assertIn("Alice Martin", _reponse.text)
        self.assertIn("Ajouter un événement", _reponse.text)
        self.assertIn('href="/evenements/nouveau?dossier=1"',
                      _reponse.text)
        self.assertIn("Ghost", _reponse.text)
        # Les deux événements du dossier, dans l'ordre de saisie.
        self.assertLess(
            _reponse.text.index("Demande"),
            _reponse.text.index("Devis"),
        )
        # La ligne entière mène à la modification (124) : plus de lien
        # « Modifier » en bout de ligne, mais un attribut
        # data-url-modification sur chaque ligne, avec libellé
        # accessible. La suppression reste un lien ordinaire, sous
        # forme d'icône 🗑️ avec aria-label.
        self.assertNotIn(">Modifier</a>", _reponse.text)
        self.assertIn(
            'data-url-modification="/evenements/1/modifier"',
            _reponse.text,
        )
        self.assertIn(
            'aria-label="Modifier l\'événement du 14/01/2025"',
            _reponse.text,
        )
        self.assertIn(
            'data-url-modification="/evenements/2/modifier"',
            _reponse.text,
        )
        self.assertNotIn(">Supprimer</a>", _reponse.text)
        self.assertIn('class="supprimer-evenement"', _reponse.text)
        self.assertIn('href="/evenements/1/supprimer"', _reponse.text)
        self.assertIn(
            'aria-label="Supprimer l\'événement du 14/01/2025"',
            _reponse.text,
        )

    def test_entete_porte_etiquette_du_type_de_personne(self) -> None:
        """L'en-tête du dossier affiche le type en étiquette colorée.

        Valeur témoin : Alice n'a aucun statut stocké dans ce jeu de
        données → étiquette neutre « statut inconnu », aux côtés de
        l'étiquette « État ». Un paiement de la photographe fait ensuite
        passer l'étiquette en vert (``badge-client``).
        """
        _reponse = self._client.get("/dossier/1")
        self.assertEqual(_reponse.status_code, 200)
        self.assertIn('class="badge badge-etat">État', _reponse.text)
        self.assertIn('class="badge">statut inconnu<', _reponse.text)
        self._client.post(
            "/evenements",
            data={"date": "2025-01-25", "dossier": "1",
                  "action_photographe": "Paiement"},
        )
        _reponse = self._client.get("/dossier/1")
        self.assertIn('class="badge badge-client">client<', _reponse.text)

    def test_dossier_inconnu_404(self) -> None:
        """Un identifiant de dossier inconnu renvoie 404."""
        self.assertEqual(self._client.get("/dossier/999").status_code, 404)
        _reponse = self._client.post("/dossier/999/ghost")
        self.assertEqual(_reponse.status_code, 404)

    def test_ajout_evenement_depuis_le_dossier(self) -> None:
        """Le formulaire ouvert depuis le dossier y rattache l'événement
        via un champ caché, avec retour à l'écran du dossier (105)."""
        _reponse = self._client.get("/evenements/nouveau?dossier=1")
        self.assertEqual(_reponse.status_code, 200)
        self.assertNotIn('<select id="dossier"', _reponse.text)
        self.assertIn(
            '<input type="hidden" name="dossier" value="1">',
            _reponse.text,
        )
        _reponse = self._client.post(
            "/evenements",
            data={"date": "2025-02-01", "personne": "Alice Martin",
                  "action_public": "RDV", "dossier": "1"},
        )
        self.assertIn("/dossier/1", str(_reponse.url))
        _base = BaseDonnees(self._chemin_base)
        try:
            _evenement = SuiviRepository(_base).obtenir(3)
        finally:
            _base.fermer()
        assert _evenement is not None
        self.assertEqual(_evenement.dossier_id, 1)

    def test_demande_depuis_le_dossier_ne_reouvre_pas(self) -> None:
        """Une « Demande » saisie depuis l'écran d'un dossier n'ouvre pas
        un nouveau dossier : elle rejoint le dossier du contexte (105)."""
        _reponse = self._client.post(
            "/evenements",
            data={"date": "2025-02-01", "personne": "Alice Martin",
                  "action_public": "Demande", "dossier": "1"},
        )
        self.assertIn("/dossier/1", str(_reponse.url))
        _base = BaseDonnees(self._chemin_base)
        try:
            _evenements = SuiviRepository(_base).lister()
            _nb_dossiers = _base.connexion.execute(
                "SELECT COUNT(*) AS n FROM dossier"
            ).fetchone()["n"]
        finally:
            _base.fermer()
        # Un seul dossier : la demande du contexte n'en a pas ouvert un.
        self.assertEqual(_nb_dossiers, 1)
        for _evenement in _evenements:
            self.assertEqual(_evenement.dossier_id, 1)

    def test_fermeture_ghost_manuelle(self) -> None:
        """Le bouton Ghost ferme le dossier, qui affiche son motif."""
        _reponse = self._client.post("/dossier/1/ghost")
        self.assertEqual(_reponse.status_code, 200)
        self.assertIn("Fermé (Ghost", _reponse.text)
        self.assertNotIn('action="/dossier/1/ghost"', _reponse.text)
        _base = BaseDonnees(self._chemin_base)
        try:
            self.assertEqual(
                DossierRepository(_base).etat_affichage(1), "Ghost"
            )
        finally:
            _base.fermer()

    def test_reeouverture_par_nouvel_evenement(self) -> None:
        """Ajouter un événement à un dossier ghosté le réouvre."""
        self._client.post("/dossier/1/ghost")
        self._client.post(
            "/evenements",
            data={"date": "2025-03-01", "personne": "Alice Martin",
                  "action_photographe": "Relance", "dossier": "1"},
        )
        _base = BaseDonnees(self._chemin_base)
        try:
            _dossier = DossierRepository(_base).obtenir(1)
        finally:
            _base.fermer()
        assert _dossier is not None
        self.assertIsNone(_dossier.fermeture_motif)

    def test_suppression_evenement_revient_au_dossier(self) -> None:
        """Supprimer un événement du dossier redirige vers son écran."""
        _reponse = self._client.post("/evenements/2/supprimer")
        self.assertEqual(_reponse.status_code, 200)
        self.assertIn("/dossier/1", str(_reponse.url))


class TestSuppressionDossierWeb(unittest.TestCase):
    """Tests de la suppression d'un dossier depuis la liste (93).

    Valeurs témoins : Alice (dossier 1, deux événements) et Bob
    (dossier 2, un événement). La suppression confirmée du dossier 1
    efface le dossier et ses deux événements ; Alice et Bob restent
    des personnes, le dossier 2 est intact.
    """

    def setUp(self) -> None:
        """Prépare une base avec deux dossiers d'une personne chacun."""
        self._dossier = tempfile.TemporaryDirectory()
        self._chemin_base = Path(self._dossier.name) / "test.sqlite3"
        _base = BaseDonnees(self._chemin_base)
        try:
            _referentiels = ReferentielRepository(_base)
            for _table, _valeurs in REFERENTIELS_TEST.items():
                for _valeur in _valeurs:
                    _referentiels.obtenir_ou_creer(_table, _valeur)
            _base.valider()
        finally:
            _base.fermer()
        self._application = ApplicationWeb(self._chemin_base)
        self._client = TestClient(self._application.application)
        _dossier_alice = creer_dossier(
            self._chemin_base, "Alice Martin", "Mariage"
        )
        self._client.post(
            "/evenements",
            data={"date": "2025-01-14", "dossier": str(_dossier_alice),
                  "action_public": "Demande"},
        )
        self._client.post(
            "/evenements",
            data={"date": "2025-01-20", "dossier": str(_dossier_alice),
                  "action_photographe": "Devis"},
        )
        _dossier_bob = creer_dossier(
            self._chemin_base, "Bob Dupont", "Séances",
            _date_ouverture="2025-01-22",
        )
        self._client.post(
            "/evenements",
            data={"date": "2025-01-22", "dossier": str(_dossier_bob),
                  "action_public": "Demande"},
        )

    def tearDown(self) -> None:
        """Supprime le dossier temporaire."""
        self._dossier.cleanup()

    def test_icone_sur_chaque_carte(self) -> None:
        """Chaque carte porte une icône corbeille vers la confirmation.

        L'icône est un lien frère du lien principal (pas de lien
        imbriqué) et porte un aria-label explicite.
        """
        _reponse = self._client.get("/")
        self.assertEqual(_reponse.status_code, 200)
        self.assertIn('href="/dossier/1/supprimer"', _reponse.text)
        self.assertIn('href="/dossier/2/supprimer"', _reponse.text)
        self.assertIn(
            'aria-label="Supprimer le dossier de Alice Martin"',
            _reponse.text,
        )
        # Le lien principal de la carte reste intact (93).
        self.assertIn('href="/dossier/1"', _reponse.text)
        self.assertIn("enveloppe-carte-dossier", _reponse.text)

    def test_icone_sur_l_ecran_du_dossier(self) -> None:
        """L'en-tête du dossier porte l'icône à droite du nom (93)."""
        _reponse = self._client.get("/dossier/1")
        self.assertEqual(_reponse.status_code, 200)
        self.assertIn(
            'href="/dossier/1/supprimer?retour=dossier"', _reponse.text
        )
        self.assertIn(
            'aria-label="Supprimer le dossier de Alice Martin"',
            _reponse.text,
        )

    def test_page_confirmation(self) -> None:
        """La page de confirmation rappelle le contenu du dossier.

        Ouverte depuis la liste (sans paramètre), le lien « Non »
        ramène à la liste des dossiers.
        """
        _reponse = self._client.get("/dossier/1/supprimer")
        self.assertEqual(_reponse.status_code, 200)
        self.assertIn("Confirmer la suppression", _reponse.text)
        self.assertIn("Alice Martin", _reponse.text)
        self.assertIn("Mariage", _reponse.text)
        self.assertIn("2", _reponse.text)
        self.assertIn("Cette action est irréversible", _reponse.text)
        self.assertIn('action="/dossier/1/supprimer"', _reponse.text)
        self.assertIn("Non, revenir aux dossiers", _reponse.text)
        self.assertIn('class="discret" href="/"', _reponse.text)

    def test_confirmation_depuis_l_ecran_du_dossier(self) -> None:
        """Depuis l'écran du dossier, « Non » ramène au dossier (93).

        Valeur témoin : l'icône de l'écran du dossier passe
        ``retour=dossier`` ; le lien « Non, revenir au dossier »
        pointe vers ``/dossier/1``.
        """
        _reponse = self._client.get(
            "/dossier/1/supprimer?retour=dossier"
        )
        self.assertEqual(_reponse.status_code, 200)
        self.assertIn("Non, revenir au dossier", _reponse.text)
        self.assertNotIn("Non, revenir aux dossiers", _reponse.text)
        self.assertIn('class="discret" href="/dossier/1"', _reponse.text)
        self.assertNotIn('class="discret" href="/"', _reponse.text)

    def test_dossier_inconnu_404(self) -> None:
        """Un identifiant inconnu renvoie 404 (GET et POST)."""
        self.assertEqual(
            self._client.get("/dossier/999/supprimer").status_code, 404
        )
        self.assertEqual(
            self._client.post("/dossier/999/supprimer").status_code, 404
        )

    def test_suppression_confirmee(self) -> None:
        """Le POST confirmé supprime dossier et événements, puis revient.

        Valeur témoin : dossier 1 (Alice, 2 événements) supprimé ;
        Alice et le dossier 2 de Bob sont intacts.
        """
        _reponse = self._client.post("/dossier/1/supprimer")
        self.assertEqual(_reponse.status_code, 200)
        self.assertIn("/", str(_reponse.url))
        self.assertIn("Dossier supprimé.", _reponse.text)
        # La carte du dossier supprimé n'apparaît plus, celle de Bob si.
        self.assertNotIn('href="/dossier/1"', _reponse.text)
        self.assertIn('href="/dossier/2"', _reponse.text)
        _base = BaseDonnees(self._chemin_base)
        try:
            self.assertIsNone(DossierRepository(_base).obtenir(1))
            _evenements = SuiviRepository(_base).lister()
            self.assertEqual(len(_evenements), 1)
            assert _evenements[0].dossier_id == 2
            # La personne est conservée (93).
            self.assertIsNotNone(
                PersonneRepository(_base).trouver_par_nom("Alice Martin")
            )
        finally:
            _base.fermer()

    def test_ecriture_interdite_depuis_un_autre_site(self) -> None:
        """Une origine externe ne peut pas supprimer un dossier (403)."""
        _reponse = self._client.post(
            "/dossier/1/supprimer",
            headers={"origin": "http://exemple-mechant.fr",
                     "host": "testserver"},
        )
        self.assertEqual(_reponse.status_code, 403)
        _base = BaseDonnees(self._chemin_base)
        try:
            self.assertIsNotNone(DossierRepository(_base).obtenir(1))
        finally:
            _base.fermer()


class TestAlertesInactivite(unittest.TestCase):
    """Tests du bandeau d'alertes et des surbrillances (R1-R7)."""

    def setUp(self) -> None:
        """Prépare une base temporaire et le client de test."""
        self._dossier = tempfile.TemporaryDirectory()
        self._chemin_base = Path(self._dossier.name) / "test.sqlite3"
        _base = BaseDonnees(self._chemin_base)
        try:
            _referentiels = ReferentielRepository(_base)
            for _table, _valeurs in REFERENTIELS_TEST.items():
                for _valeur in _valeurs:
                    _referentiels.obtenir_ou_creer(_table, _valeur)
            _base.valider()
        finally:
            _base.fermer()
        self._application = ApplicationWeb(self._chemin_base)
        self._client = TestClient(self._application.application)

    def tearDown(self) -> None:
        """Supprime le dossier temporaire."""
        self._dossier.cleanup()

    def _creer_dossier(self, _personne: str, _date: str) -> int:
        """Ouvre un dossier par une Demande à la date donnée."""
        _dossier_id = creer_dossier(
            self._chemin_base, _personne, _date_ouverture=_date
        )
        self._client.post(
            "/evenements",
            data={"date": _date, "dossier": str(_dossier_id),
                  "action_public": "Demande"},
        )
        return _dossier_id

    def test_bandeau_masque_sans_alerte(self) -> None:
        """Aucun dossier inactif : pas de bandeau (R1-R7)."""
        _aujourdhui = date.today().isoformat()
        self._creer_dossier("Alice Martin", _aujourdhui)
        _reponse = self._client.get("/")
        self.assertNotIn('class="bandeau bandeau-alertes"', _reponse.text)

    def test_bandeau_compte_les_inactifs(self) -> None:
        """Le bandeau compte sans mouvement (> 7 j) et candidats (> 30 j).

        Valeurs témoins : un dossier actif (hier), un figé (il y a 10
        jours) et un candidat ghost (il y a 40 jours) → bandeau affiche
        1 dossier sans mouvement et 1 candidat au ghosting (R8 :
        catégories disjointes, le candidat ghost ne compte pas comme
        « sans mouvement »).
        """
        from datetime import timedelta
        self._creer_dossier(
            "Actif", (date.today() - timedelta(days=1)).isoformat()
        )
        self._creer_dossier(
            "Figé", (date.today() - timedelta(days=10)).isoformat()
        )
        self._creer_dossier(
            "Ancien", (date.today() - timedelta(days=40)).isoformat()
        )
        _reponse = self._client.get("/")
        self.assertIn('class="bandeau bandeau-alertes"', _reponse.text)
        self.assertIn("1 dossier sans mouvement", _reponse.text)
        self.assertIn("depuis plus de 7 jours", _reponse.text)
        self.assertIn("1 candidat au ghosting", _reponse.text)
        self.assertNotIn("2 dossier", _reponse.text)
        # Surbrillance et badge sur les cartes rendues (palette 92).
        self.assertIn('class="carte-dossier carte-candidat-ghost"',
                      _reponse.text)
        self.assertIn('class="carte-dossier carte-sans-mouvement"',
                      _reponse.text)
        self.assertIn("candidat au ghosting</span>", _reponse.text)

    def test_vue_alerte_sans_mouvement(self) -> None:
        """La vue sans mouvement exclut actifs et candidats ghost (R8)."""
        from datetime import timedelta
        self._creer_dossier(
            "Actif", (date.today() - timedelta(days=1)).isoformat()
        )
        self._creer_dossier(
            "Figé", (date.today() - timedelta(days=10)).isoformat()
        )
        self._creer_dossier(
            "Ancien", (date.today() - timedelta(days=40)).isoformat()
        )
        _reponse = self._client.get("/?alerte=sans_mouvement")
        self.assertIn("Figé", _reponse.text)
        self.assertNotIn("Actif", _reponse.text)
        self.assertNotIn("Ancien", _reponse.text)
        self.assertIn("Vue d'alerte active", _reponse.text)

    def test_vue_alerte_candidat_ghost(self) -> None:
        """La vue candidat ghosting ne garde que les plus de 30 jours."""
        from datetime import timedelta
        self._creer_dossier(
            "Figé", (date.today() - timedelta(days=10)).isoformat()
        )
        self._creer_dossier(
            "Ancien", (date.today() - timedelta(days=40)).isoformat()
        )
        _reponse = self._client.get("/?alerte=candidat_ghost")
        self.assertIn("Ancien", _reponse.text)
        self.assertNotIn("Figé", _reponse.text)

    def test_dossier_ferme_n_alerte_plus(self) -> None:
        """Un dossier ghosté quitte les alertes."""
        from datetime import timedelta
        self._creer_dossier(
            "Ancien", (date.today() - timedelta(days=40)).isoformat()
        )
        self._client.post("/dossier/1/ghost")
        _reponse = self._client.get("/?alerte=candidat_ghost")
        self.assertNotIn("Ancien", _reponse.text)

    def test_code_couleur_des_statuts(self) -> None:
        """Chaque carte porte la classe de couleur de son statut (92).

        Valeurs témoins : dossier actif (hier) → ``carte-en-cours`` ;
        dossier figé (10 jours) → ``carte-sans-mouvement`` ; dossier
        ancien (40 jours) fermé Ghost → ``carte-ghoste`` ; dossier
        refusé → ``carte-ferme``. Le dossier ghosté ne porte plus la
        classe du candidat au ghosting (priorité ghosté).
        """
        from datetime import timedelta
        self._creer_dossier(
            "Actif", (date.today() - timedelta(days=1)).isoformat()
        )
        self._creer_dossier(
            "Figé", (date.today() - timedelta(days=10)).isoformat()
        )
        self._creer_dossier(
            "Ancien", (date.today() - timedelta(days=40)).isoformat()
        )
        self._creer_dossier(
            "Refusé", (date.today() - timedelta(days=1)).isoformat()
        )
        # Le Refus du contact ferme le dossier « Refusé » (règle métier).
        self._client.post(
            "/evenements",
            data={"date": date.today().isoformat(), "personne": "Refusé",
                  "action_public": "Refus", "dossier": "4"},
        )
        # Fermeture manuelle Ghost du dossier « Ancien ».
        self._client.post("/dossier/3/ghost")
        _reponse = self._client.get("/")
        self.assertEqual(_reponse.status_code, 200)
        _html = _reponse.text
        self.assertIn('class="carte-dossier carte-en-cours"', _html)
        self.assertIn('class="carte-dossier carte-sans-mouvement"', _html)
        self.assertIn('class="carte-dossier carte-ghoste"', _html)
        self.assertIn('class="carte-dossier carte-ferme"', _html)
        self.assertNotIn(
            'class="carte-dossier carte-candidat-ghost"', _html
        )

    def test_entete_dossier_meme_code_couleur(self) -> None:
        """L'en-tête de l'écran du dossier suit le code couleur (92).

        Valeurs témoins : un dossier candidat au ghosting (40 jours)
        porte le liseré jaune ``carte-candidat-ghost`` ; un dossier
        actif porte ``carte-en-cours``.
        """
        from datetime import timedelta
        self._creer_dossier(
            "Actif", (date.today() - timedelta(days=1)).isoformat()
        )
        self._creer_dossier(
            "Ancien", (date.today() - timedelta(days=40)).isoformat()
        )
        _detail = self._client.get("/dossier/2")
        self.assertEqual(_detail.status_code, 200)
        self.assertIn('class="entete-dossier carte-candidat-ghost"',
                      _detail.text)
        _detail = self._client.get("/dossier/1")
        self.assertEqual(_detail.status_code, 200)
        self.assertIn('class="entete-dossier carte-en-cours"',
                      _detail.text)

    def test_seuils_parametrables(self) -> None:
        """Le seuil d'alerte se règle via la table parametre."""
        from datetime import timedelta
        _base = BaseDonnees(self._chemin_base)
        try:
            ParametreRepository(_base).definir("seuil_alerte_jours", "3")
            _base.valider()
        finally:
            _base.fermer()
        self._creer_dossier(
            "Figé", (date.today() - timedelta(days=5)).isoformat()
        )
        _reponse = self._client.get("/")
        self.assertIn('class="carte-dossier carte-sans-mouvement"',
                      _reponse.text)

    def test_edition_des_seuils_depuis_listes(self) -> None:
        """Les seuils s'éditent sur l'écran Listes (R1-R7)."""
        _reponse = self._client.get("/listes")
        self.assertEqual(_reponse.status_code, 200)
        self.assertIn("Seuils d'inactivité des dossiers", _reponse.text)
        # Valeurs par défaut affichées : 7 et 30 jours.
        self.assertIn('value="7"', _reponse.text)
        self.assertIn('value="30"', _reponse.text)
        # Enregistrement de nouvelles valeurs.
        _reponse = self._client.post(
            "/listes/parametres",
            data={"seuil_alerte_jours": "3",
                  "seuil_inactivite_jours": "45"},
        )
        # Le message d'apostrophe est échappé dans le rendu HTML.
        self.assertIn(
            "Seuils d&#39;inactivité enregistrés", _reponse.text
        )
        _base = BaseDonnees(self._chemin_base)
        try:
            self.assertEqual(
                ParametreRepository(_base).obtenir("seuil_alerte_jours"),
                "3",
            )
            self.assertEqual(
                ParametreRepository(_base).obtenir(
                    "seuil_inactivite_jours"
                ),
                "45",
            )
        finally:
            _base.fermer()

    def test_edition_seuil_invalide_refusee(self) -> None:
        """Un seuil vide ou non entier est refusé, sans écriture."""
        _reponse = self._client.post(
            "/listes/parametres",
            data={"seuil_alerte_jours": "pas-un-nombre",
                  "seuil_inactivite_jours": "30"},
        )
        self.assertIn("nombres entiers", _reponse.text)
        _base = BaseDonnees(self._chemin_base)
        try:
            self.assertEqual(
                ParametreRepository(_base).obtenir("seuil_alerte_jours"),
                "7",
            )
        finally:
            _base.fermer()


class TestMigrationAutomatiqueOrphelins(unittest.TestCase):
    """Tests du rattachement rétroactif intégré au démarrage (R1-R7)."""

    def test_orphelins_rattaches_au_demarrage(self) -> None:
        """Des événements orphelins préexistants sont rattachés dès le
        lancement de l'application, sans commande manuelle.

        Valeurs témoins : une base héritée avec deux événements
        orphelins (un Devis puis une Demande d'Alice) → au démarrage,
        2 dossiers implicites/explicites créés, 0 orphelin restant.
        """
        self._dossier = tempfile.TemporaryDirectory()
        self.addCleanup(self._dossier.cleanup)
        self._chemin_base = Path(self._dossier.name) / "test.sqlite3"
        _base = BaseDonnees(self._chemin_base)
        try:
            _referentiels = ReferentielRepository(_base)
            for _table, _valeurs in REFERENTIELS_TEST.items():
                for _valeur in _valeurs:
                    _referentiels.obtenir_ou_creer(_table, _valeur)
            _suivi = SuiviRepository(_base)
            _suivi.ajouter(EvenementSuivi(
                date=date(2026, 6, 27), personne="Alice Martin",
                action_photographe="Devis", prestation="Mariage",
            ))
            _suivi.ajouter(EvenementSuivi(
                date=date(2026, 6, 28), personne="Alice Martin",
                action_public="Demande", prestation="Mariage",
            ))
            # Simuler une base héritée : tout est orphelin.
            _base.connexion.execute(
                "UPDATE suivi_activite SET dossier_id = NULL"
            )
            _base.connexion.execute("DELETE FROM dossier_personne")
            _base.connexion.execute("DELETE FROM dossier")
            _base.valider()
        finally:
            _base.fermer()

        _application = ApplicationWeb(self._chemin_base)
        _client = TestClient(_application.application)
        _reponse = _client.get("/")
        self.assertEqual(_reponse.status_code, 200)
        # Les deux dossiers reconstruits apparaissent dans la liste.
        self.assertIn("Alice Martin", _reponse.text)
        _base = BaseDonnees(self._chemin_base)
        try:
            _orphelins = _base.connexion.execute(
                "SELECT COUNT(*) AS n FROM suivi_activite "
                "WHERE dossier_id IS NULL"
            ).fetchone()
            self.assertEqual(int(_orphelins["n"]), 0)
            _dossiers = DossierRepository(_base).lister_cartes()
            self.assertEqual(len(_dossiers), 2)
        finally:
            _base.fermer()


class TestRepriseCycleVie(unittest.TestCase):
    """Tests de la reprise du cycle de vie au démarrage (demande 89).

    Valeurs témoins : une base « d'avant la demande 89 » contient le
    dossier d'Alice Martin (Demande le 2026-03-01, Paiement photographe
    le 2026-03-10) resté ouvert, Alice étant « prospect ». Au
    démarrage du serveur, la passe ferme le dossier (motif
    « Confirmation », 2026-03-10) et fait passer Alice en « client ».
    """

    def setUp(self) -> None:
        """Prépare la base héritée puis démarre le serveur."""
        self._dossier_tmp = tempfile.TemporaryDirectory()
        self._chemin_base = Path(self._dossier_tmp.name) / "test.sqlite3"
        _base = BaseDonnees(self._chemin_base)
        try:
            _referentiels = ReferentielRepository(_base)
            for _table, _valeurs in REFERENTIELS_TEST.items():
                for _valeur in _valeurs:
                    _referentiels.obtenir_ou_creer(_table, _valeur)
            _base.valider()
            _suivi = SuiviRepository(_base)
            _dossiers = DossierRepository(_base)
            _id = _suivi.ajouter(
                EvenementSuivi(
                    date=date.fromisoformat("2026-03-01"),
                    personne="Alice Martin",
                    action_public="Demande",
                    prestation="Mariage",
                )
            )
            _evenement = _suivi.obtenir(_id)
            assert _evenement is not None
            assert _evenement.dossier_id is not None
            _suivi.ajouter(
                EvenementSuivi(
                    date=date.fromisoformat("2026-03-10"),
                    personne="Alice Martin",
                    action_photographe="Paiement",
                    dossier_id=_evenement.dossier_id,
                )
            )
            # Données d'avant la demande 89 : dossier rouvert, Alice
            # sans date de passage client.
            _dossiers.rouvrir_si_ferme(_evenement.dossier_id)
            _base.connexion.execute(
                "UPDATE personne SET date_passage_client = NULL "
                "WHERE nom = 'Alice Martin'"
            )
            _base.valider()
        finally:
            _base.fermer()
        # L'instanciation du serveur déclenche la passe de reprise.
        self._application = ApplicationWeb(self._chemin_base)
        self._client = TestClient(self._application.application)

    def tearDown(self) -> None:
        """Supprime le dossier temporaire."""
        self._dossier_tmp.cleanup()

    def _lire_dossier_1(self) -> tuple[str | None, str | None]:
        """Retourne (motif, date) de fermeture du dossier d'Alice."""
        _base = BaseDonnees(self._chemin_base)
        try:
            _dossier = DossierRepository(_base).obtenir(1)
            assert _dossier is not None
            return (_dossier.fermeture_motif, _dossier.fermeture_date)
        finally:
            _base.fermer()

    def test_demarrage_ferme_et_passe_client(self) -> None:
        """La passe de démarrage ferme le dossier payé et passe Alice en
        « client » (étiquette verte badge-client)."""
        self.assertEqual(
            self._lire_dossier_1(), ("Confirmation", "2026-03-10")
        )
        _reponse = self._client.get("/")
        self.assertEqual(_reponse.status_code, 200)
        self.assertIn('class="badge badge-client">client<', _reponse.text)
        self.assertNotIn('class="badge badge-prospect">prospect<',
                         _reponse.text)
        _base = BaseDonnees(self._chemin_base)
        try:
            _personnes = PersonneRepository(_base)
            _pid = _personnes.trouver_par_nom("Alice Martin")
            assert _pid is not None
            _personne = _personnes.obtenir(_pid)
            assert _personne is not None
            self.assertEqual(_personne.date_passage_client, "2026-03-10")
        finally:
            _base.fermer()

    def test_second_demarrage_sans_changement(self) -> None:
        """Un second démarrage ne referme rien ni ne change la date."""
        self.assertEqual(
            self._lire_dossier_1(), ("Confirmation", "2026-03-10")
        )
        _application2 = ApplicationWeb(self._chemin_base)
        _client2 = TestClient(_application2.application)
        _reponse = _client2.get("/")
        self.assertEqual(_reponse.status_code, 200)
        self.assertEqual(
            self._lire_dossier_1(), ("Confirmation", "2026-03-10")
        )
        _base = BaseDonnees(self._chemin_base)
        try:
            _personnes = PersonneRepository(_base)
            _pid = _personnes.trouver_par_nom("Alice Martin")
            assert _pid is not None
            _personne = _personnes.obtenir(_pid)
            assert _personne is not None
            self.assertEqual(_personne.date_passage_client, "2026-03-10")
        finally:
            _base.fermer()


if __name__ == "__main__":
    unittest.main()


class TestModificationDossier(unittest.TestCase):
    """Tests de la modification des informations d'un dossier (98)."""

    def setUp(self) -> None:
        """Prépare un dossier d'Alice avec prestation « Mariage »."""
        self._dossier = tempfile.TemporaryDirectory()
        self._chemin_base = Path(self._dossier.name) / "test.sqlite3"
        _base = BaseDonnees(self._chemin_base)
        try:
            _referentiels = ReferentielRepository(_base)
            for _table, _valeurs in REFERENTIELS_TEST.items():
                for _valeur in _valeurs:
                    _referentiels.obtenir_ou_creer(_table, _valeur)
            _base.valider()
        finally:
            _base.fermer()
        self._application = ApplicationWeb(self._chemin_base)
        self._client = TestClient(self._application.application)
        self._client.post(
            "/dossier",
            data={
                "personne": "Alice Martin",
                "telephone[]": ["06 11 11 11 11"],
                "email[]": ["alice@exemple.fr"],
                "statut_contact": "prospect",
                "prestation": "Mariage — Famille",
                "date": "2025-01-14",
                "action_public": "Demande",
            },
        )

    def tearDown(self) -> None:
        """Supprime le dossier temporaire."""
        self._dossier.cleanup()

    def _lire_personne(self):
        """Retourne la personne d'Alice avec une connexion indépendante."""
        _base = BaseDonnees(self._chemin_base)
        try:
            _personnes = PersonneRepository(_base)
            _pid = _personnes.trouver_par_nom("Alice Martin")
            return _personnes.obtenir(_pid) if _pid else None
        finally:
            _base.fermer()

    def _id_dossier(self) -> int:
        """Retourne l'identifiant du premier dossier."""
        _base = BaseDonnees(self._chemin_base)
        try:
            return int(
                _base.connexion.execute(
                    "SELECT MIN(id) AS id FROM dossier"
                ).fetchone()["id"]
            )
        finally:
            _base.fermer()

    def test_acces_et_pre_remplissage(self) -> None:
        """Le formulaire ne porte que la prestation (us-176)."""
        _reponse = self._client.get(f"/dossier/{self._id_dossier()}/modifier")
        self.assertEqual(_reponse.status_code, 200)
        self.assertIn("Modifier le dossier", _reponse.text)
        # Le nom de la personne est rappelé en lecture seule ; aucune
        # saisie de coordonnée ni de statut : les personnes du dossier
        # se modifient depuis l'écran du dossier (us-176).
        self.assertIn("Alice Martin", _reponse.text)
        self.assertNotIn('name="telephone[]"', _reponse.text)
        self.assertNotIn('name="email[]"', _reponse.text)
        self.assertNotIn('name="instagram[]"', _reponse.text)
        self.assertNotIn('name="statut_contact"', _reponse.text)
        # La déroulante unique sélectionne le libellé calculé (125).
        self.assertRegex(
            _reponse.text, r'<option value="Mariage — Famille" selected>'
        )
        # Aucun champ d'événement : la modification est hors événements.
        self.assertNotIn('name="date"', _reponse.text)
        self.assertNotIn('name="action_public"', _reponse.text)

    def test_dossier_inconnu_404(self) -> None:
        """Un identifiant inconnu renvoie 404 (GET et POST)."""
        self.assertEqual(
            self._client.get("/dossier/999/modifier").status_code, 404
        )
        self.assertEqual(
            self._client.post("/dossier/999/modifier").status_code, 404
        )

    def test_enregistrement_valide(self) -> None:
        """Prestation mise à jour, personne inchangée, redirection."""
        _id = self._id_dossier()
        _avant = self._lire_personne()
        assert _avant is not None
        _reponse = self._client.post(
            f"/dossier/{_id}/modifier",
            data={"prestation": "Mariage — Château"},
        )
        # Le client de test suit la redirection vers l'écran du dossier.
        self.assertEqual(_reponse.status_code, 200)
        self.assertIn(f"/dossier/{_id}", str(_reponse.url))
        self.assertIn("Dossier modifié.", _reponse.text)
        # Les coordonnées et le statut de la personne sont conservés
        # tels quels (us-176 : la modification du dossier ne les touche
        # plus).
        _personne = self._lire_personne()
        assert _personne is not None
        self.assertEqual(_personne.telephones, _avant.telephones)
        self.assertEqual(_personne.emails, _avant.emails)
        self.assertEqual(_personne.statut, _avant.statut)
        # Le couple inconnu « Château » est créé et posé sur le dossier.
        _base = BaseDonnees(self._chemin_base)
        try:
            _ligne = _base.connexion.execute(
                """
                SELECT pe.nom, pe.detail FROM dossier d
                JOIN prestation pe ON pe.id = d.prestation_id
                WHERE d.id = ?
                """,
                (_id,),
            ).fetchone()
            self.assertEqual(
                (_ligne["nom"], _ligne["detail"]),
                ("Mariage", "Château"),
            )
        finally:
            _base.fermer()
        # L'écran du dossier affiche le bandeau et le nouveau détail.
        _ecran = self._client.get(
            f"/dossier/{_id}?message_info=Dossier%20modifi%C3%A9."
        )
        self.assertIn("Dossier modifié.", _ecran.text)
        self.assertIn("Château", _ecran.text)

    def test_modification_vers_prestation_sans_detail(self) -> None:
        """Changer de prestation vers « Mariage » supprime le détail (125).

        Valeurs témoins : le dossier porte (« Mariage », « Famille ») ;
        après modification avec le libellé « Mariage », il porte
        (« Mariage », sans détail) et l'écran n'affiche plus
        « Famille ».
        """
        _id = self._id_dossier()
        _reponse = self._client.post(
            f"/dossier/{_id}/modifier",
            data={"prestation": "Mariage"},
        )
        self.assertEqual(_reponse.status_code, 200)
        self.assertIn(f"/dossier/{_id}", str(_reponse.url))
        _base = BaseDonnees(self._chemin_base)
        try:
            _ligne = _base.connexion.execute(
                """
                SELECT pe.nom, pe.detail FROM dossier d
                JOIN prestation pe ON pe.id = d.prestation_id
                WHERE d.id = ?
                """,
                (_id,),
            ).fetchone()
            self.assertEqual(
                (_ligne["nom"], _ligne["detail"]), ("Mariage", None)
            )
        finally:
            _base.fermer()
        self.assertNotIn("Mariage — Famille", _reponse.text)

    def test_prestation_inconnue_creee_a_la_volee(self) -> None:
        """Un couple absent de la liste est créé à l'enregistrement."""
        _id = self._id_dossier()
        _reponse = self._client.post(
            f"/dossier/{_id}/modifier",
            data={"prestation": "Séances — Portrait"},
            follow_redirects=False,
        )
        self.assertEqual(_reponse.status_code, 303)
        _base = BaseDonnees(self._chemin_base)
        try:
            _ligne = _base.connexion.execute(
                """
                SELECT pe.nom, pe.detail FROM dossier d
                JOIN prestation pe ON pe.id = d.prestation_id
                WHERE d.id = ?
                """,
                (_id,),
            ).fetchone()
            self.assertEqual(
                (_ligne["nom"], _ligne["detail"]),
                ("Séances", "Portrait"),
            )
        finally:
            _base.fermer()

    def test_prestation_vide_defaut_obligatoire(self) -> None:
        """Une prestation vide retombe sur « prestation non définie » (133).

        La liste Prestation du formulaire de modification propose la
        valeur obligatoire par défaut et n'offre plus de choix vide :
        un POST sans prestation (forgé) est normalisé sur cette valeur.
        """
        _id = self._id_dossier()
        _reponse = self._client.post(
            f"/dossier/{_id}/modifier",
            data={
                "telephone[]": ["06 11 11 11 11"],
                "email[]": ["alice@exemple.fr"],
                "statut_contact": "",
                "prestation": "",
            },
            follow_redirects=False,
        )
        self.assertEqual(_reponse.status_code, 303)
        _base = BaseDonnees(self._chemin_base)
        try:
            _dossier = DossierRepository(_base).obtenir(_id)
            assert _dossier is not None
            self.assertEqual(
                _dossier.prestation, "prestation non définie"
            )
        finally:
            _base.fermer()

    def test_bouton_modifier_sur_l_ecran_du_dossier(self) -> None:
        """L'en-tête du dossier porte l'icône ✏️ vers le formulaire.

        L'icône est identique à celle de la liste (classe, libellé),
        à côté de la corbeille ; plus de bouton « Modifier » en toutes
        lettres dans les actions.
        """
        _id = self._id_dossier()
        _reponse = self._client.get(f"/dossier/{_id}")
        self.assertEqual(_reponse.status_code, 200)
        self.assertIn(
            f'href="/dossier/{_id}/modifier"', _reponse.text
        )
        self.assertIn('class="modifier-dossier"', _reponse.text)
        self.assertIn(
            'aria-label="Modifier les informations du dossier',
            _reponse.text,
        )
        self.assertIn(">✏️</a>", _reponse.text)
        # L'icône ✏️ précède la corbeille dans la ligne du nom.
        _texte = _reponse.text
        self.assertIn(">🗑️</a>", _texte)
        self.assertLess(
            _texte.index(">✏️</a>"), _texte.index(">🗑️</a>")
        )
        # Le bouton « Modifier » en toutes lettres a disparu.
        self.assertNotIn(
            f'class="secondaire" href="/dossier/{_id}/modifier"',
            _reponse.text,
        )

    def test_icone_modification_sur_chaque_carte(self) -> None:
        """Chaque carte de la liste porte l'icône ✏️ vers le formulaire.

        L'icône n'altère ni le lien principal, ni la corbeille.
        """
        self._client.post(
            "/dossier",
            data={
                "personne": "Bob Dupont",
                "telephone[]": ["06 33 33 33 33"],
                "prestation": "Séances",
                "date": "2025-02-01",
                "action_public": "Demande",
            },
        )
        _reponse = self._client.get("/")
        self.assertEqual(_reponse.status_code, 200)
        self.assertEqual(_reponse.text.count('class="modifier-dossier"'), 2)
        self.assertIn('aria-label="Modifier les informations du dossier', _reponse.text)
        self.assertIn(">✏️</a>", _reponse.text)
        # L'icône porte le retour contextuel : annuler depuis la liste
        # ramène à la liste des dossiers.
        _id = self._id_dossier()
        self.assertIn(
            f'href="/dossier/{_id}/modifier?retour=liste"', _reponse.text
        )
        # Le lien principal et la corbeille restent présents.
        self.assertEqual(_reponse.text.count('class="carte-dossier'), 2)
        self.assertEqual(_reponse.text.count('class="supprimer-dossier"'), 2)

    def test_annuler_depuis_le_dossier_revient_au_dossier(self) -> None:
        """Sans paramètre, « Annuler » et « Fermer » ramènent au dossier.

        Valeur témoin : accès par le bouton « Modifier » de l'écran du
        dossier → abandon vers l'écran du dossier.
        """
        _id = self._id_dossier()
        _reponse = self._client.get(f"/dossier/{_id}/modifier")
        self.assertEqual(_reponse.status_code, 200)
        # « Fermer » et « Annuler » pointent vers l'écran du dossier
        # (l'onglet « Dossiers » de la barre compte pour un « / »).
        self.assertEqual(_reponse.text.count(f'href="/dossier/{_id}"'), 2)
        self.assertEqual(_reponse.text.count('href="/"'), 1)

    def test_annuler_depuis_la_liste_revient_aux_dossiers(self) -> None:
        """Avec « retour=liste », l'abandon ramène à la liste.

        Valeur témoin : accès par l'icône ✏️ d'une carte → « Annuler »
        et « Fermer » pointent vers « / ».
        """
        _id = self._id_dossier()
        _reponse = self._client.get(
            f"/dossier/{_id}/modifier?retour=liste"
        )
        self.assertEqual(_reponse.status_code, 200)
        # Onglet « Dossiers » + « Fermer » + « Annuler » pointent vers « / ».
        self.assertEqual(_reponse.text.count('href="/"'), 3)
        self.assertNotIn(f'href="/dossier/{_id}"', _reponse.text)

    def test_enregistrement_depuis_la_liste_revient_aux_dossiers(self) -> None:
        """« Enregistrer » depuis la liste ramène à la liste (98).

        Valeur témoin : formulaire ouvert par l'icône ✏️ d'une carte
        (champ caché « retour=liste ») → redirection 303 vers « / »
        avec le bandeau, et la modification est bien enregistrée.
        """
        _id = self._id_dossier()
        _reponse = self._client.post(
            f"/dossier/{_id}/modifier",
            data={
                "prestation": "Mariage",
                "retour": "liste",
            },
            follow_redirects=False,
        )
        self.assertEqual(_reponse.status_code, 303)
        self.assertEqual(
            _reponse.headers["location"],
            "/?message_info=Dossier%20modifi%C3%A9.",
        )
        # La modification est bien persistée malgré le retour à la liste.
        _base = BaseDonnees(self._chemin_base)
        try:
            _ligne = _base.connexion.execute(
                "SELECT pe.nom FROM dossier d "
                "JOIN prestation pe ON pe.id = d.prestation_id "
                "WHERE d.id = ?",
                (_id,),
            ).fetchone()
            self.assertEqual(_ligne["nom"], "Mariage")
        finally:
            _base.fermer()

    def test_detail_affiche_le_detail_de_la_prestation_du_dossier(self) -> None:
        """Le détail affiché vient de la prestation du dossier (98).

        Valeur témoin : modification du détail en « Château » alors
        qu'aucun événement ne porte ce détail → l'écran du dossier
        affiche « Mariage — Château ».
        """
        _id = self._id_dossier()
        self._client.post(
            f"/dossier/{_id}/modifier",
            data={"prestation": "Mariage — Château"},
        )
        _reponse = self._client.get(f"/dossier/{_id}")
        # Le gabarit insère un saut de ligne : le nom et le détail de la
        # prestation du dossier sont affichés ensemble.
        self.assertRegex(
            _reponse.text, r"Mariage\s*—\s*Château"
        )
        # Le tableau des événements n'a plus de colonne Statut (98).
        self.assertNotIn("<th scope=\"col\">Statut</th>", _reponse.text)

    def test_filtres_statut_et_detail_lus_sur_le_dossier(self) -> None:
        """Les filtres statut et détail lisent le dossier, pas l'événement.

        Valeur témoin : Alice « client » (statut stocké) et prestation
        « Mariage — Château » → le filtre statut=client + détail=Château
        garde son dossier, le filtre détail=Famille l'exclut.
        """
        _id = self._id_dossier()
        self._client.post(
            f"/dossier/{_id}/modifier",
            data={"prestation": "Mariage — Château"},
        )
        # Statut posé directement sur la personne (us-176 : le
        # formulaire de modification du dossier ne porte plus le statut).
        _base = BaseDonnees(self._chemin_base)
        try:
            PersonneRepository(_base).definir_statut(
                self._lire_personne().id, "client"
            )
            _base.valider()
        finally:
            _base.fermer()
        _reponse = self._client.get(
            "/?filtre_statut=client&filtre_detail=Château"
        )
        self.assertEqual(_reponse.status_code, 200)
        self.assertIn("Alice Martin", _reponse.text)
        _reponse = self._client.get("/?filtre_detail=Famille")
        self.assertNotIn('class="carte-personne">Alice Martin', _reponse.text)

    def test_saisie_evenement_sans_champ_statut(self) -> None:
        """Ajout et modification d'événement sans champ statut (98)."""
        _reponse = self._client.get("/evenements/nouveau")
        self.assertNotIn('id="statut_contact"', _reponse.text)
        _id_evenement = 1
        _reponse = self._client.get(
            f"/evenements/{_id_evenement}/modifier"
        )
        self.assertEqual(_reponse.status_code, 200)
        self.assertNotIn('id="statut_contact"', _reponse.text)


def bloc_select(_texte: str, _identifiant: str) -> str:
    """Extrait le bloc HTML d'une liste déroulante par son identifiant."""
    _motif = re.compile(
        r'<select id="' + re.escape(_identifiant) + r'".*?</select>',
        re.DOTALL,
    )
    _bloc = _motif.search(_texte)
    assert _bloc is not None, f"Liste « {_identifiant} » introuvable"
    return _bloc.group(0)


class TestDefautsObligatoiresSaisie(unittest.TestCase):
    """Tests des valeurs obligatoires par défaut dans les listes (133)."""

    def setUp(self) -> None:
        """Prépare une base temporaire amorcée et le client de test."""
        self._dossier = tempfile.TemporaryDirectory()
        self._chemin_base = Path(self._dossier.name) / "test.sqlite3"
        _base = BaseDonnees(self._chemin_base)
        try:
            _referentiels = ReferentielRepository(_base)
            for _table, _valeurs in REFERENTIELS_TEST.items():
                for _valeur in _valeurs:
                    _referentiels.obtenir_ou_creer(_table, _valeur)
            _base.valider()
        finally:
            _base.fermer()
        self._application = ApplicationWeb(self._chemin_base)
        self._client = TestClient(self._application.application)

    def tearDown(self) -> None:
        """Supprime le dossier temporaire (le client est déjà refermé)."""
        self._dossier.cleanup()

    def _ajouter_evenement(self, **_champs) -> int:
        """Ajoute un événement rattaché au dossier d'Alice, retourne son id."""
        _base = BaseDonnees(self._chemin_base)
        try:
            _identifiant = SuiviRepository(_base).ajouter(
                EvenementSuivi(
                    date=date(2026, 6, 28),
                    personne="Alice Martin",
                    **_champs,
                )
            )
            _base.valider()
        finally:
            _base.fermer()
        return _identifiant

    def test_nouveau_dossier_defauts_affiches(self) -> None:
        """« + Dossier » présente les valeurs obligatoires (133).

        Valeurs témoins : prestation « prestation non définie », canaux
        « canal non défini », provenance « provenance non définie »,
        action photographe « Réponse », action du contact
        « Demande » ; le statut, lui, présente « prospect » par
        défaut (133).
        """
        _reponse = self._client.get("/nouveau-dossier")
        self.assertEqual(_reponse.status_code, 200)
        _attendus = {
            "prestation": "prestation non définie",
            "canal": "canal non défini",
            "canal2": "canal non défini",
            "provenance": "provenance non définie",
            "action_photographe": "Réponse",
            "action_public": "Demande",
            "statut_contact": "prospect",
        }
        for _champ, _valeur in _attendus.items():
            _bloc = bloc_select(_reponse.text, _champ)
            self.assertIn(
                f'<option value="{_valeur}" selected>', _bloc, _champ
            )
            self.assertNotIn("<option value=\"\">—", _bloc, _champ)

    def test_saisie_evenement_defauts_et_data_defaut(self) -> None:
        """Le formulaire d'événement porte les défauts et data-defaut (133)."""
        _dossier = creer_dossier(self._chemin_base)
        _reponse = self._client.get(f"/evenements/nouveau?dossier={_dossier}")
        self.assertEqual(_reponse.status_code, 200)
        _attendus = {
            "action_public": "Demande",
            "canal": "canal non défini",
            "canal2": "canal non défini",
            "provenance": "provenance non définie",
            "action_photographe": "Réponse",
        }
        for _champ, _valeur in _attendus.items():
            _bloc = bloc_select(_reponse.text, _champ)
            self.assertIn(
                f'<option value="{_valeur}" selected>', _bloc, _champ
            )
            self.assertIn(f'data-defaut="{_valeur}"', _bloc, _champ)
            self.assertNotIn("<option value=\"\">—", _bloc, _champ)
        # « Tout effacer » restaure les défauts, pas des champs vides.
        self.assertIn("champ.value = champ.dataset.defaut", _reponse.text)

    def test_modification_evenement_valeur_stockee_prime(self) -> None:
        """La valeur stockée prime sur la valeur obligatoire (133).

        Valeur témoin : événement avec canal « instagram » — la liste
        Canal du contact sélectionne « instagram » ; les champs absents
        de l'événement stocké présentent leur valeur obligatoire.
        """
        _dossier = creer_dossier(self._chemin_base)
        _identifiant = self._ajouter_evenement(
            action_public="Demande", canal="instagram",
            dossier_id=_dossier,
        )
        _reponse = self._client.get(f"/evenements/{_identifiant}/modifier")
        self.assertEqual(_reponse.status_code, 200)
        self.assertIn(
            '<option value="instagram" selected>',
            bloc_select(_reponse.text, "canal"),
        )
        self.assertIn(
            '<option value="provenance non définie" selected>',
            bloc_select(_reponse.text, "provenance"),
        )
        self.assertIn(
            '<option value="Réponse" selected>',
            bloc_select(_reponse.text, "action_photographe"),
        )

    def test_modification_evenement_canal_vide_defaut(self) -> None:
        """Un événement sans canal présente « non défini » (133)."""
        _dossier = creer_dossier(self._chemin_base)
        _identifiant = self._ajouter_evenement(dossier_id=_dossier)
        _reponse = self._client.get(f"/evenements/{_identifiant}/modifier")
        self.assertEqual(_reponse.status_code, 200)
        self.assertIn(
            '<option value="canal non défini" selected>',
            bloc_select(_reponse.text, "canal"),
        )

    def test_modification_dossier_sans_prestation_defaut(self) -> None:
        """Un dossier sans prestation présente la valeur par défaut (133)."""
        _dossier = creer_dossier(self._chemin_base, _prestation=None)
        _reponse = self._client.get(f"/dossier/{_dossier}/modifier")
        self.assertEqual(_reponse.status_code, 200)
        _bloc = bloc_select(_reponse.text, "prestation")
        self.assertIn(
            '<option value="prestation non définie" selected>', _bloc
        )
        self.assertNotIn("<option value=\"\">—", _bloc)

    def test_enregistrement_evenement_stockage_explicite(self) -> None:
        """Enregistrer sans toucher aux listes stocke « non défini(e) » (133).

        Valeur témoin : POST du formulaire d'ajout avec tous les champs
        de parcours vides — l'événement stocké porte les valeurs
        obligatoires, aucune colonne de parcours n'est NULL.
        """
        _dossier = creer_dossier(self._chemin_base)
        _reponse = self._client.post(
            "/evenements",
            data={"date": "2026-06-28", "dossier": str(_dossier)},
            follow_redirects=False,
        )
        self.assertEqual(_reponse.status_code, 303)
        _base = BaseDonnees(self._chemin_base)
        try:
            _evenements = SuiviRepository(_base).lister_par_dossier(_dossier)
            self.assertEqual(len(_evenements), 1)
            self.assertEqual(_evenements[0].action_public, "Demande")
            self.assertEqual(_evenements[0].canal, "canal non défini")
            self.assertEqual(
                _evenements[0].provenance, "provenance non définie"
            )
            self.assertEqual(
                _evenements[0].action_photographe, "Réponse"
            )
            self.assertEqual(_evenements[0].canal2, "canal non défini")
        finally:
            _base.fermer()

    def test_reaffichage_erreur_conserve_les_defauts(self) -> None:
        """Le ré-affichage après erreur garde listes et data-defaut (133)."""
        _dossier = creer_dossier(self._chemin_base)
        _reponse = self._client.post(
            "/evenements",
            data={"date": "pas-une-date", "dossier": str(_dossier)},
        )
        self.assertEqual(_reponse.status_code, 400)
        _bloc = bloc_select(_reponse.text, "canal")
        self.assertIn('data-defaut="canal non défini"', _bloc)
        self.assertNotIn("<option value=\"\">—", _bloc)
        self.assertIn("pas valide (jj/mm/aaaa)", _reponse.text)

    def test_action_demande_obligatoire_defaut_inchange(self) -> None:
        """« Demande » obligatoire : retrait refusé, défaut conservé (142).

        Valeurs témoins : le retrait de « Demande » du référentiel du
        contact lève l'erreur des valeurs obligatoires, et le champ
        « Action du contact » du formulaire « + Dossier » présente
        toujours « Demande » avec son data-defaut.
        """
        _base = BaseDonnees(self._chemin_base)
        try:
            with self.assertRaises(ValeurObligatoireError):
                ReferentielRepository(_base).retirer(
                    "action_contact", "Demande"
                )
        finally:
            _base.fermer()
        _reponse = self._client.get("/nouveau-dossier")
        self.assertEqual(_reponse.status_code, 200)
        _bloc = bloc_select(_reponse.text, "action_public")
        self.assertIn('data-defaut="Demande"', _bloc)
        self.assertIn('<option value="Demande" selected>', _bloc)

    def test_kpi_canaux_normalises_apres_renommage(self) -> None:
        """KPI : NULL et valeur obligatoire regroupés après renommage (133).

        Valeur témoin : canal obligatoire renommé « N/D », un événement
        sans canal et un événement portant « N/D » — la normalisation
        les aligne tous deux sur « N/D ». Les actions obligatoires
        (« Demande », « Réponse », 142) ne sont jamais neutralisées :
        une demande reste une demande.
        """
        _base = BaseDonnees(self._chemin_base)
        try:
            self.assertTrue(
                ReferentielRepository(_base).renommer(
                    "canal", "canal non défini", "N/D"
                )
            )
            _base.valider()
            _evenements = [
                EvenementSuivi(
                    date=date(2026, 1, 5), personne="Alice"
                ),
                EvenementSuivi(
                    date=date(2026, 1, 6), personne="Bob", canal="N/D"
                ),
                EvenementSuivi(
                    date=date(2026, 1, 7), personne="Carole",
                    action_public="Demande",
                    action_photographe="Réponse",
                ),
            ]
            _normalises = ApplicationWeb._normaliser_evenements_kpi(
                _base, _evenements
            )
            self.assertEqual(
                [_e.canal for _e in _normalises], ["N/D", "N/D", "N/D"]
            )
            self.assertEqual(
                [_e.canal2 for _e in _normalises], ["N/D", "N/D", "N/D"]
            )
            self.assertEqual(
                _normalises[2].action_public, "Demande"
            )
            self.assertEqual(
                _normalises[2].action_photographe, "Réponse"
            )
        finally:
            _base.fermer()


class TestPersonnesDossierWeb(unittest.TestCase):
    """Gestion des personnes rattachées à un dossier, côté web (us-176)."""

    def setUp(self) -> None:
        """Prépare une base avec un dossier d'Alice et une personne Bob."""
        self._dossier = tempfile.TemporaryDirectory()
        self._chemin_base = Path(self._dossier.name) / "test.sqlite3"
        _base = BaseDonnees(self._chemin_base)
        try:
            _referentiels = ReferentielRepository(_base)
            for _table, _valeurs in REFERENTIELS_TEST.items():
                for _valeur in _valeurs:
                    _referentiels.obtenir_ou_creer(_table, _valeur)
            _base.valider()
        finally:
            _base.fermer()
        self._application = ApplicationWeb(self._chemin_base)
        self._client = TestClient(self._application.application)
        self._dossier_id = creer_dossier(
            self._chemin_base, "Alice Martin", "Mariage"
        )
        _base = BaseDonnees(self._chemin_base)
        try:
            self._bob = PersonneRepository(_base).obtenir_ou_creer(
                "Bob Dupont", ("07 98 76 54 32",)
            )
            _base.valider()
        finally:
            _base.fermer()

    def tearDown(self) -> None:
        """Supprime le dossier temporaire."""
        self._dossier.cleanup()

    def _rattacher_bob(self) -> None:
        """Rattache Bob au dossier du test (par le dépôt)."""
        _base = BaseDonnees(self._chemin_base)
        try:
            DossierRepository(_base).rattacher_personne(
                self._dossier_id, self._bob
            )
            _base.valider()
        finally:
            _base.fermer()

    def test_section_personnes_dossier(self) -> None:
        """L'écran du dossier liste ses personnes, principale d'abord."""
        self._rattacher_bob()
        _reponse = self._client.get(f"/dossier/{self._dossier_id}")
        self.assertEqual(_reponse.status_code, 200)
        self.assertIn("Personnes du dossier", _reponse.text)
        self.assertIn("Ajouter une personne", _reponse.text)
        self.assertIn("contact principal", _reponse.text)
        # La personne secondaire porte un lien de détachement et
        # l'action « principale ».
        self.assertIn(
            f"/dossier/{self._dossier_id}/personne/{self._bob}/detacher",
            _reponse.text,
        )
        self.assertIn(
            f"/dossier/{self._dossier_id}/personne/{self._bob}/principale",
            _reponse.text,
        )

    def test_ajout_personne_existante(self) -> None:
        """Une personne connue est rattachée telle quelle."""
        _reponse = self._client.post(
            f"/dossier/{self._dossier_id}/personne/ajouter",
            data={"personne": "Bob Dupont", "telephone[]": ""},
        )
        self.assertEqual(_reponse.history[-1].status_code, 303)
        self.assertIn("Personne rattachée.", _reponse.text)
        _page = self._client.get(f"/dossier/{self._dossier_id}")
        self.assertIn("Bob Dupont", _page.text)
        # Bob n'est pas principal : Alice reste sur la carte.
        _liste = self._client.get("/")
        self.assertIn("Alice Martin", _liste.text)

    def test_ajout_personne_nouvelle_avec_coordonnees(self) -> None:
        """Une personne nouvelle est créée puis rattachée."""
        _reponse = self._client.post(
            f"/dossier/{self._dossier_id}/personne/ajouter",
            data={"personne": "Marc Dupuis", "telephone[]": "06 11 22 33 44"},
        )
        self.assertEqual(_reponse.history[-1].status_code, 303)
        _page = self._client.get(f"/dossier/{self._dossier_id}")
        self.assertIn("Marc Dupuis", _page.text)
        _base = BaseDonnees(self._chemin_base)
        try:
            _personnes = PersonneRepository(_base)
            _pid = _personnes.trouver_par_nom("Marc Dupuis")
            assert _pid is not None
            _personne = _personnes.obtenir(_pid)
            assert _personne is not None
            self.assertEqual(_personne.telephones, ("06 11 22 33 44",))
        finally:
            _base.fermer()

    def test_ajout_personne_nouvelle_sans_coordonnee_refuse(self) -> None:
        """Une personne nouvelle sans coordonnée est refusée."""
        _reponse = self._client.post(
            f"/dossier/{self._dossier_id}/personne/ajouter",
            data={"personne": "Marc Dupuis", "telephone[]": ""},
        )
        self.assertEqual(_reponse.status_code, 400)
        self.assertIn("au moins un numéro", _reponse.text)

    def test_ajout_personne_deja_rattachee_refuse(self) -> None:
        """Rattacher deux fois la même personne est refusé."""
        self._rattacher_bob()
        _reponse = self._client.post(
            f"/dossier/{self._dossier_id}/personne/ajouter",
            data={"personne": "Bob Dupont", "telephone[]": ""},
        )
        self.assertEqual(_reponse.status_code, 400)
        self.assertIn("déjà rattachée", _reponse.text)

    def test_ajout_coordonnee_d_autre_personne_refuse(self) -> None:
        """Une coordonnée déjà portée par une autre personne est refusée."""
        _reponse = self._client.post(
            f"/dossier/{self._dossier_id}/personne/ajouter",
            data={
                "personne": "Marc Dupuis",
                "telephone[]": "07 98 76 54 32",
            },
        )
        self.assertEqual(_reponse.status_code, 400)
        self.assertIn("déjà", _reponse.text)

    def test_detachement_confirme(self) -> None:
        """La poubelle mène à une confirmation puis détache la personne."""
        self._rattacher_bob()
        _confirmation = self._client.get(
            f"/dossier/{self._dossier_id}/personne/{self._bob}/detacher"
        )
        self.assertEqual(_confirmation.status_code, 200)
        self.assertIn("Bob Dupont", _confirmation.text)
        self.assertIn("Oui, détacher", _confirmation.text)
        _reponse = self._client.post(
            f"/dossier/{self._dossier_id}/personne/{self._bob}/detacher",
        )
        self.assertEqual(_reponse.history[-1].status_code, 303)
        self.assertIn("Personne détachée.", _reponse.text)
        _page = self._client.get(f"/dossier/{self._dossier_id}")
        self.assertNotIn("Bob Dupont", _page.text)
        # La personne reste en base avec ses coordonnées.
        _base = BaseDonnees(self._chemin_base)
        try:
            _personne = PersonneRepository(_base).obtenir(self._bob)
            assert _personne is not None
            self.assertEqual(_personne.telephones, ("07 98 76 54 32",))
        finally:
            _base.fermer()

    def test_detachement_du_principal_refuse(self) -> None:
        """Le contact principal ne peut pas être détaché."""
        _alice = PersonneRepository(
            BaseDonnees(self._chemin_base)
        ).trouver_par_nom("Alice Martin")
        assert _alice is not None
        # La page de confirmation n'offre aucun bouton.
        _confirmation = self._client.get(
            f"/dossier/{self._dossier_id}/personne/{_alice}/detacher"
        )
        self.assertEqual(_confirmation.status_code, 200)
        self.assertNotIn("Oui, détacher", _confirmation.text)
        self.assertIn("contact principal", _confirmation.text)
        # Le POST est refusé avec un message explicite.
        _reponse = self._client.post(
            f"/dossier/{self._dossier_id}/personne/{_alice}/detacher",
        )
        self.assertEqual(_reponse.history[-1].status_code, 303)
        _page = self._client.get(f"/dossier/{self._dossier_id}")
        self.assertIn("contact principal", _page.text)
        self.assertIn("Alice Martin", _page.text)

    def test_modification_par_clic_sur_la_ligne(self) -> None:
        """Chaque ligne de personne mène à son formulaire de modification."""
        self._rattacher_bob()
        _reponse = self._client.get(f"/dossier/{self._dossier_id}")
        self.assertIn(
            "data-url-modification="
            f"\"/dossier/{self._dossier_id}/personne/{self._bob}/modifier\"",
            _reponse.text,
        )
        _formulaire = self._client.get(
            f"/dossier/{self._dossier_id}/personne/{self._bob}/modifier"
        )
        self.assertEqual(_formulaire.status_code, 200)
        self.assertIn('value="Bob Dupont"', _formulaire.text)

    def test_modification_nom_et_coordonnees(self) -> None:
        """Le nom et les coordonnées d'une personne rattachée se modifient."""
        self._rattacher_bob()
        _reponse = self._client.post(
            f"/dossier/{self._dossier_id}/personne/{self._bob}/modifier",
            data={
                "personne": "Bob Dupuis",
                "telephone[]": ["07 98 76 54 32", "07 11 22 33 44"],
            },
        )
        self.assertEqual(_reponse.history[-1].status_code, 303)
        self.assertIn("Personne modifiée.", _reponse.text)
        _page = self._client.get(f"/dossier/{self._dossier_id}")
        self.assertIn("Bob Dupuis", _page.text)

    def test_renommage_en_collision_refuse(self) -> None:
        """Renommer une personne sur un nom existant est refusé."""
        self._rattacher_bob()
        _reponse = self._client.post(
            f"/dossier/{self._dossier_id}/personne/{self._bob}/modifier",
            data={"personne": "Alice Martin", "telephone[]": "07 98 76 54 32"},
        )
        self.assertEqual(_reponse.status_code, 400)
        self.assertIn("déjà porté", _reponse.text)

    def test_suppression_totale_coordonnees_refusee(self) -> None:
        """Supprimer toutes les coordonnées d'une personne est refusé.

        Valeur témoin : POST de modification avec les trois listes
        vides → 400 avec le message « au moins une coordonnée », et
        Bob garde son téléphone enregistré.
        """
        self._rattacher_bob()
        _reponse = self._client.post(
            f"/dossier/{self._dossier_id}/personne/{self._bob}/modifier",
            data={
                "personne": "Bob Dupont",
                "telephone[]": "",
                "email[]": "",
                "instagram[]": "",
            },
        )
        self.assertEqual(_reponse.status_code, 400)
        self.assertIn("au moins", _reponse.text)
        _base = BaseDonnees(self._chemin_base)
        try:
            _personne = PersonneRepository(_base).obtenir(self._bob)
            assert _personne is not None
            self.assertEqual(_personne.telephones, ("07 98 76 54 32",))
        finally:
            _base.fermer()

    def test_retrogradation_cliente_refusee(self) -> None:
        """Une cliente ne peut pas redevenir « prospect » (us-176)."""
        self._rattacher_bob()
        _base = BaseDonnees(self._chemin_base)
        try:
            PersonneRepository(_base).definir_statut(self._bob, "client")
            _base.valider()
        finally:
            _base.fermer()
        _reponse = self._client.post(
            f"/dossier/{self._dossier_id}/personne/{self._bob}/modifier",
            data={
                "personne": "Bob Dupont",
                "telephone[]": "07 98 76 54 32",
                "statut_contact": "prospect",
            },
        )
        self.assertEqual(_reponse.status_code, 400)
        self.assertIn("définitif", _reponse.text)
        _base = BaseDonnees(self._chemin_base)
        try:
            _personne = PersonneRepository(_base).obtenir(self._bob)
            assert _personne is not None
            self.assertEqual(_personne.statut, "client")
        finally:
            _base.fermer()

    def test_definition_principale(self) -> None:
        """Le bouton ⭐ désigne la personne comme contact principal."""
        self._rattacher_bob()
        _reponse = self._client.post(
            f"/dossier/{self._dossier_id}/personne/{self._bob}/principale",
        )
        self.assertEqual(_reponse.history[-1].status_code, 303)
        self.assertIn("Contact principal mis à jour.", _reponse.text)
        _liste = self._client.get("/")
        # La carte affiche désormais le nom de la nouvelle principale.
        self.assertIn("Bob Dupont", _liste.text)

    def test_filtre_personne_trouve_une_personne_secondaire(self) -> None:
        """Le filtre personne porte sur toutes les personnes rattachées."""
        self._rattacher_bob()
        _reponse = self._client.get("/?filtre_personne=Bob")
        self.assertIn("Alice Martin", _reponse.text)
        _reponse = self._client.get("/?filtre_personne=Inconnu")
        self.assertNotIn("Alice Martin", _reponse.text)

    def test_evenement_sans_choix_de_personne(self) -> None:
        """Un événement ajouté au dossier porte la personne principale."""
        self._rattacher_bob()
        self._client.post(
            "/evenements",
            data={"date": "2025-01-15", "dossier": str(self._dossier_id),
                  "action_public": "Demande"},
        )
        _base = BaseDonnees(self._chemin_base)
        try:
            _evenement = SuiviRepository(_base).obtenir(1)
            assert _evenement is not None
            self.assertEqual(_evenement.personne, "Alice Martin")
        finally:
            _base.fermer()


class TestFusionDossierWeb(unittest.TestCase):
    """Tests web de la fusion d'un dossier source dans un dossier cible.

    Valeurs témoins : dossier 1 (Alice Martin, principale) et dossier
    2 (Bob Dupont rattaché). La fusion du dossier 2 dans le dossier 1
    transfère personnes et événements, puis supprime le dossier 2.
    """

    def setUp(self) -> None:
        """Prépare une base temporaire avec deux dossiers."""
        self._dossier = tempfile.TemporaryDirectory()
        self._chemin_base = Path(self._dossier.name) / "test.sqlite3"
        _base = BaseDonnees(self._chemin_base)
        try:
            _referentiels = ReferentielRepository(_base)
            for _table, _valeurs in REFERENTIELS_TEST.items():
                for _valeur in _valeurs:
                    _referentiels.obtenir_ou_creer(_table, _valeur)
            _base.valider()
        finally:
            _base.fermer()
        self._application = ApplicationWeb(self._chemin_base)
        self._client = TestClient(self._application.application)
        self._id_cible = creer_dossier(
            self._chemin_base, "Alice Martin", "Mariage"
        )
        self._id_source = creer_dossier(
            self._chemin_base, "Bob Dupont", "Séances",
            _date_ouverture="2025-01-22",
        )

    def tearDown(self) -> None:
        """Supprime le dossier temporaire."""
        self._dossier.cleanup()

    def test_page_fusionne_affiche_la_liste_des_autres_dossiers(self) -> None:
        """Le formulaire de fusion liste les autres dossiers.

        Le numéro du dossier courant (cible) est rappelé sur l'écran.
        """
        _reponse = self._client.get(
            f"/dossier/{self._id_cible}/fusionner"
        )
        self.assertEqual(_reponse.status_code, 200)
        self.assertIn("Fusionner", _reponse.text)
        self.assertIn('name="source_id"', _reponse.text)
        self.assertIn(f"n° {self._id_cible}", _reponse.text)
        self.assertIn(
            f'action="/dossier/{self._id_cible}/fusionner"',
            _reponse.text,
        )

    def test_fusion_confirmee_transfere_personnes_et_evenements(self) -> None:
        """Le POST confirmé rattache personnes, événements, supprime."""
        _reponse = self._client.post(
            f"/dossier/{self._id_cible}/fusionner",
            data={"source_id": str(self._id_source), "confirmer": "oui"},
        )
        # Le client de test suit les redirections : l'affichage final
        # est celui du dossier cible.
        self.assertEqual(_reponse.status_code, 200)
        _base = BaseDonnees(self._chemin_base)
        try:
            _dossiers = DossierRepository(_base)
            self.assertIsNone(_dossiers.obtenir(self._id_source))
            self.assertIsNotNone(_dossiers.obtenir(self._id_cible))
            _rattachees = _dossiers.personnes_dossier(self._id_cible)
            self.assertEqual(
                [_p["nom"] for _p in _rattachees],
                ["Alice Martin", "Bob Dupont"],
            )
        finally:
            _base.fermer()

    def test_fusion_dans_soi_meme_refusee(self) -> None:
        """Un dossier ne peut pas être fusionné avec lui-même (400)."""
        _reponse = self._client.post(
            f"/dossier/{self._id_cible}/fusionner",
            data={"source_id": str(self._id_cible), "confirmer": "oui"},
        )
        self.assertEqual(_reponse.status_code, 400)
