"""Tests de host-runner/src/catalog.py (catalogue host-commands.yaml).

Le catalogue est la frontière de sécurité du host-runner : il décide de ce
que l'agent peut exécuter sur l'hôte. Ces tests protègent les règles du
format validé (placeholders = éléments entiers, enum/pattern obligatoire,
binaires existants, noms réservés) : toute faille ici rendrait exécutable
une commande ou une valeur non prévue.
"""

import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "host-runner" / "src"))

import builtin  # noqa: E402
import catalog  # noqa: E402

VALID = """
version: 1
commands:
  journal-service:
    description: "Consulter le journal d'un service"
    argv: ["echo", "-u", "{service}", "-n", "{lignes}"]
    params:
      service:
        required: true
        enum: [apache2, postgresql]
      lignes:
        required: false
        default: "100"
        pattern: "^[0-9]{1,4}$"
    timeout: 30
  purger:
    description: "Purge des temporaires"
    argv:
      - "echo"
      - "purge"
"""


class ParseCatalogTest(unittest.TestCase):
    def test_catalogue_valide(self):
        aliases = catalog.parse_catalog(VALID)
        self.assertEqual(sorted(aliases), ["journal-service", "purger"])
        alias = aliases["journal-service"]
        self.assertEqual(alias.timeout, 30)
        self.assertFalse(alias.requires_lock)
        self.assertEqual(alias.params["service"].enum, ("apache2", "postgresql"))
        self.assertEqual(alias.params["lignes"].default, "100")

    def test_version_invalide(self):
        with self.assertRaises(catalog.CatalogError):
            catalog.parse_catalog("version: 2\ncommands: {}\n")

    def test_nom_alias_invalide(self):
        for name in ("X", "-x", "a b"):
            with self.assertRaises(catalog.CatalogError):
                catalog.parse_catalog(
                    f'version: 1\ncommands:\n  "{name}":\n'
                    '    description: d\n    argv: ["echo"]\n'
                )

    def test_nom_reserve(self):
        """Un alias projet ne peut pas masquer un alias embarqué boilersuit.*."""
        with self.assertRaises(catalog.CatalogError):
            catalog.parse_catalog(
                'version: 1\ncommands:\n  boilersuit.list:\n'
                '    description: d\n    argv: ["echo"]\n',
                reserved=tuple(builtin.BUILTIN),
            )

    def test_placeholder_sans_parametre(self):
        with self.assertRaises(catalog.CatalogError):
            catalog.parse_catalog(
                'version: 1\ncommands:\n  x:\n    description: d\n'
                '    argv: ["echo", "{p}"]\n'
            )

    def test_parametre_sans_placeholder(self):
        with self.assertRaises(catalog.CatalogError):
            catalog.parse_catalog(
                'version: 1\ncommands:\n  x:\n    description: d\n'
                '    argv: ["echo"]\n'
                '    params:\n      p:\n        pattern: "^a$"\n'
            )

    def test_placeholder_partiel_interdit(self):
        """Un placeholder doit être un élément entier — sinon injection dans un argument."""
        with self.assertRaises(catalog.CatalogError):
            catalog.parse_catalog(
                'version: 1\ncommands:\n  x:\n    description: d\n'
                '    argv: ["echo", "pre{p}post"]\n'
                '    params:\n      p:\n        pattern: "^a$"\n'
            )

    def test_binaire_placeholder_interdit(self):
        with self.assertRaises(catalog.CatalogError):
            catalog.parse_catalog(
                'version: 1\ncommands:\n  x:\n    description: d\n'
                '    argv: ["{bin}", "y"]\n'
                '    params:\n      bin:\n        pattern: "^a$"\n'
            )

    def test_enum_ou_pattern_exclusif(self):
        base = (
            'version: 1\ncommands:\n  x:\n    description: d\n'
            '    argv: ["echo", "{p}"]\n    params:\n      p:\n'
        )
        with self.assertRaises(catalog.CatalogError):
            catalog.parse_catalog(base + '        enum: [a]\n        pattern: "^a$"\n')
        with self.assertRaises(catalog.CatalogError):
            catalog.parse_catalog(base + '        description: d\n')

    def test_default_doit_conformer(self):
        with self.assertRaises(catalog.CatalogError):
            catalog.parse_catalog(
                'version: 1\ncommands:\n  x:\n    description: d\n'
                '    argv: ["echo", "{p}"]\n    params:\n      p:\n'
                '        pattern: "^a$"\n        default: "zzz"\n'
            )

    def test_required_et_default_exclus(self):
        with self.assertRaises(catalog.CatalogError):
            catalog.parse_catalog(
                'version: 1\ncommands:\n  x:\n    description: d\n'
                '    argv: ["echo", "{p}"]\n    params:\n      p:\n'
                '        pattern: "^a$"\n        required: true\n        default: "a"\n'
            )

    def test_flag_invalide(self):
        with self.assertRaises(catalog.CatalogError):
            catalog.parse_catalog(
                'version: 1\ncommands:\n  x:\n    description: d\n'
                '    argv: ["echo", "{p}"]\n    params:\n      p:\n'
                '        pattern: "^a$"\n        flag: "base"\n'
            )

    def test_cle_inconnue(self):
        with self.assertRaises(catalog.CatalogError):
            catalog.parse_catalog(
                'version: 1\ncommands:\n  x:\n    description: d\n'
                '    argv: ["echo"]\n    inconnue: 1\n'
            )

    def test_timeout(self):
        # Le parseur YAML sous-ensemble rend les scalaires en texte.
        # Non-régression : "30" était rejeté comme non numérique.
        alias = catalog.parse_catalog(
            'version: 1\ncommands:\n  x:\n    description: d\n'
            '    argv: ["echo"]\n    timeout: 30\n'
        )["x"]
        self.assertEqual(alias.timeout, 30)
        for bad in ("0", "9999", "abc"):
            with self.assertRaises(catalog.CatalogError):
                catalog.parse_catalog(
                    f'version: 1\ncommands:\n  x:\n    description: d\n'
                    f'    argv: ["echo"]\n    timeout: {bad}\n'
                )


class LoadCatalogTest(unittest.TestCase):
    def test_fichier_absent(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(catalog.load_catalog(Path(tmp)), {})

    def test_binaire_introuvable(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / catalog.CATALOG_FILENAME
            path.write_text(
                'version: 1\ncommands:\n  x:\n    description: d\n'
                '    argv: ["/introuvable/binaire"]\n',
                encoding="utf-8",
            )
            with self.assertRaises(catalog.CatalogError):
                catalog.load_catalog(Path(tmp))

    def test_binaire_valide(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / catalog.CATALOG_FILENAME
            path.write_text(
                'version: 1\ncommands:\n  x:\n    description: d\n'
                '    argv: ["echo", "ok"]\n',
                encoding="utf-8",
            )
            self.assertEqual(list(catalog.load_catalog(Path(tmp))), ["x"])


class BuiltinTest(unittest.TestCase):
    """Le tier embarqué : structure validée et périmètre de la sélection."""

    def test_structure(self):
        for name, alias in builtin.BUILTIN.items():
            self.assertEqual(name, alias.name)
            self.assertTrue(alias.description)
            self.assertTrue(alias.binary.endswith("boilersuit"))
            self.assertTrue(Path(alias.binary).is_file())

    def test_parametres_internes(self):
        """`{project}` est rempli par le serveur, jamais par l'agent."""
        for alias in builtin.BUILTIN.values():
            for param in alias.params.values():
                if param.name == "project":
                    self.assertTrue(param.internal)
                    self.assertTrue(param.required)

    def test_web_open_n_accepte_que_des_urls_http(self):
        """Ouverture de page : http(s) seulement, refusée sinon avant exécution."""
        alias = builtin.BUILTIN["boilersuit.web.open"]
        url = alias.params["url"]

        self.assertEqual(url.validate("https://exemple.test/x"), "https://exemple.test/x")
        self.assertEqual(url.validate("http://127.0.0.1:4096/auth/connect/t"),
                         "http://127.0.0.1:4096/auth/connect/t")

        for refused in ("ftp://exemple.test", "https://x y", "file:///etc/passwd", ""):
            with self.assertRaises(catalog.CatalogError):
                url.validate(refused)

    def test_tiers_exposes(self):
        # Lecture, worktrees et ouverture de page : exposés.
        for name in (
            "boilersuit.list",
            "boilersuit.validate-context",
            "boilersuit.asset.list",
            "boilersuit.worktree.list",
            "boilersuit.worktree.status",
            "boilersuit.worktree.add",
            "boilersuit.worktree.reserve",
            "boilersuit.worktree.force",
            "boilersuit.git.push",
            "boilersuit.web.open",
        ):
            self.assertIn(name, builtin.BUILTIN)

    def test_git_push_pousse_une_branche_nomme_vers_un_remote_nomme(self):
        """Livraison : branche et remote validés, défaut origin — jamais d'URL."""
        alias = builtin.BUILTIN["boilersuit.git.push"]
        branche = alias.params["branche"]
        remote = alias.params["remote"]

        self.assertEqual(branche.validate("v1/275-fix"), "v1/275-fix")
        self.assertEqual(remote.default, "origin")

        for refused in ("", "-oProxyCommand=evil", "a b", "a;rm -rf /"):
            with self.assertRaises(catalog.CatalogError):
                branche.validate(refused)
        for refused in ("", "https://x/y", "a b", "-x"):
            with self.assertRaises(catalog.CatalogError):
                remote.validate(refused)

    def test_tier_never(self):
        """Vie de l'instance et auto-modification : jamais exposées."""
        for suffix in (
            "start", "restart", "stop", "forget", "sync", "build",
            "asset.enable", "asset.disable", "runtime", "mcp",
        ):
            self.assertNotIn(f"boilersuit.{suffix}", builtin.BUILTIN)


if __name__ == "__main__":
    unittest.main()
