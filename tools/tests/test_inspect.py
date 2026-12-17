"""Tests de tools/cli/commands/inspect.py (colonnes runner de `list`,
ligne conteneur applicatif de `status`).

Pourquoi la ligne applicative : le conteneur `app` est le mode nominal du
projet géré, mais son absence reste utilisable (mode dégradé) — elle doit
être visible d'un coup d'œil dans `status` sans jamais faire échouer la
commande.
"""

import io
import os
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import cli.commands.inspect as inspect_cmd  # noqa: E402
from cli.commands.inspect import _runner_label  # noqa: E402


class RunnerLabelTest(unittest.TestCase):
    def test_en_marche(self):
        self.assertEqual(_runner_label(True)[0], "EN MARCHE")
        self.assertEqual(_runner_label(True)[1], "vert")

    def test_arrete(self):
        self.assertEqual(_runner_label(False)[0], "ARRÊTÉ")
        self.assertEqual(_runner_label(False)[1], "rouge")


class ShowAppStateTest(unittest.TestCase):
    """Ligne « Conteneur applicatif (app) » de `boilersuit status`."""

    def _show(self, state, detail):
        with mock.patch.object(
            inspect_cmd.appstate, "app_container_state", return_value=(state, detail)
        ):
            with redirect_stdout(io.StringIO()) as out:
                inspect_cmd._show_app_state(Path("/projet"))
        return out.getvalue()

    def test_en_marche(self):
        self.assertIn("EN MARCHE (abc123)", self._show("running", "abc123"))

    def test_arrete_visible(self):
        self.assertIn("ARRÊTÉ (service app arrêté)", self._show("stopped", "service app arrêté"))

    def test_absent_visible(self):
        self.assertIn("ABSENT", self._show("absent", "aucune stack Compose"))


if __name__ == "__main__":
    unittest.main()
