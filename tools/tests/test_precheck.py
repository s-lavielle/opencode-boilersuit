#!/usr/bin/env python3
"""Tests du pré-check de démarrage (tools/cli/precheck).

Non-régression du contrôle des dépendances non satisfaites avant
start/restart. Ce contrôle protège d'une friction du 2026-11-20 (montée
de version OpenCode) : les modules « en attente » (dépendances non
satisfaites) ne sont jamais copiés dans l'instance et leur absence ne se
lisait que dans `module check <projet>` — un skill pouvait rester
invoquable nulle part sans que personne ne soit prévenu au démarrage.

Lancement :
    python3 -m unittest discover -s tools -p 'test_*.py'
ou
    python3 tools/tests/test_precheck.py
"""

import contextlib
import io
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import cli.precheck as precheck  # noqa: E402
from cli import parser  # noqa: E402

MODULE_YAML = """\
id: t/m
description: Module de test
depends:
requires:
"""

MCP_JSONC = '{"t/m": {"type": "local", "command": ["true"]}}'

R1_YAML = """\
id: t/r1
description: Module de test dépendant
depends:
  modules:
    - t/m
"""

R1_MCP_JSONC = '{"t/r1": {"type": "local", "command": ["true"]}}'

# Instance sans module actif : le module t/r1 (voulu) attend « module t/m ».
MODULES_YAML = "enabled:\n  - t/r1\ndisabled:\n"

PENDING_R1 = {("module", "t/r1"): ["module t/m"]}


class PendingTest(unittest.TestCase):
    """`_pending` reflète le même calcul que `module check`."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        root = Path(self._tmp.name)
        self.sources = (root / "modules",)
        for name, yaml_text, jsonc in (("t/m", MODULE_YAML, MCP_JSONC),
                                       ("t/r1", R1_YAML, R1_MCP_JSONC)):
            d = self.sources[0] / name
            d.mkdir(parents=True)
            (d / "module.yaml").write_text(yaml_text)
            (d / "mcp.jsonc").write_text(jsonc)
        self.config_dir = root / "config"
        self.config_dir.mkdir()
        (self.config_dir / "modules.yaml").write_text(MODULES_YAML)

    def tearDown(self):
        self._tmp.cleanup()

    def test_dependance_non_satisfaite_remonte(self):
        pending = precheck._pending(self.config_dir, self.sources)
        self.assertEqual(pending, PENDING_R1)

    def test_dependance_satisfaite_aucune_entree(self):
        (self.config_dir / "modules.yaml").write_text(
            "enabled:\n  - t/m\n  - t/r1\ndisabled:\n")
        pending = precheck._pending(self.config_dir, self.sources)
        self.assertEqual(pending, {})


class FakeAsk:
    """Réponses jouées au prompt, puis None (comme un non-TTY)."""

    def __init__(self, answers):
        self.answers = list(answers)

    def __call__(self):
        return self.answers.pop(0) if self.answers else None


class ConfirmTest(unittest.TestCase):
    """Dialogues du pré-check : continuer, interrompre, détails."""

    def run_confirm(self, answers, pending=PENDING_R1):
        out = io.StringIO()
        with mock.patch.object(precheck, "_pending", return_value=pending), \
                mock.patch.object(precheck, "_ask", FakeAsk(answers)), \
                contextlib.redirect_stdout(out):
            result = precheck.confirm_dependencies(Path("/tmp/projet-test"))
        return result, out.getvalue()

    def test_aucune_entree_pas_de_prompt(self):
        result, out = self.run_confirm([], pending={})
        self.assertTrue(result)
        self.assertNotIn("dépendance", out)

    def test_continuer(self):
        result, out = self.run_confirm(["c"])
        self.assertTrue(result)
        self.assertIn("1 dépendance n'est pas satisfaite", out)

    def test_interrompre(self):
        result, _ = self.run_confirm(["i"])
        self.assertFalse(result)

    def test_details_puis_continuer(self):
        result, out = self.run_confirm(["d", "c"])
        self.assertTrue(result)
        self.assertIn("EN ATTENTE module t/r1 : nécessite : module t/m", out)

    def test_reponse_invalide_repose_la_question(self):
        result, out = self.run_confirm(["x", "i"])
        self.assertFalse(result)
        self.assertIn("[c]ontinuer", out)

    def test_sans_tty_avertit_et_continue(self):
        result, out = self.run_confirm([None], pending={
            ("skill", "s1"): ["module m"], ("skill", "s2"): ["module m2"]})
        self.assertTrue(result)
        self.assertIn("2 dépendances ne sont pas satisfaites", out)
        self.assertIn("module check", out)
        self.assertNotIn("EN ATTENTE", out)


class ParserGateTest(unittest.TestCase):
    """Le portail ne couvre que start et restart (arbitrage du 2026-11-20)."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.project = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def test_start_interrompu(self):
        with mock.patch.object(precheck, "confirm_dependencies",
                               return_value=False) as gate, \
                contextlib.redirect_stdout(io.StringIO()):
            rc = parser.main(["start", str(self.project)])
        self.assertEqual(rc, 1)
        gate.assert_called_once()

    def test_restart_interrompu(self):
        with mock.patch.object(precheck, "confirm_dependencies",
                               return_value=False) as gate, \
                contextlib.redirect_stdout(io.StringIO()):
            rc = parser.main(["restart", str(self.project)])
        self.assertEqual(rc, 1)
        gate.assert_called_once()

    def test_stop_ignore_le_portail(self):
        with mock.patch.object(precheck, "confirm_dependencies",
                               return_value=False) as gate, \
                mock.patch("cli.commands.lifecycle.cmd_stop",
                           return_value=0), \
                contextlib.redirect_stdout(io.StringIO()):
            rc = parser.main(["stop", str(self.project)])
        self.assertEqual(rc, 0)
        gate.assert_not_called()


if __name__ == "__main__":
    unittest.main()
