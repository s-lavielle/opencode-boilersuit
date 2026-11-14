"""Tests de tools/common/runtime.py et des garde-fous du lanceur bash.

Transition vers le mode container : ces tests verrouillent que le mode
classique (host) reste le défaut, que les valeurs invalides sont
refusées, et que le lanceur ne tente jamais un `docker run` sans docker.
"""

import contextlib
import io
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from common.errors import CommandError  # noqa: E402
from common.paths import REPO_ROOT  # noqa: E402
import common.runtime as runtime  # noqa: E402

LAUNCHER = REPO_ROOT / "opencode-project-py"


class ModeTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.addCleanup(setattr, runtime, "RUNTIME_FILE", runtime.RUNTIME_FILE)
        runtime.RUNTIME_FILE = Path(self.tmp.name) / ".runtime"
        for key in (
            "OPENCODE_PROJECT_RUNTIME",
            "OPENCODE_OUTILLAGE",
            "OPENCODE_TOOLS_MOUNTS",
        ):
            self.addCleanup(os.environ.pop, key, None)
            os.environ.pop(key, None)

    def test_defaut_host(self):
        self.assertEqual(runtime.runtime_mode(), runtime.MODE_HOST)
        self.assertEqual(runtime.runtime_source(), "défaut")

    def test_valeurs_explicites(self):
        os.environ["OPENCODE_PROJECT_RUNTIME"] = "container"
        self.assertEqual(runtime.runtime_mode(), runtime.MODE_CONTAINER)
        os.environ["OPENCODE_PROJECT_RUNTIME"] = "host"
        self.assertEqual(runtime.runtime_mode(), runtime.MODE_HOST)

    def test_valeur_invalide_refusee(self):
        os.environ["OPENCODE_PROJECT_RUNTIME"] = "bogus"
        with self.assertRaises(CommandError):
            runtime.runtime_mode()

    def test_preference_enregistree(self):
        runtime.set_runtime_mode(runtime.MODE_CONTAINER)
        self.assertEqual(runtime.runtime_mode(), runtime.MODE_CONTAINER)
        self.assertEqual(runtime.runtime_source(), "fichier")

    def test_la_variable_prime_sur_le_fichier(self):
        runtime.set_runtime_mode(runtime.MODE_CONTAINER)
        os.environ["OPENCODE_PROJECT_RUNTIME"] = "host"
        self.assertEqual(runtime.runtime_mode(), runtime.MODE_HOST)
        self.assertEqual(runtime.runtime_source(), "env")

    def test_fichier_invalide_refuse(self):
        runtime.RUNTIME_FILE.write_text("bogus\n", encoding="utf-8")
        with self.assertRaises(CommandError):
            runtime.runtime_mode()

    def test_fichier_vide_ou_absent(self):
        runtime.RUNTIME_FILE.write_text("\n", encoding="utf-8")
        self.assertIsNone(runtime._file_mode())
        runtime.RUNTIME_FILE.unlink()
        self.assertIsNone(runtime._file_mode())

    def test_marqueur_outillage(self):
        self.assertFalse(runtime.in_outillage())
        os.environ["OPENCODE_OUTILLAGE"] = "1"
        self.assertTrue(runtime.in_outillage())

    def test_mounts_additionnels(self):
        self.assertEqual(runtime.extra_mounts(), [])
        os.environ["OPENCODE_TOOLS_MOUNTS"] = "-v /a:/a  -v /b:/b"
        self.assertEqual(runtime.extra_mounts(), ["-v", "/a:/a", "-v", "/b:/b"])


class LauncherTest(unittest.TestCase):
    """Garde-fous du lanceur bash, sans dépendre de docker."""

    def _run(self, extra_env: dict, path: str | None = None) -> subprocess.CompletedProcess:
        env = dict(os.environ)
        env.update(extra_env)
        if path is not None:
            env["PATH"] = path
        # Chemin absolu : avec un PATH restreint, `bash` ne serait pas trouvé.
        return subprocess.run(
            [shutil.which("bash"), str(LAUNCHER), "list"],
            capture_output=True, text=True, env=env, check=False,
        )

    def test_valeur_invalide_refusee(self):
        result = self._run({"OPENCODE_PROJECT_RUNTIME": "bogus"})
        self.assertEqual(result.returncode, 1)
        self.assertIn("OPENCODE_PROJECT_RUNTIME", result.stderr)

    def test_container_sans_docker(self):
        """Sans docker dans le PATH, sortie nette (127) — jamais un run silencieux."""
        with tempfile.TemporaryDirectory() as tmp:
            bindir = Path(tmp) / "bin"
            bindir.mkdir()
            # outils shell nécessaires avant le contrôle de docker
            os.symlink(shutil.which("dirname"), bindir / "dirname")
            result = self._run(
                {"OPENCODE_PROJECT_RUNTIME": "container"},
                path=str(bindir),
            )
        self.assertEqual(result.returncode, 127)
        self.assertIn("docker est introuvable", result.stderr)

    def test_preference_fichier_lue_par_le_lanceur(self):
        """Le lanceur bash applique la préférence enregistrée (commande `runtime`).

        Copie du lanceur dans un bac factice : le fichier de préférence se
        lit à côté du script, inutile de toucher au checkout réel.
        """
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            launcher = root / "opencode-project-py"
            shutil.copy2(LAUNCHER, launcher)
            (root / "opencode-home").mkdir()
            (root / "opencode-home" / ".runtime").write_text(
                "container\n", encoding="utf-8"
            )
            bindir = root / "bin"
            bindir.mkdir()
            os.symlink(shutil.which("dirname"), bindir / "dirname")
            os.symlink(shutil.which("tr"), bindir / "tr")
            env = dict(os.environ)
            env.pop("OPENCODE_PROJECT_RUNTIME", None)
            env["PATH"] = str(bindir)
            result = subprocess.run(
                [shutil.which("bash"), str(launcher), "list"],
                capture_output=True, text=True, env=env, check=False,
            )
        self.assertEqual(result.returncode, 127)
        self.assertIn("docker est introuvable", result.stderr)

    def test_runtime_execute_sur_l_hote(self):
        """La commande `runtime` ignore la préférence container (échappatoire).

        Non-régression : une fois le mode container enregistré, il doit
        rester possible de revenir à host même quand le mode container est
        cassé (docker absent, image absente) — sinon le sélecteur est pris
        au piège de son propre choix.
        """
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            launcher = root / "opencode-project-py"
            shutil.copy2(LAUNCHER, launcher)
            (root / "opencode-home").mkdir()
            (root / "opencode-home" / ".runtime").write_text(
                "container\n", encoding="utf-8"
            )
            bindir = root / "bin"
            bindir.mkdir()
            for tool in ("dirname", "tr", "python3"):
                os.symlink(shutil.which(tool), bindir / tool)
            env = dict(os.environ)
            env.pop("OPENCODE_PROJECT_RUNTIME", None)
            env["PATH"] = str(bindir)
            result = subprocess.run(
                [shutil.which("bash"), str(launcher), "runtime"],
                capture_output=True, text=True, env=env, check=False,
            )
        # Le lancement local tente python3 (le bac factice n'a pas tools/) :
        # l'important est qu'il n'ait pas tenté docker.
        self.assertNotIn("docker est introuvable", result.stderr)
        self.assertIn("__main__.py", result.stderr)


class CommandeRuntimeTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.addCleanup(setattr, runtime, "RUNTIME_FILE", runtime.RUNTIME_FILE)
        runtime.RUNTIME_FILE = Path(self.tmp.name) / ".runtime"
        self.addCleanup(os.environ.pop, "OPENCODE_PROJECT_RUNTIME", None)
        os.environ.pop("OPENCODE_PROJECT_RUNTIME", None)

    def _run(self, args):
        from cli.commands.runtime import cmd_runtime

        with contextlib.redirect_stdout(io.StringIO()):
            return cmd_runtime(args)

    def test_usage(self):
        from cli.commands.runtime import cmd_runtime

        with self.assertRaises(CommandError):
            cmd_runtime(["bogus"])
        with self.assertRaises(CommandError):
            cmd_runtime(["host", "en-trop"])

    def test_enregistre_le_mode(self):
        self.assertEqual(self._run(["container"]), 0)
        self.assertEqual(runtime.runtime_mode(), runtime.MODE_CONTAINER)
        self.assertEqual(self._run(["host"]), 0)
        self.assertEqual(runtime.runtime_mode(), runtime.MODE_HOST)
        self.assertEqual(self._run([]), 0)  # status


if __name__ == "__main__":
    unittest.main()
