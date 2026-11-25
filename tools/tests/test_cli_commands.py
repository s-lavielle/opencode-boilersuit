#!/usr/bin/env python3
"""Tests unaires de tools/cli/commands/ (adaptateur des CLI de catalogue).

Non-régression : un `SystemExit(message)` — par exemple un conflit de
sources (`SourceError`) — sortait en traceback, `int(exc.code)` tentant
de convertir le message texte en code. L'adaptateur `run_shim` affiche
le message en [ERROR] et rend 1.

Lancement :
    python3 -m unittest discover -s tools -p 'test_*.py'
"""

import io
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from assets.cli import main as asset_main  # noqa: E402
from cli.commands import run_shim  # noqa: E402
from tests.test_rule_config import make_rule  # noqa: E402


def _exit(code=None):
    raise SystemExit(code)


class CapabilityCommandTest(unittest.TestCase):
    """Surface d'arguments de `boilersuit capability` (validation avant shim)."""

    def test_usage_sans_sous_commande(self):
        from cli.commands.capability import cmd_capability
        from common.errors import CommandError

        with self.assertRaises(CommandError):
            cmd_capability([])

    def test_sous_commande_inconnue(self):
        from cli.commands.capability import cmd_capability
        from common.errors import CommandError

        with self.assertRaises(CommandError):
            cmd_capability(["info"])

    def test_option_inconnue(self):
        from cli.commands.capability import cmd_capability
        from common.errors import CommandError

        with self.assertRaises(CommandError):
            cmd_capability(["list", "--force"])


class RunShimTest(unittest.TestCase):
    def test_code_entier_rendu_tel_quel(self):
        self.assertEqual(run_shim(lambda argv: 3, []), 3)
        self.assertEqual(run_shim(lambda argv: _exit(2), []), 2)

    def test_sans_message_rend_zero(self):
        self.assertEqual(run_shim(lambda argv: _exit(), []), 0)

    def test_message_affiche_et_code_un(self):
        err = io.StringIO()
        with redirect_stderr(err):
            code = run_shim(lambda argv: _exit("règle inconnue : x"), [])
        self.assertEqual(code, 1)
        self.assertIn("règle inconnue : x", err.getvalue())

    def test_conflit_de_sources_sans_traceback(self):
        with tempfile.TemporaryDirectory() as tmp:
            gen, ent = Path(tmp) / "gen", Path(tmp) / "ent"
            gen.mkdir()
            ent.mkdir()
            make_rule(gen, "commits", default=False)
            (ent / "commits.md").write_text(
                "---\ndescription: x\ndefault: false\n---\n# commits\n",
                encoding="utf-8")
            argv = ["list", "--type", "rule",
                    "--rules-dir", f"generique={gen}",
                    "--rules-dir", f"entreprise={ent}",
                    "--modules-dir", str(gen)]
            err = io.StringIO()
            with redirect_stderr(err), redirect_stdout(io.StringIO()):
                code = run_shim(asset_main, argv)
            self.assertEqual(code, 1)
            self.assertIn("deux sources", err.getvalue())


if __name__ == "__main__":
    unittest.main()
