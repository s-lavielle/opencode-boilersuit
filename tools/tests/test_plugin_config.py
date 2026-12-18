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
from unittest import mock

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


class EntriesTest(PluginDirCase):
    """Le vocabulaire d'affichage de session-info voyage dans la config.

    Pourquoi : le plugin `session-info` est agnostique — sections et
    libellés viennent des options de l'instance. Si l'entrée perd ses
    options, le volet retombe sur des clés brutes sans que rien ne
    l'annonce : ces tests verrouillent le transport.
    """

    def test_session_info_porte_son_vocabulaire(self):
        self.make_plugin("session-info")
        self.make_plugin("profiles")
        self.assertEqual(pc.plugin_entries(), [
            "./plugins/profiles",
            {
                "package": "./plugins/session-info",
                "options": {
                    "sections": pc.SESSION_INFO_SECTIONS,
                    "labels": pc.SESSION_INFO_LABELS,
                },
            },
        ])

    def test_chaque_section_a_son_libelle(self):
        self.assertEqual(
            set(pc.SESSION_INFO_SECTIONS), set(pc.SESSION_INFO_LABELS)
        )

    def test_autres_ferme_le_vocabulaire(self):
        """Les sections prioritaires d'abord, « Autres » en bout de volet.

        Pourquoi : la répartition prioritaire/secondaire du volet
        (règle `info-session.md`) tient à l'ordre des sections — le
        premier niveau reste l'état structuré (session, git, ticket,
        blocage) et `autres` reçoit tout le journal. Une section
        glissée après `autres`, ou un fourre-tout remonté devant les
        sections prioritaires, casserait cette lecture.
        """
        self.assertEqual(pc.SESSION_INFO_SECTIONS[-1], "autres")
        self.assertEqual(
            pc.SESSION_INFO_SECTIONS[:-1],
            ["session", "git", "ticket", "blocage"],
        )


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
        # Un fichier de code ajouté à la main disparaît à la recopie
        # (les artefacts générés, eux, sont préservés — test dédié).
        (config_dir / "plugins" / "profiles" / "vieux.ts").write_text("{}")
        (plugin / "nouveau.ts").write_text("x")
        pc.install(config_dir)
        self.assertFalse((config_dir / "plugins" / "profiles" / "vieux.ts").exists())
        self.assertTrue((config_dir / "plugins" / "profiles" / "nouveau.ts").is_file())

    def test_donnees_generees_preservees(self):
        # Les artefacts de génération (data.json, data/) survivent à la
        # copie propre : `asset generate` ne doit pas effacer les données
        # de `profile generate` (constaté en test de bout en bout).
        plugin = self.make_plugin("profiles")
        config_dir = self.root / "config"
        config_dir.mkdir()
        pc.install(config_dir)
        dest = config_dir / "plugins" / "profiles"
        (dest / "data.json").write_text("{}")
        (dest / "data" / "rules").mkdir(parents=True)
        (dest / "data" / "rules" / "r.md").write_text("x")
        (plugin / "nouveau.ts").write_text("y")
        pc.install(config_dir)
        self.assertTrue((dest / "data.json").is_file())
        self.assertTrue((dest / "data" / "rules" / "r.md").is_file())
        self.assertTrue((dest / "nouveau.ts").is_file())

    def test_repertoires_inconnus_purges(self):
        # La V2 auto-découvre <config-dir>/plugins/ : un orphelin (ex.
        # l'ancien `ticket-question` laissé par un renommage) y reste
        # chargé et se bat avec le plugin courant — constat 2026-12-15,
        # titres de session ré-écrasés. La synchro le purge et le signale.
        self.make_plugin("profiles")
        config_dir = self.root / "config"
        (config_dir / "plugins" / "perso").mkdir(parents=True)
        (config_dir / "plugins" / "perso" / "index.js").write_text("x")
        pc.install(config_dir)
        self.assertFalse((config_dir / "plugins" / "perso").exists())
        self.assertTrue((config_dir / "plugins" / "profiles").is_dir())

    def test_purge_signalee(self):
        self.make_plugin("profiles")
        config_dir = self.root / "config"
        (config_dir / "plugins" / "perso").mkdir(parents=True)
        with mock.patch.object(pc, "info") as info:
            pc.install(config_dir)
        info.assert_called_once()
        self.assertIn("perso", info.call_args[0][0])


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
        mod = self.root / "modules" / "t" / "plug"
        (mod / "plugin" / "plugin-exemple").mkdir(parents=True)
        (mod / "module.yaml").write_text(
            "id: t/plug\ndescription: d\nplugins:\n  - plugin/plugin-exemple\n")
        (mod / "mcp.jsonc").write_text('{"test": {"type": "local", "command": ["true"]}}')
        text = self.generate(mc.load_modules(self.root / "modules"), ["t/plug"])
        i_core = text.index("./plugins/profiles")
        i_mod = text.index("./modules/t/plug/plugin/plugin-exemple")
        self.assertLess(i_core, i_mod)

    def test_idempotent(self):
        self.make_plugin("profiles")
        self.generate()
        text = self.generate()
        self.assertEqual(text.count('"plugins"'), 1)
        self.assertEqual(text.count("./plugins/profiles"), 1)


if __name__ == "__main__":
    unittest.main()
