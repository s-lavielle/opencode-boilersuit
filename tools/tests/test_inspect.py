"""Tests de tools/cli/commands/inspect.py (colonnes runner de `list`)."""

import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from cli.commands.inspect import _runner_label  # noqa: E402


class RunnerLabelTest(unittest.TestCase):
    def test_en_marche(self):
        self.assertEqual(_runner_label(True, False)[0], "EN MARCHE")
        self.assertEqual(_runner_label(True, None)[0], "EN MARCHE")

    def test_module_inactif_non_attendu(self):
        """Un runner dont le module est inactif affiche « — », pas un faux ARRÊTÉ."""
        self.assertEqual(_runner_label(False, False)[0], "—")

    def test_arrete(self):
        self.assertEqual(_runner_label(False, True)[0], "ARRÊTÉ")
        # État des modules inconnu : repli sur l'affichage historique.
        self.assertEqual(_runner_label(False, None)[0], "ARRÊTÉ")


if __name__ == "__main__":
    unittest.main()
