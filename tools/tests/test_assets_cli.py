#!/usr/bin/env python3
"""Tests de la commande unique `asset` (famille module, --type, résolution).

Le socle ne porte que la famille module. Lancement :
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


def make_module(root: Path, name: str, description="Module de test",
                default=False, settings=(), modules=(), capabilities=()):
    dep = ""
    caps = ""
    if modules or settings:
        dep = "depends:\n"
        if modules:
            dep += "  modules:\n" + "".join(f"    - {m}\n" for m in modules)
        if settings:
            # Dépendances vers la couche settings : tolérées, ignorées.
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
    """--type : défaut all, valeur explicite."""

    def test_omis_equivalent_all(self):
        self.assertEqual([k.key for k in select(None)], list(ORDER))
        self.assertEqual([k.key for k in select("all")], list(ORDER))

    def test_famille_unique(self):
        self.assertEqual([k.key for k in select("module")], ["module"])

    def test_seule_la_famille_module(self):
        self.assertEqual(ORDER, ("module",))


class ResolutionTest(unittest.TestCase):
    """Résolution de noms : inconnu, explicite."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        root = Path(self._tmp.name)
        (root / "modules").mkdir()
        self.config_dir = root / "config"
        self.config_dir.mkdir()
        make_module(root / "modules", "t/commits", default=False)
        make_module(root / "modules", "t/relecture", default=False)
        self.root = root

    def tearDown(self):
        self._tmp.cleanup()

    def snap(self):
        return load_snapshot(str(self.config_dir), self.root / "modules")

    def args(self, *names, type="all", cascade=False):
        return argparse.Namespace(config_dir=str(self.config_dir), json=False,
                                  cascade=cascade, names=list(names), type=type)

    def test_nom_inconnu(self):
        with self.assertRaises(SystemExit) as ctx:
            asset_cli.cmd_info(self.args("fantome"), self.snap())
        self.assertIn("inconnu", str(ctx.exception))

    def test_type_explicite(self):
        payload = asset_cli.cmd_info(self.args("t/commits", type="module"),
                                     self.snap())
        self.assertIn("Module : t/commits", payload["lines"][0])

    def test_enable_deux_modules(self):
        payload = asset_cli.cmd_enable(
            self.args("t/relecture", "t/commits", type="all"), self.snap())
        self.assertEqual(sorted(payload["active"]["module"]),
                         ["t/commits", "t/relecture"])


class SocleModuleDisableTest(unittest.TestCase):
    """Modules de socle : `asset disable` refuse, sauf `--force`.

    Choix validé le 2026-11-23 : les runners (boilersuit/project-runner,
    boilersuit/host-runner) sont indispensables au fonctionnement de
    boilersuit ; leur désactivation ne doit arriver ni par erreur, ni
    « par ricochet » via un `--cascade`.
    """

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        root = Path(self._tmp.name)
        (root / "modules").mkdir()
        self.config_dir = root / "config"
        self.config_dir.mkdir()
        make_module(root / "modules", "t/socle-runner", default=True)
        make_module(root / "modules", "t/optionnel", default=False)
        make_module(root / "modules", "t/socle-dep", default=True,
                    settings=("git-base",))
        self.root = root

    def tearDown(self):
        self._tmp.cleanup()

    def snap(self):
        return load_snapshot(str(self.config_dir), self.root / "modules")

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

    def test_dependance_settings_ignoree(self):
        """depends.settings ne pendent ni ne bloquent rien dans le socle.

        Les fragments de settings vivent dans l'outillage complémentaire :
        un module qui en déclare (ex. zereight/mcp-gitlab → git-base)
        s'active normalement, sans cascade et sans « en attente ».
        """
        payload = asset_cli.cmd_enable(
            self.args("t/socle-dep", type="module"), self.snap())
        self.assertIn("t/socle-dep", payload["active"]["module"])
        self.assertEqual(payload.get("pending", {"module": {}}),
                         {"module": {}})

    def test_ricochet_module_socle_refuse(self):
        """Le garde-fou vaut pour les ricochets module -> module.

        Un --cascade qui emporterait un module de socle reste refusé
        (les runners sont indispensables).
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
        (root / "modules").mkdir()
        make_module(root / "modules", "t/commits", default=True)
        self.root = root

    def tearDown(self):
        if self._old_no_color is None:
            del os.environ["NO_COLOR"]
        else:
            os.environ["NO_COLOR"] = self._old_no_color
        self._tmp.cleanup()

    def snap(self):
        return load_snapshot(None, self.root / "modules")

    def test_list_sans_projet(self):
        payload = asset_cli.cmd_list(
            argparse.Namespace(json=False, type="module", names=[]), self.snap())
        self.assertEqual(payload["rows"][0]["state"], "disponible")
        self.assertIn("(pas de projet", payload["lines"][-1])

    def test_active_sans_projet_donne_le_catalogue(self):
        payload = asset_cli.cmd_active(
            argparse.Namespace(json=False, type="module", names=[]), self.snap())
        self.assertEqual(payload["lines"], ["t/commits"])


if __name__ == "__main__":
    unittest.main()
