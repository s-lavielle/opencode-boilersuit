#!/usr/bin/env python3
"""Non-régression : `sync` initialise le template AVANT de générer.

Constaté le 2026-12-18 sur un test réel : au premier `start` d'une
instance neuve, `sync` tournait **avant** la copie du template —
`generate` trouvait « instance non initialisée : rien à régénérer » et
sautait la génération ; le template copié ensuite gardait sa région
`mcp` **vide**, et le serveur démarrait sans aucun MCP (« No MCP servers
configured », que le diagnostic lisait comme une config non chargée).
Un second sync/start corrigeait — d'où la fausse piste.

Lancement :
    python3 -m unittest discover -s tools -p 'test_*.py'
"""

import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import instance.envfile as envfile_mod  # noqa: E402
import instance.identity as identity  # noqa: E402
import instance.ports as ports_mod  # noqa: E402
from cli.commands.sync import sync_common_config  # noqa: E402


class SyncInitTest(unittest.TestCase):
    """Premier sync d'une instance neuve : régions générées, pas vides."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.addCleanup(setattr, identity, "HOME_BASE", identity.HOME_BASE)
        self.addCleanup(setattr, identity, "ENV_DIR", identity.ENV_DIR)
        self.addCleanup(setattr, envfile_mod, "ENV_DIR", envfile_mod.ENV_DIR)
        self.addCleanup(setattr, envfile_mod, "HOME_BASE", envfile_mod.HOME_BASE)
        self.addCleanup(setattr, ports_mod, "PORTS_FILE", ports_mod.PORTS_FILE)
        base = Path(self._tmp.name)
        identity.HOME_BASE = base / "homes"
        identity.ENV_DIR = base / "env.d"
        envfile_mod.HOME_BASE = base / "homes"
        envfile_mod.ENV_DIR = base / "env.d"
        ports_mod.PORTS_FILE = base / "homes" / ".ports"
        self.project = base / "projet"
        self.project.mkdir()

    def test_premier_sync_genere_les_regions(self):
        inst = envfile_mod.write_env(self.project)
        sync_common_config(inst)

        cfg = inst.config_dir / "opencode.jsonc"
        self.assertTrue(cfg.is_file(), "le template doit être initialisé")
        text = cfg.read_text()
        # La région `mcp` est remplie avec les modules de socle : sans
        # cela, le serveur démarre « No MCP servers configured ».
        self.assertIn('"boilersuit/project-runner"', text)
        self.assertIn('"boilersuit/host-runner"', text)
        self.assertNotIn('"servers": {}', text)

    def test_sync_ulterieur_ne_reinitialise_pas(self):
        # Idempotence : un second sync ne réécrit pas le template au
        # détriment des réglages locaux de l'instance.
        inst = envfile_mod.write_env(self.project)
        sync_common_config(inst)
        cfg = inst.config_dir / "opencode.jsonc"
        before = cfg.read_text()
        sync_common_config(inst)
        self.assertEqual(cfg.read_text(), before)


if __name__ == "__main__":
    unittest.main()
