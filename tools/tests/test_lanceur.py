"""Tests du lanceur bash `boilersuit` (mode nominal unique).

Pourquoi : aucun Python ne doit être requis sur l'hôte — le lanceur est
en bash et délègue toute la CLI à l'image d'outillage. Ces tests
verrouillent ses garde-fous : docker absent = sortie nette (127), image
absente = message qui renvoie au bootstrap, et le bootstrap
`outillage build` construit l'image en `docker build` direct (jamais un
appel Python côté hôte).
"""

import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from common.paths import REPO_ROOT  # noqa: E402

LAUNCHER = REPO_ROOT / "boilersuit"


class LauncherTest(unittest.TestCase):
    """Garde-fous du lanceur bash, sans dépendre de docker ni de python3."""

    def _bindir(self, tmp: str, tools: tuple[str, ...] = ("dirname",)) -> Path:
        """Bac factice d'outils : jamais `docker`, jamais `python3`."""
        bindir = Path(tmp) / "bin"
        bindir.mkdir()
        for tool in tools:
            os.symlink(shutil.which(tool), bindir / tool)
        return bindir

    def _fake_docker(self, bindir: Path, body: str) -> Path:
        """`docker` factice : journalise ses argv (FAKE_LOG) et suit `body`."""
        docker = bindir / "docker"
        docker.write_text(
            f"#!{shutil.which('bash')}\n"
            'printf \'%s\\n\' "$*" >> "$FAKE_LOG"\n'
            f"{body}\n",
            encoding="utf-8",
        )
        docker.chmod(0o755)
        return docker

    def _run(self, args: list[str], bindir: Path, log: Path) -> subprocess.CompletedProcess:
        env = dict(os.environ)
        env["PATH"] = str(bindir)
        env["FAKE_LOG"] = str(log)
        env.pop("OPENCODE_OUTILLAGE", None)
        # Chemin absolu : avec un PATH restreint, `bash` ne serait pas trouvé.
        return subprocess.run(
            [shutil.which("bash"), str(LAUNCHER), *args],
            capture_output=True, text=True, env=env, check=False,
        )

    def test_sans_docker_sortie_nette(self):
        """Sans docker dans le PATH, sortie nette (127) — jamais un run silencieux."""
        with tempfile.TemporaryDirectory() as tmp:
            bindir = self._bindir(tmp)
            result = self._run(["list"], bindir, Path(tmp) / "log")
        self.assertEqual(result.returncode, 127)
        self.assertIn("docker est introuvable", result.stderr)

    def test_image_absente_indique_le_bootstrap(self):
        """Image absente : le message renvoie à `outillage build`, pas à un repli hôte."""
        with tempfile.TemporaryDirectory() as tmp:
            bindir = self._bindir(tmp)
            self._fake_docker(bindir, "case \"${1:-}\" in image) exit 1 ;; *) exit 0 ;; esac")
            result = self._run(["list"], bindir, Path(tmp) / "log")
        self.assertEqual(result.returncode, 1)
        self.assertIn("Image d'outillage absente", result.stderr)
        self.assertIn("outillage build", result.stderr)

    def test_bootstrap_outillage_build_en_docker_build(self):
        """Non-régression : `outillage build` construit l'image sans image ni Python.

        L'image ne peut pas se construire depuis elle-même : le lanceur
        exécute `docker build` en bash quand elle est absente — c'est la
        seule sortie du lanceur hors de l'image, et elle ne demande aucun
        Python sur l'hôte (objectif « zéro Python hôte »).
        """
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "log"
            bindir = self._bindir(tmp)
            self._fake_docker(bindir, 'case "${1:-}" in image) exit 1 ;; *) exit 0 ;; esac')
            result = self._run(["outillage", "build"], bindir, log)
            argv = log.read_text(encoding="utf-8").strip().splitlines()[-1]

        self.assertEqual(result.returncode, 0)
        self.assertTrue(argv.startswith("build "), argv)
        self.assertIn(f"-f {LAUNCHER.parent / 'Dockerfile.outillage'}", argv)
        self.assertIn("-t opencode-outillage:latest", argv)

    def test_dispatch_delegue_a_l_image(self):
        """La CLI ne tourne jamais sur l'hôte : elle part en `docker run`."""
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "log"
            bindir = self._bindir(tmp, tools=("dirname", "id", "stat"))
            self._fake_docker(bindir, "exit 0")
            result = self._run(["list"], bindir, log)
            argv = log.read_text(encoding="utf-8").strip().splitlines()[-1]

        self.assertEqual(result.returncode, 0)
        self.assertTrue(argv.startswith("run "), argv)
        self.assertIn("tools/cli/__main__.py", argv)
        self.assertTrue(argv.endswith("list"), argv)


if __name__ == "__main__":
    unittest.main()
