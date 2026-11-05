"""Tests de tools/worktrees (nomenclature des répertoires de worktrees)."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from worktrees.naming import NAME_RE, worktree_dir_name  # noqa: E402


class NamingTest(unittest.TestCase):
    def test_slash_devient_tiret(self):
        self.assertEqual(worktree_dir_name("v2/1234-fix-login"), "v2-1234-fix-login")

    def test_caracteres_interdits_remplaces(self):
        self.assertEqual(worktree_dir_name('a/b\\c:d*e?f"g<h>i|j k'), "a-b-c-d-e-f-g-h-i-j-k")

    def test_nom_simple_inchange(self):
        self.assertEqual(worktree_dir_name("main"), "main")

    def test_nom_valide(self):
        self.assertTrue(NAME_RE.match(worktree_dir_name("v2/1234-fix-login")))
        self.assertFalse(NAME_RE.match("with space"))
        self.assertFalse(NAME_RE.match("accénts"))


if __name__ == "__main__":
    unittest.main()
