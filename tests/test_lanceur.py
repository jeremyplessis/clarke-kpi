"""Tests du lanceur macOS Clarke-KPI.command (uv + mise à jour automatique).

Chaque test exécute le vrai script ``Clarke-KPI.command`` via subprocess dans un
clone git temporaire ayant un remote local (dépôt bare), avec un faux
binaire ``uv`` (journalisant ses appels, mode échec activable) et un faux
``curl`` simulant l'installateur officiel. Le vrai dépôt du projet, le vrai
``.venv`` et le vrai ``$HOME`` ne sont jamais touchés : chaque test reçoit
un ``$HOME`` isolé et un PATH contrôlé.
"""

import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

#: Racine du projet (là où se trouve le vrai Clarke-KPI.command).
RACINE_PROJET = Path(__file__).resolve().parents[1]

#: Contenu du faux uv : journalise ses arguments dans $KPI_TEST_LOG,
#: échoue si $KPI_TEST_UV_ECHEC est positionné, et simule « uv sync » en
#: recréant un .venv/bin/clarke-kpi fonctionnel (copie du faux clarke-kpi).
FAUX_UV = (
    '#!/bin/bash\n'
    'echo "uv $*" >> "$KPI_TEST_LOG"\n'
    'if [ -n "$KPI_TEST_UV_ECHEC" ]; then\n'
    '    exit 1\n'
    'fi\n'
    'if [ "$1" = "sync" ]; then\n'
    '    mkdir -p .venv/bin\n'
    '    cp "$KPI_TEST_FAUX_KPI" .venv/bin/clarke-kpi\n'
    '    chmod +x .venv/bin/clarke-kpi\n'
    'fi\n'
    'exit 0\n'
)

#: Contenu du faux curl : journalise ses arguments, échoue si
#: $KPI_TEST_CURL_ECHEC est positionné, sinon simule l'installateur
#: officiel en plaçant le faux uv dans $HOME/.local/bin.
FAUX_CURL = (
    '#!/bin/bash\n'
    'echo "curl $*" >> "$KPI_TEST_LOG"\n'
    'if [ -n "$KPI_TEST_CURL_ECHEC" ]; then\n'
    '    exit 1\n'
    'fi\n'
    'mkdir -p "$HOME/.local/bin"\n'
    'cp "$KPI_TEST_FAUX_UV" "$HOME/.local/bin/uv"\n'
    'chmod +x "$HOME/.local/bin/uv"\n'
    'exit 0\n'
)

#: Contenu Du faux clarke-kpi : journalise son dossier de travail et ses arguments
#: dans $KPI_TEST_LOG (le dossier prouve le lancement depuis le bon chemin).
FAUX_KPI = '#!/bin/bash\necho "clarke-kpi $(pwd) $*" >> "$KPI_TEST_LOG"\n'


class TestLanceurCommand(unittest.TestCase):
    """Exécute Clarke-KPI.command dans un clone git temporaire isolé."""

    def setUp(self) -> None:
        """Construit un remote bare, un clone propre et les faux binaires."""
        self._dossier = tempfile.TemporaryDirectory()
        _racine = Path(self._dossier.name)
        self._tmp = _racine
        self._remote = _racine / "remote.git"
        self._clone = _racine / "clone"
        self._maison = _racine / "maison"  # $HOME isolé de chaque test
        self._bin = _racine / "bin"  # PATH contrôlé de chaque test
        self._chemin_log = _racine / "appels.log"
        self._maison.mkdir()
        self._bin.mkdir()
        # Sources des faux binaires (le faux curl « installe » le faux uv
        # en copiant $KPI_TEST_FAUX_UV).
        self._faux_uv = _racine / "faux-uv"
        self._faux_kpi = _racine / "faux-kpi"
        self._faux_uv.write_text(FAUX_UV)
        self._faux_kpi.write_text(FAUX_KPI)
        self._git(["init", "--bare", str(self._remote)])
        self._git(["clone", str(self._remote), str(self._clone)])
        self._branche = self._git(
            ["symbolic-ref", "--short", "HEAD"], cwd=self._clone
        ).stdout.strip()
        # Contenu initial du clone : pyproject.toml, .gitignore, Clarke-KPI.command
        (self._clone / "pyproject.toml").write_text(
            "[project]\nname = 'clarke-kpi'\n"
        )
        (self._clone / ".gitignore").write_text(".venv/\n")
        shutil.copy(RACINE_PROJET / "Clarke-KPI.command", self._clone / "Clarke-KPI.command")
        self._git(["add", "."], cwd=self._clone)
        self._git(["commit", "-m", "initial"], cwd=self._clone)
        self._git(["push", "-u", "origin", self._branche], cwd=self._clone)

    def tearDown(self) -> None:
        """Supprime le dossier temporaire."""
        self._dossier.cleanup()

    def _git(
        self, args: list[str], cwd: Path | None = None
    ) -> subprocess.CompletedProcess[str]:
        """Exécute une commande git avec une identité de test fixe."""
        return subprocess.run(
            [
                "git",
                "-c",
                "user.email=test@example.com",
                "-c",
                "user.name=Test",
                *args,
            ],
            cwd=cwd or self._tmp,
            capture_output=True,
            text=True,
            check=True,
        )

    def _lancer(
        self,
        env_supp: dict[str, str] | None = None,
        avec_uv: bool = True,
        avec_curl: bool = True,
        dossier: Path | None = None,
    ) -> subprocess.CompletedProcess[str]:
        """Exécute Clarke-KPI.command dans le clone, comme un double-clic Finder.

        :param env_supp: variables d'environnement additionnelles.
        :param avec_uv: place le faux uv sur le PATH du script.
        :param avec_curl: place le faux curl sur le PATH du script.
        :param dossier: dossier de lancement (défaut : le clone).
        :returns: le résultat du subprocess.
        """
        # PATH contrôlé : seuls les faux binaires et les outils système
        # sont accessibles — le vrai uv n'est jamais détecté.
        if avec_uv:
            self._ecrire_executable(self._bin / "uv", FAUX_UV)
        elif (self._bin / "uv").exists():
            (self._bin / "uv").unlink()
        if avec_curl:
            self._ecrire_executable(self._bin / "curl", FAUX_CURL)
        elif (self._bin / "curl").exists():
            (self._bin / "curl").unlink()
        _env = dict(os.environ)
        _env.pop("CLARKE_KPI_SANS_MISE_A_JOUR", None)
        _env.pop("_CLARKE_KPI_MAJ_REEXEC", None)
        _env["KPI_TEST_LOG"] = str(self._chemin_log)
        _env["KPI_TEST_FAUX_UV"] = str(self._faux_uv)
        _env["KPI_TEST_FAUX_KPI"] = str(self._faux_kpi)
        _env["HOME"] = str(self._maison)
        _env["PATH"] = f"{self._bin}:/usr/bin:/bin"
        if env_supp:
            _env.update(env_supp)
        return subprocess.run(
            ["bash", "Clarke-KPI.command"],
            cwd=dossier or self._clone,
            env=_env,
            input="\n",  # simule la touche Entrée du read final
            capture_output=True,
            text=True,
            timeout=120,
        )

    def _ecrire_executable(self, _chemin: Path, _contenu: str) -> None:
        """Écrit un script exécutable au chemin donné."""
        _chemin.write_text(_contenu)
        _chemin.chmod(0o755)

    def _avancer_remote(self) -> str:
        """Pousse un nouveau commit sur le remote depuis un second clone.

        :returns: le message du commit poussé.
        """
        _autre = self._clone.parent / "autre"
        self._git(["clone", str(self._remote), str(_autre)])
        (_autre / "README.md").write_text("nouveau contenu\n")
        self._git(["add", "."], cwd=_autre)
        self._git(["commit", "-m", "commit distant"], cwd=_autre)
        self._git(["push", "origin", self._branche], cwd=_autre)
        return "commit distant"

    def _log(self) -> list[str]:
        """Retourne les lignes du journal des faux binaires."""
        if not self._chemin_log.exists():
            return []
        return self._chemin_log.read_text().splitlines()

    def _nb_kpi(self) -> int:
        """Compte les lancements du faux clarke-kpi dans le journal."""
        return sum(1 for _l in self._log() if _l.startswith("clarke-kpi"))

    def _head(self) -> str:
        """Retourne le message du commit HEAD du clone."""
        return self._git(
            ["log", "-1", "--format=%s"], cwd=self._clone
        ).stdout.strip()

    def test_premier_lancement_cree_lenvironnement(self) -> None:
        """Sans .venv, uv sync est exécuté et l'application démarre."""
        _resultat = self._lancer()
        self.assertEqual(_resultat.returncode, 0, _resultat.stderr)
        # Le faux uv sync a bien recréé .venv/bin/clarke-kpi fonctionnel
        self.assertTrue(
            (self._clone / ".venv" / "bin" / "clarke-kpi").exists()
        )
        self.assertTrue(
            any(_l.startswith("uv sync") for _l in self._log())
        )
        self.assertEqual(self._nb_kpi(), 1)

    def test_lancements_repetes_un_seul_kpi(self) -> None:
        """Lancements successifs : uv sync rejoué, un seul clarke-kpi à la fois."""
        self._lancer()
        self._chemin_log.unlink()
        _resultat = self._lancer()
        self.assertEqual(_resultat.returncode, 0, _resultat.stderr)
        self.assertNotIn("Mise à jour du code", _resultat.stdout)
        self.assertTrue(any(_l.startswith("uv sync") for _l in self._log()))
        self.assertEqual(self._nb_kpi(), 1)

    def test_uv_absent_installation_automatique(self) -> None:
        """uv absent : curl installe uv, sync puis lancement."""
        _resultat = self._lancer(avec_uv=False)
        self.assertEqual(_resultat.returncode, 0, _resultat.stderr)
        self.assertIn("installation automatique", _resultat.stdout)
        self.assertTrue(any(_l.startswith("curl") for _l in self._log()))
        # uv a bien été localisé dans $HOME/.local/bin après installation
        self.assertTrue((self._maison / ".local" / "bin" / "uv").exists())
        self.assertTrue(any(_l.startswith("uv sync") for _l in self._log()))
        self.assertEqual(self._nb_kpi(), 1)

    def test_uv_absent_installation_impossible(self) -> None:
        """uv absent et curl en échec : message manuel, aucun lancement."""
        _env = {"KPI_TEST_CURL_ECHEC": "1"}
        _resultat = self._lancer(env_supp=_env, avec_uv=False)
        self.assertEqual(_resultat.returncode, 1, _resultat.stderr)
        self.assertIn("Installation de uv impossible", _resultat.stdout)
        self.assertIn("relancement de Clarke-KPI.command", _resultat.stdout)
        self.assertEqual(self._nb_kpi(), 0)

    def test_uv_installe_hors_du_path(self) -> None:
        """uv dans ~/.local/bin, hors PATH : utilisé sans réinstallation."""
        _bin_uv = self._maison / ".local" / "bin"
        _bin_uv.mkdir(parents=True)
        self._ecrire_executable(_bin_uv / "uv", FAUX_UV)
        _resultat = self._lancer(avec_uv=False, avec_curl=False)
        self.assertEqual(_resultat.returncode, 0, _resultat.stderr)
        self.assertNotIn("installation automatique", _resultat.stdout)
        self.assertFalse(any(_l.startswith("curl") for _l in self._log()))
        self.assertTrue(any(_l.startswith("uv sync") for _l in self._log()))
        self.assertEqual(self._nb_kpi(), 1)

    def test_sync_echoue_venv_existant(self) -> None:
        """uv sync en échec : avertissement, lancement avec l'existant."""
        self._lancer()  # premier lancement : le faux uv sync crée .venv
        self._chemin_log.unlink()
        _resultat = self._lancer(env_supp={"KPI_TEST_UV_ECHEC": "1"})
        self.assertEqual(_resultat.returncode, 0, _resultat.stderr)
        self.assertIn(
            "synchronisation de l'environnement impossible", _resultat.stdout
        )
        self.assertEqual(self._nb_kpi(), 1)

    def test_sync_echoue_sans_venv(self) -> None:
        """uv sync en échec sans .venv : message d'erreur, arrêt propre."""
        _resultat = self._lancer(env_supp={"KPI_TEST_UV_ECHEC": "1"})
        self.assertEqual(_resultat.returncode, 1, _resultat.stderr)
        self.assertIn(
            "l'environnement n'a pas pu être préparé", _resultat.stdout
        )
        self.assertEqual(self._nb_kpi(), 0)

    def test_deplacement_du_dossier(self) -> None:
        """Dossier déplacé : uv sync recrée l'environnement, clarke-kpi démarre."""
        self._lancer()  # premier lancement depuis l'emplacement initial
        _nouveau = self._clone.parent / "projet-deplace"
        self._clone.rename(_nouveau)
        # Simuler un venv cassé par le déplacement : .venv/bin/clarke-kpi invalide
        (_nouveau / ".venv" / "bin" / "clarke-kpi").unlink()
        self._chemin_log.unlink()
        _resultat = self._lancer(dossier=_nouveau)
        self.assertEqual(_resultat.returncode, 0, _resultat.stderr)
        self.assertTrue(any(_l.startswith("uv sync") for _l in self._log()))
        self.assertEqual(self._nb_kpi(), 1)
        # kpi a été lancé depuis le nouvel emplacement (journal : pwd)
        _ligne_kpi = next(_l for _l in self._log() if _l.startswith("clarke-kpi"))
        self.assertTrue(str(_nouveau) in _ligne_kpi)

    def test_pull_quand_en_retard(self) -> None:
        """Un commit en retard sur origin déclenche pull + ré-exécution."""
        _message = self._avancer_remote()
        _resultat = self._lancer()
        self.assertEqual(_resultat.returncode, 0, _resultat.stderr)
        self.assertIn("Mise à jour du code depuis origin...", _resultat.stdout)
        self.assertEqual(self._head(), _message)
        # Une seule exécution de clarke-kpi malgré la ré-exécution du script
        self.assertEqual(self._nb_kpi(), 1)

    def test_repli_origin_sans_upstream(self) -> None:
        """Sans upstream, la branche amont est origin/<branche courante>."""
        self._git(["branch", "--unset-upstream"], cwd=self._clone)
        _message = self._avancer_remote()
        _resultat = self._lancer()
        self.assertEqual(_resultat.returncode, 0, _resultat.stderr)
        self.assertEqual(self._head(), _message)

    def test_env_desactive_mise_a_jour(self) -> None:
        """CLARKE_KPI_SANS_MISE_A_JOUR=1 : ni pull, mais uv sync et clarke-kpi lancés."""
        self._avancer_remote()
        _avant = self._head()
        _resultat = self._lancer({"CLARKE_KPI_SANS_MISE_A_JOUR": "1"})
        self.assertEqual(_resultat.returncode, 0, _resultat.stderr)
        self.assertEqual(self._head(), _avant)
        self.assertNotIn("Mise à jour", _resultat.stdout)
        # La synchronisation uv reste active (seul le code est figé)
        self.assertTrue(any(_l.startswith("uv sync") for _l in self._log()))
        self.assertEqual(self._nb_kpi(), 1)

    def test_remote_injoignable(self) -> None:
        """Fetch en échec (hors ligne) : avertissement, lancement normal."""
        self._git(
            ["remote", "set-url", "origin", "/chemin/inexistant"],
            cwd=self._clone,
        )
        _resultat = self._lancer()
        self.assertEqual(_resultat.returncode, 0, _resultat.stderr)
        self.assertIn("origin injoignable", _resultat.stdout)
        self.assertEqual(self._nb_kpi(), 1)

    def test_pull_impossible_arbre_sale(self) -> None:
        """Pull --ff-only refusé (arbre sale) : avertissement, clarke-kpi lancé."""
        self._avancer_remote()  # modifie README.md côté distant
        # modification locale non commitée du même fichier
        (self._clone / "README.md").write_text("modif locale\n")
        _avant = self._head()
        _resultat = self._lancer()
        self.assertEqual(_resultat.returncode, 0, _resultat.stderr)
        self.assertIn("git pull impossible", _resultat.stdout)
        self.assertEqual(self._head(), _avant)  # pas de pull effectué
        self.assertEqual(self._nb_kpi(), 1)

    def test_hors_depot_git(self) -> None:
        """Hors d'un dépôt git, le bloc git est ignoré et clarke-kpi est lancé."""
        _dossier = tempfile.TemporaryDirectory()
        self.addCleanup(_dossier.cleanup)
        _racine = Path(_dossier.name)
        shutil.copy(RACINE_PROJET / "Clarke-KPI.command", _racine / "Clarke-KPI.command")
        (_racine / "pyproject.toml").write_text(
            "[project]\nname = 'clarke-kpi'\n"
        )
        _bin = _racine / "bin"
        _bin.mkdir()
        self._ecrire_executable(_bin / "uv", FAUX_UV)
        _env = dict(os.environ)
        _env["KPI_TEST_LOG"] = str(self._chemin_log)
        _env["KPI_TEST_FAUX_UV"] = str(self._faux_uv)
        _env["KPI_TEST_FAUX_KPI"] = str(self._faux_kpi)
        _env["HOME"] = str(self._maison)
        _env["PATH"] = f"{_bin}:/usr/bin:/bin"
        _resultat = subprocess.run(
            ["bash", "Clarke-KPI.command"],
            cwd=_racine,
            env=_env,
            input="\n",  # simule la touche Entrée du read final
            capture_output=True,
            text=True,
            timeout=120,
        )
        self.assertEqual(_resultat.returncode, 0, _resultat.stderr)
        self.assertEqual(self._nb_kpi(), 1)


if __name__ == "__main__":
    unittest.main()
