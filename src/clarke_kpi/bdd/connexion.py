"""Ouverture et initialisation de la base SQLite de l'application.

La base est un simple fichier unique (par défaut ``clarke-kpi.sqlite3``)
situé à côté de l'application : la sauvegarde de l'outil se réduit donc à la
copie de ce fichier. Voir ``documentation/technique/architecture.md`` pour
le modèle de données complet.
"""

import os
import re
import shutil
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

from clarke_kpi.bdd import obligatoires

#: Nom du fichier de base par défaut de l'application.
NOM_BASE_PAR_DEFAUT = "clarke-kpi.sqlite3"

#: Ancien nom du fichier de base, migré au premier lancement (us-137).
ANCIEN_NOM_BASE = "kpi.sqlite3"


def renommer_ancienne_base(
    _chemin: str | Path = NOM_BASE_PAR_DEFAUT,
) -> bool:
    """Renomme l'ancienne base ``kpi.sqlite3`` au nom actuel.

    Au premier lancement qui suit le renommage de l'application, la base
    existante (données réelles) doit être reprise telle quelle : un simple
    renommage suffit, sans copie ni duplication. Rien n'est fait si la
    base au nouveau nom existe déjà, si l'ancienne est absente, ou si un
    chemin explicite autre que le nom par défaut est utilisé.

    :param _chemin: chemin cible (nom par défaut par défaut).
    :returns: ``True`` si le renommage a été effectué.
    :raises OSError: si le renommage échoue (permissions, disque...).
    """
    _cible = Path(_chemin)
    # L'ancienne base est cherchée À CÔTÉ de la cible, jamais dans le
    # répertoire courant : un chemin cible explicite ne doit jamais
    # déclencher un renommage ailleurs (us-137).
    _ancien = _cible.parent / ANCIEN_NOM_BASE
    if _cible.exists() or not _ancien.exists():
        return False
    try:
        os.rename(_ancien, _cible)
    except OSError as _erreur:
        raise OSError(
            f"Impossible de renommer {_ancien} en {_cible} : {_erreur}"
        ) from _erreur
    return True


#: Schéma de la base : tables de référence, table principale et relevés GA.
SCHEMA = """
CREATE TABLE IF NOT EXISTS canal (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nom TEXT NOT NULL UNIQUE,
    actif INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS provenance (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nom TEXT NOT NULL UNIQUE,
    actif INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS statut_contact (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nom TEXT NOT NULL UNIQUE,
    actif INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS prestation (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nom TEXT NOT NULL,
    detail TEXT,
    actif INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS action_contact (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nom TEXT NOT NULL UNIQUE,
    actif INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS action_photographe (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nom TEXT NOT NULL UNIQUE,
    actif INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS personne (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nom TEXT NOT NULL,
    statut_contact_id INTEGER REFERENCES statut_contact(id),
    date_passage_client TEXT,
    actif INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS personne_telephone (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    personne_id INTEGER NOT NULL REFERENCES personne(id),
    valeur TEXT NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS idx_personne_telephone_valeur
    ON personne_telephone(valeur) WHERE valeur != '';
CREATE INDEX IF NOT EXISTS idx_personne_telephone_personne
    ON personne_telephone(personne_id);

CREATE TABLE IF NOT EXISTS personne_email (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    personne_id INTEGER NOT NULL REFERENCES personne(id),
    valeur TEXT NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS idx_personne_email_valeur
    ON personne_email(valeur) WHERE valeur != '';
CREATE INDEX IF NOT EXISTS idx_personne_email_personne
    ON personne_email(personne_id);

CREATE TABLE IF NOT EXISTS personne_instagram (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    personne_id INTEGER NOT NULL REFERENCES personne(id),
    valeur TEXT NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS idx_personne_instagram_valeur
    ON personne_instagram(valeur) WHERE valeur != '';
CREATE INDEX IF NOT EXISTS idx_personne_instagram_personne
    ON personne_instagram(personne_id);

CREATE TABLE IF NOT EXISTS dossier (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    personne_id INTEGER NOT NULL REFERENCES personne(id),
    prestation_id INTEGER REFERENCES prestation(id),
    date_ouverture TEXT NOT NULL,
    libelle TEXT,
    fermeture_motif TEXT,
    fermeture_date TEXT
);
CREATE INDEX IF NOT EXISTS idx_dossier_personne ON dossier(personne_id);

CREATE TABLE IF NOT EXISTS dossier_personne (
    dossier_id INTEGER NOT NULL REFERENCES dossier(id),
    personne_id INTEGER NOT NULL REFERENCES personne(id),
    principale INTEGER NOT NULL DEFAULT 0,
    UNIQUE(dossier_id, personne_id)
);
CREATE INDEX IF NOT EXISTS idx_dossier_personne_personne
    ON dossier_personne(personne_id);
CREATE UNIQUE INDEX IF NOT EXISTS idx_dossier_personne_principale
    ON dossier_personne(dossier_id) WHERE principale = 1;

CREATE TABLE IF NOT EXISTS parametre (
    nom TEXT PRIMARY KEY,
    valeur TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS suivi_activite (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT NOT NULL,
    ordre_saisie INTEGER NOT NULL DEFAULT 0,
    personne_id INTEGER NOT NULL REFERENCES personne(id),
    action_public_id INTEGER REFERENCES action_contact(id),
    canal_id INTEGER REFERENCES canal(id),
    provenance_id INTEGER REFERENCES provenance(id),
    prestation_id INTEGER REFERENCES prestation(id),
    action_photographe_id INTEGER REFERENCES action_photographe(id),
    canal2_id INTEGER REFERENCES canal(id),
    dossier_id INTEGER REFERENCES dossier(id),
    commentaire TEXT
);
CREATE INDEX IF NOT EXISTS idx_suivi_date ON suivi_activite(date);
CREATE INDEX IF NOT EXISTS idx_suivi_personne ON suivi_activite(personne_id);
CREATE INDEX IF NOT EXISTS idx_suivi_prestation ON suivi_activite(prestation_id);
CREATE INDEX IF NOT EXISTS idx_suivi_canal ON suivi_activite(canal_id);
CREATE INDEX IF NOT EXISTS idx_suivi_canal2 ON suivi_activite(canal2_id);
CREATE INDEX IF NOT EXISTS idx_suivi_provenance ON suivi_activite(provenance_id);
CREATE INDEX IF NOT EXISTS idx_suivi_action_public ON suivi_activite(action_public_id);
CREATE INDEX IF NOT EXISTS idx_suivi_action_photo ON suivi_activite(action_photographe_id);

CREATE TABLE IF NOT EXISTS ga_visiteurs (
    annee INTEGER NOT NULL,
    mois INTEGER NOT NULL,
    visiteurs INTEGER NOT NULL,
    origine TEXT NOT NULL DEFAULT 'manuel',
    date_maj TEXT NOT NULL,
    PRIMARY KEY (annee, mois)
);

CREATE TABLE IF NOT EXISTS ga_canaux (
    annee INTEGER NOT NULL,
    mois INTEGER NOT NULL,
    canal TEXT NOT NULL,
    visiteurs INTEGER NOT NULL,
    origine TEXT NOT NULL DEFAULT 'manuel',
    date_maj TEXT NOT NULL,
    PRIMARY KEY (annee, mois, canal)
);

CREATE TABLE IF NOT EXISTS ga_requetes (
    annee INTEGER NOT NULL,
    mois INTEGER NOT NULL,
    requete TEXT NOT NULL,
    occurrences INTEGER NOT NULL,
    origine TEXT NOT NULL DEFAULT 'manuel',
    date_maj TEXT NOT NULL,
    PRIMARY KEY (annee, mois, requete)
);
"""

#: Nombre maximum de sauvegardes horodatées conservées pour une base.
MAX_SAUVEGARDES = 7

#: Colonnes ajoutées par les migrations : (table, colonne, définition).
#: Source unique partagée entre la migration et la détection de
#: modification effective (110) : toute nouvelle migration ajoute sa
#: colonne ici.
MIGRATIONS_COLONNES: tuple[tuple[str, str, str], ...] = (
    ("suivi_activite", "ordre_saisie", "INTEGER NOT NULL DEFAULT 0"),
    ("personne", "date_passage_client", "TEXT"),
    (
        "suivi_activite",
        "dossier_id",
        "INTEGER REFERENCES dossier(id)",
    ),
    ("dossier", "fermeture_motif", "TEXT"),
    ("dossier", "fermeture_date", "TEXT"),
    (
        "personne",
        "statut_contact_id",
        "INTEGER REFERENCES statut_contact(id)",
    ),
)

#: Index créés par les migrations : (nom, requête de création).
#: Leur nom sert aussi à la détection de modification effective.
MIGRATIONS_INDEX: tuple[tuple[str, str], ...] = (
    (
        "idx_suivi_ordre",
        "CREATE INDEX IF NOT EXISTS idx_suivi_ordre "
        "ON suivi_activite(ordre_saisie)",
    ),
    (
        "idx_suivi_dossier",
        "CREATE INDEX IF NOT EXISTS idx_suivi_dossier "
        "ON suivi_activite(dossier_id)",
    ),
    (
        "idx_personne_statut",
        "CREATE INDEX IF NOT EXISTS idx_personne_statut "
        "ON personne(statut_contact_id)",
    ),
    (
        "idx_prestation_couple",
        "CREATE UNIQUE INDEX IF NOT EXISTS idx_prestation_couple "
        "ON prestation(nom, COALESCE(detail, ''))",
    ),
)


class BaseDonnees:
    """Gestion de la connexion à la base SQLite de l'application.

    :param _chemin: chemin du fichier de base (créé s'il n'existe pas).
    """

    #: Chemins déjà sauvegardés dans ce processus : une seule
    #: sauvegarde par lancement, quelle que soit la modification
    #: effective qui la déclenche (110).
    _SAUVEGARDES_PRIS: set[str] = set()

    def __init__(self, _chemin: str | Path = NOM_BASE_PAR_DEFAUT) -> None:
        """Ouvre la base, active les clés étrangères et crée le schéma."""
        self.chemin = Path(_chemin)
        if self.chemin == Path(NOM_BASE_PAR_DEFAUT):
            # Migration du nom de fichier (us-137) : uniquement pour la
            # base par défaut, jamais pour un chemin explicite.
            renommer_ancienne_base(self.chemin)
        _existant = self.chemin.exists()
        self.connexion = sqlite3.connect(self.chemin)
        self.connexion.row_factory = sqlite3.Row
        self.connexion.execute("PRAGMA foreign_keys = ON")
        if _existant and self._modification_schema_necessaire():
            # Témoin de l'état antérieur avant toute écriture : la
            # sauvegarde précède toujours la modification (110).
            self.sauvegarder_une_fois()
        self._creer_schema()
        self._migrer_schema()
        # Amorçage des valeurs obligatoires (117) : création, réactivation
        # et suivi d'identité ; n'écrit rien sur une base déjà conforme.
        # Aucune modification de schéma : pas de sauvegarde déclenchée.
        obligatoires.amorcer(self.connexion)

    def sauvegarder_une_fois(self) -> bool:
        """Sauvegarde la base une fois par lancement, pas deux.

        Un lancement peut enchaîner plusieurs modifications
        effectives (migration de schéma, rattachement des orphelins,
        reprise du cycle de vie) : la première prend le témoin de
        l'état antérieur au lancement, les suivantes n'en prennent
        plus. Le registre vit dans le processus : un lancement
        ultérieur repart à zéro.

        :returns: ``True`` si une sauvegarde a été créée.
        """
        _cle = str(self.chemin.resolve())
        if _cle in BaseDonnees._SAUVEGARDES_PRIS:
            return False
        self.sauvegarder()
        BaseDonnees._SAUVEGARDES_PRIS.add(_cle)
        return True

    def sauvegarder(self) -> Path:
        """Crée une copie horodatée de la base puis applique la rotation.

        La copie est binaire (métadonnées comprises) et atomique :
        l'écriture se fait vers un nom temporaire puis un renommage,
        si bien qu'une sauvegarde visible est toujours complète. Un
        échec de copie lève une exception explicite : l'appelante
        (migration ou passe de correction) ne doit pas modifier la
        base sans témoin de l'état antérieur.

        :returns: chemin de la sauvegarde créée.
        """
        _horodatage = datetime.now().strftime("%Y-%m-%dT%H-%M-%S")
        _nom = f"{self.chemin.name}.sauvegarde-{_horodatage}"
        _compteur = 1
        while (self.chemin.parent / _nom).exists():
            # Deux sauvegardes dans la même seconde : numéro de suite.
            _nom = (
                f"{self.chemin.name}.sauvegarde-"
                f"{_horodatage}-{_compteur}"
            )
            _compteur += 1
        _cible = self.chemin.parent / _nom
        _temporaire = self.chemin.parent / f"{self.chemin.name}.sauvegarde-tmp"
        try:
            shutil.copy2(self.chemin, _temporaire)
            os.replace(_temporaire, _cible)
        except OSError as _erreur:
            raise RuntimeError(
                f"Sauvegarde impossible de {self.chemin} : {_erreur}"
            ) from _erreur
        self._faire_rotation()
        return _cible

    def _faire_rotation(self) -> None:
        """Supprime les sauvegardes les plus anciennes au-delà du plafond.

        L'ordre lexicographique des noms est l'ordre chronologique
        (horodatage ISO tronqué). Un échec de suppression est signalé
        sur la sortie d'erreur sans interrompre : la sauvegarde vient
        d'être créée, elle est saine.
        """
        _sauvegardes = sorted(
            _fichier
            for _fichier in self.chemin.parent.glob(
                f"{self.chemin.name}.sauvegarde-*"
            )
            if _fichier.name != f"{self.chemin.name}.sauvegarde-tmp"
        )
        _excédent = len(_sauvegardes) - MAX_SAUVEGARDES
        for _ancienne in _sauvegardes[:max(0, _excédent)]:
            try:
                _ancienne.unlink()
            except OSError as _erreur:
                sys.stderr.write(
                    f"Sauvegarde {_ancienne} non supprimable : {_erreur}\n"
                )

    def _colonnes_table(self, _table: str) -> set[str]:
        """Retourne les noms de colonnes d'une table (lecture seule).

        :param _table: nom de la table (littéral interne, jamais saisi).
        """
        return {
            _ligne["name"]
            for _ligne in self.connexion.execute(
                f"PRAGMA table_info({_table})"
            ).fetchall()
        }

    def _modification_schema_necessaire(self) -> bool:
        """Détermine en lecture seule si l'ouverture va modifier la base.

        Évalue, avant toute écriture, les mêmes conditions que les
        migrations : objets du schéma de création absents, colonnes
        manquantes (:data:`MIGRATIONS_COLONNES`), index manquants
        (:data:`MIGRATIONS_INDEX`), reconstruction de ``prestation``
        (colonne ``detail`` absente) et passe de données 98 (anciennes
        colonnes ou référentiel ``detail_prestation`` encore présents).

        :returns: ``True`` si une sauvegarde doit précéder l'ouverture.
        """
        _noms = {
            _ligne["name"]
            for _ligne in self.connexion.execute(
                "SELECT name FROM sqlite_master "
                "WHERE type IN ('table', 'index')"
            ).fetchall()
        }
        for _nom in re.findall(
            r"CREATE (?:TABLE|INDEX) IF NOT EXISTS (\w+)", SCHEMA
        ):
            if _nom not in _noms:
                return True
        for _table, _colonne, _ in MIGRATIONS_COLONNES:
            if _table in _noms and _colonne not in self._colonnes_table(
                _table
            ):
                return True
        for _nom, _ in MIGRATIONS_INDEX:
            if _nom not in _noms:
                return True
        # Ancienne base à référentiel ``action`` unique (142) : la
        # reconstruction de ``suivi_activite`` et l'éclatement des
        # actions vont modifier la base.
        if "action" in _noms:
            return True
        if "prestation" in _noms and "detail" not in self._colonnes_table(
            "prestation"
        ):
            return True
        # Ancienne base au format « un téléphone / un email » par
        # personne (us-175) : la migration va copier puis supprimer
        # les colonnes.
        if "personne" in _noms and (
            "telephone" in self._colonnes_table("personne")
            or "email" in self._colonnes_table("personne")
        ):
            return True
        if "suivi_activite" in _noms:
            _colonnes = self._colonnes_table("suivi_activite")
            if (
                "statut_contact_id" in _colonnes
                or "detail_prestation_id" in _colonnes
            ):
                return True
        return False

    def _creer_schema(self) -> None:
        """Crée les tables et index s'ils n'existent pas encore."""
        self.connexion.executescript(SCHEMA)
        self.connexion.commit()

    def _migrer_schema(self) -> None:
        """Applique les migrations idempotentes sur une base existante.

        Ajoute les colonnes manquantes (:data:`MIGRATIONS_COLONNES`) —
        la colonne ``ordre_saisie`` est renseignée par ordre croissant
        de ``id`` (qui reflète l'ordre d'insertion) — puis reconstruit
        la table ``prestation`` en entité (nom, détail) si besoin,
        crée les index manquants (:data:`MIGRATIONS_INDEX`) et joue la
        passe de données de la demande 98. Les index portent sur des
        colonnes ajoutées ou reconstruites ici : ils vivent dans la
        migration, jamais dans le schéma de création (une base
        ancienne n'a pas encore les colonnes quand le schéma
        s'exécute).
        """
        if "ordre_saisie" not in self._colonnes_table("suivi_activite"):
            self.connexion.execute(
                "ALTER TABLE suivi_activite "
                "ADD COLUMN ordre_saisie INTEGER NOT NULL DEFAULT 0"
            )
            self.connexion.execute(
                """
                UPDATE suivi_activite
                SET ordre_saisie = (
                    SELECT COUNT(*)
                    FROM suivi_activite s2
                    WHERE s2.id <= suivi_activite.id
                )
                """
            )
            self.connexion.commit()
        for _table, _colonne, _definition in MIGRATIONS_COLONNES:
            self._ajouter_colonne_si_absente(_table, _colonne, _definition)
        self._migrer_prestation_couples()
        for _, _requete in MIGRATIONS_INDEX:
            self.connexion.execute(_requete)
        self._migrer_coordonnees_personne()
        self._migrer_personnes_dossier()
        self._migrer_donnees_dossier()
        self._migrer_actions_deux_listes()
        self.connexion.commit()

    def _migrer_coordonnees_personne(self) -> None:
        """Copie ``personne.telephone`` / ``personne.email`` puis les retire.

        Les bases au format antérieur (us-175) portent un téléphone et
        un email uniques par personne, en colonnes : les valeurs non
        vides migrent vers ``personne_telephone`` et ``personne_email``
        (``INSERT OR IGNORE`` : l'index unique protège d'un doublon
        historique, la première personne rencontrée conserve la
        valeur), puis les colonnes sont supprimées (``DROP COLUMN``,
        SQLite 3.35+ ; l'ancien index unique partiel disparaît avec sa
        colonne). Idempotente : sans ces colonnes, rien n'est écrit.
        """
        _colonnes = self._colonnes_table("personne")
        _ancien_telephone = "telephone" in _colonnes
        _ancien_email = "email" in _colonnes
        if not _ancien_telephone and not _ancien_email:
            return
        # L'ancien index unique partiel référence la colonne : SQLite
        # refuse le DROP COLUMN tant qu'il existe.
        self.connexion.execute("DROP INDEX IF EXISTS idx_personne_telephone")
        self.connexion.commit()
        self.connexion.execute("BEGIN")
        try:
            for _table, _colonne in (
                ("personne_telephone", "telephone"),
                ("personne_email", "email"),
            ):
                if _colonne not in _colonnes:
                    continue
                self.connexion.execute(
                    f"INSERT OR IGNORE INTO {_table} (personne_id, valeur) "
                    f"SELECT id, {_colonne} FROM personne "
                    f"WHERE {_colonne} IS NOT NULL AND {_colonne} != ''"
                )
                _doublons = self.connexion.execute(
                    f"SELECT COUNT(*) AS total FROM {_table}"
                ).fetchone()["total"]
                _sources = self.connexion.execute(
                    f"SELECT COUNT(*) AS total FROM personne "
                    f"WHERE {_colonne} IS NOT NULL AND {_colonne} != ''"
                ).fetchone()["total"]
                if _doublons < _sources:
                    sys.stderr.write(
                        f"Migration us-175 : {_sources - _doublons} "
                        f"coordonnée(s) de {_colonne} en doublon entre "
                        "personnes, seule la première a été conservée.\n"
                    )
                self.connexion.execute(
                    f"ALTER TABLE personne DROP COLUMN {_colonne}"
                )
            self.connexion.execute("COMMIT")
        except Exception:
            self.connexion.execute("ROLLBACK")
            raise

    def _migrer_personnes_dossier(self) -> None:
        """Peuple ``dossier_personne`` depuis ``dossier.personne_id``.

        Bases au format antérieur à us-176 (une personne par dossier,
        en colonne) : chaque dossier reçoit une ligne de rattachement
        principale pour sa personne actuelle. Idempotente : un dossier
        déjà rattaché à sa personne (ou ayant déjà une personne
        principale) n'est pas touché, et un second démarrage n'écrit
        rien. La colonne ``dossier.personne_id`` est ensuite resynchronisée
        sur la personne principale de la table d'association (réparation
        d'une éventuelle désynchronisation).

        Une table ``dossier`` héritée sans clé primaire déclarée (base
        reconstruite à l'ancienne, sans index sur ``id``) rend la
        référence inutilisable : la passe est sautée, la colonne
        ``personne_id`` restant la source de fait.
        """
        _colonnes = self.connexion.execute(
            "PRAGMA table_info(dossier)"
        ).fetchall()
        if not any(_colonne["pk"] for _colonne in _colonnes):
            return
        self.connexion.execute(
            """
            INSERT INTO dossier_personne (dossier_id, personne_id, principale)
            SELECT d.id, d.personne_id, 1
            FROM dossier d
            WHERE d.personne_id IS NOT NULL
              AND NOT EXISTS (
                  SELECT 1 FROM dossier_personne dp
                  WHERE dp.dossier_id = d.id
                    AND dp.personne_id = d.personne_id
              )
              AND NOT EXISTS (
                  SELECT 1 FROM dossier_personne dp2
                  WHERE dp2.dossier_id = d.id AND dp2.principale = 1
              )
            """
        )
        self.connexion.execute(
            """
            UPDATE dossier
            SET personne_id = (
                SELECT dp.personne_id FROM dossier_personne dp
                WHERE dp.dossier_id = dossier.id AND dp.principale = 1
            )
            WHERE EXISTS (
                SELECT 1 FROM dossier_personne dp
                WHERE dp.dossier_id = dossier.id AND dp.principale = 1
            )
            """
        )

    def _migrer_prestation_couples(self) -> None:
        """Reconstruit la table ``prestation`` en entité (nom, détail).

        L'ancienne table porte une contrainte ``nom UNIQUE`` incompatible
        avec les couples (nom, détail) : la reconstruction suit la
        procédure officielle SQLite de changement de schéma (clés
        étrangères désactivées, transaction, copie à identifiants
        conservés, renommage), puis l'index unique des couples est créé.
        Idempotente : une table portant déjà la colonne ``detail`` n'est
        pas reconstruite (98).
        """
        _colonnes = {
            _ligne["name"]
            for _ligne in self.connexion.execute(
                "PRAGMA table_info(prestation)"
            ).fetchall()
        }
        if "detail" in _colonnes:
            return
        self.connexion.commit()
        self.connexion.execute("PRAGMA foreign_keys = OFF")
        try:
            self.connexion.execute("BEGIN")
            self.connexion.execute(
                "CREATE TABLE prestation_nouvelle ("
                "id INTEGER PRIMARY KEY AUTOINCREMENT, "
                "nom TEXT NOT NULL, "
                "detail TEXT, "
                "actif INTEGER NOT NULL DEFAULT 1)"
            )
            self.connexion.execute(
                "INSERT INTO prestation_nouvelle (id, nom, detail, actif) "
                "SELECT id, nom, NULL, actif FROM prestation"
            )
            self.connexion.execute("DROP TABLE prestation")
            self.connexion.execute(
                "ALTER TABLE prestation_nouvelle RENAME TO prestation"
            )
            self.connexion.execute(
                "CREATE UNIQUE INDEX IF NOT EXISTS idx_prestation_couple "
                "ON prestation(nom, COALESCE(detail, ''))"
            )
            self.connexion.execute("COMMIT")
        except Exception:
            self.connexion.execute("ROLLBACK")
            raise
        finally:
            self.connexion.execute("PRAGMA foreign_keys = ON")

    def _migrer_donnees_dossier(self) -> None:
        """Passe de données idempotente de la demande 98.

        Le statut migre des événements vers la personne (statut du
        dernier événement porteur, « client » si la date de passage
        client est renseignée), le détail migre vers l'entité prestation
        (chaque événement référence le couple nom + détail, chaque
        dossier reçoit le couple de sa prestation et du dernier détail
        connu de ses événements), puis les colonnes devenues caduques
        et le référentiel ``detail_prestation`` sont supprimés.

        Un second démarrage ne modifie rien : la passe ne s'exécute que
        si les anciennes colonnes existent encore. Un événement portant
        un détail sans prestation est un cas limite conservé tel quel
        (un couple exige un nom).
        """
        _colonnes = {
            _ligne["name"]
            for _ligne in self.connexion.execute(
                "PRAGMA table_info(suivi_activite)"
            ).fetchall()
        }
        _ancien_statut = "statut_contact_id" in _colonnes
        _ancien_detail = "detail_prestation_id" in _colonnes
        if not _ancien_statut and not _ancien_detail:
            return
        self.connexion.commit()
        self.connexion.execute("BEGIN")
        try:
            self._migrer_donnees_dossier_corps(
                _ancien_statut, _ancien_detail
            )
            self.connexion.execute("COMMIT")
        except Exception:
            self.connexion.execute("ROLLBACK")
            raise

    def _migrer_donnees_dossier_corps(
        self, _ancien_statut: bool, _ancien_detail: bool
    ) -> None:
        """Corps transactionnel de la passe de données de la demande 98."""
        # 1. Statut stocké : dernier statut connu, client prioritaire.
        if _ancien_statut:
            self.connexion.execute(
                """
                UPDATE personne SET statut_contact_id = (
                    SELECT s.statut_contact_id FROM suivi_activite s
                    WHERE s.personne_id = personne.id
                      AND s.statut_contact_id IS NOT NULL
                    ORDER BY s.date DESC, s.ordre_saisie DESC
                    LIMIT 1
                ) WHERE statut_contact_id IS NULL
                """
            )
            self.connexion.execute(
                """
                UPDATE personne SET statut_contact_id = (
                    SELECT id FROM statut_contact WHERE nom = 'client'
                ) WHERE date_passage_client IS NOT NULL
                """
            )
        # 2. Couples des événements : (prestation, détail) → une ligne.
        if _ancien_detail:
            _lignes = self.connexion.execute(
                """
                SELECT s.id, pe.nom AS nom, dp.nom AS detail
                FROM suivi_activite s
                JOIN prestation pe ON pe.id = s.prestation_id
                JOIN detail_prestation dp ON dp.id = s.detail_prestation_id
                """
            ).fetchall()
            for _ligne in _lignes:
                _id_couple = self._id_couple_prestation(
                    str(_ligne["nom"]), str(_ligne["detail"])
                )
                self.connexion.execute(
                    "UPDATE suivi_activite SET prestation_id = ? "
                    "WHERE id = ?",
                    (_id_couple, _ligne["id"]),
                )
            # 3. Couples des dossiers : prestation + dernier détail connu.
            _dossiers = self.connexion.execute(
                """
                SELECT d.id, pe.nom AS nom,
                       (SELECT pe2.detail
                        FROM suivi_activite s
                        JOIN prestation pe2 ON pe2.id = s.prestation_id
                        WHERE s.dossier_id = d.id AND pe2.detail IS NOT NULL
                        ORDER BY s.date DESC, s.ordre_saisie DESC
                        LIMIT 1) AS detail
                FROM dossier d
                JOIN prestation pe ON pe.id = d.prestation_id
                """
            ).fetchall()
            for _ligne in _dossiers:
                if _ligne["detail"] is None:
                    continue
                _id_couple = self._id_couple_prestation(
                    str(_ligne["nom"]), str(_ligne["detail"])
                )
                self.connexion.execute(
                    "UPDATE dossier SET prestation_id = ? WHERE id = ?",
                    (_id_couple, _ligne["id"]),
                )
        # 4. Colonnes et référentiel supprimés (index d'abord).
        self.connexion.execute("DROP INDEX IF EXISTS idx_suivi_statut")
        self.connexion.execute("DROP INDEX IF EXISTS idx_suivi_detail")
        if _ancien_statut:
            self.connexion.execute(
                "ALTER TABLE suivi_activite DROP COLUMN statut_contact_id"
            )
        if _ancien_detail:
            self.connexion.execute(
                "ALTER TABLE suivi_activite "
                "DROP COLUMN detail_prestation_id"
            )
        self.connexion.execute("DROP TABLE IF EXISTS detail_prestation")

    def _migrer_actions_deux_listes(self) -> None:
        """Recâble ``suivi_activite`` vers les deux listes d'actions (142).

        L'ancienne table unique ``action`` est remplacée par
        ``action_contact`` et ``action_photographe`` : la table
        ``suivi_activite`` créée avant ce changement référence encore
        ``action(id)`` dans sa définition. La reconstruction suit la
        procédure officielle SQLite (clés étrangères désactivées,
        transaction, copie à identifiants conservés, renommage) et
        recrée les index de la table. La distribution des valeurs et
        le re-pointage des événements sont joués ensuite par
        l'amorçage (``obligatoires._eclater_action``) : cette passe
        ne s'occupe que du schéma. Idempotente : sans table
        ``action``, rien n'est écrit.
        """
        _noms = {
            _ligne["name"]
            for _ligne in self.connexion.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            ).fetchall()
        }
        if "action" not in _noms:
            return
        self.connexion.commit()
        self.connexion.execute("PRAGMA foreign_keys = OFF")
        try:
            self.connexion.execute("BEGIN")
            self.connexion.execute(
                """
                CREATE TABLE suivi_activite_nouvelle (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    date TEXT NOT NULL,
                    ordre_saisie INTEGER NOT NULL DEFAULT 0,
                    personne_id INTEGER NOT NULL REFERENCES personne(id),
                    action_public_id INTEGER REFERENCES action_contact(id),
                    canal_id INTEGER REFERENCES canal(id),
                    provenance_id INTEGER REFERENCES provenance(id),
                    prestation_id INTEGER REFERENCES prestation(id),
                    action_photographe_id INTEGER
                        REFERENCES action_photographe(id),
                    canal2_id INTEGER REFERENCES canal(id),
                    dossier_id INTEGER REFERENCES dossier(id),
                    commentaire TEXT
                )
                """
            )
            self.connexion.execute(
                "INSERT INTO suivi_activite_nouvelle "
                "SELECT id, date, ordre_saisie, personne_id, "
                "action_public_id, canal_id, provenance_id, "
                "prestation_id, action_photographe_id, canal2_id, "
                "dossier_id, commentaire FROM suivi_activite"
            )
            self.connexion.execute("DROP TABLE suivi_activite")
            self.connexion.execute(
                "ALTER TABLE suivi_activite_nouvelle "
                "RENAME TO suivi_activite"
            )
            for _nom, _requete in MIGRATIONS_INDEX:
                if _nom.startswith("idx_suivi_"):
                    self.connexion.execute(_requete)
            for _requete in (
                "CREATE INDEX IF NOT EXISTS idx_suivi_date "
                "ON suivi_activite(date)",
                "CREATE INDEX IF NOT EXISTS idx_suivi_personne "
                "ON suivi_activite(personne_id)",
                "CREATE INDEX IF NOT EXISTS idx_suivi_prestation "
                "ON suivi_activite(prestation_id)",
                "CREATE INDEX IF NOT EXISTS idx_suivi_canal "
                "ON suivi_activite(canal_id)",
                "CREATE INDEX IF NOT EXISTS idx_suivi_canal2 "
                "ON suivi_activite(canal2_id)",
                "CREATE INDEX IF NOT EXISTS idx_suivi_provenance "
                "ON suivi_activite(provenance_id)",
                "CREATE INDEX IF NOT EXISTS idx_suivi_action_public "
                "ON suivi_activite(action_public_id)",
                "CREATE INDEX IF NOT EXISTS idx_suivi_action_photo "
                "ON suivi_activite(action_photographe_id)",
            ):
                self.connexion.execute(_requete)
            self.connexion.execute("COMMIT")
        except Exception:
            self.connexion.execute("ROLLBACK")
            raise
        finally:
            self.connexion.execute("PRAGMA foreign_keys = ON")

    def _id_couple_prestation(self, _nom: str, _detail: str) -> int:
        """Retourne l'identifiant du couple (nom, détail), créé si besoin.

        Résolution propre à la migration : les couples créés ici sont
        actifs ; le premier enregistreur gagne, les suivants réutilisent
        la ligne (index unique ``idx_prestation_couple``).
        """
        _ligne = self.connexion.execute(
            "SELECT id FROM prestation "
            "WHERE nom = ? AND COALESCE(detail, '') = ? AND actif = 1",
            (_nom, _detail),
        ).fetchone()
        if _ligne is not None:
            return int(_ligne["id"])
        _curseur = self.connexion.execute(
            "INSERT INTO prestation (nom, detail) VALUES (?, ?)",
            (_nom, _detail),
        )
        return int(_curseur.lastrowid)

    def _ajouter_colonne_si_absente(
        self, _table: str, _colonne: str, _definition: str
    ) -> None:
        """Ajoute une colonne à une table si elle n'existe pas encore.

        :param _table: nom de la table (littéral interne, jamais saisi).
        :param _colonne: nom de la colonne à ajouter.
        :param _definition: type et contraintes de la colonne.
        """
        if _colonne not in self._colonnes_table(_table):
            self.connexion.execute(
                f"ALTER TABLE {_table} ADD COLUMN {_colonne} {_definition}"
            )

    def valider(self) -> None:
        """Valide durablement les modifications en cours (COMMIT).

        À appeler explicitement après une écriture : la validation ne se
        fait plus implicitement à la fermeture, afin qu'un incident ne
        laisse jamais persister une écriture partielle.
        """
        self.connexion.commit()

    def annuler(self) -> None:
        """Annule les modifications en cours (ROLLBACK)."""
        self.connexion.rollback()

    def fermer(self) -> None:
        """Ferme la connexion sans valider.

        Les modifications non validées par :meth:`valider` sont perdues :
        c'est le comportement voulu pour ne jamais persister un état
        incohérent par accident.
        """
        self.connexion.close()
