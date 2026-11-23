"""Tests de `boilersuit hostcheck` (contrôle administrateur du catalogue).

Le catalogue host-commands.yaml décide de ce que l'agent peut exécuter sur
l'hôte : hostcheck doit refuser tout catalogue qui ne respecte pas le
format, avant que l'agent n'ait à le découvrir par un refus en session.
"""

import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "host-runner" / "src"))

import catalog  # noqa: E402
from cli.commands.hostcheck import cmd_hostcheck  # noqa: E402

VALID = """
version: 1
commands:
  journal-service:
    description: "Consulter le journal d'un service"
    argv: ["echo", "-u", "{service}"]
    params:
      service:
        required: true
        enum: [apache2, postgresql]
  purger:
    description: "Purge des temporaires"
    argv: ["echo", "purge"]
"""


class HostcheckCliTest(unittest.TestCase):
    def test_absent_valide(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(cmd_hostcheck(Path(tmp)), 0)

    def test_catalogue_valide(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / catalog.CATALOG_FILENAME).write_text(VALID, encoding="utf-8")
            self.assertEqual(cmd_hostcheck(Path(tmp)), 0)

    def test_catalogue_invalide(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / catalog.CATALOG_FILENAME).write_text(
                'version: 1\ncommands:\n  x:\n    description: d\n    argv: []\n',
                encoding="utf-8",
            )
            self.assertEqual(cmd_hostcheck(Path(tmp)), 1)


if __name__ == "__main__":
    unittest.main()
