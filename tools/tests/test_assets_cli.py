#!/usr/bin/env python3
"""Tests de la commande unique `asset` (familles, --type, résolution).

Lancement :
    python3 -m unittest discover -s tools -p 'test_*.py'
ou
    python3 tools/tests/test_assets_cli.py
"""

import argparse
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from assets import cli as asset_cli  # noqa: E402
from assets.kinds import ORDER, select  # noqa: E402
from deps.apply import load_snapshot  # noqa: E402
from tests.test_settings_config import make_settings_fragment  # noqa: E402
from tests.test_rule_config import make_rule  # noqa: E402


def make_skill(root: Path, name: str, description="Skill de test",
               default=True, modules=(), settings=()):
    dep = ""
    if modules or settings:
        dep = "depends:\n"
        if modules:
            dep += "  modules:\n" + "".join(f"    - {m}\n" for m in modules)
        if settings:
            dep += "  settings:\n" + "".join(f"    - {c}\n" for c in settings)
    d = root / name
    d.mkdir(parents=True)
    (d / "SKILL.md").write_text(
        f"---\nname: {name}\ndescription: {description}\n---\n\n# {name}\n",
        encoding="utf-8")
    (d / "skill.yaml").write_text(
        f"id: {name}\ndefault: {'true' if default else 'false'}\n{dep}",
        encoding="utf-8")
    return d


def make_module(root: Path, name: str, description="Module de test",
                default=False, settings=(), modules=(), capabilities=()):
    dep = ""
    caps = ""
    if modules or settings:
        dep = "depends:\n"
        if modules:
            dep += "  modules:\n" + "".join(f"    - {m}\n" for m in modules)
        if settings:
            dep += "  settings:\n" + "".join(f"    - {c}\n" for c in settings)
    if capabilities:
        caps = "capabilities:\n" + "".join(f"  - {c}\n" for c in capabilities)
    d = root / name
    d.mkdir(parents=True)
    (d / "module.yaml").write_text(
        f"id: {name}\ndescription: {description}\n"
        f"default: {'true' if default else 'false'}\n{caps}{dep}",
        encoding="utf-8")
    (d / "mcp.jsonc").write_text(
        '{"srv": {"type": "local", "command": ["echo"]}}', encoding="utf-8")
    return d


class TypeSelectionTest(unittest.TestCase):
    """--type : défaut all, valeurs explicites, ordre des familles."""

    def test_omis_equivalent_all(self):
        self.assertEqual([k.key for k in select(None)], list(ORDER))
        self.assertEqual([k.key for k in select("all")], list(ORDER))

    def test_famille_unique(self):
        self.assertEqual([k.key for k in select("rule")], ["rule"])
        self.assertEqual([k.key for k in select("settings")], ["settings"])

    def test_ordre_des_couches(self):
        self.assertEqual(ORDER, ("module", "skill", "rule", "settings"))


class ResolutionTest(unittest.TestCase):
    """Résolution de noms : inconnu, ambigu, croisée."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        root = Path(self._tmp.name)
        (root / "modules").mkdir()
        (root / "rules").mkdir()
        (root / "skills").mkdir()
        (root / "settings").mkdir()
        self.config_dir = root / "config"
        self.config_dir.mkdir()
        make_rule(root / "rules", "commits", default=True)
        make_skill(root / "skills", "commits", default=False)
        make_skill(root / "skills", "relecture", default=False)
        make_settings_fragment(root / "settings", "base",
                              {"properties": {"base": {}}}, default=False)
        self.root = root

    def tearDown(self):
        self._tmp.cleanup()

    def snap(self):
        return load_snapshot(
            str(self.config_dir), self.root / "modules", self.root / "skills",
            self.root / "rules", self.root / "settings")

    def args(self, *names, type="all", cascade=False):
        return argparse.Namespace(config_dir=str(self.config_dir), json=False,
                                  cascade=cascade, names=list(names), type=type)

    def test_nom_inconnu(self):
        with self.assertRaises(SystemExit) as ctx:
            asset_cli.cmd_info(self.args("fantome"), self.snap())
        self.assertIn("inconnu", str(ctx.exception))

    def test_nom_ambigu_demande_le_type(self):
        # « commits » existe comme règle ET comme skill.
        with self.assertRaises(SystemExit) as ctx:
            asset_cli.cmd_info(self.args("commits"), self.snap())
        self.assertIn("ambigu", str(ctx.exception))
        self.assertIn("rule", str(ctx.exception))
        self.assertIn("skill", str(ctx.exception))
        self.assertIn("--type", str(ctx.exception))

    def test_type_explicite_leve_l_ambiguite(self):
        payload = asset_cli.cmd_info(self.args("commits", type="rule"),
                                     self.snap())
        self.assertIn("Règle : commits", payload["lines"][0])

    def test_enable_croise_deux_familles(self):
        payload = asset_cli.cmd_enable(
            self.args("relecture", "base", type="all"), self.snap())
        # Le skill « relecture » et le fragment « base » sont activés ensemble.
        self.assertIn("Skills actifs : relecture", "\n".join(payload["lines"]))
        self.assertIn("Fragments actifs : base", "\n".join(payload["lines"]))
        self.assertEqual(payload["active"]["skill"], ["relecture"])
        self.assertEqual(payload["active"]["settings"], ["base"])


class SocleModuleDisableTest(unittest.TestCase):
    """Modules de socle : `asset disable` refuse, sauf `--force`.

    Choix validé le 2026-11-23 : project-runner et host-runner sont
    indispensables au fonctionnement de boilersuit ; leur désactivation ne
    doit arriver ni par erreur, ni « par ricochet » via un `--cascade`.
    """

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        root = Path(self._tmp.name)
        for family in ("modules", "rules", "skills", "settings"):
            (root / family).mkdir()
        self.config_dir = root / "config"
        self.config_dir.mkdir()
        make_module(root / "modules", "t/socle-runner", default=True)
        make_module(root / "modules", "t/optionnel", default=False)
        make_settings_fragment(root / "settings", "base",
                              {"properties": {"base": {}}}, default=False)
        make_module(root / "modules", "t/socle-dep", default=True,
                    settings=("base",))
        self.root = root

    def tearDown(self):
        self._tmp.cleanup()

    def snap(self):
        return load_snapshot(str(self.config_dir), self.root / "modules",
                             self.root / "skills", self.root / "rules",
                             self.root / "settings")

    def args(self, *names, type="all", cascade=False, force=False):
        return argparse.Namespace(
            config_dir=str(self.config_dir), json=False, cascade=cascade,
            force=force, names=list(names), type=type)

    def test_disable_socle_refuse(self):
        with self.assertRaises(SystemExit) as ctx:
            asset_cli.cmd_disable(
                self.args("t/socle-runner", type="module"), self.snap())
        self.assertIn("socle", str(ctx.exception))

    def test_disable_socle_force(self):
        payload = asset_cli.cmd_disable(
            self.args("t/socle-runner", type="module", force=True), self.snap())
        self.assertNotIn("t/socle-runner", payload["active"]["module"])

    def test_disable_optionnel_sans_force(self):
        payload = asset_cli.cmd_disable(
            self.args("t/optionnel", type="module"), self.snap())
        self.assertNotIn("t/optionnel", payload["active"]["module"])

    def test_desactivation_fragment_laisse_vivre_ses_consommateurs(self):
        """Un --cascade n'emporte jamais les consommateurs d'un fragment.

        Arête `settings` souple : la dérogation (retirer un fragment dont
        un actif dépend encore) reste possible, y compris avec un module
        de socle comme consommateur — il survit. C'est le cas refonte-
        stgs : gitlab tire git-base, sans que le fragment soit figé.
        """
        asset_cli.cmd_enable(self.args("t/socle-dep", "base"), self.snap())
        payload = asset_cli.cmd_disable(
            self.args("base", type="settings", cascade=True), self.snap())
        self.assertNotIn("base", payload["active"]["settings"])
        self.assertIn("t/socle-dep", self.snap().wanted["module"])

    def test_ricochet_module_socle_refuse(self):
        """Le garde-fou vaut toujours pour les ricochets module -> module.

        La souplesse ne concerne que les arêtes `settings` : un --cascade
        qui emporterait un module de socle par une arête module reste
        refusé (project-runner et host-runner sont indispensables).
        """
        make_module(self.root / "modules", "t/socle-dep-2", default=True,
                    modules=("t/optionnel",))
        with self.assertRaises(SystemExit) as ctx:
            asset_cli.cmd_disable(
                self.args("t/optionnel", type="module", cascade=True), self.snap())
        self.assertIn("socle", str(ctx.exception))


class NoProjectTest(unittest.TestCase):
    """Sans projet : catalogue seul, jamais d'état."""

    def setUp(self):
        self._old_no_color = os.environ.get("NO_COLOR")
        os.environ["NO_COLOR"] = "1"
        self._tmp = tempfile.TemporaryDirectory()
        root = Path(self._tmp.name)
        for family in ("modules", "rules", "skills", "settings"):
            (root / family).mkdir()
        make_rule(root / "rules", "commits", default=True)
        self.root = root

    def tearDown(self):
        if self._old_no_color is None:
            del os.environ["NO_COLOR"]
        else:
            os.environ["NO_COLOR"] = self._old_no_color
        self._tmp.cleanup()

    def snap(self):
        return load_snapshot(None, self.root / "modules", self.root / "skills",
                             self.root / "rules", self.root / "settings")

    def test_list_sans_projet(self):
        payload = asset_cli.cmd_list(
            argparse.Namespace(json=False, type="rule", names=[]), self.snap())
        self.assertEqual(payload["rows"][0]["state"], "disponible")
        self.assertIn("(pas de projet", payload["lines"][-1])

    def test_active_sans_projet_donne_le_catalogue(self):
        payload = asset_cli.cmd_active(
            argparse.Namespace(json=False, type="rule", names=[]), self.snap())
        self.assertEqual(payload["lines"], ["commits"])


class RegressionTest(unittest.TestCase):
    """Non-régression : les actives couvrent toutes les familles.

    Un défaut passé classait « en attente » une règle dont la dépendance
    était un fragment actif (actives partiels à la synchro, complets à
    l'affichage) : jamais installée sur une instance neuve.
    """

    def test_dependance_fragment_active_installe_la_regle(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for family in ("modules", "skills", "rules", "settings"):
                (root / family).mkdir()
            config = root / "config"
            config.mkdir()
            make_settings_fragment(root / "settings", "base",
                                  {"properties": {"base": {}}}, default=False)
            # Socle : la règle est voulue d'office, comme
            # rules/fichiers-echange.md dans le catalogue réel.
            make_rule(root / "rules", "fichette", default=True,
                      settings=("base",))
            snap = load_snapshot(str(config), root / "modules", root / "skills",
                                 root / "rules", root / "settings")
            # Sans manifeste, tous les fragments sont actifs : la règle
            # s'installe, elle ne reste pas « en attente ».
            payload = asset_cli.cmd_generate(
                argparse.Namespace(json=False, type="rule", names=[]), snap)
            self.assertTrue((config / "rules" / "fichette.md").is_file())
            self.assertEqual(payload["pending"], {"rule": {}})


if __name__ == "__main__":
    unittest.main()
