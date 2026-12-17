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
    def test_dockerfile_ne_porte_pas_jsonschema(self):
        """L'image ne porte pas `jsonschema` — le socle n'a pas de settings projet.

        La validation des settings par fragments (et sa dépendance
        `jsonschema[format]`) ont quitté le socle : l'image d'outillage
        n'installe que `mcp[cli]`, les runners s'en satisfont. Test de
        non-régression contre un retour de dépendance orpheline.
        """
        dockerfile = OUTILLAGE_DOCKERFILE.read_text(encoding="utf-8")
        self.assertNotIn("jsonschema", dockerfile)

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


class ContexteBuildTest(unittest.TestCase):
    def test_dockerignore_restreint_le_contexte(self):
        """Le contexte de build reste minimal (liste blanche).

        2026-11-25 : sans `.dockerignore`, `boilersuit start` archivait la
        racine du dépôt entière — `opencode-home/` (~5 Go, sockets Unix et
        stores sqlite) et `tmp/` (~4 Go) — pour un Dockerfile qui ne copie
        rien du contexte : minutes d'archivage, « archive/tar: sockets not
        supported », sqlite « read/write on closed pipe ». Le test garde la
        liste blanche en place.
        """
        dockerignore = (REPO_ROOT / ".dockerignore").read_text(encoding="utf-8")
        lignes = {
            ligne.strip()
            for ligne in dockerignore.splitlines()
            if ligne.strip() and not ligne.strip().startswith("#")
        }
        # Tout exclure, puis réinclure uniquement ce que les Dockerfiles
        # copient (`patches/` pour la construction de l'artefact OpenCode).
        self.assertIn("*", lignes)
        self.assertIn("!patches", lignes)
        self.assertIn("!patches/**", lignes)
        self.assertIn("!Dockerfile", lignes)
        self.assertIn("!Dockerfile.outillage", lignes)
        # Le socle ne copie plus de catalogue dans les images.
        self.assertNotIn("!modules", lignes)

    def test_les_copys_des_dockerfiles_sont_couverts(self):
        """Tout ce que les Dockerfiles copient entre dans la liste blanche.

        Garde-fou du `.dockerignore` : ajouter un `COPY` sans l'ajouter au
        contexte ferait échouer le build (« file not found in build
        context »). Ce test le signale sans docker, là où le build réel
        n'est pas testable en CI.
        """
        dockerignore = (REPO_ROOT / ".dockerignore").read_text(encoding="utf-8")
        inclus = [
            ligne.strip()[1:].rstrip("/")
            for ligne in dockerignore.splitlines()
            if ligne.strip().startswith("!")
        ]
        for chemin in (REPO_ROOT / "Dockerfile", REPO_ROOT / "Dockerfile.opencode", OUTILLAGE_DOCKERFILE):
            for ligne in chemin.read_text(encoding="utf-8").splitlines():
                mots = ligne.split()
                if not mots or mots[0] not in ("COPY", "ADD"):
                    continue
                # Tous les arguments sauf le dernier sont des sources ;
                # les éventuels flags (--from, --chown…) sont ignorés.
                flags = [m for m in mots[1:-1] if m.startswith("--")]
                # Un `--from=` copie d'un stage ou d'une image, pas du
                # contexte de build : hors liste blanche.
                if any(f.startswith("--from=") for f in flags):
                    continue
                sources = [m for m in mots[1:-1] if not m.startswith("--")]
                for src in sources:
                    src = src.rstrip("/")
                    self.assertTrue(
                        any(src == inc or src.startswith(inc + "/") for inc in inclus),
                        f"{chemin.name} : {mots[0]} {src} hors liste blanche "
                        "du .dockerignore",
                    )


if __name__ == "__main__":
    unittest.main()
