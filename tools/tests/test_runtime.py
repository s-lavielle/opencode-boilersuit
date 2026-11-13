"""Tests de tools/common/runtime.py et des garde-fous du lanceur bash.

Transition vers le mode container : ces tests verrouillent que le mode
classique (host) reste le défaut, que les valeurs invalides sont
refusées, et que le lanceur ne tente jamais un `docker run` sans docker.
"""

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
        for key in (
            "OPENCODE_PROJECT_RUNTIME",
            "OPENCODE_OUTILLAGE",
            "OPENCODE_TOOLS_MOUNTS",
        ):
            self.addCleanup(os.environ.pop, key, None)
            os.environ.pop(key, None)

    def test_defaut_host(self):
        self.assertEqual(runtime.runtime_mode(), runtime.MODE_HOST)

    def test_valeurs_explicites(self):
        os.environ["OPENCODE_PROJECT_RUNTIME"] = "container"
        self.assertEqual(runtime.runtime_mode(), runtime.MODE_CONTAINER)
        os.environ["OPENCODE_PROJECT_RUNTIME"] = "host"
        self.assertEqual(runtime.runtime_mode(), runtime.MODE_HOST)

    def test_valeur_invalide_refusee(self):
        os.environ["OPENCODE_PROJECT_RUNTIME"] = "bogus"
        with self.assertRaises(CommandError):
            runtime.runtime_mode()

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


if __name__ == "__main__":
    unittest.main()
