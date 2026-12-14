"""Tests de tools/plugin_config/pull.py (récupération des plugins cœur).

Pourquoi : `plugin pull` remplace le contenu de `plugins/<nom>/` — une
erreur de garde-fou y détruirait du travail non commité ou non poussé.
Ces tests verrouillent les refus (ce qui protège le travail), les deux
états du répertoire (clone de travail avec `.git`, copie vendorisée
sans), et la préservation de PROVENANCE.md — seul fichier propre à
boilersuit.
"""

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from common.errors import CommandError  # noqa: E402
from plugin_config import pull as pull_mod  # noqa: E402

GIT_ENV = {
    "GIT_AUTHOR_NAME": "test",
    "GIT_AUTHOR_EMAIL": "test@example.com",
    "GIT_COMMITTER_NAME": "test",
    "GIT_COMMITTER_EMAIL": "test@example.com",
}


def git(*args: str, cwd: Path) -> str:
    proc = subprocess.run(
        ["git", *args], cwd=str(cwd), capture_output=True, text=True, env={**GIT_ENV}
    )
    assert proc.returncode == 0, proc.stderr
    return proc.stdout.strip()


class PullTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.plugins = self.root / "plugins"
        self.plugins.mkdir()

        # Dépôt source local (joue le rôle de GitHub en test).
        self.source = self.root / "source"
        self.source.mkdir()
        git("init", "--quiet", "--initial-branch=main", cwd=self.source)
        # Source locale non-bare : autoriser le push de la branche courante
        # (scénario du cycle dev → push → revendorisation).
        git("config", "receive.denyCurrentBranch", "updateInstead", cwd=self.source)
        (self.source / "index.ts").write_text("export const v = 1\n")
        git("add", ".", cwd=self.source)
        git("commit", "--quiet", "-m", "init", cwd=self.source)
        self.sha = git("rev-parse", "HEAD", cwd=self.source)

        # Copie vendorisée de départ + provenance déclarant la source.
        demo = self.plugins / "demo"
        demo.mkdir()
        (demo / "index.ts").write_text("export const v = 1\n")
        (demo / pull_mod.PROVENANCE).write_text(
            "# Provenance\n\n"
            f"- **Source** : `{self.source}`\n"
            f"- **Commit repris** : `{'0' * 40}` (2026-01-01) — note à juger.\n"
            "## Politique de synchro\n\nTexte stable.\n"
        )

    def tearDown(self):
        self._tmp.cleanup()

    def pull(self, **kwargs):
        pull_mod.pull("demo", plugins_dir=self.plugins, **kwargs)

    # --- états -------------------------------------------------------------

    def test_pull_vendorise_sans_git(self):
        """Le mode normal laisse une copie plate, PROVENANCE.md tenu à jour."""
        self.pull()
        demo = self.plugins / "demo"
        self.assertFalse((demo / ".git").exists())
        self.assertEqual((demo / "index.ts").read_text(), "export const v = 1\n")
        prov = (demo / pull_mod.PROVENANCE).read_text()
        self.assertIn(self.sha, prov)
        self.assertIn("Politique de synchro", prov)  # le corps humain est gardé
        self.assertNotIn("note à juger", prov)  # la note de l'ancien commit tombe

    def test_pull_dev_clone_de_travail(self):
        """--dev installe un vrai clone, PROVENANCE.md préservé et exclu localement."""
        self.pull(dev=True)
        demo = self.plugins / "demo"
        self.assertTrue((demo / ".git").exists())
        self.assertTrue((demo / pull_mod.PROVENANCE).exists())
        exclude = (demo / ".git" / "info" / "exclude").read_text()
        self.assertIn(pull_mod.PROVENANCE, exclude)
        self.assertEqual(git("status", "--porcelain", cwd=demo), "")

    def test_cycle_dev_puis_vendorise(self):
        """--dev puis pull simple : retour à la copie plate, mise à jour faite."""
        self.pull(dev=True)
        (self.plugins / "demo" / "index.ts").write_text("export const v = 2\n")
        git("add", ".", cwd=self.plugins / "demo")
        git("commit", "--quiet", "-m", "v2", cwd=self.plugins / "demo")
        git("push", "--quiet", "origin", "HEAD", cwd=self.plugins / "demo")
        self.pull()
        demo = self.plugins / "demo"
        self.assertFalse((demo / ".git").exists())
        self.assertEqual((demo / "index.ts").read_text(), "export const v = 2\n")

    # --- refus : ce qui protège le travail ---------------------------------

    def test_refus_modifications_non_commitees(self):
        self.pull(dev=True)
        (self.plugins / "demo" / "index.ts").write_text("export const v = 99\n")
        with self.assertRaises(CommandError):
            self.pull()

    def test_refus_commits_non_pousses(self):
        """Un commit non poussé serait perdu au remplacement : refus."""
        self.pull(dev=True)
        (self.plugins / "demo" / "index.ts").write_text("export const v = 3\n")
        git("add", ".", cwd=self.plugins / "demo")
        git("commit", "--quiet", "-m", "v3", cwd=self.plugins / "demo")
        with self.assertRaises(CommandError):
            self.pull()

    def test_refus_edits_vendorisee_non_commitees(self):
        """La copie vendorisée a-t-elle des retouches locales ? Refus aussi."""
        (self.plugins / "demo" / "index.ts").write_text("export const v = 7\n")
        # Le contrôle s'appuie sur un toplevel git : on en fournit un.
        git("init", "--quiet", "--initial-branch=main", cwd=self.root)
        git("add", ".", cwd=self.root)
        git("commit", "--quiet", "-m", "base", cwd=self.root)
        (self.plugins / "demo" / "index.ts").write_text("export const v = 8\n")
        self.assertTrue(pull_mod.vendored_edits(self.plugins / "demo"))
        with self.assertRaises(CommandError):
            self.pull()

    def test_provenance_seule_ne_bloque_pas(self):
        """PROVENANCE.md bouge à chaque reprise : ça ne compte pas comme une édition."""
        (self.plugins / "demo" / pull_mod.PROVENANCE).write_text("# Provenance\n")
        git("init", "--quiet", "--initial-branch=main", cwd=self.root)
        git("add", ".", cwd=self.root)
        git("commit", "--quiet", "-m", "base", cwd=self.root)
        self.assertFalse(pull_mod.vendored_edits(self.plugins / "demo"))

    def test_refus_sans_provenance(self):
        (self.plugins / "demo" / pull_mod.PROVENANCE).unlink()
        with self.assertRaises(CommandError):
            self.pull()


if __name__ == "__main__":
    unittest.main()
