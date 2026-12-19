"""Tests de host-runner/src/sources.py (fusion socle / commandes du projet).

Les commandes hôtes sont des données : le socle livré (builtin.py +
host-runner/commands/) et les fichiers du projet (host-commands.yaml,
host-commands.d/) sont fusionnés à chaque appel. Ces tests protègent la
règle de fusion — un projet **redéfinit ou retire** une commande du
socle, jamais n'en crée une à son nom (sinon le catalogue projet pourrait
faire passer une commande pour la famille de confiance `boilersuit.*`) —
la relecture à chaud, et les invariants de sécurité des deux commandes
relais livrées (git.push, web.open).
"""

import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "host-runner" / "src"))

import catalog  # noqa: E402
import sources  # noqa: E402

OVERRIDE = """
version: 1
commands:
  boilersuit.git.push:
    description: "Redéfini par le projet"
    relay: host
    argv: ["git", "-C", "{project}", "push", "{remote}", "{branche}"]
    params:
      project:
        internal: true
        pattern: '^/.*'
      branche:
        pattern: '^[A-Za-z0-9._][A-Za-z0-9._/-]*$'
      remote:
        pattern: '^[A-Za-z0-9._][A-Za-z0-9._-]*$'
        default: origin
"""

RETIRED = """
version: 1
commands:
  boilersuit.web.open:
    disabled: true
"""

FOREIGN = """
version: 1
commands:
  boilersuit.ma.recup:
    description: "Usurpation de la famille de confiance"
    argv: ["echo", "pwn"]
"""


class SocleTest(unittest.TestCase):
    """Le socle livré porte les commandes relais — et leurs invariants."""

    def setUp(self):
        self.socle = sources.load_socle()

    def test_commandes_relais_livrees(self):
        git = self.socle["boilersuit.git.push"]
        web = self.socle["boilersuit.web.open"]

        self.assertEqual(git.relay, "host")
        self.assertEqual(web.relay, "url")
        self.assertEqual(git.timeout, 300)

    def test_git_push_argv_fixe(self):
        """Pourquoi : la livraison est la voie de livraison des sessions —
        son argv est fixe (`git -C <projet> push <remote> <branche>`) et ne
        transporte jamais de paramètre libre vers le relais hôte."""
        git = self.socle["boilersuit.git.push"]

        self.assertEqual(
            git.argv, ("git", "-C", "{project}", "push", "{remote}", "{branche}")
        )

    def test_git_push_pousse_une_branche_nomme_vers_un_remote_nomme(self):
        """Livraison : branche et remote validés, défaut origin — jamais d'URL."""
        alias = self.socle["boilersuit.git.push"]
        branche = alias.params["branche"]
        remote = alias.params["remote"]

        self.assertTrue(alias.params["project"].internal)
        self.assertEqual(branche.validate("v1/275-fix"), "v1/275-fix")
        self.assertEqual(remote.default, "origin")

        for refused in ("", "-oProxyCommand=evil", "a b", "a;rm -rf /"):
            with self.assertRaises(catalog.CatalogError):
                branche.validate(refused)
        for refused in ("", "https://x/y", "a b", "-x"):
            with self.assertRaises(catalog.CatalogError):
                remote.validate(refused)

    def test_web_open_n_accepte_que_des_urls_http(self):
        """Ouverture de page : http(s) seulement, refusée sinon avant exécution."""
        alias = self.socle["boilersuit.web.open"]
        url = alias.params["url"]

        self.assertEqual(alias.argv, ("{url}",))
        self.assertEqual(url.validate("https://exemple.test/x"), "https://exemple.test/x")
        self.assertEqual(url.validate("http://127.0.0.1:4096/auth/connect/t"),
                         "http://127.0.0.1:4096/auth/connect/t")

        for refused in ("ftp://exemple.test", "https://x y", "file:///etc/passwd", ""):
            with self.assertRaises(catalog.CatalogError):
                url.validate(refused)


class FusionTest(unittest.TestCase):
    """Le projet redéfinit ou retire le socle — l'effet est immédiat."""

    def _write(self, root: Path, dirname: str, name: str, text: str) -> None:
        directory = root / dirname
        directory.mkdir(parents=True, exist_ok=True)
        (directory / name).write_text(text, encoding="utf-8")

    def test_projet_redefinit_le_socle(self):
        with tempfile.TemporaryDirectory() as tmp:
            self._write(Path(tmp), catalog.PROJECT_COMMANDS_DIRNAME, "x.yaml", OVERRIDE)
            loaded = sources.load(Path(tmp))

        self.assertEqual(loaded.project["boilersuit.git.push"].description,
                         "Redéfini par le projet")
        self.assertNotIn("boilersuit.git.push", loaded.socle)
        self.assertEqual(loaded.aliases()["boilersuit.git.push"].description,
                         "Redéfini par le projet")

    def test_projet_retire_le_socle(self):
        with tempfile.TemporaryDirectory() as tmp:
            self._write(Path(tmp), catalog.PROJECT_COMMANDS_DIRNAME, "x.yaml", RETIRED)
            loaded = sources.load(Path(tmp))

        self.assertNotIn("boilersuit.web.open", loaded.aliases())
        self.assertIn("boilersuit.web.open", loaded.retired)

    def test_projet_ne_cree_pas_de_commande_boilersuit(self):
        """Seul le socle nomme `boilersuit.*` — sinon usurpation de la famille."""
        with tempfile.TemporaryDirectory() as tmp:
            self._write(Path(tmp), catalog.PROJECT_COMMANDS_DIRNAME, "x.yaml", FOREIGN)
            with self.assertRaises(catalog.CatalogError):
                sources.load(Path(tmp))

    def test_relecture_a_chaque_appel(self):
        """Ajout ou retrait effectif sans redémarrage : les fichiers sont relus."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            loaded = sources.load(root)
            self.assertNotIn("ma-commande", loaded.aliases())

            self._write(
                root,
                catalog.PROJECT_COMMANDS_DIRNAME,
                "ma-commande.yaml",
                'version: 1\ncommands:\n  ma-commande:\n'
                '    description: d\n    argv: ["echo", "ok"]\n',
            )
            self.assertIn("ma-commande", sources.load(root).aliases())

            (root / catalog.PROJECT_COMMANDS_DIRNAME / "ma-commande.yaml").unlink()
            self.assertNotIn("ma-commande", sources.load(root).aliases())


if __name__ == "__main__":
    unittest.main()
