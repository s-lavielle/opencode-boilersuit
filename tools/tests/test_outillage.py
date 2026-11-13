"""Tests de la commande `outillage` et de l'image Dockerfile.outillage."""

import re
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from common.errors import CommandError  # noqa: E402
from common.paths import OUTILLAGE_DOCKERFILE, OUTILLAGE_IMAGE, REPO_ROOT  # noqa: E402
import compose.client as compose_client  # noqa: E402


class BuildOutillageTest(unittest.TestCase):
    def test_commande_build(self):
        captured = {}

        def fake_run(command, **kwargs):
            captured["command"] = command
            return subprocess.CompletedProcess(command, 0)

        with mock.patch.object(compose_client.subprocess, "run", side_effect=fake_run):
            result = compose_client.build_outillage()

        self.assertEqual(result.returncode, 0)
        self.assertEqual(
            captured["command"],
            [
                "docker", "build",
                "-f", str(OUTILLAGE_DOCKERFILE),
                "-t", OUTILLAGE_IMAGE,
                str(REPO_ROOT),
            ],
        )


class CommandeOutillageTest(unittest.TestCase):
    def test_usage(self):
        from cli.commands.outillage import cmd_outillage

        with self.assertRaises(CommandError):
            cmd_outillage([])
        with self.assertRaises(CommandError):
            cmd_outillage(["build", "en-trop"])


class DependancesTest(unittest.TestCase):
    def test_dockerfile_installe_jsonschema(self):
        """L'image porte `jsonschema[format]`, comme le mode classique.

        IDEA-010 : la validation du contexte projet (`validate-context`)
        dépend de `jsonschema`. Le mode container doit offrir les mêmes
        capacités que l'hôte ; la contrainte exacte vit du côté de la
        validation du contexte projet (INSTALL.md, schema.py), le test
        vérifie que l'image ne l'a pas perdue.
        """
        dockerfile = OUTILLAGE_DOCKERFILE.read_text(encoding="utf-8")
        self.assertIn("jsonschema[format]", dockerfile)

    def test_dockerfile_et_pyproject_en_phase(self):
        """La contrainte `mcp[cli]` du Dockerfile suit project-runner/pyproject.toml.

        Deux sources de vérité pour la même dépendance : le Dockerfile ne
        peut pas installer le paquet depuis le checkout monté (l'image ne
        porte que l'environnement). Ce test empêche la dérive silencieuse
        entre les deux.
        """
        dockerfile = OUTILLAGE_DOCKERFILE.read_text(encoding="utf-8")
        pyproject = (REPO_ROOT / "project-runner" / "pyproject.toml").read_text(
            encoding="utf-8"
        )
        contrainte_docker = re.search(r'"mcp\[cli\]([^"]*)"', dockerfile).group(1)
        contrainte_pyproject = re.search(r'"mcp\[cli\]([^"]*)"', pyproject).group(1)
        self.assertEqual(contrainte_docker, contrainte_pyproject)


if __name__ == "__main__":
    unittest.main()
