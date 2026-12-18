"""Tests du parsing d'état MCP (tools/runner/health.py).

Non-régression : `check_modules` concluait « n'est pas connecté » sur une
photo unique prise au démarrage (faux positif gitlab observé au smoke du
mode container) et affichait un snapshot périmé qui contredisait les
lignes OK voisines. Ces tests verrouillent la classification des états
retournés par `opencode mcp list`.
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from runner.health import mcp_connected, mcp_needs_auth, mcp_status_line  # noqa: E402


class StatusLineTest(unittest.TestCase):
    OUTPUT = (
        "    ○ zereight/mcp-gitlab          pending\n"
        "    ✗ zzet/gortex          failed: Connection closed\n"
        "    ✓ penpot/penpot          connected\n"
    )

    def test_extrait_la_ligne_du_serveur(self):
        line = mcp_status_line(self.OUTPUT, "zzet/gortex")
        self.assertIn("failed", line)
        self.assertNotIn("penpot/penpot", line)

    def test_insensible_a_la_casse(self):
        self.assertIn("connected", mcp_status_line(self.OUTPUT, "PENPOT/PENPOT"))


class ConnectedTest(unittest.TestCase):
    def test_connecte(self):
        self.assertTrue(mcp_connected("    ✓ penpot/penpot          connected"))

    def test_pending_pas_connecte(self):
        self.assertFalse(mcp_connected("    ○ zereight/mcp-gitlab          pending"))

    def test_deconnecte_ne_matche_pas_connected(self):
        # Le motif doit matcher "connected" comme mot entier, sinon
        # "disconnected" passerait pour connecté.
        self.assertFalse(mcp_connected("    ✗ x               disconnected"))

    def test_echec_pas_connecte(self):
        self.assertFalse(mcp_connected("    ✗ zzet/gortex          failed: boom"))


class NeedsAuthTest(unittest.TestCase):
    def test_attente_authentification(self):
        self.assertTrue(mcp_needs_auth("    ! x               needs authentication"))

    def test_autres_etats(self):
        self.assertFalse(mcp_needs_auth("    ✓ penpot/penpot          connected"))
        self.assertFalse(mcp_needs_auth(""))


if __name__ == "__main__":
    unittest.main()
