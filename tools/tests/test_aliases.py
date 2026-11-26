"""Tests de tools/instance/aliases.py — alias de projets.

Ce qu'ils protègent : la résolution d'un argument `<projet>`/`<repo>` par
alias ne doit jamais prendre le pas sur un vrai répertoire (pas de
substitution surprise sur un chemin existant), et un registre cassé doit
refuser de servir plutôt que de deviner — une erreur de saisie masquée se
révélerait bien plus tard, sur la mauvaise instance.
"""

import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from common.errors import CommandError  # noqa: E402
import instance.aliases as aliases_mod  # noqa: E402
from instance.aliases import (  # noqa: E402
    add_alias,
    load_aliases,
    remove_alias,
    resolve_project,
    save_aliases,
)


class BaseTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.registry = self.root / "aliases.yaml"
        self.project = self.root / "mon-projet"
        self.project.mkdir()


class RegistryTest(BaseTest):
    def test_registre_absent(self):
        self.assertEqual(load_aliases(self.registry), {})

    def test_add_et_chargement(self):
        recorded = add_alias("mp", self.project, self.registry)
        self.assertEqual(recorded, self.project.resolve())
        self.assertEqual(load_aliases(self.registry),
                         {"mp": str(self.project.resolve())})

    def test_add_remplace(self):
        add_alias("mp", self.project, self.registry)
        other = self.root / "autre"
        other.mkdir()
        add_alias("mp", other, self.registry)
        self.assertEqual(load_aliases(self.registry)["mp"], str(other.resolve()))

    def test_remove(self):
        add_alias("mp", self.project, self.registry)
        self.assertTrue(remove_alias("mp", self.registry))
        self.assertFalse(remove_alias("mp", self.registry))
        self.assertEqual(load_aliases(self.registry), {})

    def test_nom_invalide(self):
        for bad in ("../x", "a/b", "-x", "", "a b"):
            with self.assertRaises(CommandError, msg=bad):
                add_alias(bad, self.project, self.registry)

    def test_cible_inexistante_refusee(self):
        # Une faute de frappe serait découverte trop tard, à la résolution.
        with self.assertRaises(CommandError):
            add_alias("mp", self.root / "jamais", self.registry)
        self.assertEqual(load_aliases(self.registry), {})

    def test_registre_invalide_refuse(self):
        self.registry.write_text("mp:\n", encoding="utf-8")
        with self.assertRaises(CommandError):
            load_aliases(self.registry)

    def test_chemins_difficiles_roundtrip(self):
        hard = self.root / 're p "oir'
        hard.mkdir()
        add_alias("mp", hard, self.registry)
        self.assertEqual(load_aliases(self.registry)["mp"], str(hard.resolve()))

    def test_les_entrees_sont_triees(self):
        add_alias("zebre", self.project, self.registry)
        add_alias("ane", self.project, self.registry)
        text = self.registry.read_text(encoding="utf-8")
        self.assertLess(text.index("ane:"), text.index("zebre:"))


class ResolveTest(BaseTest):
    def test_chemin_reel_gagne_sur_alias(self):
        # Jamais de substitution surprise : un vrai répertoire passe avant.
        other = self.root / "autre"
        other.mkdir()
        add_alias("mp", other, self.registry)
        cwd = self.root / "cwd"
        (cwd / "mp").mkdir(parents=True)
        old = Path.cwd()
        os.chdir(cwd)
        self.addCleanup(os.chdir, old)
        self.assertEqual(resolve_project("mp", self.registry),
                         (cwd / "mp").resolve())

    def test_alias_resolu(self):
        add_alias("mp", self.project, self.registry)
        self.assertEqual(resolve_project("mp", self.registry),
                         self.project.resolve())

    def test_chemin_reel_hors_alias(self):
        self.assertEqual(resolve_project(self.project, self.registry),
                         self.project.resolve())

    def test_alias_inconnu_liste_les_connus(self):
        add_alias("mp", self.project, self.registry)
        with self.assertRaises(CommandError) as ctx:
            resolve_project("inconnu", self.registry)
        self.assertIn("mp", str(ctx.exception))

    def test_cible_cassee_signalee(self):
        save_aliases({"mp": str(self.root / "jamais")}, self.registry)
        with self.assertRaises(CommandError):
            resolve_project("mp", self.registry)


class CmdAliasTest(BaseTest):
    def setUp(self):
        super().setUp()
        self.addCleanup(setattr, aliases_mod, "ALIASES_FILE", aliases_mod.ALIASES_FILE)
        aliases_mod.ALIASES_FILE = self.registry
        from cli.commands.alias import cmd_alias

        self.cmd_alias = cmd_alias

    def test_add_list_remove(self):
        self.assertEqual(self.cmd_alias(["add", "mp", str(self.project)]), 0)
        self.assertEqual(load_aliases(self.registry)["mp"],
                         str(self.project.resolve()))
        self.assertEqual(self.cmd_alias(["list"]), 0)
        self.assertEqual(self.cmd_alias(["remove", "mp"]), 0)
        self.assertEqual(load_aliases(self.registry), {})

    def test_add_remplace_avertit(self):
        add_alias("mp", self.project, self.registry)
        self.assertEqual(self.cmd_alias(["add", "mp", str(self.project)]), 0)

    def test_remove_inconnu(self):
        with self.assertRaises(CommandError):
            self.cmd_alias(["remove", "inconnu"])

    def test_sous_commande_inconnue(self):
        self.assertEqual(self.cmd_alias(["futur"]), 1)

    def test_usage(self):
        with self.assertRaises(CommandError):
            self.cmd_alias(["add", "mp"])
        with self.assertRaises(CommandError):
            self.cmd_alias(["list", "en-trop"])


class ParserTest(BaseTest):
    """Garde de non-régression : les commandes à arguments autonomes
    (`alias`, `asset`, `worktree`…) ne résolvent pas leur premier argument
    comme un `<projet>` — `alias add` a été lu « projet "add" » (2026-11-25).
    """

    def setUp(self):
        super().setUp()
        self.addCleanup(setattr, aliases_mod, "ALIASES_FILE", aliases_mod.ALIASES_FILE)
        aliases_mod.ALIASES_FILE = self.registry
        from cli import parser

        self.parser = parser

    def test_alias_ne_resout_pas_de_projet(self):
        add_alias("mp", self.project, self.registry)
        self.assertEqual(self.parser.main(["alias", "list"]), 0)

    def test_projet_inconnu_liste_les_alias(self):
        add_alias("mp", self.project, self.registry)
        self.assertEqual(self.parser.main(["validate-settings", "inconnu"]), 1)


if __name__ == "__main__":
    unittest.main()
