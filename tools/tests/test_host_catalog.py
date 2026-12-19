"""Tests de host-runner/src/catalog.py (catalogue de commandes hôtes).

Le catalogue est la frontière de sécurité du host-runner : il décide de ce
que l'agent peut exécuter sur l'hôte. Ces tests protègent les règles du
format validé (placeholders = éléments entiers, enum/pattern obligatoire,
binaires existants, canaux de relais validés) : toute faille ici
rendrait exécutable une commande ou une valeur non prévue.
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
        """La règle du préfixe `boilersuit.` se joue à la fusion des sources.

        Elle n'est pas de la validation de format : voir test_host_sources
        (un projet peut redéfinir ou retirer une commande du socle, pas en
        créer une nouvelle).
        """
        aliases = catalog.parse_catalog(
            'version: 1\ncommands:\n  boilersuit.list:\n'
            '    description: d\n    argv: ["echo"]\n'
        )
        self.assertIn("boilersuit.list", aliases)

    def test_retrait(self):
        """`disabled: true` seul retire une commande (y compris du socle)."""
        aliases = catalog.parse_catalog(
            'version: 1\ncommands:\n  boilersuit.git.push:\n'
            '    disabled: true\n'
        )
        self.assertIsNone(aliases["boilersuit.git.push"])

    def test_retrait_malforme(self):
        """Un retrait n'accompagne rien d'autre : sinon le sens est ambigu."""
        for body in (
            '    disabled: true\n    description: d\n',
            '    disabled: false\n',
        ):
            with self.assertRaises(catalog.CatalogError):
                catalog.parse_catalog(
                    f'version: 1\ncommands:\n  x:\n{body}'
                )

    def test_relay_canal_inconnu_refuse(self):
        """Un canal de relais doit exister (host-runner/relays/<canal>.py)."""
        with self.assertRaises(catalog.CatalogError):
            catalog.parse_catalog(
                'version: 1\ncommands:\n  x:\n    description: d\n'
                '    relay: introuvable\n    argv: ["echo"]\n'
            )

    def test_relay_url_impose_un_unique_placeholder(self):
        """Le canal url ouvre une URL venue d'un paramètre validé, jamais un argv libre."""
        base = (
            'version: 1\ncommands:\n  x:\n    description: d\n'
            '    relay: url\n'
        )
        with self.assertRaises(catalog.CatalogError):
            catalog.parse_catalog(base + '    argv: ["https://x.test"]\n')
        with self.assertRaises(catalog.CatalogError):
            catalog.parse_catalog(
                base + '    argv: ["{url}", "deux"]\n'
                '    params:\n      url:\n        pattern: "^https?://"\n'
            )
        aliases = catalog.parse_catalog(
            base + '    argv: ["{url}"]\n'
            '    params:\n      url:\n        pattern: "^https?://"\n'
        )
        self.assertEqual(aliases["x"].relay, "url")

    def test_parametre_interne(self):
        """`internal: true` rend le paramètre rempli par le serveur (jamais l'agent)."""
        aliases = catalog.parse_catalog(
            'version: 1\ncommands:\n  x:\n    description: d\n'
            '    argv: ["echo", "{project}"]\n'
            '    params:\n      project:\n'
            '        internal: true\n        pattern: "^/.*"\n'
        )
        self.assertTrue(aliases["x"].params["project"].internal)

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


class LoadCommandsTest(unittest.TestCase):
    """Chargement des fichiers : absents tolérés, binaires contrôlés,
    fusion de répertoire (les derniers fichiers l'emportent)."""

    def test_fichier_absent(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(catalog.load_command_file(Path(tmp) / "absent.yaml"), {})

    def test_binaire_introuvable(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / catalog.CATALOG_FILENAME
            path.write_text(
                'version: 1\ncommands:\n  x:\n    description: d\n'
                '    argv: ["/introuvable/binaire"]\n',
                encoding="utf-8",
            )
            with self.assertRaises(catalog.CatalogError):
                catalog.load_command_file(path)

    def test_binaire_valide(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / catalog.CATALOG_FILENAME
            path.write_text(
                'version: 1\ncommands:\n  x:\n    description: d\n'
                '    argv: ["echo", "ok"]\n',
                encoding="utf-8",
            )
            self.assertEqual(list(catalog.load_command_file(path)), ["x"])

    def test_repertoire_fusionne_et_trie(self):
        """Un fichier par commande ; le dernier fichier (tri alphabétique) l'emporte."""
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            (directory / "a.yaml").write_text(
                'version: 1\ncommands:\n  x:\n    description: "premier"\n'
                '    argv: ["echo", "1"]\n',
                encoding="utf-8",
            )
            (directory / "b.yaml").write_text(
                'version: 1\ncommands:\n  x:\n    description: "second"\n'
                '    argv: ["echo", "2"]\n',
                encoding="utf-8",
            )
            aliases = catalog.load_command_dir(directory)
            self.assertEqual(aliases["x"].description, "second")

    def test_commandes_projet_fichier_puis_repertoire(self):
        """host-commands.d/ l'emporte sur host-commands.yaml (le plus près du projet)."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / catalog.CATALOG_FILENAME).write_text(
                'version: 1\ncommands:\n  x:\n    description: "fichier"\n'
                '    argv: ["echo", "1"]\n',
                encoding="utf-8",
            )
            declared = root / catalog.PROJECT_COMMANDS_DIRNAME
            declared.mkdir()
            (declared / "x.yaml").write_text(
                'version: 1\ncommands:\n  x:\n    description: "repertoire"\n'
                '    argv: ["echo", "2"]\n',
                encoding="utf-8",
            )
            aliases = catalog.load_project_commands(root)
            self.assertEqual(aliases["x"].description, "repertoire")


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

    def test_tiers_exposes(self):
        # Socle code : lecture et worktrees. Les commandes relais
        # (git.push, web.open) sont déclarées en YAML — testées dans
        # test_host_sources.
        for name in (
            "boilersuit.list",
            "boilersuit.validate-context",
            "boilersuit.asset.list",
            "boilersuit.worktree.list",
            "boilersuit.worktree.status",
            "boilersuit.worktree.add",
            "boilersuit.worktree.reserve",
            "boilersuit.worktree.force",
        ):
            self.assertIn(name, builtin.BUILTIN)

    def test_tier_never(self):
        """Vie de l'instance et auto-modification : jamais exposées."""
        for suffix in (
            "start", "restart", "stop", "forget", "sync", "build",
            "asset.enable", "asset.disable", "runtime", "mcp",
        ):
            self.assertNotIn(f"boilersuit.{suffix}", builtin.BUILTIN)


if __name__ == "__main__":
    unittest.main()
