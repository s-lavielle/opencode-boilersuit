#!/usr/bin/env python3
"""Tests du pré-check de démarrage (tools/cli/precheck).

Non-régression du contrôle des dépendances non satisfaites avant
start/restart. Ce contrôle protège d'une friction du 2026-11-20 (montée
de version OpenCode) : les assets « en attente » (dépendances non
satisfaites) ne sont jamais copiés dans l'instance et leur absence ne se
lisait que dans `asset check <projet>` — un skill pouvait rester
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
id: m
description: Module de test
depends:
requires:
"""

MCP_JSONC = '{"servers": {"m": {"type": "local", "command": ["true"]}}}'

SKILL_MD = """\
---
name: s1
description: Skill de test
---

# s1
"""

SKILL_YAML = """\
id: s1
default: true
depends:
  modules:
    - m
"""

# Instance sans module actif : le skill s1 (voulu) attend « module m ».
MODULES_YAML = "active:\n"
SKILLS_YAML = "enabled:\n  - s1\ndisabled:\n"

PENDING_S1 = {("skill", "s1"): ["module m"]}


class PendingTest(unittest.TestCase):
    """`_pending` reflète le même calcul que `asset check`."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        root = Path(self._tmp.name)
        self.sources = (root / "modules", root / "skills", root / "rules", None)
        (self.sources[0] / "m").mkdir(parents=True)
        (self.sources[1] / "s1").mkdir(parents=True)
        self.sources[2].mkdir()
        (self.sources[0] / "m" / "module.yaml").write_text(MODULE_YAML)
        (self.sources[0] / "m" / "mcp.jsonc").write_text(MCP_JSONC)
        (self.sources[1] / "s1" / "SKILL.md").write_text(SKILL_MD)
        (self.sources[1] / "s1" / "skill.yaml").write_text(SKILL_YAML)
        self.config_dir = root / "config"
        self.config_dir.mkdir()
        (self.config_dir / "modules.yaml").write_text(MODULES_YAML)
        (self.config_dir / "skills.yaml").write_text(SKILLS_YAML)

    def tearDown(self):
        self._tmp.cleanup()

    def test_dependance_non_satisfaite_remonte(self):
        pending = precheck._pending(self.config_dir, self.sources)
        self.assertEqual(pending, PENDING_S1)

    def test_dependance_satisfaite_aucune_entree(self):
        (self.config_dir / "modules.yaml").write_text("active:\n  - m\n")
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

    def run_confirm(self, answers, pending=PENDING_S1):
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
        self.assertIn("EN ATTENTE skill s1 : nécessite : module m", out)

    def test_reponse_invalide_repose_la_question(self):
        result, out = self.run_confirm(["x", "i"])
        self.assertFalse(result)
        self.assertIn("[c]ontinuer", out)

    def test_sans_tty_avertit_et_continue(self):
        result, out = self.run_confirm([None], pending={
            ("skill", "s1"): ["module m"], ("skill", "s2"): ["module m2"]})
        self.assertTrue(result)
        self.assertIn("2 dépendances ne sont pas satisfaites", out)
        self.assertIn("asset check", out)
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
