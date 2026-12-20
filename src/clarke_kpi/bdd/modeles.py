"""Dépôts d'accès aux données de la base SQLite.

Chaque classe de ce module encapsule les requêtes SQL d'un périmètre
(référentiels, personnes, suivi, Google Analytics) : le reste de
l'application ne construit jamais de SQL lui-même.
"""

import unicodedata
from dataclasses import dataclass
from datetime import date

from clarke_kpi.bdd import obligatoires
from clarke_kpi.bdd.connexion import BaseDonnees
from clarke_kpi.suivi import EvenementSuivi

#: Tables de référence autorisées (garde-fou contre l'injection SQL).
TABLES_REFERENTIELLES = (
    "canal",
    "provenance",
    "statut_contact",
    "prestation",
    "action_contact",
    "action_photographe",
)


#: Colonnes qui référencent chaque référentiel, préfixées par leur table
#: (le canal est utilisé à deux endroits du formulaire ; les actions
#: vivent dans deux référentiels distincts depuis 142, chacun référencé
#: par sa colonne du suivi ; la prestation est portée par les
#: événements et les dossiers, le statut par la personne depuis la
#: demande 98).
COLONNES_UTILISATION = {
    "canal": (("suivi_activite", "canal_id"), ("suivi_activite", "canal2_id")),
    "provenance": (("suivi_activite", "provenance_id"),),
    "statut_contact": (("personne", "statut_contact_id"),),
    "prestation": (
        ("suivi_activite", "prestation_id"),
        ("dossier", "prestation_id"),
    ),
    "action_contact": (
        ("suivi_activite", "action_public_id"),
    ),
    "action_photographe": (
        ("suivi_activite", "action_photographe_id"),
    ),
}


#: Séparateur du libellé d'un couple de prestation « Nom — Détail »
#: (la page « Listes » et les formulaires utilisent ce libellé, 98).
SEPARATEUR_COUPLE = " — "


#: Libellé obligatoire du détail « sans détail » d'une prestation
#: (125) : il ne s'agit pas d'une ligne du référentiel ``prestation``
#: mais de l'état « detail » absent des couples. Affiché dans la
#: colonne « Détails » de la page « Listes » et proposé par le
#: formulaire de correction, il ne se renomme pas et ne se retire pas.
DETAIL_NON_DEFINI = "non défini"


def normaliser_detail(_detail: str | None) -> str | None:
    """Normalise un détail de prestation (125).

    Une valeur vide ou « non défini » — le libellé de l'absence de
    détail — devient ``None`` : le couple reste sans détail.
    """
    _texte = (_detail or "").strip()
    if not _texte or _texte == DETAIL_NON_DEFINI:
        return None
    return _texte


def libelle_couple(_nom: str, _detail: str | None) -> str:
    """Libellé lisible d'une prestation : « Nom — Détail » ou le nom seul.

    :param _nom: nom de la prestation.
    :param _detail: détail facultatif (vide ou None = nom seul).
    """
    if _detail:
        return f"{_nom}{SEPARATEUR_COUPLE}{_detail}"
    return _nom


def analyser_libelle_couple(_libelle: str) -> tuple[str, str | None]:
    """Décompose un libellé de couple en (nom, détail).

    Inverse de :func:`libelle_couple` : « Mariage — Famille » donne
    ``("Mariage", "Famille")``, « Mariage » donne ``("Mariage", None)``.
    """
    if SEPARATEUR_COUPLE in _libelle:
        _nom, _detail = _libelle.split(SEPARATEUR_COUPLE, 1)
        return _nom.strip(), _detail.strip() or None
    return _libelle.strip(), None


def cle_tri_alphabetique(_valeur: str) -> str:
    """Clé de tri alphabétique insensible à la casse et aux accents.

    Décompose la valeur (NFD), retire les marques combinantes (diacritiques)
    puis passe en minuscules : « Échantillon » et « echantillon » donnent
    la même clé, l'affichage reste inchangé.

    :param _valeur: valeur d'origine.
    """
    return unicodedata.normalize(
        "NFD", _valeur.casefold()
    )


class ValeurUtiliseeError(Exception):
    """Levée quand on tente de retirer une valeur encore utilisée.

    Une valeur de référentiel référencée par au moins un événement du
    suivi ou un dossier ne peut pas être retirée de sa liste (D75, 98).
    """

    def __init__(self, _table: str, _valeur: str, _utilisations: int) -> None:
        """Mémorise la valeur concernée et son nombre d'utilisations."""
        self.table = _table
        self.valeur = _valeur
        self.utilisations = _utilisations
        super().__init__(
            f"« {_valeur} » ({_table}) est utilisée par "
            f"{_utilisations} événement(s) ou dossier(s)."
        )


class ValeurObligatoireError(Exception):
    """Levée quand on tente de retirer une valeur obligatoire (117).

    Les valeurs obligatoires garantissent le fonctionnement de
    l'application (statuts « client » et « prospect », valeurs
    « non définie » / « non défini ») : elles ne peuvent pas être
    retirées, même non utilisées.
    """

    def __init__(self, _table: str, _valeur: str) -> None:
        """Mémorise la valeur obligatoire concernée."""
        self.table = _table
        self.valeur = _valeur
        super().__init__(
            f"« {_valeur} » ({_table}) est une valeur obligatoire : "
            "elle ne peut pas être retirée."
        )


class CoordonneeUtiliseError(Exception):
    """Levée quand une coordonnée déjà portée par une personne est ressaisie.

    Une coordonnée non vide (téléphone, email, compte Instagram) ne peut
    pas être partagée par deux personnes (us-175) : l'enregistrement est
    refusé avec un message clair.
    """

    def __init__(self, _type: str, _valeur: str, _personne: str) -> None:
        """Mémorise le type, la valeur refusée et la personne qui la porte."""
        self.type = _type
        self.valeur = _valeur
        self.personne = _personne
        super().__init__(
            f"La coordonnée « {_valeur} » ({_type}) est déjà celle de "
            f"« {_personne} »."
        )


class CoordonneeObligatoireError(Exception):
    """Levée quand une personne n'a plus aucune coordonnée (us-175).

    Une personne doit posséder au moins un numéro de téléphone, une
    adresse email ou un compte Instagram : le remplacement de toutes ses
    coordonnées par des listes vides est refusé.
    """

    def __init__(self) -> None:
        """Message clair invitant à renseigner au moins une coordonnée."""
        super().__init__(
            "Une personne doit posséder au moins un numéro de téléphone, "
            "une adresse email ou un compte Instagram."
        )


class PersonneDejaRattacheeError(Exception):
    """Levée quand on rattache au dossier une personne déjà rattachée (176).

    Une personne ne peut figurer qu'une fois dans les personnes d'un
    dossier : la table d'association porte une contrainte d'unicité
    (dossier, personne) que l'écriture ne tente même pas de violer.
    """

    def __init__(self, _nom: str) -> None:
        """Mémorise le nom de la personne déjà rattachée."""
        self.nom = _nom
        super().__init__(
            f"« {_nom} » est déjà rattachée à ce dossier."
        )


class PersonnePrincipaleError(Exception):
    """Levée quand on tente de détacher le contact principal (176).

    Le contact principal ne peut pas être détaché tant qu'il est
    principal : il faut d'abord définir un autre contact principal.
    """

    def __init__(self, _nom: str) -> None:
        """Mémorise le nom du contact principal à préserver."""
        self.nom = _nom
        super().__init__(
            f"« {_nom} » est le contact principal du dossier : "
            "définissez d'abord un autre contact principal pour le "
            "détacher."
        )


#: Types de coordonnées d'une personne : tables porteuses (us-175).
#: Tuple de liste blanche : toute requête ciblant l'une de ces tables
#: passe par lui (même convention que TABLES_REFERENTIELLES).
TABLES_COORDONNEES = (
    "personne_telephone",
    "personne_email",
    "personne_instagram",
)


@dataclass
class Personne:
    """Une personne suivie, avec ses coordonnées structurées (D2, us-175).

    Les coordonnées sont des listes : une personne peut porter plusieurs
    numéros de téléphone, adresses email et comptes Instagram, chacun
    unique parmi toutes les personnes.
    """

    id: int
    nom: str
    #: Numéros de téléphone portés par la personne (ordre d'insertion).
    telephones: tuple[str, ...] = ()
    #: Adresses email portées par la personne (ordre d'insertion).
    emails: tuple[str, ...] = ()
    #: Comptes Instagram portés par la personne (ordre d'insertion).
    instagram: tuple[str, ...] = ()
    #: Statut stocké de la personne (« prospect » ou « client », 98) ;
    #: None = « statut inconnu ».
    statut: str | None = None
    #: Date ISO du passage client, jamais écrasée.
    date_passage_client: str | None = None


@dataclass
class Dossier:
    """Un dossier : une demande et les événements qui en découlent (D2)."""

    id: int
    personne_id: int
    prestation_id: int | None = None
    #: Nom lisible de la prestation (jointure de lecture, jamais saisi).
    prestation: str | None = None
    #: Détail porté par la prestation du dossier (98, jointure de lecture).
    prestation_detail: str | None = None
    date_ouverture: str = ""
    libelle: str | None = None
    #: Motif de fermeture : Confirmation, Refus ou Ghost (None = ouvert).
    fermeture_motif: str | None = None
    #: Date ISO de la fermeture du dossier.
    fermeture_date: str | None = None

    def libelle_affichage(self) -> str:
        """Libellé lisible du dossier pour les listes déroulantes."""
        _texte = self.libelle or self.prestation or "Dossier"
        return f"{_texte} ({self.date_ouverture})"


class ReferentielRepository:
    """Accès en lecture et écriture aux tables de référence.

    Les tables de référence alimentent les listes déroulantes de la saisie
    (issues de l'onglet ``Listes`` du classeur d'origine).
    """

    def __init__(self, _base: BaseDonnees) -> None:
        """Mémorise la connexion à la base."""
        self._base = _base

    def lister(self, _table: str) -> list[str]:
        """Retourne les valeurs actives d'un référentiel, triées par nom.

        Pour ``prestation``, chaque valeur est le libellé du couple
        « Nom — Détail » (une ligne par couple, 98).

        :param _table: nom de la table de référence.
        :raises ValueError: si la table n'est pas un référentiel connu.
        """
        if _table not in TABLES_REFERENTIELLES:
            raise ValueError(f"Table de référence inconnue : {_table}")
        if _table == "prestation":
            _curseur = self._base.connexion.execute(
                "SELECT nom, detail FROM prestation WHERE actif = 1 "
                "ORDER BY nom, COALESCE(detail, '')"
            )
            _libelles = [
                libelle_couple(_ligne["nom"], _ligne["detail"])
                for _ligne in _curseur.fetchall()
            ]
            return sorted(_libelles, key=cle_tri_alphabetique)
        _curseur = self._base.connexion.execute(
            f"SELECT nom FROM {_table} WHERE actif = 1 ORDER BY nom"  # noqa: S608 - table listée blanche
        )
        _valeurs = [_ligne["nom"] for _ligne in _curseur.fetchall()]
        return sorted(_valeurs, key=cle_tri_alphabetique)

    def identifier_couple(
        self, _nom: str, _detail: str | None
    ) -> int | None:
        """Retourne l'identifiant du couple (nom, détail), ou None.

        La comparaison du détail vide et de l'absence de détail est
        identique (``COALESCE``), conformément à l'index unique des
        couples. Une ligne retirée (inactive) est trouvée elle aussi :
        le ré-ajout la réactive.
        """
        _curseur = self._base.connexion.execute(
            "SELECT id FROM prestation "
            "WHERE nom = ? AND COALESCE(detail, '') = COALESCE(?, '')",
            (_nom, _detail or ""),
        )
        _ligne = _curseur.fetchone()
        return _ligne["id"] if _ligne else None

    def obtenir_ou_creer_couple(
        self, _nom: str, _detail: str | None
    ) -> int:
        """Retourne l'identifiant du couple (nom, détail), créé si besoin.

        Un couple retiré est réactivé plutôt que dupliqué (même sémantique
        que :meth:`ajouter`). Le premier enregistreur gagne : les
        enregistrements suivants réutilisent la ligne (98).
        """
        _id = self.identifier_couple(_nom, _detail)
        if _id is not None:
            self._base.connexion.execute(
                "UPDATE prestation SET actif = 1 "
                "WHERE id = ? AND actif = 0",
                (_id,),
            )
            return _id
        _curseur = self._base.connexion.execute(
            "INSERT INTO prestation (nom, detail) VALUES (?, ?)",
            (_nom, _detail or None),
        )
        return int(_curseur.lastrowid)

    def ajouter_prestation(self, _nom: str, _detail: str | None) -> bool:
        """Ajoute une prestation en deux champs séparés (nom, détail).

        Le couple (nom, détail) est créé, ou réactivé s'il existait
        retiré : même sémantique que :meth:`ajouter`. Le nom est requis
        et le séparateur « — » est interdit dans les deux champs, pour
        que les valeurs restent décomposées (125).

        :returns: True si la prestation est désormais dans la liste,
            False si le couple y était déjà (actif).
        :raises ValueError: si le nom est vide ou si un champ contient
            le séparateur « — ».
        """
        _nom = _nom.strip()
        _detail = normaliser_detail(_detail)
        if not _nom:
            raise ValueError(
                "Le nom d'une prestation ne peut pas être vide."
            )
        if SEPARATEUR_COUPLE in _nom or (
            _detail and SEPARATEUR_COUPLE in _detail
        ):
            raise ValueError(
                "Le nom et le détail d'une prestation ne peuvent pas "
                f"contenir le séparateur « {SEPARATEUR_COUPLE.strip()} »."
            )
        _id = self.identifier_couple(_nom, _detail)
        if _id is not None:
            _curseur = self._base.connexion.execute(
                "UPDATE prestation SET actif = 1 WHERE id = ? AND actif = 0",
                (_id,),
            )
            return bool(_curseur.rowcount)
        self.obtenir_ou_creer_couple(_nom, _detail)
        return True

    def lister_prestations(self) -> list[tuple[str, str | None]]:
        """Couples actifs (nom, détail) de la section Prestations (125).

        Une ligne par prestation, triée par nom puis détail ; le
        détail absent vaut None (affiché « non défini »).
        """
        _curseur = self._base.connexion.execute(
            "SELECT nom, detail FROM prestation WHERE actif = 1 "
            "ORDER BY nom, COALESCE(detail, '')"
        )
        return [
            (_ligne["nom"], _ligne["detail"]) for _ligne in _curseur.fetchall()
        ]

    def renommer_prestation(
        self,
        _nom: str,
        _detail: str | None,
        _nouveau_nom: str,
        _nouveau_detail: str | None,
    ) -> bool:
        """Corrige le nom et le détail d'une prestation (125, 133).

        Seule la ligne du couple visé est modifiée : les autres
        prestations portant le même nom ou le même détail ne changent
        pas. Quand le couple cible existe déjà — actif ou retiré —, la
        correction est une **fusion** : les dossiers et événements du
        couple source migrent vers le couple cible, la cible est
        réactivée si besoin et la ligne source disparaît. Fusionner
        la prestation obligatoire dans une autre est refusé : son
        identité suivie ne doit pas disparaître.

        :returns: True si la prestation a été corrigée (ou fusionnée),
            False si elle est introuvable, si la source est la
            prestation obligatoire ou si la correction est sans effet.
        """
        _nom = _nom.strip()
        _detail = normaliser_detail(_detail)
        _nouveau_nom = _nouveau_nom.strip()
        _nouveau_detail = normaliser_detail(_nouveau_detail)
        if not _nom or not _nouveau_nom:
            return False
        if (_nouveau_nom, _nouveau_detail) == (_nom, _detail):
            # Sans changement : la ligne existe, la correction n'a
            # rien à faire.
            return (
                self.identifier_couple(_nom, _detail) is not None
            )
        _id_cible = self.identifier_couple(_nouveau_nom, _nouveau_detail)
        if _id_cible is not None:
            return self._fusionner_prestation(
                self.identifier_couple(_nom, _detail), _id_cible
            )
        _curseur = self._base.connexion.execute(
            "UPDATE prestation SET nom = ?, detail = ? "
            "WHERE nom = ? AND COALESCE(detail, '') = COALESCE(?, '')",
            (_nouveau_nom, _nouveau_detail, _nom, _detail or ""),
        )
        return bool(_curseur.rowcount)

    def _fusionner_prestation(
        self, _id_source: int | None, _id_cible: int
    ) -> bool:
        """Fusionne le couple source dans le couple cible (133).

        Les dossiers et événements référencés par la source migrent
        vers la cible, la cible est réactivée si elle était retirée,
        puis la ligne source disparaît.
        """
        if _id_source is None or _id_source == _id_cible:
            return False
        # La prestation obligatoire ne fusionne pas : son identité
        # suivie (117) doit rester une ligne à elle seule.
        _ligne = self._base.connexion.execute(
            "SELECT nom, detail FROM prestation WHERE id = ?",
            (_id_source,),
        ).fetchone()
        if _ligne is None:
            return False
        if self.est_obligatoire(
            "prestation",
            libelle_couple(_ligne["nom"], _ligne["detail"]),
        ):
            return False
        self._base.connexion.execute(
            "UPDATE dossier SET prestation_id = ? WHERE prestation_id = ?",
            (_id_cible, _id_source),
        )
        self._base.connexion.execute(
            "UPDATE suivi_activite SET prestation_id = ? "
            "WHERE prestation_id = ?",
            (_id_cible, _id_source),
        )
        self._base.connexion.execute(
            "UPDATE prestation SET actif = 1 WHERE id = ? AND actif = 0",
            (_id_cible,),
        )
        self._base.connexion.execute(
            "DELETE FROM prestation WHERE id = ?",
            (_id_source,),
        )
        return True

    def retirer_prestation(self, _nom: str, _detail: str | None) -> bool:
        """Retire une prestation : la ligne du couple seul (125).

        :returns: True si la prestation a été retirée, False si elle
            est introuvable.
        :raises ValeurObligatoireError: pour la prestation obligatoire
            « non définie » (résolue par identité, 117).
        :raises ValeurUtiliseeError: si un événement ou un dossier
            référence la prestation.
        """
        _nom = _nom.strip()
        _detail = (_detail or "").strip() or None
        _libelle = libelle_couple(_nom, _detail)
        if self.est_obligatoire("prestation", _libelle):
            raise ValeurObligatoireError("prestation", _libelle)
        _utilisations = self.compter_utilisation("prestation", _libelle)
        if _utilisations:
            raise ValeurUtiliseeError("prestation", _libelle, _utilisations)
        _curseur = self._base.connexion.execute(
            "UPDATE prestation SET actif = 0 "
            "WHERE nom = ? AND COALESCE(detail, '') = COALESCE(?, '') "
            "AND actif = 1",
            (_nom, _detail or ""),
        )
        return bool(_curseur.rowcount)

    def identifier(self, _table: str, _valeur: str) -> int | None:
        """Retourne l'identifiant d'une valeur d'un référentiel, ou None.

        Pour ``prestation``, la valeur est le libellé du couple
        « Nom — Détail » (98).
        """
        if _table not in TABLES_REFERENTIELLES:
            raise ValueError(f"Table de référence inconnue : {_table}")
        if _table == "prestation":
            _nom, _detail = analyser_libelle_couple(_valeur)
            return self.identifier_couple(_nom, _detail)
        _curseur = self._base.connexion.execute(
            f"SELECT id FROM {_table} WHERE nom = ?",  # noqa: S608 - table listée blanche
            (_valeur,),
        )
        _ligne = _curseur.fetchone()
        return _ligne["id"] if _ligne else None

    def est_active(self, _table: str, _valeur: str) -> bool:
        """Retourne True si la valeur est une valeur active du référentiel.

        Utilisé par la saisie web pour la liste fermée des actions : une
        valeur retirée (``actif = 0``) n'est plus acceptée à la saisie.
        """
        if _table not in TABLES_REFERENTIELLES:
            raise ValueError(f"Table de référence inconnue : {_table}")
        _curseur = self._base.connexion.execute(
            f"SELECT 1 FROM {_table} WHERE nom = ? AND actif = 1",  # noqa: S608 - table listée blanche
            (_valeur,),
        )
        return _curseur.fetchone() is not None

    def obtenir_ou_creer(self, _table: str, _valeur: str) -> int:
        """Retourne l'identifiant d'une valeur, en la créant si nécessaire.

        Utilisé par l'import du classeur : une valeur rencontrée dans le suivi
        mais absente de la liste (par exemple une action saisie librement)
        est ajoutée au référentiel plutôt que perdue. Pour ``prestation``,
        la valeur est le libellé du couple « Nom — Détail » (98).
        """
        if _table == "prestation":
            _nom, _detail = analyser_libelle_couple(_valeur)
            return self.obtenir_ou_creer_couple(_nom, _detail)
        _id = self.identifier(_table, _valeur)
        if _id is not None:
            return _id
        _curseur = self._base.connexion.execute(
            f"INSERT INTO {_table} (nom) VALUES (?)",  # noqa: S608 - table listée blanche
            (_valeur,),
        )
        return int(_curseur.lastrowid)

    def ajouter(self, _table: str, _valeur: str) -> bool:
        """Ajoute une valeur à un référentiel.

        Une valeur qui avait été retirée est remise dans la liste : le
        ré-ajout la réactive plutôt que de créer un doublon.

        :returns: True si la valeur est désormais dans la liste, False si
            elle y était déjà.
        """
        _id = self.identifier(_table, _valeur)
        if _id is not None:
            # Réactive uniquement si la valeur avait été retirée : si elle
            # est déjà dans la liste, il n'y a rien à faire.
            _curseur = self._base.connexion.execute(
                f"UPDATE {_table} SET actif = 1 WHERE id = ? AND actif = 0",  # noqa: S608 - table listée blanche
                (_id,),
            )
            return bool(_curseur.rowcount)
        self.obtenir_ou_creer(_table, _valeur)
        return True

    def renommer(self, _table: str, _ancienne: str, _nouvelle: str) -> bool:
        """Renomme une valeur du référentiel.

        Les événements existants affichent automatiquement le nouveau nom
        (ils référencent la valeur par son identifiant, inchangé). Pour
        ``prestation``, le renommage s'applique au couple « Nom — Détail » :
        seule la ligne du couple est modifiée, les autres couples du même
        nom restent inchangés (98).

        :returns: True si le renommage a eu lieu, False si l'ancienne
            valeur est introuvable ou si le nouveau nom est déjà pris.
        """
        if _table not in TABLES_REFERENTIELLES:
            raise ValueError(f"Table de référence inconnue : {_table}")
        if _table == "prestation":
            _ancien_nom, _ancien_detail = analyser_libelle_couple(_ancienne)
            _nouveau_nom, _nouveau_detail = analyser_libelle_couple(_nouvelle)
            if self.identifier_couple(
                _nouveau_nom, _nouveau_detail
            ) is not None:
                return False
            _curseur = self._base.connexion.execute(
                "UPDATE prestation SET nom = ?, detail = ? "
                "WHERE nom = ? AND COALESCE(detail, '') = COALESCE(?, '')",
                (_nouveau_nom, _nouveau_detail, _ancien_nom, _ancien_detail),
            )
            return bool(_curseur.rowcount)
        if self.identifier(_table, _nouvelle) is not None:
            return False
        _curseur = self._base.connexion.execute(
            f"UPDATE {_table} SET nom = ? WHERE nom = ?",  # noqa: S608 - table listée blanche
            (_nouvelle, _ancienne),
        )
        return bool(_curseur.rowcount)

    def est_obligatoire(self, _table: str, _valeur: str) -> bool:
        """Retourne True si la valeur est une valeur obligatoire (117).

        La résolution passe par l'identifiant de la ligne (identité
        suivie dans ``parametre``) : après un renommage, la valeur reste
        obligatoire. Pour ``prestation``, la valeur est le libellé du
        couple « Nom — Détail ».
        """
        if _table not in TABLES_REFERENTIELLES:
            raise ValueError(f"Table de référence inconnue : {_table}")
        _identifiant = self.identifier(_table, _valeur)
        if _identifiant is None:
            return False
        _suivis = obligatoires.roles_obligatoires(
            self._base.connexion, _table
        )
        return _identifiant in frozenset(_suivis.values())

    def nom_obligatoire(self, _table: str, _role: str) -> str | None:
        """Nom courant d'une valeur obligatoire, résolu par identité (133).

        L'identité suivie dans ``parametre`` (117) prime sur le nom : un
        renommage ultérieur de la valeur obligatoire est suivi. Pour
        ``prestation``, le libellé calculé du couple est retourné.

        :returns: le nom courant, ou None si le rôle n'est pas suivi
            (base non amorcée) ou si la ligne a disparu.
        """
        if _table not in TABLES_REFERENTIELLES:
            raise ValueError(f"Table de référence inconnue : {_table}")
        _identifiant = obligatoires.lire_identifiant(
            self._base.connexion, _table, _role
        )
        if _identifiant is None:
            return None
        if _table == "prestation":
            _ligne = self._base.connexion.execute(
                "SELECT nom, detail FROM prestation WHERE id = ?",
                (_identifiant,),
            ).fetchone()
            if _ligne is None:
                return None
            return libelle_couple(_ligne["nom"], _ligne["detail"])
        _ligne = self._base.connexion.execute(
            f"SELECT nom FROM {_table} WHERE id = ?",  # noqa: S608 - table listée blanche
            (_identifiant,),
        ).fetchone()
        return _ligne["nom"] if _ligne else None

    def retirer(self, _table: str, _valeur: str) -> bool:
        """Retire une valeur des listes (sans toucher aux événements).

        La valeur est désactivée plutôt que détruite, et le ré-ajout du
        même nom la réactive. Une valeur encore utilisée par au moins un
        événement ou un dossier ne peut pas être retirée (D75, 98). Une
        valeur obligatoire ne peut jamais être retirée, même non
        utilisée (117).

        :returns: True si la valeur a été retirée, False si introuvable.
        :raises ValeurObligatoireError: si la valeur est obligatoire.
        :raises ValeurUtiliseeError: si la valeur est utilisée.
        """
        if _table not in TABLES_REFERENTIELLES:
            raise ValueError(f"Table de référence inconnue : {_table}")
        if self.est_obligatoire(_table, _valeur):
            raise ValeurObligatoireError(_table, _valeur)
        _utilisations = self.compter_utilisation(_table, _valeur)
        if _utilisations:
            raise ValeurUtiliseeError(_table, _valeur, _utilisations)
        if _table == "prestation":
            _nom, _detail = analyser_libelle_couple(_valeur)
            _curseur = self._base.connexion.execute(
                "UPDATE prestation SET actif = 0 "
                "WHERE nom = ? AND COALESCE(detail, '') = COALESCE(?, '') "
                "AND actif = 1",
                (_nom, _detail or ""),
            )
            return bool(_curseur.rowcount)
        _curseur = self._base.connexion.execute(
            f"UPDATE {_table} SET actif = 0 WHERE nom = ? AND actif = 1",  # noqa: S608 - table listée blanche
            (_valeur,),
        )
        return bool(_curseur.rowcount)

    def compter_utilisation(self, _table: str, _valeur: str) -> int:
        """Compte les utilisations actives de cette valeur de référence.

        Les événements et les dossiers comptent : la prestation est
        portée par les deux (98), les autres référentiels par les
        événements seuls. Sert à prévenir l'utilisatrice au moment de
        retirer une valeur : les événements concernés conservent leur
        contenu.
        """
        if _table not in TABLES_REFERENTIELLES:
            raise ValueError(f"Table de référence inconnue : {_table}")
        _id = self.identifier(_table, _valeur)
        if _id is None:
            return 0
        _total = 0
        for _table_liee, _colonne in COLONNES_UTILISATION[_table]:
            _curseur = self._base.connexion.execute(
                f"SELECT COUNT(*) AS total "  # noqa: S608 - table listée blanche
                f"FROM {_table_liee} WHERE {_colonne} = ?",
                (_id,),
            )
            _total += int(_curseur.fetchone()["total"])
        return _total


class PersonneRepository:
    """Accès aux personnes suivies (prospects et clientes)."""

    def __init__(self, _base: BaseDonnees) -> None:
        """Mémorise la connexion à la base."""
        self._base = _base

    def obtenir_ou_creer(
        self,
        _nom: str,
        _telephones: tuple[str, ...] = (),
        _emails: tuple[str, ...] = (),
        _instagram: tuple[str, ...] = (),
    ) -> int:
        """Retourne l'identifiant d'une personne, en la créant si nécessaire.

        Les coordonnées fournies ne sont enregistrées qu'à la création :
        une personne existante n'est jamais modifiée par ce passage
        (demande D2). Aucun minimum de coordonnées n'est imposé ici :
        l'import initial crée des personnes sans coordonnée (le classeur
        n'en porte pas) — la règle « au moins une coordonnée » relève de
        la couche web et de :meth:`definir_coordonnees` (us-175).

        :param _nom: nom exact de la personne.
        :param _telephones: téléphones facultatifs, enregistrés si création.
        :param _emails: emails facultatifs, enregistrés si création.
        :param _instagram: comptes Instagram facultatifs, si création.
        :raises CoordonneeUtiliseError: si une coordonnée fournie est
            déjà portée par une autre personne.
        """
        _curseur = self._base.connexion.execute(
            "SELECT id FROM personne WHERE nom = ?", (_nom,)
        )
        _ligne = _curseur.fetchone()
        if _ligne:
            return _ligne["id"]
        _propres = self._coordonnees_propres(
            _telephones, _emails, _instagram, _personne_id=None
        )
        _curseur = self._base.connexion.execute(
            "INSERT INTO personne (nom) VALUES (?)", (_nom,)
        )
        _id = int(_curseur.lastrowid)
        self._ecrire_coordonnees(_id, _propres)
        return _id

    def _lister_coordonnees(
        self, _personne_id: int
    ) -> dict[str, tuple[str, ...]]:
        """Retourne les coordonnées d'une personne, par type (us-175)."""
        _coordonnees: dict[str, tuple[str, ...]] = {}
        for _table in TABLES_COORDONNEES:
            _lignes = self._base.connexion.execute(
                f"SELECT valeur FROM {_table} "
                "WHERE personne_id = ? ORDER BY id",
                (_personne_id,),
            ).fetchall()
            _coordonnees[_table] = tuple(
                _ligne["valeur"] for _ligne in _lignes
            )
        return _coordonnees

    def _coordonnees_propres(
        self,
        _telephones: tuple[str, ...],
        _emails: tuple[str, ...],
        _instagram: tuple[str, ...],
        _personne_id: int | None,
    ) -> dict[str, tuple[str, ...]]:
        """Nettoie et vérifie les coordonnées avant écriture (us-175).

        Valeurs vides retirées, doublon intra-personne refusé, valeur
        déjà portée par une **autre** personne refusée.

        :param _personne_id: ``None`` pour une création (toute autre
            personne fait obstacle) ; sinon son identifiant, exclu du
            contrôle d'unicité.
        :raises CoordonneeUtiliseError: si une valeur est déjà portée.
        :raises ValueError: si une valeur figure deux fois dans la même
            liste.
        """
        _propres: dict[str, tuple[str, ...]] = {}
        for _table, _valeurs in (
            ("personne_telephone", _telephones),
            ("personne_email", _emails),
            ("personne_instagram", _instagram),
        ):
            _nettoyees: list[str] = []
            for _valeur in _valeurs:
                _valeur = _valeur.strip() if _valeur else ""
                if not _valeur:
                    continue
                if _valeur in _nettoyees:
                    raise ValueError(
                        f"La coordonnée « {_valeur} » figure deux fois "
                        "dans la saisie de la même personne."
                    )
                _proprietaire = self.porteur_coordonnee(_table, _valeur)
                if _proprietaire is not None and _proprietaire != (
                    _personne_id
                ):
                    _ligne = self._base.connexion.execute(
                        "SELECT nom FROM personne WHERE id = ?",
                        (_proprietaire,),
                    ).fetchone()
                    raise CoordonneeUtiliseError(
                        _table, _valeur, str(_ligne["nom"])
                    )
                _nettoyees.append(_valeur)
            _propres[_table] = tuple(_nettoyees)
        return _propres

    def porteur_coordonnee(
        self, _type: str, _valeur: str
    ) -> int | None:
        """Identifiant du porteur d'une coordonnée non vide, sinon None.

        :param _type: un élément de :data:`TABLES_COORDONNEES`.
        """
        if _type not in TABLES_COORDONNEES or not _valeur.strip():
            return None
        _ligne = self._base.connexion.execute(
            f"SELECT personne_id FROM {_type} WHERE valeur = ?",
            (_valeur.strip(),),
        ).fetchone()
        return int(_ligne["personne_id"]) if _ligne else None

    def _ecrire_coordonnees(
        self, _personne_id: int, _coordonnees: dict[str, tuple[str, ...]]
    ) -> None:
        """Remplace l'intégralité des coordonnées d'une personne (us-175).

        Les lignes existantes des trois tables sont supprimées puis
        réécrites, sans validation : l'appelante maîtrise la
        transaction (``valider`` / ``annuler``).
        """
        for _table in TABLES_COORDONNEES:
            self._base.connexion.execute(
                f"DELETE FROM {_table} WHERE personne_id = ?",
                (_personne_id,),
            )
            for _valeur in _coordonnees.get(_table, ()):
                self._base.connexion.execute(
                    f"INSERT INTO {_table} (personne_id, valeur) "
                    "VALUES (?, ?)",
                    (_personne_id, _valeur),
                )

    def obtenir(self, _identifiant: int) -> Personne | None:
        """Retourne la personne avec ses coordonnées, ou None si inconnue."""
        _ligne = self._base.connexion.execute(
            "SELECT p.id, p.nom, p.date_passage_client, "
            "sc.nom AS statut "
            "FROM personne p "
            "LEFT JOIN statut_contact sc ON sc.id = p.statut_contact_id "
            "WHERE p.id = ?",
            (_identifiant,),
        ).fetchone()
        if not _ligne:
            return None
        _coordonnees = self._lister_coordonnees(_identifiant)
        return Personne(
            id=_ligne["id"],
            nom=_ligne["nom"],
            telephones=_coordonnees["personne_telephone"],
            emails=_coordonnees["personne_email"],
            instagram=_coordonnees["personne_instagram"],
            statut=_ligne["statut"],
            date_passage_client=_ligne["date_passage_client"],
        )

    def definir_coordonnees(
        self,
        _identifiant: int,
        _telephones: tuple[str, ...] = (),
        _emails: tuple[str, ...] = (),
        _instagram: tuple[str, ...] = (),
    ) -> None:
        """Remplace les coordonnées d'une personne par les listes saisies.

        La règle « au moins une coordonnée » s'applique : le remplacement
        par trois listes vides est refusé (us-175). Les coordonnées de la
        personne visée sont exclues du contrôle d'unicité (conserver sa
        propre valeur reste valide), et le remplacement est transactionnel.

        :raises CoordonneeObligatoireError: si aucune coordonnée n'est
            fournie : une personne ne peut jamais se retrouver sans
            aucune coordonnée (us-175).
        :raises CoordonneeUtiliseError: si une coordonnée est déjà portée
            par une autre personne que celle visée.
        :raises ValueError: si une valeur figure deux fois dans la même
            liste.
        """
        _propres = self._coordonnees_propres(
            _telephones, _emails, _instagram, _personne_id=_identifiant
        )
        if not any(_propres[_table] for _table in TABLES_COORDONNEES):
            raise CoordonneeObligatoireError()
        self._ecrire_coordonnees(_identifiant, _propres)

    def coordonnee_utilisee(self, _type: str, _valeur: str) -> bool:
        """Retourne True si une coordonnée non vide est déjà portée.

        :param _type: un élément de :data:`TABLES_COORDONNEES`.
        """
        return self.porteur_coordonnee(_type, _valeur) is not None

    def coordonnee_utilisee_par_autre(
        self, _type: str, _valeur: str, _personne_id: int
    ) -> str | None:
        """Nom de l'autre porteur de la coordonnée, sinon None.

        Le contrôle d'unicité (us-175) exclut la personne visée : sa
        propre coordonnée reste valide. Utilisé par la validation des
        formulaires avant enregistrement.

        :param _type: un élément de :data:`TABLES_COORDONNEES`.
        """
        _porteur = self.porteur_coordonnee(_type, _valeur)
        if _porteur is None or _porteur == _personne_id:
            return None
        _ligne = self._base.connexion.execute(
            "SELECT nom FROM personne WHERE id = ?", (_porteur,)
        ).fetchone()
        return str(_ligne["nom"]) if _ligne else None

    def _id_statut_client(self) -> int:
        """Identité suivie du statut obligatoire « client » (117).

        La résolution passe par ``parametre`` : le statut peut avoir été
        renommé, l'identité ne change pas.

        :raises RoleObligatoireManquantError: si l'identité n'est pas
            suivie (base non amorcée).
        """
        return obligatoires.identifiant_role(
            self._base.connexion, "statut_contact", "statut_client"
        )

    def nom_statut_obligatoire(self, _role: str) -> str:
        """Nom actuel du statut obligatoire suivi (117).

        Après un renommage, c'est le nouveau nom qui est retourné : les
        comparaisons de la logique de cycle de vie s'appuient sur lui,
        jamais sur un nom codé en dur.
        """
        _identifiant = obligatoires.identifiant_role(
            self._base.connexion, "statut_contact", _role
        )
        _ligne = self._base.connexion.execute(
            "SELECT nom FROM statut_contact WHERE id = ?",
            (_identifiant,),
        ).fetchone()
        return str(_ligne["nom"])

    def enregistrer_passage_client(
        self, _identifiant: int, _date: str
    ) -> bool:
        """Renseigne le passage client si elle ne l'est pas déjà.

        La première date l'emporte : un appel ultérieur ne modifie rien
        (demande D2, la personne ne devient cliente qu'une fois). Le
        statut stocké suit : il devient « client » en même temps que la
        première date (98), résolu par identité (117).

        :returns: True si la date a été inscrite, False si elle l'était
            déjà.
        """
        _curseur = self._base.connexion.execute(
            "UPDATE personne SET date_passage_client = ?, "
            "statut_contact_id = ? "
            "WHERE id = ? AND date_passage_client IS NULL",
            (
                _date,
                self._id_statut_client(),
                _identifiant,
            ),
        )
        return bool(_curseur.rowcount)

    def lister(self) -> list[str]:
        """Retourne les noms des personnes actives, triés par nom."""
        _curseur = self._base.connexion.execute(
            "SELECT nom FROM personne WHERE actif = 1 ORDER BY nom"
        )
        return [_ligne["nom"] for _ligne in _curseur.fetchall()]

    def lister_actives(self) -> list[Personne]:
        """Retourne les personnes actives avec leurs coordonnées (94, 98).

        Sert à la remontée automatique des informations dans le
        formulaire « + Dossier » : nom, listes de coordonnées (us-175)
        et statut stocké de chaque personne active.
        """
        _curseur = self._base.connexion.execute(
            "SELECT p.id, p.nom, p.date_passage_client, "
            "sc.nom AS statut "
            "FROM personne p "
            "LEFT JOIN statut_contact sc ON sc.id = p.statut_contact_id "
            "WHERE p.actif = 1 ORDER BY p.nom"
        )
        _personnes: list[Personne] = []
        for _ligne in _curseur.fetchall():
            _coordonnees = self._lister_coordonnees(_ligne["id"])
            _personnes.append(
                Personne(
                    id=_ligne["id"],
                    nom=_ligne["nom"],
                    telephones=_coordonnees["personne_telephone"],
                    emails=_coordonnees["personne_email"],
                    instagram=_coordonnees["personne_instagram"],
                    statut=_ligne["statut"],
                    date_passage_client=_ligne["date_passage_client"],
                )
            )
        return _personnes

    def definir_statut(self, _identifiant: int, _statut: str | None) -> bool:
        """Pose le statut stocké de la personne (98).

        Le statut « client » est **définitif** : il inscrit la date de
        passage client du jour (la première date l'emporte) et le statut
        reste « client » ensuite — poser un autre statut sur une
        personne déjà cliente est refusé sans écriture.

        :param _statut: « prospect », « client », ou None/vidé pour
            effacer le statut d'une personne jamais cliente. Le statut
            obligatoire « client » est reconnu par son nom actuel (117) :
            un renommage ne casse pas la règle.
        :returns: True si le statut a été posé, False si refusé
            (personne déjà cliente).
        :raises ValueError: si la personne est inconnue.
        """
        _ligne = self._base.connexion.execute(
            "SELECT date_passage_client FROM personne WHERE id = ?",
            (_identifiant,),
        ).fetchone()
        if _ligne is None:
            raise ValueError(f"Personne inconnue : {_identifiant}")
        _normalise = (_statut or "").strip().lower()
        _nom_client = self.nom_statut_obligatoire(
            "statut_client"
        ).strip().lower()
        if _ligne["date_passage_client"] and _normalise != _nom_client:
            return False
        if _normalise == _nom_client:
            self._base.connexion.execute(
                "UPDATE personne SET statut_contact_id = ? WHERE id = ?",
                (self._id_statut_client(), _identifiant),
            )
            self.enregistrer_passage_client(
                _identifiant, date.today().isoformat()
            )
        else:
            self._base.connexion.execute(
                "UPDATE personne SET statut_contact_id = ? WHERE id = ?",
                (
                    self._id_statut(_normalise) if _normalise else None,
                    _identifiant,
                ),
            )
        return True

    def poser_statut(self, _identifiant: int, _statut: str | None) -> None:
        """Pose le statut stocké sans règle de cycle de vie (98).

        Réservé à l'import initial et aux migrations : contrairement à
        :meth:`definir_statut`, aucune date de passage client n'est
        inscrite et aucun refus n'est opposé.
        """
        self._base.connexion.execute(
            "UPDATE personne SET statut_contact_id = ? WHERE id = ?",
            (
                self._id_statut(_statut) if (_statut or "").strip() else None,
                _identifiant,
            ),
        )

    def _id_statut(self, _nom: str) -> int:
        """Identifiant du statut de ce nom, créé s'il manque (référentiel)."""
        _ligne = self._base.connexion.execute(
            "SELECT id FROM statut_contact WHERE nom = ?", (_nom,)
        ).fetchone()
        if _ligne is not None:
            return int(_ligne["id"])
        _curseur = self._base.connexion.execute(
            "INSERT INTO statut_contact (nom) VALUES (?)", (_nom,)
        )
        return int(_curseur.lastrowid)

    def trouver_par_nom(self, _nom: str) -> int | None:
        """Retourne l'identifiant d'une personne active par son nom exact."""
        _curseur = self._base.connexion.execute(
            "SELECT id FROM personne WHERE nom = ? AND actif = 1", (_nom,)
        )
        _ligne = _curseur.fetchone()
        return _ligne["id"] if _ligne else None

    def renommer(self, _identifiant: int, _nom: str) -> None:
        """Renomme une personne existante (us-176).

        L'écriture est directe : le contrôle anti-doublon (unicité du
        nom normalisé parmi les autres personnes) relève de l'appelante,
        qui réaffiche alors son formulaire avec l'erreur.
        """
        self._base.connexion.execute(
            "UPDATE personne SET nom = ? WHERE id = ?",
            (_nom.strip(), _identifiant),
        )

    @staticmethod
    def normaliser_nom(_nom: str) -> str:
        """Normalise un nom pour la comparaison anti-doublon.

        Minuscules, suppression des accents (NFKD), espaces retirés :
        « Justine Têtu » et « justine tetu » produisent la même clé.
        """
        _sans_accents = "".join(
            _c for _c in unicodedata.normalize("NFKD", _nom)
            if not unicodedata.combining(_c)
        )
        return _sans_accents.lower().replace(" ", "")

    def trouver_par_nom_normalise(self, _nom: str) -> int | None:
        """Retourne l'identifiant d'une personne active dont le nom normalisé correspond.

        La comparaison se fait en Python (SQLite ne normalise pas Unicode) :
        la table personne étant petite, un scan est acceptable.
        """
        _cle = self.normaliser_nom(_nom)
        _curseur = self._base.connexion.execute(
            "SELECT id, nom FROM personne WHERE actif = 1"
        )
        for _ligne in _curseur.fetchall():
            if self.normaliser_nom(_ligne["nom"]) == _cle:
                return _ligne["id"]
        return None


class DossierRepository:
    """Accès à la table ``dossier`` (demande D2).

    Un dossier regroupe les événements d'une même demande : il est ouvert
    automatiquement à la première action « Demande » ou « Réservation »,
    et reste ouvert tant qu'aucun de ses événements ne porte un refus du
    contact ou une confirmation de la photographe.
    """

    def __init__(self, _base: BaseDonnees) -> None:
        """Mémorise la connexion à la base."""
        self._base = _base

    #: Lecture d'un dossier avec le nom et le détail de sa prestation.
    REQUETE_LECTURE = """
            SELECT d.id, d.personne_id, d.prestation_id,
                   pe.nom AS prestation, pe.detail AS prestation_detail,
                   d.date_ouverture, d.libelle,
                   d.fermeture_motif, d.fermeture_date
            FROM dossier d
            LEFT JOIN prestation pe ON pe.id = d.prestation_id
            """

    # --- Personnes rattachées au dossier (us-176) ---

    def rattacher_personne(
        self, _dossier_id: int, _personne_id: int, _principale: bool = False
    ) -> None:
        """Rattache une personne à un dossier (us-176).

        Une même personne ne peut pas être rattachée deux fois au même
        dossier ; une personne rattachée principale est unique par
        dossier (index partiel). L'écriture se fait dans la transaction
        en cours (l'appelante valide ou annule).

        :param _principale: la personne devient le contact principal ;
            la colonne ``dossier.personne_id`` est synchronisée.
        :raises PersonneDejaRattacheeError: si la personne est déjà
            rattachée à ce dossier.
        :raises ValueError: si le dossier est inconnu.
        """
        _dossier = self.obtenir(_dossier_id)
        if _dossier is None:
            raise ValueError(f"Dossier inconnu : {_dossier_id}")
        _nom = self._base.connexion.execute(
            "SELECT nom FROM personne WHERE id = ?", (_personne_id,)
        ).fetchone()
        if _nom is None:
            raise ValueError(f"Personne inconnue : {_personne_id}")
        _deja = self._base.connexion.execute(
            "SELECT 1 FROM dossier_personne "
            "WHERE dossier_id = ? AND personne_id = ?",
            (_dossier_id, _personne_id),
        ).fetchone()
        if _deja:
            raise PersonneDejaRattacheeError(str(_nom["nom"]))
        if _principale:
            # Rattachement initial en principale : la ligne est posée
            # d'abord, la synchronisation de ``dossier.personne_id``
            # suit (la désignation générale exige une ligne existante).
            self._base.connexion.execute(
                "INSERT INTO dossier_personne "
                "(dossier_id, personne_id, principale) VALUES (?, ?, 1)",
                (_dossier_id, _personne_id),
            )
            self._base.connexion.execute(
                "UPDATE dossier SET personne_id = ? WHERE id = ?",
                (_personne_id, _dossier_id),
            )
            return
        self._base.connexion.execute(
            "INSERT INTO dossier_personne "
            "(dossier_id, personne_id, principale) VALUES (?, ?, 0)",
            (_dossier_id, _personne_id),
        )

    def detacher_personne(self, _dossier_id: int, _personne_id: int) -> None:
        """Détache une personne d'un dossier (us-176).

        La personne reste en base avec ses coordonnées et ses autres
        dossiers : seul le rattachement disparaît.

        :raises PersonnePrincipaleError: si la personne est le contact
            principal du dossier (le détacher est refusé).
        :raises ValueError: si la personne n'est pas rattachée à ce
            dossier ou si le dossier est inconnu.
        """
        _rattachee = self._base.connexion.execute(
            "SELECT dp.principale AS principale, p.nom AS nom "
            "FROM dossier_personne dp "
            "JOIN personne p ON p.id = dp.personne_id "
            "WHERE dp.dossier_id = ? AND dp.personne_id = ?",
            (_dossier_id, _personne_id),
        ).fetchone()
        if _rattachee is None:
            raise ValueError(
                f"Personne {_personne_id} non rattachée au dossier "
                f"{_dossier_id}."
            )
        if _rattachee["principale"]:
            raise PersonnePrincipaleError(str(_rattachee["nom"]))
        self._base.connexion.execute(
            "DELETE FROM dossier_personne "
            "WHERE dossier_id = ? AND personne_id = ?",
            (_dossier_id, _personne_id),
        )

    def definir_personne_principale(
        self, _dossier_id: int, _personne_id: int
    ) -> None:
        """Désigne le contact principal d'un dossier (us-176).

        La personne doit être rattachée au dossier ; elle devient
        l'unique personne principale (l'index partiel le garantit) et
        la colonne ``dossier.personne_id`` est synchronisée dans la
        même transaction.

        :raises ValueError: si la personne n'est pas rattachée à ce
            dossier ou si le dossier est inconnu.
        """
        _rattachee = self._base.connexion.execute(
            "SELECT 1 FROM dossier_personne "
            "WHERE dossier_id = ? AND personne_id = ?",
            (_dossier_id, _personne_id),
        ).fetchone()
        if _rattachee is None:
            raise ValueError(
                f"Personne {_personne_id} non rattachée au dossier "
                f"{_dossier_id}."
            )
        self._base.connexion.execute(
            "UPDATE dossier_personne SET principale = 0 WHERE dossier_id = ?",
            (_dossier_id,),
        )
        self._base.connexion.execute(
            "UPDATE dossier_personne SET principale = 1 "
            "WHERE dossier_id = ? AND personne_id = ?",
            (_dossier_id, _personne_id),
        )
        self._base.connexion.execute(
            "UPDATE dossier SET personne_id = ? WHERE id = ?",
            (_personne_id, _dossier_id),
        )

    def personnes_dossier(self, _dossier_id: int) -> list[dict]:
        """Personnes rattachées à un dossier, principale d'abord (us-176).

        :returns: une liste de dictionnaires ``personne_id``, ``nom``,
            ``principale`` (booléen), triée principale d'abord puis par
            nom.
        """
        _lignes = self._base.connexion.execute(
            """
            SELECT dp.personne_id AS personne_id, p.nom AS nom,
                   dp.principale AS principale
            FROM dossier_personne dp
            JOIN personne p ON p.id = dp.personne_id
            WHERE dp.dossier_id = ?
            ORDER BY dp.principale DESC, p.nom
            """,
            (_dossier_id,),
        ).fetchall()
        return [
            {
                "personne_id": int(_ligne["personne_id"]),
                "nom": str(_ligne["nom"]),
                "principale": bool(_ligne["principale"]),
            }
            for _ligne in _lignes
        ]

    def creer(
        self,
        _personne_id: int,
        _date_ouverture: str,
        _prestation_id: int | None = None,
        _libelle: str | None = None,
    ) -> int:
        """Crée un dossier et retourne son identifiant.

        :param _personne_id: personne concernée par la demande ; elle
            devient le contact principal du dossier (us-176).
        :param _date_ouverture: date ISO de l'événement ouvrant le dossier.
        :param _prestation_id: prestation demandée, si connue.
        :param _libelle: libellé libre, facultatif.
        """
        _curseur = self._base.connexion.execute(
            "INSERT INTO dossier "
            "(personne_id, prestation_id, date_ouverture, libelle) "
            "VALUES (?, ?, ?, ?)",
            (_personne_id, _prestation_id, _date_ouverture, _libelle),
        )
        _dossier_id = int(_curseur.lastrowid)
        self.rattacher_personne(_dossier_id, _personne_id, _principale=True)
        return _dossier_id

    def _vers_dossier(self, _ligne) -> Dossier:
        """Construit un dossier depuis une ligne de lecture SQL."""
        return Dossier(
            id=_ligne["id"],
            personne_id=_ligne["personne_id"],
            prestation_id=_ligne["prestation_id"],
            prestation=_ligne["prestation"],
            prestation_detail=_ligne["prestation_detail"],
            date_ouverture=_ligne["date_ouverture"],
            libelle=_ligne["libelle"],
            fermeture_motif=_ligne["fermeture_motif"],
            fermeture_date=_ligne["fermeture_date"],
        )

    def obtenir(self, _identifiant: int) -> Dossier | None:
        """Retourne le dossier portant cet identifiant, ou None."""
        _ligne = self._base.connexion.execute(
            self.REQUETE_LECTURE + " WHERE d.id = ?",
            (_identifiant,),
        ).fetchone()
        return self._vers_dossier(_ligne) if _ligne else None

    def ouvert_pour(self, _personne_id: int) -> Dossier | None:
        """Retourne le dossier ouvert le plus récent d'une personne.

        Un dossier est ouvert s'il n'a aucun événement ``action_public =
        « Refus »`` ni ``action_photographe = « Confirmation »`` et s'il
        ne porte aucune fermeture explicite (Ghost inclus, amendement
        R1-R7).

        :returns: le dossier ouvert le plus récent, ou None s'il n'y
            en a aucun.
        """
        _ligne = self._base.connexion.execute(
            self.REQUETE_LECTURE
            + """
            WHERE d.personne_id = ?
              AND d.fermeture_motif IS NULL
              AND NOT EXISTS (
                  SELECT 1 FROM suivi_activite s
                  JOIN action_contact ap
                      ON ap.id = s.action_public_id
                  WHERE s.dossier_id = d.id AND ap.nom = 'Refus'
              )
              AND NOT EXISTS (
                  SELECT 1 FROM suivi_activite s
                  JOIN action_photographe aph
                      ON aph.id = s.action_photographe_id
                  WHERE s.dossier_id = d.id AND aph.nom = 'Confirmation'
              )
            ORDER BY d.date_ouverture DESC, d.id DESC
            LIMIT 1
            """,
            (_personne_id,),
        ).fetchone()
        return self._vers_dossier(_ligne) if _ligne else None

    def lister_par_personne(self, _personne_id: int) -> list[Dossier]:
        """Dossiers d'une personne, du plus récent au plus ancien."""
        _curseur = self._base.connexion.execute(
            self.REQUETE_LECTURE
            + " WHERE d.personne_id = ?"
            " ORDER BY d.date_ouverture DESC, d.id DESC",
            (_personne_id,),
        )
        return [self._vers_dossier(_ligne) for _ligne in _curseur.fetchall()]

    def lister_cartes(self) -> list[dict]:
        """Cartes de dossiers pour l'écran « Evénements » (R7).

        Chaque carte porte : le contact principal (nom — à défaut son
        téléphone, son email, son compte Instagram, us-176), statut
        dérivé du contact principal, prestation et détail, état déduit,
        date du dernier événement et nombre de jours sans mouvement.
        Les clés « noms_tous », « telephone », « email » et « statuts »
        agrègent **toutes** les personnes rattachées (us-176) : les
        filtres de personnes les lisent, un dossier apparaît dès qu'une
        de ses personnes correspond. L'état et les signaux sont
        précalculés ici pour que le filtrage et le rendu restent de
        simples lectures.
        """
        _curseur = self._base.connexion.execute(
            self.REQUETE_LECTURE
            + " ORDER BY d.date_ouverture DESC, d.id DESC"
        )
        _cartes: list[dict] = []
        for _ligne in _curseur.fetchall():
            _dossier = self._vers_dossier(_ligne)
            # Personnes rattachées (us-176) : la première est le
            # contact principal ; l'historique (dossier sans rattachement
            # résiduel) retombe sur la colonne personne_id.
            _rattachees = self.personnes_dossier(_dossier.id)
            _principale_id = (
                _rattachees[0]["personne_id"]
                if _rattachees and _rattachees[0]["principale"]
                else _dossier.personne_id
            )
            _personnes = PersonneRepository(self._base)
            _principale = _personnes.obtenir(_principale_id)
            _derniere = self.date_dernier_evenement(_dossier.id)
            # Agrégat des coordonnées et noms de toutes les personnes
            # rattachées (us-176) : jointes pour le filtrage texte.
            _noms: list[str] = []
            _telephones: list[str] = []
            _emails: list[str] = []
            _statuts: list[str] = []
            for _rattachee in _rattachees or [{"personne_id": _principale_id}]:
                _pid = int(_rattachee["personne_id"])
                _info = _personnes.obtenir(_pid)
                if _info is None:
                    continue
                _noms.append(_info.nom)
                _telephones.extend(_info.telephones)
                _emails.extend(_info.emails)
                if _info.statut:
                    _statuts.append(_info.statut)
            # Nom affiché (us-176) : nom du contact principal, à défaut
            # son premier téléphone, sa première adresse email, son
            # compte Instagram.
            _nom_affiche = ""
            if _principale is not None:
                _nom_affiche = (
                    _principale.nom
                    or next(iter(_principale.telephones), "")
                    or next(iter(_principale.emails), "")
                    or next(iter(_principale.instagram), "")
                )
            _cartes.append({
                "id": _dossier.id,
                "personne": _nom_affiche or "?",
                "personne_id": _principale_id,
                "noms_tous": " ".join(_noms),
                "telephone": " ".join(_telephones),
                "email": " ".join(_emails),
                "statut": self.statut_personne(_principale_id),
                "statut_role": self.statut_obligatoire_personne(
                    _principale_id
                ),
                "statuts": tuple(_statuts),
                "prestation": _dossier.prestation,
                "detail": _dossier.prestation_detail,
                "etat": self.etat_affichage(_dossier.id),
                "ferme": _dossier.fermeture_motif is not None,
                "date_ouverture": _dossier.date_ouverture,
                "date_dernier": _derniere,
                "jours_sans_mouvement": self._jours_sans_mouvement(
                    _derniere
                ),
            })
        return _cartes

    def compter_orphelins(self) -> int:
        """Compte les événements orphelins, sans écrire (110).

        La passe :meth:`rattacher_orphelins` n'écrit que si ce compte
        est non nul : ce comptage en lecture seule conditionne la
        sauvegarde préalable de la base.

        :returns: nombre d'événements sans dossier.
        """
        _ligne = self._base.connexion.execute(
            "SELECT COUNT(*) AS total FROM suivi_activite "
            "WHERE dossier_id IS NULL"
        ).fetchone()
        return int(_ligne["total"])

    def compter_reprises_cycle_vie(self) -> int:
        """Compte les écritures prévues par la reprise du cycle de vie.

        Mêmes critères que :meth:`reprendre_dossiers_aboutis`, en
        lecture seule (110) : dossiers ouverts aboutissants à fermer
        (action photographe « Confirmation » ou « Paiement »), et
        personnes de dossiers aboutis à dater comme clientes. La passe
        n'écrit que si ce compte est non nul.

        :returns: nombre total d'écritures prévues par la passe.
        """
        _dossiers = int(
            self._base.connexion.execute(
                """
                SELECT COUNT(*) AS total
                FROM dossier d
                WHERE d.fermeture_motif IS NULL
                  AND EXISTS (
                    SELECT 1 FROM suivi_activite s
                    JOIN action_photographe aph
                        ON aph.id = s.action_photographe_id
                    WHERE s.dossier_id = d.id
                      AND aph.nom IN (?, ?)
                  )
                """,
                self.ACTIONS_ABOUTISSANTES,
            ).fetchone()["total"]
        )
        _personnes = int(
            self._base.connexion.execute(
                """
                SELECT COUNT(*) AS total
                FROM dossier d
                WHERE d.fermeture_motif IS NOT NULL
                  AND d.fermeture_date IS NOT NULL
                  AND EXISTS (
                    SELECT 1 FROM suivi_activite s
                    JOIN action_photographe aph
                        ON aph.id = s.action_photographe_id
                    WHERE s.dossier_id = d.id
                      AND aph.nom IN (?, ?)
                  )
                  AND EXISTS (
                    SELECT 1 FROM personne p
                    WHERE p.id = d.personne_id
                      AND p.date_passage_client IS NULL
                  )
                """,
                self.ACTIONS_ABOUTISSANTES,
            ).fetchone()["total"]
        )
        return _dossiers + _personnes

    def rattacher_orphelins(self) -> tuple[int, int]:
        """Rattache les événements orphelins à des dossiers reconstruits.

        Amendement R1-R7 : parcours des événements sans dossier
        (``dossier_id`` NULL) par personne, dans l'ordre de saisie, en
        rejouant les règles d'ouverture et de rattachement — une action
        « Demande » ou « Réservation » ouvre un dossier, les événements
        suivants s'y rattachent jusqu'à fermeture (Refus du contact ou
        Confirmation de la photographe), un nouveau cycle ouvre un
        nouveau dossier. Tout événement antérieur à une demande ouvre
        un dossier implicite : aucun événement n'est perdu.

        Idempotent : seuls les événements encore orphelins sont
        traités, une seconde exécution ne change rien.

        :returns: (nombre de dossiers créés, nombre d'événements
            rattachés).
        """
        _lignes = self._base.connexion.execute(
            """
            SELECT s.id, s.personne_id, s.date, s.prestation_id,
                   ap.nom AS action_public,
                   aph.nom AS action_photographe
            FROM suivi_activite s
            LEFT JOIN action_contact ap
     ON ap.id = s.action_public_id
            LEFT JOIN action_photographe aph
     ON aph.id = s.action_photographe_id
            WHERE s.dossier_id IS NULL
            ORDER BY s.personne_id, s.ordre_saisie ASC, s.id ASC
            """
        ).fetchall()
        _courants: dict[int, int | None] = {}
        _dossiers_crees = 0
        _evenements_rattaches = 0
        for _ligne in _lignes:
            _pid = int(_ligne["personne_id"])
            _courant = _courants.get(_pid)
            _action = str(_ligne["action_public"] or "")
            if _action in self.ACTIONS_OUVERTURE or _courant is None:
                # Nouvelle demande, ou événement antérieur à toute
                # demande : ouverture d'un dossier (implicite le cas
                # échéant) portant la prestation de l'événement.
                _courant = self.creer(
                    _pid,
                    str(_ligne["date"]),
                    _ligne["prestation_id"],
                )
                _dossiers_crees += 1
            self._base.connexion.execute(
                "UPDATE suivi_activite SET dossier_id = ? WHERE id = ?",
                (_courant, _ligne["id"]),
            )
            _evenements_rattaches += 1
            if _action == "Refus":
                self.fermer(_courant, "Refus", str(_ligne["date"]))
                _courant = None
            elif _ligne["action_photographe"] == "Confirmation":
                self.fermer(
                    _courant, "Confirmation", str(_ligne["date"])
                )
                _courant = None
            _courants[_pid] = _courant
        return (_dossiers_crees, _evenements_rattaches)

    def statut_personne(self, _personne_id: int) -> str:
        """Statut stocké d'une personne, définitif une fois cliente (98).

        Le statut vit sur la personne (colonne ``statut_contact_id``) :
        il évolue par le passage client automatique du cycle de vie et
        par la modification manuelle du dossier, plus par les événements
        (qui ne portent plus de statut). Vide = « statut inconnu ».
        """
        _ligne = self._base.connexion.execute(
            """
            SELECT sc.nom AS statut
            FROM personne p
            LEFT JOIN statut_contact sc ON sc.id = p.statut_contact_id
            WHERE p.id = ?
            """,
            (_personne_id,),
        ).fetchone()
        return str(_ligne["statut"]) if _ligne and _ligne["statut"] else ""

    def statut_obligatoire_personne(self, _personne_id: int) -> str | None:
        """Rôle canonique du statut obligatoire de la personne (117).

        « client » ou « prospect » résolu par l'identité suivie (pas par
        le nom) : le badge de la carte reste correct après un renommage
        du statut. ``None`` si le statut n'est pas un statut
        obligatoire.
        """
        _ligne = self._base.connexion.execute(
            f"SELECT {_colonne_statut_obligatoire()} AS role "  # noqa: S608 - expression du catalogue obligatoire
            "FROM personne p WHERE p.id = ?",
            (_personne_id,),
        ).fetchone()
        return _ligne["role"] if _ligne and _ligne["role"] else None

    @staticmethod
    def _jours_sans_mouvement(_date_derniere: str | None) -> int | None:
        """Jours écoulés depuis la dernière date d'événement d'un dossier.

        :returns: le nombre de jours, ou None si le dossier est vide ou
            si la date est illisible.
        """
        if not _date_derniere:
            return None
        try:
            _derniere = date.fromisoformat(str(_date_derniere))
        except ValueError:
            return None
        return (date.today() - _derniere).days

    # --- Amendement R1-R7 : fermeture explicite et signaux d'inactivité ---

    #: Motifs de fermeture valides (Ghost = fermeture manuelle seule).
    MOTIFS_FERMETURE = ("Confirmation", "Refus", "Ghost")

    #: Actions photographe qui aboutissent un dossier (demande 89) : le
    #: dossier fermé contenant un de ces événements fait passer la
    #: personne en statut « client ».
    ACTIONS_ABOUTISSANTES = ("Confirmation", "Paiement")

    def fermer(
        self, _dossier_id: int, _motif: str, _date: str
    ) -> bool:
        """Ferme un dossier avec un motif explicite.

        :param _motif: motif de fermeture (Confirmation, Refus ou Ghost).
        :param _date: date ISO de la fermeture.
        :returns: True si le dossier était ouvert et désormais fermé.
        """
        if _motif not in self.MOTIFS_FERMETURE:
            raise ValueError(f"Motif de fermeture inconnu : {_motif}")
        _curseur = self._base.connexion.execute(
            "UPDATE dossier SET fermeture_motif = ?, fermeture_date = ? "
            "WHERE id = ? AND fermeture_motif IS NULL",
            (_motif, _date, _dossier_id),
        )
        return bool(_curseur.rowcount)

    def definir_prestation(
        self, _dossier_id: int, _prestation_id: int | None
    ) -> bool:
        """Change la prestation d'un dossier (98).

        :param _prestation_id: identifiant du couple (nom, détail).
        :returns: True si le dossier a été modifié.
        """
        _curseur = self._base.connexion.execute(
            "UPDATE dossier SET prestation_id = ? WHERE id = ?",
            (_prestation_id, _dossier_id),
        )
        return bool(_curseur.rowcount)

    def fermer_ghost(self, _dossier_id: int, _date: str) -> bool:
        """Ferme un dossier avec le motif Ghost (action manuelle).

        :returns: True si le dossier était ouvert et désormais fermé.
        """
        return self.fermer(_dossier_id, "Ghost", _date)

    def rouvrir_si_ferme(self, _dossier_id: int) -> bool:
        """Réouvre un dossier fermé si un nouvel événement le justifie.

        Efface le motif et la date de fermeture : le dossier redevient
        ouvert (amendement R1-R7, réouverture par ajout d'événement).

        :returns: True si le dossier était fermé et désormais rouvert.
        """
        _curseur = self._base.connexion.execute(
            "UPDATE dossier SET fermeture_motif = NULL, fermeture_date = "
            "NULL WHERE id = ? AND fermeture_motif IS NOT NULL",
            (_dossier_id,),
        )
        return bool(_curseur.rowcount)

    def est_abouti(self, _dossier_id: int) -> bool:
        """Dit si un dossier a abouti à une prestation (demande 89).

        Un dossier est abouti s'il est fermé et contient au moins un
        événement avec action photographe « Confirmation » ou
        « Paiement » : la personne suit alors le cycle de vie
        prospect → client.

        :param _dossier_id: identifiant du dossier examiné.
        :returns: True si le dossier est abouti.
        """
        _ligne = self._base.connexion.execute(
            """
            SELECT 1
            FROM dossier d
            JOIN suivi_activite s ON s.dossier_id = d.id
            JOIN action_photographe aph
                ON aph.id = s.action_photographe_id
            WHERE d.id = ? AND d.fermeture_motif IS NOT NULL
              AND aph.nom IN (?, ?)
            LIMIT 1
            """,
            (_dossier_id, *self.ACTIONS_ABOUTISSANTES),
        ).fetchone()
        return _ligne is not None

    def _fermer_premier_aboutissant(self, _dossier_id: int) -> None:
        """Ferme un dossier ouvert sur son premier événement aboutissant.

        La date de fermeture retenue est celle du premier événement avec
        action photographe « Confirmation » ou « Paiement » (par date,
        puis ordre de saisie), le même dateur que le déclencheur en
        direct (demande 89).
        """
        _ligne = self._base.connexion.execute(
            """
            SELECT s.date AS date
            FROM suivi_activite s
            JOIN action_photographe aph
                ON aph.id = s.action_photographe_id
            WHERE s.dossier_id = ? AND aph.nom IN (?, ?)
            ORDER BY s.date, s.ordre_saisie
            LIMIT 1
            """,
            (_dossier_id, *self.ACTIONS_ABOUTISSANTES),
        ).fetchone()
        if _ligne is not None:
            self.fermer(_dossier_id, "Confirmation", str(_ligne["date"]))

    def reprendre_dossiers_aboutis(self) -> tuple[int, int]:
        """Rejoue les règles du cycle de vie sur les données existantes.

        Reprise rétroactive idempotente (demande 89) :
        1. tout dossier ouvert contenant un événement avec action
           photographe « Confirmation » ou « Paiement » est fermé avec
           le motif « Confirmation », daté du premier de ces
           événements ;
        2. toute personne d'un dossier abouti reçoit la date de
           fermeture du dossier comme date de passage client, si elle
           n'est pas déjà renseignée.

        La passe ne modifie jamais une fermeture ni une date déjà
        posées : rejouée, elle ne change rien.

        :returns: (nombre de dossiers fermés rétroactivement, nombre
            de personnes passées clientes).
        """
        _curseur = self._base.connexion.execute(
            """
            SELECT d.id AS dossier_id
            FROM dossier d
            WHERE d.fermeture_motif IS NULL
              AND EXISTS (
                SELECT 1 FROM suivi_activite s
                JOIN action_photographe aph
                    ON aph.id = s.action_photographe_id
                WHERE s.dossier_id = d.id AND aph.nom IN (?, ?)
              )
            ORDER BY d.id
            """,
            self.ACTIONS_ABOUTISSANTES,
        )
        _dossiers_fermes = 0
        for _ligne in _curseur.fetchall():
            self._fermer_premier_aboutissant(int(_ligne["dossier_id"]))
            _dossiers_fermes += 1
        _personnes = PersonneRepository(self._base)
        _curseur = self._base.connexion.execute(
            """
            SELECT d.personne_id AS personne_id,
                   d.fermeture_date AS fermeture_date
            FROM dossier d
            WHERE d.fermeture_motif IS NOT NULL
              AND d.fermeture_date IS NOT NULL
              AND EXISTS (
                SELECT 1 FROM suivi_activite s
                JOIN action_photographe aph
                    ON aph.id = s.action_photographe_id
                WHERE s.dossier_id = d.id AND aph.nom IN (?, ?)
              )
              AND EXISTS (
                SELECT 1 FROM personne p
                WHERE p.id = d.personne_id
                  AND p.date_passage_client IS NULL
              )
            ORDER BY d.personne_id, d.fermeture_date
            """,
            self.ACTIONS_ABOUTISSANTES,
        )
        _clients = 0
        for _ligne in _curseur.fetchall():
            if _personnes.enregistrer_passage_client(
                int(_ligne["personne_id"]), str(_ligne["fermeture_date"])
            ):
                _clients += 1
        return (_dossiers_fermes, _clients)

    def supprimer(self, _identifiant: int) -> None:
        """Supprime définitivement un dossier et ses événements.

        La suppression est en cascade (demande 93) : tous les
        événements rattachés au dossier sont supprimés avec lui, dans
        la transaction en cours. La personne liée est conservée.
        Des événements détachés seraient en effet rattachés à un
        dossier reconstruit au démarrage suivant
        (``rattacher_orphelins``).

        :param _identifiant: identifiant du dossier à supprimer.
        :raises ValueError: si aucun dossier ne porte cet identifiant.
        """
        _ligne = self._base.connexion.execute(
            "SELECT id FROM dossier WHERE id = ?", (_identifiant,)
        ).fetchone()
        if _ligne is None:
            raise ValueError(f"Dossier inconnu : {_identifiant}")
        self._base.connexion.execute(
            "DELETE FROM dossier_personne WHERE dossier_id = ?",
            (_identifiant,),
        )
        self._base.connexion.execute(
            "DELETE FROM suivi_activite WHERE dossier_id = ?",
            (_identifiant,),
        )
        self._base.connexion.execute(
            "DELETE FROM dossier WHERE id = ?", (_identifiant,)
        )

    def fusionner(self, _cible_id: int, _source_id: int) -> int:
        """Fusionne le dossier source dans le dossier cible.

        Tous les événements de suivi rattachés au dossier source sont
        réattachés au dossier cible, ses rattachements de personnes
        (``dossier_personne``, us-176) lui sont transférés, puis le
        dossier source est supprimé. Une personne déjà rattachée aux
        deux dossiers ne compte qu'une fois sur la cible ; le contact
        principal de la cible est conservé si elle en a déjà un.

        :param _cible_id: identifiant du dossier cible (destinataire).
        :param _source_id: identifiant du dossier source (fusionné).
        :returns: le nombre d'événements déplacés.
        """
        _curseur = self._base.connexion.execute(
            "UPDATE suivi_activite SET dossier_id = ? WHERE dossier_id = ?",
            (_cible_id, _source_id),
        )
        # Transfert des rattachements de personnes : tous en secondaire
        # (principale = 0), pour ne pas heurter l'index partiel unique
        # du contact principal si la cible en a déjà un.
        self._base.connexion.execute(
            "INSERT OR IGNORE INTO dossier_personne "
            "(dossier_id, personne_id, principale) "
            "SELECT ?, personne_id, 0 "
            "FROM dossier_personne WHERE dossier_id = ?",
            (_cible_id, _source_id),
        )
        # Si la cible n'a pas de contact principal, le principal du
        # source le devient (sinon il reste un secondaire).
        _principale_cible = self._base.connexion.execute(
            "SELECT 1 FROM dossier_personne "
            "WHERE dossier_id = ? AND principale = 1",
            (_cible_id,),
        ).fetchone()
        if _principale_cible is None:
            self._base.connexion.execute(
                "UPDATE dossier_personne SET principale = 1 "
                "WHERE dossier_id = ? AND personne_id = ("
                "SELECT personne_id FROM dossier_personne "
                "WHERE dossier_id = ? AND principale = 1)",
                (_cible_id, _source_id),
            )
        self._base.connexion.execute(
            "DELETE FROM dossier_personne WHERE dossier_id = ?",
            (_source_id,),
        )
        self._base.connexion.execute(
            "DELETE FROM dossier WHERE id = ?", (_source_id,)
        )
        return int(_curseur.rowcount)

    #: Actions publiques qui ouvrent un dossier (règle D2, reprise par
    #: le rattachement rétroactif R1-R7).
    ACTIONS_OUVERTURE = ("Demande", "Réservation")

    def etat_affichage(self, _dossier_id: int) -> str:
        """État lisible d'un dossier, déduit de ses événements.

        Dossier fermé → motif de fermeture ; dossier ouvert → dernière
        « Action du contact » portée par ses événements (hors « - », sans
        action) dans l'ordre de saisie, sinon « Demande » (premier
        événement obligatoire de tout dossier).
        """
        _dossier = self.obtenir(_dossier_id)
        if _dossier is None:
            raise ValueError(f"Dossier inconnu : {_dossier_id}")
        if _dossier.fermeture_motif:
            return _dossier.fermeture_motif
        # Repli hérité : dossiers fermés par événement avant l'amendement
        # R1-R7 (colonnes de fermeture absentes des données importées).
        _ligne = self._base.connexion.execute(
            """
            SELECT ap.nom AS action
            FROM suivi_activite s
            LEFT JOIN action_contact ap
     ON ap.id = s.action_public_id
            LEFT JOIN action_photographe aph
     ON aph.id = s.action_photographe_id
            WHERE s.dossier_id = ?
              AND (ap.nom = 'Refus' OR aph.nom = 'Confirmation')
            ORDER BY s.ordre_saisie DESC
            LIMIT 1
            """,
            (_dossier_id,),
        ).fetchone()
        if _ligne and _ligne["action"] == "Refus":
            return "Refus"
        if _ligne:
            return "Confirmation"
        _ligne = self._base.connexion.execute(
            """
            SELECT ap.nom AS action
            FROM suivi_activite s
            JOIN action_contact ap
                ON ap.id = s.action_public_id
            WHERE s.dossier_id = ?
              AND ap.nom <> '-'
            ORDER BY s.ordre_saisie DESC
            LIMIT 1
            """,
            (_dossier_id,),
        ).fetchone()
        return _ligne["action"] if _ligne else "Demande"

    def date_dernier_evenement(self, _dossier_id: int) -> str | None:
        """Date ISO du dernier événement du dossier (max de saisie/date)."""
        _ligne = self._base.connexion.execute(
            """
            SELECT MAX(s.date) AS derniere
            FROM suivi_activite s
            WHERE s.dossier_id = ?
            """,
            (_dossier_id,),
        ).fetchone()
        return _ligne["derniere"] if _ligne else None

    def compter_alertes(
        self, _seuil_alerte_jours: int, _seuil_ghost_jours: int
    ) -> tuple[int, int]:
        """Décomptes d'alertes sur les dossiers ouverts (R1-R8).

        Un dossier ouvert sans événement depuis plus de
        ``_seuil_alerte_jours`` jours mais moins de
        ``_seuil_ghost_jours`` jours est « sans mouvement » ; au-delà
        de ``_seuil_ghost_jours`` jours il est « candidat au
        ghosting ». Les deux catégories sont disjointes (R8). Le
        comptage est indépendant des filtres de l'interface.

        :returns: (nombre sans mouvement, nombre candidats ghosting).
        """
        _ligne = self._base.connexion.execute(
            """
            SELECT
                SUM(CASE WHEN sans_mouvement >= ?
                              AND sans_mouvement < ? THEN 1 ELSE 0 END),
                SUM(CASE WHEN sans_mouvement >= ? THEN 1 ELSE 0 END)
            FROM (
                SELECT
                    CAST(julianday('now') - julianday(
                        MAX(s.date)) AS INTEGER) AS sans_mouvement
                FROM suivi_activite s
                JOIN dossier d ON d.id = s.dossier_id
                WHERE d.fermeture_motif IS NULL
                  AND NOT EXISTS (
                      SELECT 1 FROM suivi_activite s2
                      JOIN action_contact ap
                          ON ap.id = s2.action_public_id
                      WHERE s2.dossier_id = d.id AND ap.nom = 'Refus')
                  AND NOT EXISTS (
                      SELECT 1 FROM suivi_activite s3
                      JOIN action_photographe aph
                          ON aph.id = s3.action_photographe_id
                      WHERE s3.dossier_id = d.id
                        AND aph.nom = 'Confirmation')
                GROUP BY d.id
            )
            """,
            (_seuil_alerte_jours, _seuil_ghost_jours, _seuil_ghost_jours),
        ).fetchone()
        return (int(_ligne[0] or 0), int(_ligne[1] or 0))


class ParametreRepository:
    """Accès à la table ``parametre`` (amendement R1-R7).

    Stocke les seuils paramétrables par l'utilisateurice :
    ``seuil_alerte_jours`` (défaut 7, surbrillance « sans mouvement »)
    et ``seuil_inactivite_jours`` (défaut 30, badge « candidat au
    ghosting »).
    """

    #: Valeurs par défaut des paramètres connus (saisies numériques).
    DEFAUTS = {
        "seuil_alerte_jours": "7",
        "seuil_inactivite_jours": "30",
    }

    def __init__(self, _base: BaseDonnees) -> None:
        """Mémorise la connexion à la base."""
        self._base = _base

    def obtenir(self, _nom: str, _defaut: str | None = None) -> str:
        """Retourne la valeur d'un paramètre, ou son défaut.

        :param _nom: nom du paramètre.
        :param _defaut: valeur de repli si le paramètre est absent
            (défaut : valeur connue de :data:`DEFAUTS`, sinon chaine
            vide).
        """
        _ligne = self._base.connexion.execute(
            "SELECT valeur FROM parametre WHERE nom = ?",
            (_nom,),
        ).fetchone()
        if _ligne:
            return str(_ligne["valeur"])
        if _defaut is not None:
            return _defaut
        return self.DEFAUTS.get(_nom, "")

    def definir(self, _nom: str, _valeur: str) -> None:
        """Enregistre la valeur d'un paramètre (insertion ou mise à jour).

        :param _nom: nom du paramètre.
        :param _valeur: valeur à conserver (texte simple).
        """
        self._base.connexion.execute(
            "INSERT INTO parametre (nom, valeur) VALUES (?, ?) "
            "ON CONFLICT(nom) DO UPDATE SET valeur = excluded.valeur",
            (_nom, _valeur),
        )


def _colonne_statut_obligatoire() -> str:
    """Expression SQL du rôle canonique du statut de la personne (117).

    Le rôle (« client » ou « prospect ») est résolu par l'identité
    suivie dans ``parametre``, pas par le nom : un renommage du statut
    ne change pas le rôle porté par les événements.
    """
    _cas = " ".join(
        f"WHEN (SELECT CAST(valeur AS INTEGER) FROM parametre "
        f"WHERE nom = '{obligatoires.cle_parametre(_table, _role)}') "
        f"THEN '{_role.removeprefix('statut_')}'"
        for _table, _role, _nom, _detail in obligatoires.VALEURS_OBLIGATOIRES
        if _table == "statut_contact"
    )
    return f"CASE p.statut_contact_id {_cas} END"


class SuiviRepository:
    """Accès à la table principale ``suivi_activite``."""

    def __init__(self, _base: BaseDonnees) -> None:
        """Prépare les dépôts auxiliaires nécessaires à l'enregistrement."""
        self._base = _base
        self._referentiels = ReferentielRepository(_base)
        self._personnes = PersonneRepository(_base)
        self._dossiers = DossierRepository(_base)

    #: Actions publiques qui ouvrent automatiquement un dossier (D2).
    ACTIONS_OUVERTURE = ("Demande", "Réservation")

    def ajouter(self, _evenement: EvenementSuivi) -> int:
        """Enregistre un événement de suivi et retourne son identifiant.

        Les valeurs de référence inconnues sont créées automatiquement : la
        saisie de l'utilisatrice ne doit jamais être bloquée par une liste
        incomplète. La prestation de l'événement est le couple (nom,
        détail) : une valeur inconnue crée le couple (98). Les événements
        ne portent plus de statut : il vit sur la personne (98).

        Règles de dossier (D2) : une action « Demande » ou « Réservation »
        sans dossier précisé ouvre un dossier ; tout autre événement sans
        dossier précisé est rattaché au dossier ouvert le plus récent de
        la personne (aucun rattachement s'il n'y en a pas).
        """
        _personne_id = self._personnes.obtenir_ou_creer(_evenement.personne)
        _dossier_id = self._resoudre_dossier(_personne_id, _evenement)
        if _evenement.ordre_saisie is not None:
            _ordre_saisie = _evenement.ordre_saisie
        else:
            _ligne_max = self._base.connexion.execute(
                "SELECT COALESCE(MAX(ordre_saisie), 0) AS max_ordre FROM suivi_activite"
            ).fetchone()
            _ordre_saisie = int(_ligne_max["max_ordre"]) + 1
        _curseur = self._base.connexion.execute(
            """
            INSERT INTO suivi_activite (
                date, ordre_saisie, personne_id, action_public_id,
                canal_id, provenance_id, prestation_id,
                action_photographe_id, canal2_id, dossier_id, commentaire
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                _evenement.date.isoformat(),
                _ordre_saisie,
                _personne_id,
                self._id_referentiel(
                    "action_contact", _evenement.action_public
                ),
                self._id_referentiel("canal", _evenement.canal),
                self._id_referentiel("provenance", _evenement.provenance),
                self._id_prestation(
                    _evenement.prestation, _evenement.detail_prestation
                ),
                self._id_referentiel(
                    "action_photographe", _evenement.action_photographe
                ),
                self._id_referentiel("canal", _evenement.canal2),
                _dossier_id,
                _evenement.commentaire,
            ),
        )
        self._maj_fermeture_dossier(_dossier_id, _evenement)
        self._maj_passage_client_dossier(_dossier_id)
        return int(_curseur.lastrowid)

    def _maj_fermeture_dossier(
        self, _dossier_id: int | None, _evenement: EvenementSuivi
    ) -> None:
        """Applique les règles de fermeture du dossier (amendement R1-R7).

        Un refus du contact ou une action photographe aboutissante
        (« Confirmation » ou « Paiement », demande 89) ferme le dossier
        (colonnes explicites) ; tout autre événement ajouté à un dossier
        fermé le réouvre.
        """
        if _dossier_id is None:
            return
        if _evenement.action_public == "Refus":
            self._dossiers.fermer(
                _dossier_id, "Refus", _evenement.date.isoformat()
            )
        elif _evenement.action_photographe in (
            self._dossiers.ACTIONS_ABOUTISSANTES
        ):
            self._dossiers.fermer(
                _dossier_id, "Confirmation", _evenement.date.isoformat()
            )
        else:
            self._dossiers.rouvrir_si_ferme(_dossier_id)

    def _maj_passage_client_dossier(
        self, _dossier_id: int | None
    ) -> None:
        """Fait passer la personne du dossier en « client » s'il est abouti.

        Un dossier abouti (fermé + action photographe « Confirmation »
        ou « Paiement », demande 89) marque la personne comme cliente
        pour de bon : sa date de passage client reçoit la date de
        fermeture du dossier si elle n'est pas déjà renseignée.
        """
        if _dossier_id is None:
            return
        _dossier = self._dossiers.obtenir(_dossier_id)
        if (
            _dossier is None
            or not _dossier.fermeture_date
            or not self._dossiers.est_abouti(_dossier_id)
        ):
            return
        self._personnes.enregistrer_passage_client(
            _dossier.personne_id, _dossier.fermeture_date
        )

    def _resoudre_dossier(
        self, _personne_id: int, _evenement: EvenementSuivi
    ) -> int | None:
        """Applique les règles d'ouverture et de rattachement de dossier.

        :returns: l'identifiant du dossier de l'événement, ou None si
            aucun dossier ne s'applique.
        """
        if _evenement.dossier_id is not None:
            return _evenement.dossier_id
        if _evenement.action_public in self.ACTIONS_OUVERTURE:
            return self._dossiers.creer(
                _personne_id,
                _evenement.date.isoformat(),
                self._id_prestation(
                    _evenement.prestation, _evenement.detail_prestation
                ),
            )
        _ouvert = self._dossiers.ouvert_pour(_personne_id)
        return _ouvert.id if _ouvert else None

    def _id_prestation(
        self, _prestation: str | None, _detail: str | None
    ) -> int | None:
        """Identifiant du couple de prestation (nom, détail), None si vide.

        Le détail sans nom ne peut pas former un couple : il est ignoré
        (98). Une valeur inconnue crée le couple.
        """
        if _prestation is None or str(_prestation).strip() == "":
            return None
        return self._referentiels.obtenir_ou_creer_couple(
            str(_prestation).strip(),
            str(_detail).strip() if _detail and str(_detail).strip() else None,
        )

    def _id_referentiel(self, _table: str, _valeur: str | None) -> int | None:
        """Retourne l'identifiant d'une valeur de référence, None si vide."""
        if _valeur is None or str(_valeur).strip() == "":
            return None
        return self._referentiels.obtenir_ou_creer(_table, str(_valeur).strip())

    #: Requête de lecture commune (création, liste, modification, suppression).
    REQUETE_LECTURE = f"""
            SELECT s.id, s.date, s.ordre_saisie, p.nom AS personne,
                   sc.nom AS statut_personne,
                   {_colonne_statut_obligatoire()} AS statut_obligatoire,
                   ap.nom AS action_public, c1.nom AS canal,
                   pr.nom AS provenance, pe.nom AS prestation,
                   pe.detail AS detail_prestation, aph.nom AS action_photographe,
                   c2.nom AS canal2, s.dossier_id, s.commentaire
            FROM suivi_activite s
            JOIN personne p ON p.id = s.personne_id
            LEFT JOIN statut_contact sc ON sc.id = p.statut_contact_id
            LEFT JOIN action_contact ap
     ON ap.id = s.action_public_id
            LEFT JOIN canal c1 ON c1.id = s.canal_id
            LEFT JOIN provenance pr ON pr.id = s.provenance_id
            LEFT JOIN prestation pe ON pe.id = s.prestation_id
            LEFT JOIN action_photographe aph
     ON aph.id = s.action_photographe_id
            LEFT JOIN canal c2 ON c2.id = s.canal2_id
            """

    def lister(self) -> list[EvenementSuivi]:
        """Retourne tous les événements du suivi, triés par date."""
        _curseur = self._base.connexion.execute(self.REQUETE_LECTURE)
        return [self._vers_evenement(_ligne) for _ligne in _curseur.fetchall()]

    def lister_par_dossier(self, _dossier_id: int) -> list[EvenementSuivi]:
        """Événements d'un dossier, dans l'ordre de saisie (R7)."""
        _curseur = self._base.connexion.execute(
            self.REQUETE_LECTURE + " WHERE s.dossier_id = ?"
            " ORDER BY s.ordre_saisie ASC",
            (_dossier_id,),
        )
        return [self._vers_evenement(_ligne) for _ligne in _curseur.fetchall()]

    def _vers_evenement(self, _ligne) -> EvenementSuivi:
        """Construit un événement depuis une ligne de lecture SQL."""
        return EvenementSuivi(
            id=_ligne["id"],
            date=date.fromisoformat(_ligne["date"]),
            ordre_saisie=_ligne["ordre_saisie"],
            personne=_ligne["personne"],
            statut_personne=_ligne["statut_personne"],
            statut_obligatoire=_ligne["statut_obligatoire"],
            action_public=_ligne["action_public"],
            canal=_ligne["canal"],
            provenance=_ligne["provenance"],
            prestation=_ligne["prestation"],
            detail_prestation=_ligne["detail_prestation"],
            action_photographe=_ligne["action_photographe"],
            canal2=_ligne["canal2"],
            dossier_id=_ligne["dossier_id"],
            commentaire=_ligne["commentaire"],
        )

    def obtenir(self, _identifiant: int) -> EvenementSuivi | None:
        """Retourne l'événement portant cet identifiant, ou None s'il n'existe pas."""
        _curseur = self._base.connexion.execute(
            self.REQUETE_LECTURE + " WHERE s.id = ?",
            (_identifiant,),
        )
        _ligne = _curseur.fetchone()
        return self._vers_evenement(_ligne) if _ligne else None

    def mettre_a_jour(self, _identifiant: int, _evenement: EvenementSuivi) -> None:
        """Remplace le contenu d'un événement existant.

        :raises ValueError: si aucun événement ne porte cet identifiant.
        """
        if self.obtenir(_identifiant) is None:
            raise ValueError(f"Événement inconnu : {_identifiant}")
        _personne_id = self._personnes.obtenir_ou_creer(_evenement.personne)
        self._base.connexion.execute(
            """
            UPDATE suivi_activite SET
                date = ?, personne_id = ?,
                action_public_id = ?, canal_id = ?, provenance_id = ?,
                prestation_id = ?,
                action_photographe_id = ?, canal2_id = ?,
                dossier_id = ?, commentaire = ?
            WHERE id = ?
            """,
            (
                _evenement.date.isoformat(),
                _personne_id,
                self._id_referentiel(
                    "action_contact", _evenement.action_public
                ),
                self._id_referentiel("canal", _evenement.canal),
                self._id_referentiel("provenance", _evenement.provenance),
                self._id_prestation(
                    _evenement.prestation, _evenement.detail_prestation
                ),
                self._id_referentiel(
                    "action_photographe", _evenement.action_photographe
                ),
                self._id_referentiel("canal", _evenement.canal2),
                _evenement.dossier_id,
                _evenement.commentaire,
                _identifiant,
            ),
        )
        # Une modification qui introduit un refus ou une action
        # photographe aboutissante ferme le dossier visé (amendement
        # R1-R7, Paiement ajouté par la demande 89) ; elle ne rouvre pas
        # un dossier fermé — seule l'ajout d'un événement le fait.
        if _evenement.dossier_id is not None:
            if _evenement.action_public == "Refus":
                self._dossiers.fermer(
                    _evenement.dossier_id,
                    "Refus",
                    _evenement.date.isoformat(),
                )
            elif _evenement.action_photographe in (
                self._dossiers.ACTIONS_ABOUTISSANTES
            ):
                self._dossiers.fermer(
                    _evenement.dossier_id,
                    "Confirmation",
                    _evenement.date.isoformat(),
                )
        self._maj_passage_client_dossier(_evenement.dossier_id)

    def supprimer(self, _identifiant: int) -> None:
        """Supprime définitivement un événement.

        Le dernier événement d'un dossier ne peut pas être supprimé :
        un dossier contient toujours au moins un événement (122).
        Pour supprimer toute la trace d'une relation, supprimer le
        dossier entier (cascade, demande 93).

        :raises ValueError: si aucun événement ne porte cet identifiant
            ou s'il est le dernier événement de son dossier.
        """
        _evenement = self.obtenir(_identifiant)
        if _evenement is None:
            raise ValueError(f"Événement inconnu : {_identifiant}")
        if (
            _evenement.dossier_id is not None
            and self.compter_par_dossier(_evenement.dossier_id) == 1
        ):
            raise ValueError(
                "Un dossier doit toujours contenir au moins un événement : "
                "supprimer le dossier entier pour effacer sa trace."
            )
        self._base.connexion.execute(
            "DELETE FROM suivi_activite WHERE id = ?", (_identifiant,)
        )

    def compter_par_dossier(self, _dossier_id: int) -> int:
        """Retourne le nombre d'événements rattachés à un dossier.

        Sert de garde à la suppression : un dossier ne doit jamais se
        retrouver vide (122). Valeur témoin : un dossier fraîchement
        ouvert par une « Demande » contient exactement 1 événement.
        """
        _curseur = self._base.connexion.execute(
            "SELECT COUNT(*) AS total FROM suivi_activite"
            " WHERE dossier_id = ?",
            (_dossier_id,),
        )
        return int(_curseur.fetchone()["total"])

    def compter(self) -> int:
        """Retourne le nombre total d'événements enregistrés."""
        _curseur = self._base.connexion.execute("SELECT COUNT(*) AS total FROM suivi_activite")
        return int(_curseur.fetchone()["total"])


class GoogleAnalyticsRepository:
    """Accès aux relevés Google Analytics (visiteurs, canaux, requêtes)."""

    def __init__(self, _base: BaseDonnees) -> None:
        """Mémorise la connexion à la base."""
        self._base = _base

    def enregistrer_visiteurs(
        self, _annee: int, _mois: int, _visiteurs: int, _origine: str = "manuel"
    ) -> None:
        """Enregistre ou met à jour le nombre de visiteurs d'un mois.

        Le rechargement d'un mois déjà relevé remplace l'ancienne valeur :
        l'import est idempotent.
        """
        self._base.connexion.execute(
            """
            INSERT INTO ga_visiteurs (annee, mois, visiteurs, origine, date_maj)
            VALUES (?, ?, ?, ?, datetime('now'))
            ON CONFLICT(annee, mois) DO UPDATE SET
                visiteurs = excluded.visiteurs,
                origine = excluded.origine,
                date_maj = excluded.date_maj
            """,
            (_annee, _mois, _visiteurs, _origine),
        )

    def enregistrer_canal(
        self, _annee: int, _mois: int, _canal: str, _visiteurs: int, _origine: str = "manuel"
    ) -> None:
        """Enregistre ou met à jour les visiteurs d'un mois pour un canal."""
        self._base.connexion.execute(
            """
            INSERT INTO ga_canaux (annee, mois, canal, visiteurs, origine, date_maj)
            VALUES (?, ?, ?, ?, ?, datetime('now'))
            ON CONFLICT(annee, mois, canal) DO UPDATE SET
                visiteurs = excluded.visiteurs,
                origine = excluded.origine,
                date_maj = excluded.date_maj
            """,
            (_annee, _mois, _canal, _visiteurs, _origine),
        )

    def enregistrer_requete(
        self, _annee: int, _mois: int, _requete: str, _occurrences: int, _origine: str = "manuel"
    ) -> None:
        """Enregistre ou met à jour les occurrences d'une requête sur un mois."""
        self._base.connexion.execute(
            """
            INSERT INTO ga_requetes (annee, mois, requete, occurrences, origine, date_maj)
            VALUES (?, ?, ?, ?, ?, datetime('now'))
            ON CONFLICT(annee, mois, requete) DO UPDATE SET
                occurrences = excluded.occurrences,
                origine = excluded.origine,
                date_maj = excluded.date_maj
            """,
            (_annee, _mois, _requete, _occurrences, _origine),
        )

    def lister_visiteurs(self) -> list[tuple[int, int, int]]:
        """Retourne les relevés mensuels (année, mois, visiteurs), triés."""
        _curseur = self._base.connexion.execute(
            "SELECT annee, mois, visiteurs FROM ga_visiteurs ORDER BY annee, mois"
        )
        return [(_l["annee"], _l["mois"], _l["visiteurs"]) for _l in _curseur.fetchall()]

    def dernier_releve(self) -> tuple[str, str] | None:
        """Retourne le relevé le plus récent, (date de mise à jour, origine).

        Les trois tables (visiteurs, canaux, requêtes) sont consultées :
        la date retenue est la plus récente inscription, quelle qu'elle
        soit. Retourne ``None`` si aucun relevé n'existe.
        """
        _curseur = self._base.connexion.execute(
            """
            SELECT date_maj, origine FROM (
                SELECT date_maj, origine FROM ga_visiteurs
                UNION ALL SELECT date_maj, origine FROM ga_canaux
                UNION ALL SELECT date_maj, origine FROM ga_requetes
            )
            ORDER BY date_maj DESC
            LIMIT 1
            """
        )
        _ligne = _curseur.fetchone()
        if _ligne is None:
            return None
        return (_ligne["date_maj"], _ligne["origine"])
