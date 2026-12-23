"""Tests de tools/cli/parser.py — aide de la CLI.

Ce qu'ils protègent : le texte d'aide est un f-string et doit rester
affichable. Un littéral `{env:VAR}` non échappé y est lu comme une
spécification de format (`{variable:spec}`) : Python évalue `env`, qui
n'existe pas, et `boilersuit` plantait sans le moindre argument
(NameError: name 'env' is not defined, constaté le 2026-12-23 sur main
dans la section « provider » de l'aide).
"""

import contextlib
import io
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cli import parser  # noqa: E402


class UsageTest(unittest.TestCase):
    """`usage()` s'affiche sans exception et montre les littéraux tels quels."""

    def _usage(self) -> str:
        sortie = io.StringIO()
        with contextlib.redirect_stdout(sortie):
            with self.assertRaises(SystemExit) as cm:
                parser.main([])
        self.assertEqual(cm.exception.code, 1)
        return sortie.getvalue()

    def test_usage_s_affiche(self):
        self.assertIn("Utilisation :", self._usage())

    def test_env_var_affiche_litteralement(self):
        self.assertIn("{env:VAR}", self._usage())


if __name__ == "__main__":
    unittest.main()
