"""Tests de tools/worktrees (nomenclature des répertoires, purge des lots livrés)."""

import contextlib
import io
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from common.errors import CommandError  # noqa: E402
from worktrees.gitops import (  # noqa: E402
    prune_delivered,
    worktree_close,
    worktree_list,
)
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


class GitFixture(unittest.TestCase):
    """Dépôt git temporaire avec amont (remote nu) et worktrees sous .worktrees/."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)

        self.remote = self.tmp / "remote.git"
        subprocess.run(["git", "init", "--bare", "-q", str(self.remote)], check=True)

        self.repo = self.tmp / "repo"
        self.repo.mkdir()
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.email", "test@example.com")
        self.git("config", "user.name", "Test")
        (self.repo / ".gitignore").write_text("vendor/\n")
        (self.repo / "fichier.txt").write_text("v1")
        self.git("add", ".gitignore", "fichier.txt")
        self.git("commit", "-q", "-m", "init")
        self.git("remote", "add", "origin", str(self.remote))
        self.git("push", "-q", "-u", "origin", "main")

        # Comme worktree_add : .worktrees/ reste hors suivi.
        exclude = self.repo / ".git" / "info" / "exclude"
        exclude.parent.mkdir(parents=True, exist_ok=True)
        with exclude.open("a", encoding="utf-8") as fh:
            fh.write(".worktrees/\n")

    def git(self, *args, cwd=None):
        return subprocess.run(
            ["git", "-C", str(cwd or self.repo), *args],
            check=True,
            capture_output=True,
            text=True,
        )

    def new_worktree(self, name, branch):
        target = self.repo / ".worktrees" / name
        self.git("worktree", "add", "-q", str(target), "-b", branch)
        return target

    def push(self, wt, branch):
        self.git("push", "-q", "-u", "origin", branch, cwd=wt)

    def make_lock(self):
        """Verrou webtest frais (donc ACTIF), au format de webtest.py."""
        lock = self.repo / ".worktrees" / ".webtest.lock"
        lock.mkdir(parents=True, exist_ok=True)
        (lock / "owner").write_text("session-test")
        (lock / "token").write_text("jeton-test")
        (lock / "since").write_text(str(time.time()))
        (lock / "feature").write_text("")

    def prune(self, keep=None, report_skips=False):
        with contextlib.redirect_stdout(io.StringIO()):
            return prune_delivered(self.repo, keep, report_skips)


class PruneDeliveredTest(GitFixture):
    """Purge des lots livrés : poussé + strictement propre, sinon conservé.

    Protège la décision « refuser si non trackés/ignorés présents » et le
    garde-fou « jamais sous verrou actif » du cycle de vie du worktree.
    """

    def test_lot_livre_supprime(self):
        wt = self.new_worktree("lot-a", "v2/lot-a")
        self.push(wt, "v2/lot-a")

        removed, kept = self.prune()

        self.assertIn("lot-a", removed)
        self.assertFalse(wt.exists())
        self.assertNotIn("lot-a", [name for name, _ in kept])

    def test_lot_non_pousse_conserve(self):
        wt = self.new_worktree("lot-b", "v2/lot-b")

        removed, kept = self.prune()

        self.assertEqual(removed, [])
        self.assertTrue(wt.exists())
        self.assertTrue(any("sans amont" in reason for _, reason in kept))

    def test_lot_en_avance_conserve(self):
        wt = self.new_worktree("lot-c", "v2/lot-c")
        self.push(wt, "v2/lot-c")
        (wt / "fichier.txt").write_text("v2")
        self.git("add", "fichier.txt", cwd=wt)
        self.git("commit", "-q", "-m", "suite", cwd=wt)

        removed, kept = self.prune()

        self.assertEqual(removed, [])
        self.assertTrue(wt.exists())
        self.assertTrue(any("non poussés" in reason for _, reason in kept))

    def test_modification_conserve(self):
        wt = self.new_worktree("lot-d", "v2/lot-d")
        self.push(wt, "v2/lot-d")
        (wt / "fichier.txt").write_text("modifié")

        removed, kept = self.prune()

        self.assertEqual(removed, [])
        self.assertTrue(wt.exists())
        self.assertTrue(any("non propre" in reason for _, reason in kept))

    def test_fichier_non_tracked_conserve(self):
        wt = self.new_worktree("lot-e", "v2/lot-e")
        self.push(wt, "v2/lot-e")
        (wt / "nouveau.txt").write_text("non tracké")

        removed, kept = self.prune()

        self.assertEqual(removed, [])
        self.assertTrue(wt.exists())
        self.assertTrue(any("non propre" in reason for _, reason in kept))

    def test_fichier_ignore_conserve(self):
        # vendor/ est ignoré (gitignore) : il compte comme empêchement,
        # au même titre que core, settings, .env (décision : strictement
        # propre = aucune modification, ni non tracké, ni ignoré).
        wt = self.new_worktree("lot-f", "v2/lot-f")
        self.push(wt, "v2/lot-f")
        (wt / "vendor").mkdir()
        (wt / "vendor" / "paquet.txt").write_text("dépendance locale")

        removed, kept = self.prune()

        self.assertEqual(removed, [])
        self.assertTrue(wt.exists())
        self.assertTrue(any("non propre" in reason for _, reason in kept))

    def test_keep_protege(self):
        wt = self.new_worktree("lot-g", "v2/lot-g")
        self.push(wt, "v2/lot-g")

        removed, kept = self.prune(keep={"lot-g": "protégé pour le test"})

        self.assertEqual(removed, [])
        self.assertTrue(wt.exists())
        self.assertIn(("lot-g", "protégé pour le test"), kept)

    def test_verrou_actif_conserve(self):
        # Jamais de suppression pendant un essai (garde-fou du modèle).
        wt = self.new_worktree("lot-h", "v2/lot-h")
        self.push(wt, "v2/lot-h")
        self.make_lock()

        removed, kept = self.prune()

        self.assertEqual(removed, [])
        self.assertTrue(wt.exists())
        self.assertTrue(any("Essai en cours" in reason for _, reason in kept))

    def test_list_signale_sans_supprimer(self):
        # Lecture seule : worktree list signale les lots livrés, sans supprimer.
        wt = self.new_worktree("lot-i", "v2/lot-i")
        self.push(wt, "v2/lot-i")

        with contextlib.redirect_stdout(io.StringIO()) as out:
            worktree_list([str(self.repo)])

        self.assertTrue(wt.exists())
        self.assertIn("Livré, supprimable : lot-i", out.getvalue())


class CloseTest(GitFixture):
    """`worktree close` : fermeture immédiate d'un lot livré, vérifications comprises."""

    def test_close_lot_livre(self):
        wt = self.new_worktree("lot-x", "v2/lot-x")
        self.push(wt, "v2/lot-x")

        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(worktree_close([str(self.repo), "lot-x"]), 0)

        self.assertFalse(wt.exists())

    def test_close_lot_non_livre_refuse(self):
        wt = self.new_worktree("lot-y", "v2/lot-y")

        with contextlib.redirect_stdout(io.StringIO()):
            with self.assertRaises(CommandError):
                worktree_close([str(self.repo), "lot-y"])

        self.assertTrue(wt.exists())

    def test_close_refuse_si_courant(self):
        # Le répertoire de travail de la session n'est jamais supprimé sous
        # ses pieds : il faut déplacer la session d'abord.
        wt = self.new_worktree("lot-z", "v2/lot-z")
        self.push(wt, "v2/lot-z")

        previous = Path.cwd()
        os.chdir(wt)
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                with self.assertRaises(CommandError):
                    worktree_close([str(self.repo), "lot-z"])
        finally:
            os.chdir(previous)

        self.assertTrue(wt.exists())


if __name__ == "__main__":
    unittest.main()
