"""Tests du parsing d'état MCP (tools/runner/health.py).

Non-régression : `check_modules` concluait « n'est pas connecté » sur une
photo unique prise au démarrage (faux positif gitlab observé au smoke du
passage à l'exécution en conteneur) et affichait un snapshot périmé qui contredisait les
lignes OK voisines. Ces tests verrouillent la classification des états
retournés par `opencode mcp list`.
"""

import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from runner.health import (  # noqa: E402
    mcp_connected,
    mcp_list_output,
    mcp_needs_auth,
    mcp_status_line,
)


class StatusLineTest(unittest.TestCase):
    OUTPUT = (
        "    ○ gitlab          pending\n"
        "    ✗ gortex          failed: Connection closed\n"
        "    ✓ penpot          connected\n"
    )

    def test_extrait_la_ligne_du_serveur(self):
        line = mcp_status_line(self.OUTPUT, "gortex")
        self.assertIn("failed", line)
        self.assertNotIn("penpot", line)

    def test_insensible_a_la_casse(self):
        self.assertIn("connected", mcp_status_line(self.OUTPUT, "Penpot"))


class ConnectedTest(unittest.TestCase):
    def test_connecte(self):
        self.assertTrue(mcp_connected("    ✓ penpot          connected"))

    def test_pending_pas_connecte(self):
        self.assertFalse(mcp_connected("    ○ gitlab          pending"))

    def test_deconnecte_ne_matche_pas_connected(self):
        # Le motif doit matcher "connected" comme mot entier, sinon
        # "disconnected" passerait pour connecté.
        self.assertFalse(mcp_connected("    ✗ x               disconnected"))

    def test_echec_pas_connecte(self):
        self.assertFalse(mcp_connected("    ✗ gortex          failed: boom"))


class NeedsAuthTest(unittest.TestCase):
    def test_attente_authentification(self):
        self.assertTrue(mcp_needs_auth("    ! x               needs authentication"))

    def test_autres_etats(self):
        self.assertFalse(mcp_needs_auth("    ✓ penpot          connected"))
        self.assertFalse(mcp_needs_auth(""))


class McpListOutputTest(unittest.TestCase):
    """`mcp list` interroge le serveur RÉEL de l'instance (via `--server`).

    Non-régression (2026-12-18) : la CLI interroge par défaut le **service
    managé** (démon `opencode serve --service`) — fenêtre de démarrage
    (« No MCP servers configured » tant que les serveurs ne sont pas
    enregistrés), conflits de port entre instances, réponses muettes :
    les serveurs MCP semblaient « absents de la configuration chargée »
    alors que tout fonctionnait (vérifié sur le binaire officiel 2.3.2).
    La voie `--server` lit l'état du serveur `serve` de l'instance,
    authentifié par `OPENCODE_PASSWORD` (env du conteneur).
    """

    def test_interroge_le_serveur_de_l_instance(self):
        class FakeInstance:
            port = 4101

        compose = mock.Mock()
        compose.exec_opencode.return_value = mock.Mock(stdout="x", stderr="")
        out = mcp_list_output(compose, FakeInstance())
        self.assertEqual(out, "x")
        args = compose.exec_opencode.call_args[0]
        self.assertEqual(args[:3], ("--server", "http://127.0.0.1:4101", "mcp"))
        self.assertIn("list", args)

    def test_stdout_et_stderr_concatenes(self):
        class FakeInstance:
            port = 4096

        compose = mock.Mock()
        compose.exec_opencode.return_value = mock.Mock(stdout="", stderr="err")
        self.assertEqual(mcp_list_output(compose, FakeInstance()), "err")


if __name__ == "__main__":
    unittest.main()
