"""Tests du moteur de calcul des indicateurs.

Jeu de données synthétique et anonyme, avec des valeurs attendues calculées
à la main. Les règles testées sont celles documentées dans
``documentation/technique/architecture.md``
(validées le 28/10/2026).
"""

import sys
import unittest
from collections import defaultdict
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from clarke_kpi.kpi.indicateurs import (  # noqa: E402 - chemin ajusté pour les tests
    NbConversions,
    NbDemandes,
    NbProspects,
    RdvParCanal,
    TauxConversion,
    TauxGhosting,
)
from clarke_kpi.suivi import EvenementSuivi  # noqa: E402 - chemin ajusté pour les tests

#: Jeu de données : 2025-01 (Alice répond, Bob et Chloé ghostent),
#: 2025-02 (Dave réserve en ligne puis paie), 2025-03 (Émilie demande
#: sans réponse, Franck demande et confirme).
EVENEMENTS = [
    EvenementSuivi(
        date=date(2025, 1, 10),
        personne="Alice",
        statut_personne="prospect",
        statut_obligatoire="prospect",
        action_public="Demande",
        canal="formulaire de contact",
    ),
    EvenementSuivi(
        date=date(2025, 1, 15),
        personne="Alice",
        action_public="RDV",
        canal="mail",
    ),
    EvenementSuivi(
        date=date(2025, 1, 10),
        personne="Bob",
        statut_personne="prospect",
        statut_obligatoire="prospect",
        action_public="Demande",
        canal="instagram",
    ),
    EvenementSuivi(
        date=date(2025, 1, 12),
        personne="Chloé",
        statut_personne="client",
        statut_obligatoire="client",
        action_public="Demande",
        canal="téléphone",
    ),
    EvenementSuivi(
        date=date(2025, 2, 3),
        personne="Dave",
        statut_personne="prospect",
        statut_obligatoire="prospect",
        action_public="Réservation",
        canal="réservation site",
    ),
    EvenementSuivi(
        date=date(2025, 2, 8),
        personne="Dave",
        action_public="Paiement",
    ),
    EvenementSuivi(
        date=date(2025, 3, 5),
        personne="Émilie",
        statut_personne="prospect",
        statut_obligatoire="prospect",
        action_public="Demande",
        canal="mariages.net",
    ),
    EvenementSuivi(
        date=date(2025, 3, 6),
        personne="Franck",
        statut_personne="prospect",
        statut_obligatoire="prospect",
        action_public="Demande",
        canal="mail",
    ),
    EvenementSuivi(
        date=date(2025, 3, 20),
        personne="Franck",
        action_public="Confirmation",
    ),
    # RDV pris par le photographe (action photographe)
    EvenementSuivi(
        date=date(2025, 1, 15),
        personne="Alice",
        action_photographe="RDV",
        canal2="mail",
    ),
    EvenementSuivi(
        date=date(2025, 2, 9),
        personne="Dave",
        action_photographe="RDV",
        canal2="téléphone",
    ),
]


class TestNbProspects(unittest.TestCase):
    """Tests de l'indicateur « Nombre de prospects »."""

    def test_regroupement_par_mois_et_canal(self) -> None:
        """Les prospects sont comptés par (année, mois, canal)."""
        _lignes = NbProspects().calculer(EVENEMENTS)
        _attendu = [
            ((2025, 1, "formulaire de contact"), 1),  # Alice
            ((2025, 1, "instagram"), 1),  # Bob
            ((2025, 2, "réservation site"), 1),  # Dave
            ((2025, 3, "mail"), 1),  # Franck
            ((2025, 3, "mariages.net"), 1),  # Émilie
        ]
        _obtenu = [(_ligne.dimensions, int(_ligne.valeur)) for _ligne in _lignes]
        self.assertEqual(_obtenu, _attendu)

    def test_client_exclu(self) -> None:
        """Une cliente (Chloé) n'est pas comptée comme prospect."""
        _lignes = NbProspects().calculer(EVENEMENTS)
        _total = sum(int(_ligne.valeur) for _ligne in _lignes)
        self.assertEqual(_total, 5)  # Alice, Bob, Dave, Émilie, Franck

    def test_statut_obligatoire_renomme_toujours_compte(self) -> None:
        """Un statut obligatoire renommé reste compté comme prospect (117).

        Valeur témoin : après renommage du statut « prospect » en
        « lead », le nom réel change mais le rôle canonique porte le
        comptage.
        """
        _evenements = [
            EvenementSuivi(
                date=date(2025, 1, 10),
                personne="Alice",
                statut_personne="lead",
                statut_obligatoire="prospect",
                action_public="Demande",
                canal="mail",
            ),
        ]
        _lignes = NbProspects().calculer(_evenements)
        _obtenu = [
            (_ligne.dimensions, int(_ligne.valeur)) for _ligne in _lignes
        ]
        self.assertEqual(_obtenu, [((2025, 1, "mail"), 1)])


class TestNbDemandes(unittest.TestCase):
    """Tests de l'indicateur « Nombre de demandes »."""

    def test_reservation_comptee_comme_demande(self) -> None:
        """Une réservation en ligne est une demande (règle du classeur)."""
        _lignes = NbDemandes().calculer(EVENEMENTS)
        _canaux_fevrier = [
            _ligne for _ligne in _lignes if _ligne.dimensions[:2] == (2025, 2)
        ]
        self.assertEqual(
            [(_ligne.dimensions[2], int(_ligne.valeur)) for _ligne in _canaux_fevrier],
            [("réservation site", 1)],
        )

    def test_personne_dedoublonnee_par_mois(self) -> None:
        """Une personne ne compte qu'une fois par mois."""
        _evenements_avec_doublon = EVENEMENTS + [
            EvenementSuivi(
                date=date(2025, 1, 20),
                personne="Alice",
                action_public="Demande",
                canal="mail",
            )
        ]
        _lignes = NbDemandes().calculer(_evenements_avec_doublon)
        _janvier = sum(
            int(_ligne.valeur)
            for _ligne in _lignes
            if _ligne.dimensions[:2] == (2025, 1)
        )
        self.assertEqual(_janvier, 3)  # Alice, Bob, Chloé : une seule fois Alice

    def test_evenements_renommes_comptes_comme_demandes(self) -> None:
        """Les événements historiques re-pointés comptent (142).

        Valeur témoin : un événement dont l'action du contact portait
        l'ancienne valeur obligatoire (« action non définie », ex-tiret
        fusionné) porte « Demande » après la migration — il compte
        comme une demande, au même titre qu'une saisie directe.
        """
        _evenements = [
            EvenementSuivi(
                date=date(2025, 8, 1),
                personne="Karine",
                action_public="Demande",
                canal="mail",
            ),
        ]
        _lignes = NbDemandes().calculer(_evenements)
        _aout = sum(
            int(_ligne.valeur)
            for _ligne in _lignes
            if _ligne.dimensions[:2] == (2025, 8)
        )
        self.assertEqual(_aout, 1)

    def test_reponse_photographe_neutre_pour_les_demandes(self) -> None:
        """« Réponse » en action de la photographe n'est pas une demande (142).

        Valeur témoin : un événement portant « Réponse » en action de
        la photographe (défaut de la liste photographe) n'entre dans
        aucun comptage d'indicateur par le fait de cette action — ni
        demandes (colonne contact), ni RDV ni conversions (colonnes
        réservées à ces actions).
        """
        _evenements = [
            EvenementSuivi(
                date=date(2025, 9, 1),
                personne="Léa",
                action_public="Demande",
                canal="mail",
                action_photographe="Réponse",
            ),
        ]
        _lignes = NbDemandes().calculer(_evenements)
        _septembre = sum(
            int(_ligne.valeur)
            for _ligne in _lignes
            if _ligne.dimensions[:2] == (2025, 9)
        )
        # Seule l'action du contact « Demande » compte : 1.
        self.assertEqual(_septembre, 1)
        _rdv = [
            _ligne
            for _ligne in RdvParCanal().calculer(_evenements)
        ]
        self.assertEqual(_rdv, [])


class TestTauxGhosting(unittest.TestCase):
    """Tests de l'indicateur « Taux de ghosting »."""

    def test_calcul_mensuel(self) -> None:
        """Janvier : 1 réponse sur 3 ; février : 1 sur 1 ; mars : 1 sur 2."""
        _detail = TauxGhosting().calculer_detail(EVENEMENTS)
        _par_mois = {(_ligne.annee, _ligne.mois): _ligne for _ligne in _detail}
        self.assertEqual(_par_mois[(2025, 1)].demandes, 3)
        self.assertEqual(_par_mois[(2025, 1)].reponses, 1)  # Alice (RDV)
        self.assertAlmostEqual(_par_mois[(2025, 1)].taux, 2 / 3)
        self.assertAlmostEqual(_par_mois[(2025, 2)].taux, 0.0)
        self.assertAlmostEqual(_par_mois[(2025, 3)].taux, 0.5)

    def test_reponse_sans_demande_du_mois_comptee(self) -> None:
        """Une réponse d'une personne sans demande ce mois-ci est comptée :
        sa demande peut dater du mois précédent (règle validée)."""
        _evenements = EVENEMENTS + [
            EvenementSuivi(
                date=date(2025, 1, 25),
                personne="Gaby",
                action_public="Réponse",
            )
        ]
        _detail = TauxGhosting().calculer_detail(_evenements)
        _janvier = [_ligne for _ligne in _detail if (_ligne.annee, _ligne.mois) == (2025, 1)][0]
        self.assertEqual(_janvier.demandes, 3)
        self.assertEqual(_janvier.reponses, 2)  # Alice, Gaby
        self.assertAlmostEqual(_janvier.taux, 1 / 3)

    def test_taux_borne_a_zero(self) -> None:
        """Plus de réponses que de demandes : le taux ne devient pas négatif."""
        _evenements = [
            EvenementSuivi(
                date=date(2025, 6, 1),
                personne="Hélène",
                action_public="Demande",
                canal="mail",
            ),
            EvenementSuivi(
                date=date(2025, 6, 2),
                personne="Hélène",
                action_public="Réponse",
            ),
            EvenementSuivi(
                date=date(2025, 6, 3),
                personne="Irène",
                action_public="Confirmation",
            ),
        ]
        _detail = TauxGhosting().calculer_detail(_evenements)
        self.assertEqual(_detail[0].demandes, 1)
        self.assertEqual(_detail[0].reponses, 2)
        self.assertEqual(_detail[0].taux, 0.0)

    def test_relance_non_comptee_comme_reponse(self) -> None:
        """Une relance est une action du photographe, pas une réponse :
        une personne dont la seule action est une relance reste ghostée
        (choix documenté, à confirmer avec l'utilisatrice)."""
        _evenements = [
            EvenementSuivi(
                date=date(2025, 7, 1),
                personne="Julie",
                action_public="Demande",
                canal="mail",
            ),
            EvenementSuivi(
                date=date(2025, 7, 10),
                personne="Julie",
                action_public="Relance",
            ),
        ]
        _detail = TauxGhosting().calculer_detail(_evenements)
        self.assertEqual(_detail[0].demandes, 1)
        self.assertEqual(_detail[0].reponses, 0)
        self.assertEqual(_detail[0].taux, 1.0)

    def test_taux_toujours_positif(self) -> None:
        """Le taux est borné à 0, même si les réponses dépassent les demandes."""
        _lignes = TauxGhosting().calculer(EVENEMENTS)
        for _ligne in _lignes:
            self.assertGreaterEqual(_ligne.valeur, 0.0)
            self.assertLessEqual(_ligne.valeur, 1.0)


class TestRdvParCanal(unittest.TestCase):
    """Tests de l'indicateur « RDV par canal »."""

    def test_regroupement_par_annee_et_canal(self) -> None:
        """Les RDV sont comptés par (année, canal de réponse)."""
        _lignes = RdvParCanal().calculer(EVENEMENTS)
        _obtenu = [(_ligne.dimensions, int(_ligne.valeur)) for _ligne in _lignes]
        self.assertEqual(
            _obtenu,
            [((2025, "mail"), 1), ((2025, "téléphone"), 1)],
        )


class TestNbConversions(unittest.TestCase):
    """Tests de l'indicateur « Nombre de conversions »."""

    #: Jeu de données dédié pour les conversions.
    #: Période testée P = mars 2025 ((2025, 3), (2025, 3)).
    #: - Alice : demande janv (avant P), pas de Confirmation → demande ouverte
    #: - Bob : demande janv (avant P), Confirmation fév (avant P) → demande FERMÉE
    #:   (la Confirmation n'est pas dans P mais avant fin P, donc la demande est fermée)
    #: - Chloé : demande mars (dans P), Confirmation mars → demande ouverte + conversion
    #: - Dave : demande fév (avant P), pas de Confirmation → demande ouverte
    #: - Émilie : demande mars (dans P), pas de Confirmation → demande ouverte
    #: - Franck : pas de demande, Confirmation mars → conversion seule (statut (vide), exclue du dépliement)
    _TOUS = [
        EvenementSuivi(
            date=date(2025, 1, 10), personne="Alice",
            statut_personne="prospect",
            statut_obligatoire="prospect",
            action_public="Demande", canal="mail",
        ),
        EvenementSuivi(
            date=date(2025, 1, 10), personne="Bob",
            statut_personne="prospect",
            statut_obligatoire="prospect",
            action_public="Demande", canal="mail",
        ),
        EvenementSuivi(
            date=date(2025, 2, 1), personne="Bob",
            action_photographe="Confirmation",  # avant P, mais ≤ fin P → ferme la demande
        ),
        EvenementSuivi(
            date=date(2025, 2, 5), personne="Dave",
            statut_personne="prospect",
            statut_obligatoire="prospect",
            action_public="Demande", canal="tel",
        ),
        EvenementSuivi(
            date=date(2025, 3, 1), personne="Chloé",
            statut_personne="client",
            statut_obligatoire="client",
            action_public="Demande", canal="mail",
        ),
        EvenementSuivi(
            date=date(2025, 3, 2), personne="Émilie",
            statut_personne="prospect",
            statut_obligatoire="prospect",
            action_public="Demande", canal="site",
        ),
        # Confirmations dans P (mars)
        EvenementSuivi(
            date=date(2025, 3, 10), personne="Bob",
            action_photographe="Confirmation",
        ),
        EvenementSuivi(
            date=date(2025, 3, 12), personne="Chloé",
            action_photographe="Confirmation",
        ),
        EvenementSuivi(
            date=date(2025, 3, 20), personne="Franck",
            action_photographe="Confirmation",
        ),
    ]
    _DEBUT = (2025, 3)
    _FIN = (2025, 3)

    def test_ligne_tous(self) -> None:
        """3 Confirmations dans P (Bob, Chloé, Franck) — total « Tous » pour 2025."""
        _lignes = NbConversions().calculer_periode(
            self._TOUS, self._DEBUT, self._FIN
        )
        _total = sum(
            _l.valeur for _l in _lignes
            if _l.dimensions[0] == "2025" and _l.dimensions[1] == "Tous"
        )
        self.assertEqual(int(_total), 3)

    def test_depliement_par_statut(self) -> None:
        """client=1 (Chloé), prospect=2 (Bob + Franck) pour l'année 2025."""
        _lignes = NbConversions().calculer_periode(
            self._TOUS, self._DEBUT, self._FIN
        )
        _par_statut = {}
        for _l in _lignes:
            if _l.dimensions[0] == "2025" and _l.dimensions[1] in ("client", "prospect"):
                _s = _l.dimensions[1]
                _par_statut[_s] = _par_statut.get(_s, 0) + int(_l.valeur)
        self.assertEqual(_par_statut.get("client"), 1)
        self.assertEqual(_par_statut.get("prospect"), 2)

    def test_confirmation_hors_periode_ignoree(self) -> None:
        """Une Confirmation en avril n'est pas comptée pour P=mars."""
        _ev = self._TOUS + [
            EvenementSuivi(
                date=date(2025, 4, 1), personne="Alice",
                action_photographe="Confirmation",
            )
        ]
        _lignes = NbConversions().calculer_periode(_ev, self._DEBUT, self._FIN)
        _total = sum(
            _l.valeur for _l in _lignes
            if _l.dimensions[0] == "2025" and _l.dimensions[1] == "Tous"
        )
        self.assertEqual(int(_total), 3)  # pas 4

    def test_regroupement_par_annee(self) -> None:
        """Confirmations en 2025 et 2026 → deux blocs année distincts.

        Période = 2025/01 → 2026/12 pour couvrir les deux années.
        Confirmations attendues : 2025 = 3 (Bob fév + Bob mars + Chloé mars + Franck mars = 4 en fait, voir détail), 2026 = 1 (Alice).
        """
        _ev = self._TOUS + [
            EvenementSuivi(
                date=date(2026, 1, 15), personne="Alice",
                action_photographe="Confirmation",
            )
        ]
        _lignes = NbConversions().calculer_periode(_ev, (2025, 1), (2026, 12))
        _annees = {_l.dimensions[0] for _l in _lignes}
        self.assertIn("2025", _annees)
        self.assertIn("2026", _annees)
        _total_2025 = sum(
            _l.valeur for _l in _lignes
            if _l.dimensions[0] == "2025" and _l.dimensions[1] == "Tous"
        )
        _total_2026 = sum(
            _l.valeur for _l in _lignes
            if _l.dimensions[0] == "2026" and _l.dimensions[1] == "Tous"
        )
        # 2025 : Bob fév, Bob mars, Chloé mars, Franck mars = 4
        self.assertEqual(int(_total_2025), 4)
        # 2026 : Alice janvier = 1
        self.assertEqual(int(_total_2026), 1)

    def test_periode_une_seule_annee(self) -> None:
        """Période 2025/03 → 2025/03 : une seule année (2025) dans les lignes."""
        _lignes = NbConversions().calculer_periode(
            self._TOUS, self._DEBUT, self._FIN
        )
        _annees = {_l.dimensions[0] for _l in _lignes}
        self.assertEqual(_annees, {"2025"})

    def test_ligne_tous_presente(self) -> None:
        """Des lignes avec dimensions[1] == 'Tous' existent (cumul par canal)."""
        _lignes = NbConversions().calculer_periode(
            self._TOUS, self._DEBUT, self._FIN
        )
        _tous = [_l for _l in _lignes if _l.dimensions[1] == "Tous"]
        self.assertGreater(len(_tous), 0)

    def test_cumul_annee_sans_double_comptage(self) -> None:
        """Le cumul de l'année = somme des vrais statuts, pas « Tous » + statuts.

        3 Confirmations dans P : total année 2025 = 3 (pas 6 si on comptait
        « Tous » en plus des vrais statuts).
        """
        _lignes = NbConversions().calculer_periode(
            self._TOUS, self._DEBUT, self._FIN
        )
        _total_vrais_statuts = sum(
            _l.valeur for _l in _lignes
            if _l.dimensions[0] == "2025" and _l.dimensions[1] != "Tous"
        )
        _total_tous = sum(
            _l.valeur for _l in _lignes
            if _l.dimensions[0] == "2025" and _l.dimensions[1] == "Tous"
        )
        # « Tous » = somme des vrais statuts (pas un double comptage)
        self.assertEqual(int(_total_vrais_statuts), 3)
        self.assertEqual(int(_total_tous), 3)


class TestTauxConversion(unittest.TestCase):
    """Tests de l'indicateur « Taux de conversion ».

    Formules pour la période P :
    - tx(P, A, statut, canal) = conf(A ∈ P, S, C) / dem(A, non ghostée, S, C) × 100
    - tx(P, A, statut)        = conf(A, S) / dem(A, S) × 100
    - tx(P)                   = conf(P) / dem(ouverture ≤ fin P, non ghostée) × 100

    « Demande non ghostée » (ouverture ≤ fin P, pas limitée à l'année
    sélectionnée) : la personne a au moins une réponse (mêmes critères que
    le taux de ghosting). Une demande conclue par un paiement compte QUAND
    MÊME dans le dénominateur.

    Jeu de données (P = mars 2025, fin = (2025, 3)) :
    - Alice : demande janv (prospect, mail) + réponse → demandeuse
    - Bob : demande mars (prospect, mail) + réponse → demandeur
    - Chloé : demande mars (client, mail) + réponse → demandeuse
    - Dave : demande mars (tel) SANS réponse → ghosté, exclu
    - Erin : demande fév (site) + réponse + Paiement en mars → demande
      payée mais NON ghostée : elle compte quand même dans le dénominateur
    - Franck : demande mars (prospect, mail) + réponse + Confirmation
      (Paiement) en mars → demande payée, compte dans le dénominateur ;
      sa Confirmation compte dans le numérateur
    """

    _TOUS = [
        EvenementSuivi(
            date=date(2025, 1, 10), personne="Alice",
            statut_personne="prospect",
            statut_obligatoire="prospect",
            action_public="Demande", canal="mail",
        ),
        EvenementSuivi(
            date=date(2025, 1, 11), personne="Alice",
            action_public="Échanges",
        ),
        EvenementSuivi(
            date=date(2025, 3, 1), personne="Chloé",
            statut_personne="client",
            statut_obligatoire="client",
            action_public="Demande", canal="mail",
        ),
        EvenementSuivi(
            date=date(2025, 3, 2), personne="Chloé",
            action_public="Réponse",
        ),
        EvenementSuivi(
            date=date(2025, 3, 10), personne="Bob",
            statut_personne="prospect",
            statut_obligatoire="prospect",
            action_public="Demande", canal="mail",
        ),
        EvenementSuivi(
            date=date(2025, 3, 11), personne="Bob",
            action_public="Réponse",
        ),
        EvenementSuivi(
            date=date(2025, 3, 5), personne="Dave",
            statut_personne="prospect",
            statut_obligatoire="prospect",
            action_public="Demande", canal="tel",
        ),
        EvenementSuivi(
            date=date(2025, 2, 1), personne="Erin",
            statut_personne="prospect",
            statut_obligatoire="prospect",
            action_public="Demande", canal="site",
        ),
        EvenementSuivi(
            date=date(2025, 2, 2), personne="Erin",
            action_public="Réponse",
        ),
        EvenementSuivi(
            date=date(2025, 3, 15), personne="Erin",
            action_public="Paiement",
        ),
        EvenementSuivi(
            date=date(2025, 3, 8), personne="Franck",
            statut_personne="prospect",
            statut_obligatoire="prospect",
            action_public="Demande", canal="mail",
        ),
        EvenementSuivi(
            date=date(2025, 3, 9), personne="Franck",
            action_public="Réponse",
        ),
        EvenementSuivi(
            date=date(2025, 3, 20), personne="Franck",
            action_public="Paiement", action_photographe="Confirmation",
        ),
    ]
    _DEBUT = (2025, 3)
    _FIN = (2025, 3)

    def test_taux_tous_mail(self) -> None:
        """tx(P, 2025, « Tous », mail) = 1 conf (Franck) / 4 demandes non
        ghostées (Alice, Bob, Chloé, Franck — Franck payé mais compté) × 100
        = 25 %."""
        _lignes = TauxConversion().calculer_periode(
            self._TOUS, self._DEBUT, self._FIN
        )
        _mail = [_l for _l in _lignes if _l.dimensions == ("2025", "Tous", "mail")][0]
        self.assertAlmostEqual(_mail.valeur, 25.0)

    def test_demande_ghostee_exclue_du_denominateur(self) -> None:
        """Dave (demande tel sans aucune réponse) est ghosté : aucune ligne tel."""
        _lignes = TauxConversion().calculer_periode(
            self._TOUS, self._DEBUT, self._FIN
        )
        self.assertEqual([_l for _l in _lignes if _l.dimensions[2] == "tel"], [])

    def test_demande_conclue_par_paiement_comptee(self) -> None:
        """Une demande payée compte QUAND MÊME dans le dénominateur :
        Erin (site, payée) est présente, et 4 demandes mail (Franck inclus)."""
        _detail = TauxConversion().calculer_detail_periode(
            self._TOUS, self._DEBUT, self._FIN
        )
        _par_cle = {_d.dimensions: _d.demandes for _d in _detail}
        self.assertEqual(_par_cle[("2025", "Tous", "site")], 1)   # Erin payée
        self.assertEqual(_par_cle[("2025", "Tous", "mail")], 4)   # dont Franck payé

    def test_demande_ouverture_avant_periode_comptee(self) -> None:
        """Alice : demande en janvier (avant P) mais ouverture ≤ fin P, non
        ghostée, non conclue → elle compte dans le dénominateur."""
        _detail = TauxConversion().calculer_detail_periode(
            self._TOUS, self._DEBUT, self._FIN
        )
        _par_cle = {_d.dimensions: _d.demandes for _d in _detail}
        self.assertEqual(_par_cle[("2025", "prospect", "mail")], 3)  # Alice + Bob + Franck
        self.assertEqual(_par_cle[("2025", "client", "mail")], 1)  # Chloé

    def test_composante_prospects(self) -> None:
        """tx(P, 2025, prospect, mail) = 1 conf (Franck) / 3 demandes (Alice,
        Bob, Franck) × 100 = 33,3 %."""
        _lignes = TauxConversion().calculer_periode(
            self._TOUS, self._DEBUT, self._FIN
        )
        _l = [_l for _l in _lignes if _l.dimensions == ("2025", "prospect", "mail")][0]
        self.assertAlmostEqual(_l.valeur, 100 / 3)

    def test_composante_client_masquee_a_0(self) -> None:
        """tx(P, 2025, client, mail) = 0/1 = 0 % → canal masqué (pas de ligne)."""
        _lignes = TauxConversion().calculer_periode(
            self._TOUS, self._DEBUT, self._FIN
        )
        self.assertEqual(
            [_l for _l in _lignes if _l.dimensions == ("2025", "client", "mail")], []
        )

    def test_decoupage_par_annee_calendaire(self) -> None:
        """P = 2025/01 → 2026/12 : blocs 2025 et 2026. Zoé (demande non ghostée
        2026, non conclue) compte dans le dénominateur 2026 ; Yan (Confirmation
        2026 seule) dans le numérateur 2026."""
        _ev = self._TOUS + [
            EvenementSuivi(
                date=date(2026, 2, 1), personne="Zoé",
                statut_personne="client",
                statut_obligatoire="client",
                action_public="Demande", canal="tel",
            ),
            EvenementSuivi(
                date=date(2026, 2, 2), personne="Zoé",
                action_public="Réponse",
            ),
            EvenementSuivi(
                date=date(2026, 2, 10), personne="Yan",
                action_public="Paiement", action_photographe="Confirmation",
            ),
        ]
        _lignes = TauxConversion().calculer_periode(_ev, (2025, 1), (2026, 12))
        _racines = {_l.dimensions[0] for _l in _lignes}
        self.assertIn("2025", _racines)
        _detail = TauxConversion().calculer_detail_periode(_ev, (2025, 1), (2026, 12))
        _cles = {_d.dimensions for _d in _detail}
        self.assertIn(("2026", "client", "tel"), _cles)   # demande Zoé
        self.assertIn(("2026", "prospect", "(vide)"), _cles)  # confirmation Yan
        # tx global = 2 conf (Franck 2025 + Yan 2026) / 6 demandes non ghostées
        # (Alice, Bob, Chloé, Franck, Erin, Zoé) = 33,3 %
        _taux = TauxConversion().taux_global_periode(_ev, (2025, 1), (2026, 12))
        self.assertAlmostEqual(_taux, 100 / 3)

    def test_aucune_demande_non_ghostee(self) -> None:
        """Période 2024 : aucune demande ouverte ≤ fin 2024 → aucune ligne."""
        _lignes = TauxConversion().calculer_periode(
            self._TOUS, (2024, 1), (2024, 1)
        )
        self.assertEqual(len(_lignes), 0)

    def test_taux_borne_0_100(self) -> None:
        """Le taux est toujours entre 0 et 100 %."""
        _lignes = TauxConversion().calculer_periode(
            self._TOUS, self._DEBUT, self._FIN
        )
        for _l in _lignes:
            self.assertGreaterEqual(_l.valeur, 0.0)
            self.assertLessEqual(_l.valeur, 100.0)

    def test_statut_vide_devient_prospect(self) -> None:
        """Une Demande avec statut=None est classée 'prospect' (pas '(vide)')."""
        _ev = self._TOUS + [
            EvenementSuivi(
                date=date(2025, 3, 5), personne="TestVide",
                statut_personne=None, action_public="Demande",
            ),
            EvenementSuivi(
                date=date(2025, 3, 10), personne="TestVide",
                action_photographe="Confirmation",
            ),
        ]
        _lignes = NbConversions().calculer_periode(_ev, self._DEBUT, self._FIN)
        _statuts = {_l.dimensions[1] for _l in _lignes}
        self.assertIn("prospect", _statuts)
        self.assertNotIn("(vide)", _statuts)

    def test_statut_premiere_demande(self) -> None:
        """Le statut retenu est celui de la première demande chronologique."""
        _ev = [
            EvenementSuivi(
                date=date(2025, 1, 1), personne="Test",
                statut_personne="prospect",
                statut_obligatoire="prospect",
                action_public="Demande",
            ),
            EvenementSuivi(
                date=date(2025, 3, 15), personne="Test",
                statut_personne="client",
                statut_obligatoire="client",
                action_public="Demande",
            ),
            EvenementSuivi(
                date=date(2025, 3, 20), personne="Test",
                action_photographe="Confirmation",
            ),
        ]
        _lignes = NbConversions().calculer_periode(_ev, (2025, 3), (2025, 3))
        _statuts = {_l.dimensions[1] for _l in _lignes}
        self.assertIn("prospect", _statuts)
        self.assertNotIn("client", _statuts)

    def test_detail_periode_compteurs(self) -> None:
        """Détail demandes/confirmations par (année, « Tous »/statut, canal)."""
        _detail = TauxConversion().calculer_detail_periode(
            self._TOUS, self._DEBUT, self._FIN
        )
        _par_cle = {
            _d.dimensions: (_d.demandes, _d.confirmations) for _d in _detail
        }
        self.assertEqual(_par_cle[("2025", "Tous", "mail")], (4, 1))
        self.assertEqual(_par_cle[("2025", "client", "mail")], (1, 0))
        self.assertEqual(_par_cle[("2025", "prospect", "mail")], (3, 1))
        self.assertEqual(_par_cle[("2025", "Tous", "site")], (1, 0))  # Erin payée, comptée
        self.assertNotIn(("2025", "Tous", "tel"), _par_cle)   # Dave ghosté

    def test_taux_global_recalcule_depuis_compteurs(self) -> None:
        """tx(P) = 1 confirmation (Franck) / 5 demandes non ghostées (Alice,
        Bob, Chloé, Franck, Erin — payés mais comptés) × 100 = 20 %."""
        _taux = TauxConversion().taux_global_periode(
            self._TOUS, self._DEBUT, self._FIN
        )
        self.assertAlmostEqual(_taux, 20.0)

    def test_taux_global_sans_demande(self) -> None:
        """Aucune demande non ghostée ouverte ≤ fin P → tx(P) = 0."""
        _taux = TauxConversion().taux_global_periode(
            self._TOUS, (2024, 1), (2024, 1)
        )
        self.assertEqual(_taux, 0.0)


if __name__ == "__main__":
    unittest.main()
