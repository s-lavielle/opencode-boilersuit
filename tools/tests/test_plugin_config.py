#!/usr/bin/env python3
"""Tests unaires de tools/plugin_config/ (plugins cœur du dépôt).

Lancement :
    python3 -m unittest discover -s tools -p 'test_*.py'
ou
    python3 tools/tests/test_plugin_config.py
"""

import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import module_config as mc  # noqa: E402
import plugin_config as pc  # noqa: E402


class PluginDirCase(unittest.TestCase):
    """Isole PLUGINS_DIR sur un répertoire temporaire (hermétisme)."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.plugins_dir = self.root / "plugins"
        self.plugins_dir.mkdir()
        self._real = pc.PLUGINS_DIR
        pc.PLUGINS_DIR = self.plugins_dir
        self.addCleanup(self.restore)

    def restore(self):
        pc.PLUGINS_DIR = self._real

    def make_plugin(self, name: str) -> Path:
        d = self.plugins_dir / name
        d.mkdir(parents=True)
        (d / "index.ts").write_text("export default {}\n")
        return d


class NamesTest(PluginDirCase):
    def test_tri_alpha(self):
        self.make_plugin("beta")
        self.make_plugin("alpha")
        self.assertEqual(pc.core_plugin_names(), ["alpha", "beta"])

    def test_repertoire_vide_ou_absent(self):
        self.assertEqual(pc.core_plugin_names(), [])
        self.assertEqual(pc.core_plugin_names(self.root / "inexistant"), [])

    def test_fichiers_ignores(self):
        (self.plugins_dir / "pas-un-plugin").write_text("x")
        self.assertEqual(pc.core_plugin_names(), [])


class TargetsTest(PluginDirCase):
    def test_chemins_relatifs_au_config_dir(self):
        self.make_plugin("profiles")
        self.assertEqual(pc.targets(), ["./plugins/profiles"])


class InstallTest(PluginDirCase):
    def test_copie(self):
        self.make_plugin("profiles")
        config_dir = self.root / "config"
        config_dir.mkdir()
        self.assertEqual(pc.install(config_dir), ["profiles"])
        self.assertTrue((config_dir / "plugins" / "profiles" / "index.ts").is_file())

    def test_copie_propre(self):
        plugin = self.make_plugin("profiles")
        config_dir = self.root / "config"
        config_dir.mkdir()
        pc.install(config_dir)
        # Un fichier ajouté au plugin installé disparaît à la recopie.
        (config_dir / "plugins" / "profiles" / "data.json").write_text("{}")
        (plugin / "nouveau.ts").write_text("x")
        pc.install(config_dir)
        self.assertFalse((config_dir / "plugins" / "profiles" / "data.json").exists())
        self.assertTrue((config_dir / "plugins" / "profiles" / "nouveau.ts").is_file())

    def test_repertoires_inconnus_preserves(self):
        self.make_plugin("profiles")
        config_dir = self.root / "config"
        (config_dir / "plugins" / "perso").mkdir(parents=True)
        pc.install(config_dir)
        self.assertTrue((config_dir / "plugins" / "perso").is_dir())


class RegionTest(PluginDirCase):
    """Le tableau `plugins` du opencode.jsonc porte les plugins cœur."""

    def setUp(self):
        super().setUp()
        self.config_dir = self.root / "config"
        self.config_dir.mkdir()
        (self.config_dir / "opencode.jsonc").write_text(
            '{\n  "instructions": [],\n  "mcp": { "servers": {} }\n}\n'
        )

    def generate(self, modules=None, active=()):
        mc.generate(self.config_dir, modules or {}, list(active))
        return (self.config_dir / "opencode.jsonc").read_text()

    def test_plugin_coeur_inscrit(self):
        self.make_plugin("profiles")
        text = self.generate()
        self.assertIn('"plugins"', text)
        self.assertIn("./plugins/profiles", text)

    def test_sans_plugin_coeur_pas_de_cle(self):
        self.assertNotIn('"plugins"', self.generate())

    def test_coeur_puis_plugins_de_modules(self):
        self.make_plugin("profiles")
        mod = self.root / "modules" / "plug"
        (mod / "plugin" / "ticket-question").mkdir(parents=True)
        (mod / "module.yaml").write_text(
            "id: plug\ndescription: d\nplugins:\n  - plugin/ticket-question\n")
        (mod / "mcp.jsonc").write_text('{"test": {"type": "local", "command": ["true"]}}')
        text = self.generate(mc.load_modules(self.root / "modules"), ["plug"])
        i_core = text.index("./plugins/profiles")
        i_mod = text.index("./modules/plug/plugin/ticket-question")
        self.assertLess(i_core, i_mod)

    def test_idempotent(self):
        self.make_plugin("profiles")
        self.generate()
        text = self.generate()
        self.assertEqual(text.count('"plugins"'), 1)
        self.assertEqual(text.count("./plugins/profiles"), 1)


if __name__ == "__main__":
    unittest.main()
