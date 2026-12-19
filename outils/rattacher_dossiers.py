"""Rattachement rétroactif des événements orphelins (amendement R1-R7).

La migration est **intégrée** : l'application web rattache elle-même les
événements orphelins à chaque démarrage
(`ApplicationWeb._rattacher_orphelins`). Ce script est un compagnon de
diagnostic : il rejoue exactement la même logique
(`DossierRepository.rattacher_orphelins`) hors de l'application, pour
vérifier sur une copie de base ce qui serait rattaché
(option ``--dry-run``) ou pour rattraper une base sans lancer le serveur.

Utilisation :

    python -m outils.rattacher_dossiers [chemin/base.sqlite3] [--dry-run]

Le rejeu est idempotent : une seconde exécution ne change rien.
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from clarke_kpi.bdd.connexion import (  # noqa: E402 - chemin ajusté
    NOM_BASE_PAR_DEFAUT,
    BaseDonnees,
)
from clarke_kpi.bdd.modeles import DossierRepository  # noqa: E402


def main() -> int:
    """Rattache les événements orphelins et affiche le rapport."""
    _analyseur = argparse.ArgumentParser(
        prog="rattacher_dossiers",
        description=(
            "Rattache les événements orphelins à des dossiers "
            "reconstruits (idempotent)."
        ),
    )
    _analyseur.add_argument(
        "base",
        nargs="?",
        default=NOM_BASE_PAR_DEFAUT,
        help=f"chemin du fichier de base (défaut : {NOM_BASE_PAR_DEFAUT})",
    )
    _analyseur.add_argument(
        "--dry-run",
        action="store_true",
        help="rapporte sans rien écrire en base",
    )
    _arguments = _analyseur.parse_args()

    _base = BaseDonnees(_arguments.base)
    try:
        _dossiers, _evenements = DossierRepository(
            _base
        ).rattacher_orphelins()
        if _arguments.dry_run:
            _base.annuler()
            print(
                "[dry-run] "
                f"{_dossiers} dossier(s) serai(en)t créé(s), "
                f"{_evenements} événement(s) rattaché(s). "
                "Rien n'a été écrit."
            )
        else:
            _base.valider()
            print(
                f"{_dossiers} dossier(s) créé(s), "
                f"{_evenements} événement(s) rattaché(s)."
            )
            if _evenements == 0:
                print(
                    "Aucun événement orphelin : la base est déjà "
                    "rattachée (l'outil est idempotent)."
                )
    except Exception as _erreur:  # pragma: aucune couverture exigée
        _base.annuler()
        print(f"Erreur : {_erreur}", file=sys.stderr)
        return 1
    finally:
        _base.fermer()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
