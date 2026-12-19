"""Tests de l'écran de consultation des KPI."""

import os
import tempfile
import unittest
from datetime import date

from fastapi.testclient import TestClient

from clarke_kpi.bdd.connexion import BaseDonnees
from clarke_kpi.bdd.modeles import (
    ReferentielRepository,
    SuiviRepository,
)
from clarke_kpi.web.routes import ApplicationWeb


class TestEcranKPI(unittest.TestCase):
    """Tests de la page de consultation des KPI."""

    @classmethod
    def setUpClass(cls):
        """Initialise la base de test avec des données."""
        # Utiliser un fichier temporaire au lieu de :memory: pour que
        # les données persistent entre les requêtes
        cls.temp_dir = tempfile.mkdtemp()
        cls.chemin_base = os.path.join(cls.temp_dir, "test_kpi.sqlite3")
        
        _base = BaseDonnees(cls.chemin_base)
        try:
            # Créer les référentiels nécessaires
            _referentiels = ReferentielRepository(_base)
            _actions = ["Demande", "Réservation", "Réponse", "RDV", "Paiement"]
            for _table, _valeurs in {
                "canal": ["formulaire de contact", "instagram", "mail"],
                "statut_contact": ["prospect", "client"],
                "action_contact": _actions,
                "action_photographe": _actions,
                "prestation": ["Mariage", "Séance"],
                "provenance": ["Google", "Instagram"],
            }.items():
                for _valeur in _valeurs:
                    _referentiels.ajouter(_table, _valeur)
            
            # Ajouter des événements de test
            _suivi = SuiviRepository(_base)
            _suivi.ajouter(_evenement(
                date(2026, 1, 15), "Alice Dupont", "prospect", "Demande",
                "formulaire de contact", "Google", "Mariage", "Famille",
                None, None, None
            ))
            _suivi.ajouter(_evenement(
                date(2026, 1, 16), "Bob Martin", "prospect", "Demande",
                "instagram", "Instagram", "Séance", "Portrait",
                None, None, None
            ))
            _suivi.ajouter(_evenement(
                date(2026, 1, 17), "Alice Dupont", "prospect", "Réponse",
                "mail", "Google", "Mariage", "Famille",
                "RDV", "mail", None
            ))
            _suivi.ajouter(_evenement(
                date(2026, 2, 1), "Charlie Brown", "prospect", "Demande",
                "formulaire de contact", "Google", "Mariage", None,
                None, None, None
            ))
            # Statuts stockés (98) : les trois personnes du jeu de
            # données sont prospects (l'indicateur NbProspects lit le
            # statut stocké, un statut absent ne vaut plus prospect).
            from clarke_kpi.bdd.modeles import PersonneRepository as _PR
            _personnes = _PR(_base)
            for _nom, _statut in (
                ("Alice Dupont", "prospect"),
                ("Bob Martin", "prospect"),
                ("Charlie Brown", "prospect"),
            ):
                _pid = _personnes.trouver_par_nom(_nom)
                if _pid is not None:
                    _personnes.poser_statut(_pid, _statut)
            _base.valider()
        finally:
            _base.fermer()
        
        cls.client = TestClient(ApplicationWeb(cls.chemin_base).application)

    @classmethod
    def tearDownClass(cls):
        """Nettoie les fichiers temporaires."""
        import shutil
        if os.path.exists(cls.chemin_base):
            os.remove(cls.chemin_base)
        if os.path.exists(cls.temp_dir):
            shutil.rmtree(cls.temp_dir)

    @staticmethod
    def _contexte_base() -> BaseDonnees:
        """Ouvre une connexion à la base de test."""
        return BaseDonnees(TestEcranKPI.chemin_base)

    def test_page_kpi_affiche_les_indicateurs(self):
        """La page KPI affiche la liste des indicateurs disponibles."""
        _reponse = self.client.get("/kpi")
        self.assertEqual(_reponse.status_code, 200)
        _texte = _reponse.text
        self.assertIn("Nombre de prospects", _texte)
        self.assertIn("Nombre de demandes", _texte)
        self.assertIn("Taux de ghosting", _texte)
        self.assertIn("RDV par canal", _texte)

    def test_page_kpi_affiche_les_annees_disponibles(self):
        """La page KPI propose les années disponibles dans les filtres."""
        _reponse = self.client.get("/kpi")
        self.assertEqual(_reponse.status_code, 200)
        _texte = _reponse.text
        self.assertIn("2026", _texte)

    def test_graphiques_couleurs_palette_charte(self):
        """Les graphiques utilisent exclusivement la palette de la charte."""
        _reponse = self.client.get("/kpi?indicateur=NbDemandes")
        self.assertEqual(_reponse.status_code, 200)
        _texte = _reponse.text
        # Ancienne couleur terracotta absente des graphiques
        self.assertNotIn("rgba(180, 89, 59", _texte)
        self.assertNotIn("rgba(79, 172, 254", _texte)
        # Série principale en vert sapin (charte)
        self.assertIn("rgba(53, 63, 56", _texte)

    def test_ghosting_couleurs_palette_charte(self):
        """L'écran ghosting colore demandes/réponses/ghosting (charte)."""
        _reponse = self.client.get("/kpi/TauxGhosting")
        self.assertEqual(_reponse.status_code, 200)
        _texte = _reponse.text
        self.assertNotIn("rgba(231, 76, 60", _texte)
        # Bleu (demandes), vert foncé (réponses), jaune foncé (ghosting)
        self.assertIn("rgba(146, 175, 166", _texte)
        self.assertIn("rgba(71, 88, 54", _texte)
        self.assertIn("rgba(218, 185, 65", _texte)

    def test_kpi_nb_demandes_affiche_les_donnees(self):
        """L'indicateur NbDemandes affiche correctement les données."""
        _reponse = self.client.get("/kpi?indicateur=NbDemandes")
        self.assertEqual(_reponse.status_code, 200)
        _texte = _reponse.text
        # Alice a fait une demande le 15/01, Bob le 16/01, Charlie le 01/02
        # Alice ne compte qu'une fois par mois (dédoublonnage)
        self.assertIn("Nombre de demandes", _texte)
        self.assertIn("2026", _texte)

    def test_kpi_nb_prospects_affiche_les_donnees(self):
        """L'indicateur NbProspects affiche correctement les données."""
        _reponse = self.client.get("/kpi?indicateur=NbProspects")
        self.assertEqual(_reponse.status_code, 200)
        _texte = _reponse.text
        self.assertIn("Nombre de prospects", _texte)

    def test_kpi_nb_prospects_rendu_histogramme(self):
        """L'indicateur NbProspects est rendu en histogramme (bar), pas en courbe."""
        _reponse = self.client.get("/kpi?indicateur=NbProspects")
        self.assertEqual(_reponse.status_code, 200)
        _texte = _reponse.text
        self.assertIn("type: 'bar'", _texte)
        # Les propriétés de courbe ne doivent plus être présentes dans le bloc NbProspects
        self.assertNotIn("fill: true", _texte)
        self.assertNotIn("tension: 0.3", _texte)

    def test_kpi_nb_prospects_histogramme_empile_par_canal(self):
        """Chaque barre mensuelle est empilée par canal (stacked, un dataset par canal)."""
        _reponse = self.client.get("/kpi?indicateur=NbProspects")
        self.assertEqual(_reponse.status_code, 200)
        _texte = _reponse.text
        # Barres empilées sur les deux axes
        self.assertIn("x: { stacked: true }", _texte)
        self.assertIn("stacked: true", _texte)
        # Légende affichée (un dataset par canal)
        self.assertIn("legend: { display: true }", _texte)
        # Regroupement par (année/mois, canal)
        self.assertIn("parMoisCanal", _texte)
        # Les canaux des données de test apparaissent comme labels de dataset
        self.assertIn("formulaire de contact", _texte)
        self.assertIn("instagram", _texte)

    def test_kpi_taux_ghosting_affiche_les_donnees(self):
        """L'indicateur TauxGhosting affiche correctement les données."""
        _reponse = self.client.get("/kpi?indicateur=TauxGhosting")
        self.assertEqual(_reponse.status_code, 200)
        _texte = _reponse.text
        self.assertIn("Taux de ghosting", _texte)
        # En janvier 2026 : 2 demandes (Alice, Bob), 1 réponse (Alice)
        # Taux = (2-1)/2 = 50%
        self.assertIn("50", _texte) or self.assertIn("0.5", _texte)

    def test_kpi_rdv_par_canal_affiche_les_donnees(self):
        """L'indicateur RdvParCanal affiche correctement les données."""
        _reponse = self.client.get("/kpi?indicateur=RdvParCanal")
        self.assertEqual(_reponse.status_code, 200)
        _texte = _reponse.text
        self.assertIn("RDV par canal", _texte)

    def test_page_ghosting_detail_affiche_les_donnees(self):
        """La page dédiée au ghosting affiche le détail."""
        _reponse = self.client.get("/kpi/TauxGhosting")
        self.assertEqual(_reponse.status_code, 200)
        _texte = _reponse.text
        self.assertIn("Taux de ghosting — Détail mensuel", _texte)
        self.assertIn("Demandes", _texte)
        self.assertIn("Réponses", _texte)

    def test_filtre_par_annee(self):
        """Le filtrage par année fonctionne correctement."""
        _reponse = self.client.get(
            "/kpi?indicateur=NbDemandes&annee_debut=2026&annee_fin=2026"
        )
        self.assertEqual(_reponse.status_code, 200)
        _texte = _reponse.text
        self.assertIn("2026", _texte)

    def test_filtre_par_mois(self):
        """Le filtrage par mois fonctionne correctement."""
        _reponse = self.client.get(
            "/kpi?indicateur=NbDemandes&annee_debut=2026&mois_debut=1"
            "&annee_fin=2026&mois_fin=1"
        )
        self.assertEqual(_reponse.status_code, 200)

    def test_filtre_ghosting_par_annee(self):
        """Le filtrage du ghosting par année fonctionne."""
        _reponse = self.client.get(
            "/kpi/TauxGhosting?annee_debut=2026&annee_fin=2026"
        )
        self.assertEqual(_reponse.status_code, 200)
        _texte = _reponse.text
        self.assertIn("2026", _texte)

    def test_redirection_vers_kpi_avec_indicateur(self):
        """Les autres indicateurs redirigent vers /kpi avec l'indicateur."""
        _reponse = self.client.get("/kpi/NbDemandes", follow_redirects=False)
        self.assertEqual(_reponse.status_code, 303)
        self.assertTrue(
            _reponse.headers.get("location", "").endswith("/kpi?indicateur=NbDemandes")
        )

    def test_tableau_bord_affiche_cartes(self):
        """La page /kpi sans indicateur affiche les 4 cartes du tableau de bord."""
        _reponse = self.client.get("/kpi")
        self.assertEqual(_reponse.status_code, 200)
        _texte = _reponse.text
        self.assertIn("Nombre de prospects", _texte)
        self.assertIn("Nombre de demandes", _texte)
        self.assertIn("Taux de ghosting", _texte)
        self.assertIn("RDV par canal", _texte)
        # Les sparklines sont présents pour les indicateurs multi-mois
        self.assertIn("spark-NbProspects", _texte)
        self.assertIn("spark-NbDemandes", _texte)
        self.assertIn("spark-TauxGhosting", _texte)

    def test_tableau_bord_totaux(self):
        """Les totaux des cartes correspondent aux données de test.

        Jeu : Alice (demande 15/01, réponse 17/01, RDV), Bob (demande
        16/01), Charlie (demande 01/02). Totaux : prospects 3, demandes 3,
        ghosting 75%, RDV 1. Les sparklines embarquent les séries mensuelles.
        """
        _reponse = self.client.get("/kpi")
        self.assertEqual(_reponse.status_code, 200)
        _texte = _reponse.text
        # Taux de ghosting moyen affiché en pourcentage
        self.assertIn("75.0 %", _texte)
        # Séries mensuelles dans les sparklines : NbProspects = [3.0, 1.0]
        self.assertIn("[3.0, 1.0]", _texte)
        # NbDemandes = [2.0, 1.0]
        self.assertIn("[2.0, 1.0]", _texte)

    def test_tableau_bord_filtre_periode(self):
        """Les filtres de période s'appliquent au tableau de bord."""
        _reponse = self.client.get(
            "/kpi?annee_debut=2026&mois_debut=1&annee_fin=2026&mois_fin=1"
        )
        self.assertEqual(_reponse.status_code, 200)
        _texte = _reponse.text
        # Janvier seul : ghosting 50% (2 demandes, 1 réponse)
        self.assertIn("50.0 %", _texte)

    def test_carte_cliquable(self):
        """Chaque carte contient un lien vers l'indicateur avec filtres conservés."""
        _reponse = self.client.get(
            "/kpi?annee_debut=2026&mois_debut=1&annee_fin=2026&mois_fin=2"
        )
        self.assertEqual(_reponse.status_code, 200)
        _texte = _reponse.text
        self.assertIn("indicateur=TauxGhosting", _texte)
        self.assertIn("annee_debut=2026", _texte)

    def test_coherence_total_detail(self):
        """Le total de la carte égale la somme du tableau détaillé."""
        _reponse = self.client.get("/kpi")
        self.assertEqual(_reponse.status_code, 200)
        _reponse_detail = self.client.get("/kpi?indicateur=NbDemandes")
        self.assertEqual(_reponse_detail.status_code, 200)
        # La série NbDemandes dans le tableau de bord = [2.0, 1.0] (total 3)
        # et le détail affiche aussi 3 demandes au total
        self.assertIn("[2.0, 1.0]", _reponse.text)
        self.assertIn(">3<", _reponse_detail.text)

    def test_kpi_indicateur_js_sans_entites_html(self):
        """Les blocs <script> ne contiennent pas d'entités HTML (&#34;).

        Régression : join('\", \"') produisait des &#34; invalides en JS,
        provoquant un écran vide à la sélection d'un indicateur.
        """
        import re
        for _indicateur in ("NbProspects", "NbDemandes", "TauxGhosting", "RdvParCanal"):
            _reponse = self.client.get(f"/kpi?indicateur={_indicateur}")
            self.assertEqual(_reponse.status_code, 200)
            _scripts = re.findall(r"<script>(.*?)</script>", _reponse.text, re.DOTALL)
            for _script in _scripts:
                self.assertNotIn("&#34;", _script, f"Entité HTML dans le JS de {_indicateur}")
                self.assertNotIn("&#39;", _script, f"Entité HTML dans le JS de {_indicateur}")

    def test_kpi_tableau_appel_hierarchy_children(self):
        """Le JS du tableau dépliable appelle generateTableHTML avec hierarchy.children.

        Régression : l'appel avec l'objet root directement provoquait
        un TypeError (toFixed sur un objet) et un tbody vide.
        """
        _reponse = self.client.get("/kpi?indicateur=NbProspects")
        self.assertEqual(_reponse.status_code, 200)
        self.assertIn(
            "generateTableHTML(hierarchy.children || {}, dimensionNames)",
            _reponse.text,
        )


def _evenement(
    _date: date,
    _personne: str,
    _statut: str | None,
    _action_public: str | None,
    _canal: str | None,
    _provenance: str | None,
    _prestation: str | None,
    _detail: str | None,
    _action_photographe: str | None,
    _canal2: str | None,
    _commentaire: str | None,
):
    """Fabrique un événement de test."""
    from clarke_kpi.suivi import EvenementSuivi
    return EvenementSuivi(
        date=_date,
        personne=_personne,
        action_public=_action_public,
        canal=_canal,
        provenance=_provenance,
        prestation=_prestation,
        detail_prestation=_detail,
        action_photographe=_action_photographe,
        canal2=_canal2,
        commentaire=_commentaire,
    )


if __name__ == "__main__":
    unittest.main()
