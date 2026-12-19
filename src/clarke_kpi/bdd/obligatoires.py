"""Valeurs obligatoires des référentiels (117).

Certaines valeurs doivent exister et rester actives pour le bon
fonctionnement de l'application : « client » et « prospect » sont attendus
par la logique de passage client et le moteur de calcul des KPI, et chaque
liste déroulante propose une valeur « non définie » / « non défini » pour
exprimer l'absence de renseignement.

Ce module centralise leur définition, leur amorçage à l'ouverture de la
base et leur résolution par identité : l'identifiant de chaque valeur
obligatoire est suivi dans la table ``parametre`` (clé
``obligatoire.<table>.<rôle>``), si bien qu'un renommage ultérieur ne casse
ni l'amorçage, ni les règles métier, ni la protection contre le retrait.

Il ne dépend d'aucun autre module du paquet : la couche de connexion
(``connexion.py``, pour l'amorçage) et les dépôts (``modeles.py``, pour la
résolution et le garde-fou) l'importent sans créer de cycle.
"""

from sqlite3 import Connection

#: Valeurs obligatoires : (table, rôle, nom, détail).
#: Le détail ne concerne que ``prestation`` (couple sans détail pour
#: « non définie ») ; il vaut ``None`` pour les autres référentiels.
#: Anciens noms du catalogue remplacés par la migration 133 : une
#: valeur obligatoire qui porte encore son ancien nom est renommée sur
#: le nom courant du catalogue ; une valeur renommée autrement par
#: l'utilisatrice reste telle quelle (le renommage libre est une
#: garantie, 117). Les actions vivent dans deux référentiels depuis
#: 142 : leurs anciens noms (« non définie », « action non définie »)
#: sont traités par :func:`_migrer_action_historique`, passe dédiée
#: à l'ancienne table unique ``action``.
ANCIENS_NOMS: dict[tuple[str, str], str] = {
    ("prestation", "prestation_non_definie"): "non définie",
    ("canal", "canal_non_defini"): "non défini",
    ("provenance", "provenance_non_definie"): "non définie",
}

#: Anciens noms de la valeur obligatoire de l'ancienne table
#: ``action`` : « non définie » (catalogue d'origine) puis
#: « action non définie » (catalogue 133), renommés « Demande »
#: par la passe dédiée (142).
ANCIENS_NOMS_ACTION: tuple[str, ...] = ("action non définie", "non définie")

#: Rôle suivi de la valeur obligatoire de l'ancienne table
#: ``action`` (117/133), migré vers ``action_contact`` /
#: ``action_demande`` par :func:`_eclater_action` (142).
ANCIEN_ROLE_ACTION: tuple[str, str] = ("action", "action_non_definie")

VALEURS_OBLIGATOIRES: tuple[tuple[str, str, str, str | None], ...] = (
    ("statut_contact", "statut_client", "client", None),
    ("statut_contact", "statut_prospect", "prospect", None),
    ("prestation", "prestation_non_definie", "prestation non définie", None),
    ("action_contact", "action_demande", "Demande", None),
    ("action_photographe", "action_reponse", "Réponse", None),
    ("canal", "canal_non_defini", "canal non défini", None),
    ("provenance", "provenance_non_definie", "provenance non définie", None),
)


class RoleObligatoireManquantError(Exception):
    """Levée quand un rôle obligatoire n'est pas résolu en base.

    L'amorçage à l'ouverture de la base garantit la présence des valeurs
    obligatoires : cette erreur signale une base incohérente plutôt que de
    substituer silencieusement une valeur.
    """

    def __init__(self, _table: str, _role: str) -> None:
        """Mémorise le rôle introuvable."""
        super().__init__(
            f"Valeur obligatoire non résolue : {_table}/{_role}. "
            "Ouvrez la base pour déclencher l'amorçage."
        )
        self.table = _table
        self.role = _role


def cle_parametre(_table: str, _role: str) -> str:
    """Clé ``parametre`` suivant l'identité d'une valeur obligatoire."""
    return f"obligatoire.{_table}.{_role}"


def lire_identifiant(
    _connexion: Connection, _table: str, _role: str
) -> int | None:
    """Identifiant suivi dans ``parametre``, ou None s'il n'est pas suivi."""
    _ligne = _connexion.execute(
        "SELECT valeur FROM parametre WHERE nom = ?",
        (cle_parametre(_table, _role),),
    ).fetchone()
    if _ligne is None:
        return None
    return int(_ligne[0])


def enregistrer_identifiant(
    _connexion: Connection, _table: str, _role: str, _identifiant: int
) -> None:
    """Enregistre l'identité d'une valeur obligatoire dans ``parametre``."""
    _connexion.execute(
        "INSERT INTO parametre (nom, valeur) VALUES (?, ?) "
        "ON CONFLICT(nom) DO UPDATE SET valeur = excluded.valeur",
        (cle_parametre(_table, _role), str(_identifiant)),
    )


def roles_obligatoires(
    _connexion: Connection, _table: str
) -> dict[str, int]:
    """Rôles obligatoires d'une table, avec leur identifiant suivi.

    Les rôles non encore suivis dans ``parametre`` (amorce non exécutée)
    sont absents du dictionnaire ; la résolution stricte passe par
    :func:`identifiant_role`.
    """
    _roles: dict[str, int] = {}
    for _table_c, _role, _nom, _detail in VALEURS_OBLIGATOIRES:
        if _table_c != _table:
            continue
        _identifiant = lire_identifiant(_connexion, _table, _role)
        if _identifiant is not None:
            _roles[_role] = _identifiant
    return _roles


def identifiant_role(
    _connexion: Connection, _table: str, _role: str
) -> int:
    """Résout strictement l'identifiant suivi d'un rôle obligatoire.

    :raises RoleObligatoireManquantError: si le rôle n'est pas suivi
        (base non amorcée ou incohérente).
    """
    _identifiant = lire_identifiant(_connexion, _table, _role)
    if _identifiant is None:
        raise RoleObligatoireManquantError(_table, _role)
    return _identifiant


def _trouver_par_nom(
    _connexion: Connection, _table: str, _nom: str, _detail: str | None
) -> int | None:
    """Identifiant de la ligne portant ce nom, ou None (sans le créer)."""
    if _table == "prestation":
        _ligne = _connexion.execute(
            "SELECT id FROM prestation "
            "WHERE nom = ? AND COALESCE(detail, '') = COALESCE(?, '')",
            (_nom, _detail or ""),
        ).fetchone()
    else:
        _ligne = _connexion.execute(
            f"SELECT id FROM {_table} WHERE nom = ?",  # noqa: S608 - table du catalogue obligatoire
            (_nom,),
        ).fetchone()
    return int(_ligne[0]) if _ligne else None


def _inserer(
    _connexion: Connection, _table: str, _nom: str, _detail: str | None
) -> int:
    """Insère la ligne de la valeur obligatoire et retourne son id."""
    if _table == "prestation":
        _curseur = _connexion.execute(
            "INSERT INTO prestation (nom, detail) VALUES (?, ?)",
            (_nom, _detail),
        )
    else:
        _curseur = _connexion.execute(
            f"INSERT INTO {_table} (nom) VALUES (?)",  # noqa: S608 - table du catalogue obligatoire
            (_nom,),
        )
    return int(_curseur.lastrowid)


def amorcer(_connexion: Connection) -> bool:
    """Garantit chaque valeur obligatoire : présente, active et suivie.

    Pour chaque valeur du catalogue : résoudre l'identité depuis
    ``parametre`` puis, à défaut, par le nom ; créer la ligne si elle est
    introuvable ; la réactiver si elle avait été retirée ; enregistrer
    l'identité si elle n'était pas suivie. Une base déjà conforme n'est
    pas écrite (pas de commit).

    Sur une base antérieure à 142, deux passes dédiées à l'ancienne
    table unique ``action`` s'exécutent d'abord :
    :func:`_migrer_action_historique` (renommage vers « Demande »,
    fusion du doublon et du tiret) puis :func:`_eclater_action`
    (distribution en ``action_contact`` / ``action_photographe`` et
    re-pointage des événements).

    :returns: ``True`` si la base a été écrite, ``False`` si elle était
        déjà conforme.
    """
    _modifie = False
    if _table_existe(_connexion, "action"):
        # Ancienne base : l'unité de migration des actions joue hors
        # contrainte d'intégrité — les re-pointages précèdent les
        # copies dans les nouvelles tables — puis rend la main avec
        # les clés étrangères réactivées et la transaction validée.
        _connexion.commit()
        _connexion.execute("PRAGMA foreign_keys = OFF")
        try:
            _modifie = _migrer_action_historique(_connexion)
            _modifie = _eclater_action(_connexion) or _modifie
            _connexion.commit()
        finally:
            _connexion.execute("PRAGMA foreign_keys = ON")
    for _table, _role, _nom, _detail in VALEURS_OBLIGATOIRES:
        _identifiant = lire_identifiant(_connexion, _table, _role)
        if _identifiant is None:
            _identifiant = _trouver_par_nom(_connexion, _table, _nom, _detail)
            _modifie = True if _identifiant is not None else _modifie
        if _identifiant is None:
            _identifiant = _inserer(_connexion, _table, _nom, _detail)
            _modifie = True
        # Réactivation seulement si la ligne avait été retirée : une base
        # déjà conforme reste en lecture seule (aucune transaction
        # d'écriture ouverte pour les requêtes qui suivent).
        _ligne = _connexion.execute(
            f"SELECT actif FROM {_table} WHERE id = ?",  # noqa: S608 - table du catalogue obligatoire
            (_identifiant,),
        ).fetchone()
        if _ligne is not None and not int(_ligne[0]):
            _connexion.execute(
                f"UPDATE {_table} SET actif = 1 "  # noqa: S608 - table du catalogue obligatoire
                "WHERE id = ? AND actif = 0",
                (_identifiant,),
            )
            _modifie = True
        if lire_identifiant(_connexion, _table, _role) is None:
            enregistrer_identifiant(_connexion, _table, _role, _identifiant)
            _modifie = True
        # Migration des anciens noms du catalogue (133) : une valeur
        # obligatoire qui porte encore l'ancien nom (« non défini(e) »)
        # est renommée sur le nom courant, identité et suivi conservés.
        # Tout autre nom courant est un renommage libre de
        # l'utilisatrice : il est respecté (117). Une collision avec
        # une valeur existante du nouveau nom laisse l'ancien nom en
        # place : l'identité prime, le renommage manuel tranche.
        _ancien = ANCIENS_NOMS.get((_table, _role))
        if _ancien is not None:
            _ligne = _connexion.execute(
                f"SELECT nom FROM {_table} WHERE id = ?",  # noqa: S608 - table du catalogue obligatoire
                (_identifiant,),
            ).fetchone()
            if _ligne is not None and str(_ligne[0]) == _ancien:
                _concurrent = _trouver_par_nom(
                    _connexion, _table, _nom, _detail
                )
                if _concurrent in (None, _identifiant):
                    _connexion.execute(
                        f"UPDATE {_table} SET nom = ? WHERE id = ?",  # noqa: S608 - table du catalogue obligatoire
                        (_nom, _identifiant),
                    )
                    _modifie = True
    if _modifie:
        _connexion.commit()
    return _modifie


def _table_existe(_connexion: Connection, _table: str) -> bool:
    """La table existe-t-elle dans le schéma courant ?"""
    return (
        _connexion.execute(
            "SELECT name FROM sqlite_master "
            "WHERE type = 'table' AND name = ?",
            (_table,),
        ).fetchone()
        is not None
    )


def _utilisee(
    _connexion: Connection, _identifiant: int, _colonne: str
) -> bool:
    """La valeur est-elle référencée par cette colonne du suivi ?"""
    return (
        _connexion.execute(
            f"SELECT 1 FROM suivi_activite WHERE {_colonne} = ? "  # noqa: S608 - colonne listée blanche
            "LIMIT 1",
            (_identifiant,),
        ).fetchone()
        is not None
    )


def _migrer_action_historique(_connexion: Connection) -> bool:
    """Prépare l'ancienne table ``action`` à l'éclatement (142).

    Passe dédiée à l'ancienne table unique ``action``, jouée avant
    l'éclatement et le catalogue standard : adoption du suivi
    d'identité pour une valeur obligatoire non encore suivie (base
    antérieure à 117), renommage vers « Demande » si elle porte un
    ancien nom du catalogue, fusion d'un doublon « Demande » ordinaire
    et fusion du tiret historique (« - » / « — », 133) dans la valeur
    obligatoire. Le renommage libre de l'utilisatrice est respecté :
    une valeur renommée autrement n'est pas forcée sur « Demande ».

    :returns: ``True`` si la base a été écrite.
    """
    if not _table_existe(_connexion, "action"):
        return False
    _modifie = False
    _id_obligatoire = lire_identifiant(
        _connexion, *ANCIEN_ROLE_ACTION
    )
    if _id_obligatoire is None:
        # Base antérieure à 117 : adopter la ligne portant un ancien
        # nom du catalogue, si elle existe.
        for _ancien in ANCIENS_NOMS_ACTION:
            _ligne = _connexion.execute(
                "SELECT id FROM action WHERE nom = ?", (_ancien,)
            ).fetchone()
            if _ligne is not None:
                _id_obligatoire = int(_ligne[0])
                enregistrer_identifiant(
                    _connexion, *ANCIEN_ROLE_ACTION, _id_obligatoire
                )
                _modifie = True
                break
    if _id_obligatoire is None:
        return _modifie
    _ligne = _connexion.execute(
        "SELECT nom FROM action WHERE id = ?", (_id_obligatoire,)
    ).fetchone()
    if _ligne is not None and str(_ligne[0]) in ANCIENS_NOMS_ACTION:
        # Renommage vers « Demande » : fusionner d'abord un éventuel
        # doublon ordinaire (patron de la fusion du tiret, 133).
        _doublon = _connexion.execute(
            "SELECT id FROM action WHERE nom = 'Demande' AND id != ?",
            (_id_obligatoire,),
        ).fetchone()
        if _doublon is not None:
            _fusionner_vers_obligatoire(
                _connexion, int(_doublon[0]), _id_obligatoire
            )
            _connexion.execute(
                "DELETE FROM action WHERE id = ?", (int(_doublon[0]),)
            )
            _modifie = True
        _connexion.execute(
            "UPDATE action SET nom = 'Demande' WHERE id = ?",
            (_id_obligatoire,),
        )
        _modifie = True
    _modifie = (
        _fusionner_tiret_vers(_connexion, _id_obligatoire) or _modifie
    )
    return _modifie


def _fusionner_vers_obligatoire(
    _connexion: Connection, _id_source: int, _id_obligatoire: int
) -> None:
    """Re-pointe les événements d'une valeur vers la obligatoire."""
    for _colonne in ("action_public_id", "action_photographe_id"):
        _connexion.execute(
            f"UPDATE suivi_activite SET {_colonne} = ? "  # noqa: S608 - colonne listée blanche
            f"WHERE {_colonne} = ?",
            (_id_obligatoire, _id_source),
        )


def _fusionner_tiret_vers(
    _connexion: Connection, _id_obligatoire: int
) -> bool:
    """Fusionne le tiret historique vers la valeur obligatoire (133).

    Le classeur d'origine exprimait l'absence d'action par un tiret
    (« - » ou « — ») : une ligne du référentiel portait ce nom et les
    événements la référençaient. La passe est idempotente : sans
    ligne tiret, la base n'est pas écrite.

    :returns: ``True`` si la base a été écrite.
    """
    _ids = [
        int(_ligne[0])
        for _ligne in _connexion.execute(
            "SELECT id FROM action WHERE nom IN ('—', '-')"
        )
    ]
    _ids = [_id for _id in _ids if _id != _id_obligatoire]
    if not _ids:
        return False
    for _id in _ids:
        _fusionner_vers_obligatoire(_connexion, _id, _id_obligatoire)
        _connexion.execute("DELETE FROM action WHERE id = ?", (_id,))
    return True


def _eclater_action(_connexion: Connection) -> bool:
    """Éclate l'ancienne table ``action`` en deux référentiels (142).

    Chaque ligne est copiée dans ``action_contact`` si des événements
    l'utilisent en colonne contact, dans ``action_photographe`` si des
    événements l'utilisent en colonne photographe, dans les deux si
    aucun événement ne l'utilise ; les identifiants sont conservés,
    si bien que les événements restent valides sans re-pointage. Cas
    particuliers : la valeur obligatoire renommée « Demande » n'est
    copiée que dans ``action_contact`` et ses références photographe
    rejoignent la valeur obligatoire « Réponse » ; une valeur
    « Réponse » existante devient la valeur obligatoire de
    ``action_photographe`` (réactivée si nécessaire). L'identité
    suivie migre vers les nouveaux rôles et la table ``action``
    disparaît.

    :returns: ``True`` si la base a été écrite (la table existait).
    """
    if not _table_existe(_connexion, "action"):
        return False
    _id_obligatoire = lire_identifiant(
        _connexion, *ANCIEN_ROLE_ACTION
    )
    _lignes = _connexion.execute(
        "SELECT id, nom, actif FROM action"
    ).fetchall()
    # 1. Valeur obligatoire « Réponse » de la liste photographe : une
    #    valeur « Réponse » existante la fournit à identité conservée
    #    (réactivée si retirée), sinon création.
    _id_reponse: int | None = None
    for _ligne in _lignes:
        if str(_ligne["nom"]) == "Réponse":
            _connexion.execute(
                "INSERT INTO action_photographe (id, nom, actif) "
                "VALUES (?, 'Réponse', 1)",
                (int(_ligne["id"]),),
            )
            _id_reponse = int(_ligne["id"])
            break
    if _id_reponse is None:
        _curseur = _connexion.execute(
            "INSERT INTO action_photographe (nom, actif) "
            "VALUES ('Réponse', 1)"
        )
        _id_reponse = int(_curseur.lastrowid)
    enregistrer_identifiant(
        _connexion, "action_photographe", "action_reponse", _id_reponse
    )
    # 2. Copies selon l'usage, identifiants conservés.
    for _ligne in _lignes:
        _id = int(_ligne["id"])
        _nom = str(_ligne["nom"])
        _actif = int(_ligne["actif"])
        _en_public = _utilisee(_connexion, _id, "action_public_id")
        _en_photo = _utilisee(_connexion, _id, "action_photographe_id")
        if _id == _id_obligatoire:
            # Valeur obligatoire du contact : copie contact active,
            # ses références photographe rejoignent « Réponse ».
            _connexion.execute(
                "INSERT INTO action_contact (id, nom, actif) "
                "VALUES (?, ?, 1)",
                (_id, _nom),
            )
            _connexion.execute(
                "UPDATE suivi_activite SET action_photographe_id = ? "
                "WHERE action_photographe_id = ?",
                (_id_reponse, _id),
            )
            continue
        if _nom == "Réponse":
            # La valeur obligatoire photographe existe déjà (même
            # identité) : seule une copie contact est utile.
            if _en_public or not _en_photo:
                _connexion.execute(
                    "INSERT INTO action_contact (id, nom, actif) "
                    "VALUES (?, ?, ?)",
                    (_id, _nom, _actif),
                )
            continue
        if _en_public or not _en_photo:
            _connexion.execute(
                "INSERT INTO action_contact (id, nom, actif) "
                "VALUES (?, ?, ?)",
                (_id, _nom, _actif),
            )
        if _en_photo or not _en_public:
            _connexion.execute(
                "INSERT INTO action_photographe (id, nom, actif) "
                "VALUES (?, ?, ?)",
                (_id, _nom, _actif),
            )
    # 3. Migration du suivi d'identité puis suppression de l'ancienne
    #    table ; sans valeur obligatoire suivie, la boucle standard
    #    d'amorçage résoudra « Demande » par son nom.
    if _id_obligatoire is not None:
        enregistrer_identifiant(
            _connexion, "action_contact", "action_demande",
            _id_obligatoire
        )
    _connexion.execute(
        "DELETE FROM parametre WHERE nom = ?",
        (cle_parametre(*ANCIEN_ROLE_ACTION),),
    )
    _connexion.execute("DROP TABLE action")
    return True
