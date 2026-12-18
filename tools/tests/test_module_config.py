#!/usr/bin/env python3
"""Tests unaires de la famille module (catalogue, rendu, génération).

Lancement :
    python3 -m unittest discover -s tools -p 'test_*.py'
ou
    python3 tools/tests/test_module_config.py
"""

import argparse
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import module_config as mc  # noqa: E402
from common import render  # noqa: E402
from assets import cli as asset_cli  # noqa: E402
from deps.apply import load_snapshot  # noqa: E402
from module_config.regions import BEGIN_MCP, LEGACY_BEGINS, region_begin  # noqa: E402

MODULE_ALPHA = """\
id: t/alpha
description: Module alpha de test
image: image/install.sh
compose: compose.yaml
requires:
  env:
    - ALPHA_TOKEN
"""

MODULE_SOCLE = """\
id: t/gamma
description: Module de socle de test
default: true
"""

MODULE_BETA = """\
id: t/beta
description: Module beta de test
"""


def fake_module(install=None, compose=None, env=(), files=(), bins=()):
    """Module factice : post_action ne lit que ces attributs."""
    return types.SimpleNamespace(
        install_file=install,
        compose_file=compose,
        requires_env=list(env),
        requires_files=list(files),
        requires_bins=list(bins),
    )


class RenderTableTest(unittest.TestCase):
    def test_alignement_et_separateur(self):
        rows = [["aa", "b"], ["ccc", "dd"]]
        self.assertEqual(
            render.render_table(["X", "Y"], rows, color=False, width=40),
            ["X    Y", "---  --", "aa   b", "ccc  dd"],
        )

    def test_couleurs_seulement_si_demandees(self):
        rows = [[("ok", "vert"), "x"]]
        colorise = render.render_table(["A", "B"], rows, color=True, width=40)[2]
        neutre = render.render_table(["A", "B"], rows, color=False, width=40)[2]
        self.assertIn(render.COLORS["vert"], colorise)
        self.assertIn(render.RESET, colorise)
        self.assertNotIn("\x1b", neutre)

    def test_sans_lignes(self):
        self.assertEqual(
            render.render_table(["A", "B"], [], color=False, width=40),
            ["A  B", "-  -"],
        )

    def test_repli_aligne_sous_la_colonne(self):
        """Anti-régression « retours de ligne intempestifs ».

        `profile list` produisait des lignes de ~490 caractères que le
        terminal repliait en fragments décalés, illisibles. Le repli est
        maintenant maîtrisé : la cellule trop large repart sur les lignes
        suivantes, alignée sous sa colonne, et la ligne reste droite.
        """
        rows = [["alpha", "un deux trois quatre cinq six sept"]]
        self.assertEqual(
            render.render_table(["NOM", "CHARGE"], rows, color=False, width=30),
            [
                "NOM    CHARGE",
                "-----  -----------------------",
                "alpha  un deux trois quatre",
                "       cinq six sept",
            ],
        )

    def test_largeur_totale_toujours_respectee(self):
        rows = [["x" * 80, "mot " * 40, "court"]]
        lines = render.render_table(["A", "B", "C"], rows, color=False, width=60)
        self.assertTrue(all(len(line) <= 60 for line in lines), lines)

    def test_couleur_sur_chaque_ligne_de_repli(self):
        rows = [[("mot mot mot mot mot", "vert"), "x"]]
        lines = render.render_table(["A", "B"], rows, color=True, width=20)
        replis = [line for line in lines[2:] if "\x1b" in line]
        self.assertGreater(len(replis), 1)
        for line in replis:
            self.assertIn(render.COLORS["vert"], line)
            self.assertIn(render.RESET, line)


class RenderBlocksTest(unittest.TestCase):
    def test_bloc_par_enregistrement(self):
        rows = [["alpha", "b", "x y z"]]
        self.assertEqual(
            render.render_blocks(["NOM", "ÉTAT", "SUITE"], rows, color=False, width=30),
            ["alpha", "  ÉTAT : b", "  SUITE : x y z"],
        )

    def test_valeur_repliee_avec_retrait(self):
        rows = [["alpha", "aaaa bbbb cccc dddd"]]
        self.assertEqual(
            render.render_blocks(["NOM", "SUITE"], rows, color=False, width=20),
            ["alpha", "  SUITE : aaaa bbbb", "          cccc dddd"],
        )


class RenderListingTest(unittest.TestCase):
    def test_tableau_quand_les_mots_tiennent(self):
        lines = render.render_listing(["NOM", "V"], [["alpha", "b"]],
                                      color=False, width=40)
        self.assertEqual(lines[-1], "alpha  b")

    def test_blocs_quand_les_mots_ne_tiennent_plus(self):
        """Anti-régression du repli vertical.

        Quand les mots entiers ne tiennent plus dans la grille (terminal
        étroit), la table devient illisible : mots coupés, colonnes de
        deux lettres. Le repli vertical garde toute l'information dans un
        bloc par enregistrement, lisible à toute largeur — jamais le
        terminal qui reprend la main.
        """
        rows = [["preparation-projet", "optionnel"]]
        self.assertEqual(
            render.render_listing(["NOM", "TYPE"], rows, color=False, width=20),
            ["preparation-projet", "  TYPE : optionnel"],
        )


class PostActionTest(unittest.TestCase):
    def test_image_seule(self):
        mod = fake_module(install=Path("install.sh"))
        self.assertEqual(mc.post_action(mod), "rebuild image, restart")

    def test_compose_seule(self):
        mod = fake_module(compose=Path("compose.yaml"))
        self.assertEqual(mc.post_action(mod), "restart")

    def test_requires_seul(self):
        self.assertEqual(mc.post_action(fake_module(env=["TOKEN"])), "prérequis")
        self.assertEqual(mc.post_action(fake_module(files=["~/.x"])), "prérequis")

    def test_binaires_couverts_par_le_build(self):
        # Les binaires déclarés sont installés dans l'image (install.sh) :
        # pas d'action utilisateur en plus du rebuild.
        self.assertEqual(mc.post_action(fake_module(bins=["x"])), "—")

    def test_rien(self):
        self.assertEqual(mc.post_action(fake_module()), "—")

    def test_ensemble_deduplique(self):
        mod = fake_module(install=Path("install.sh"), compose=Path("compose.yaml"),
                          env=["TOKEN"])
        self.assertEqual(mc.post_action(mod), "rebuild image, restart, prérequis")


class CmdListTest(unittest.TestCase):
    """`asset list --type module` sur une instance temporaire."""

    def setUp(self):
        # Les rendus doivent être déterministes : jamais de codes ANSI.
        self._old_no_color = os.environ.get("NO_COLOR")
        os.environ["NO_COLOR"] = "1"
        self._tmp = tempfile.TemporaryDirectory()
        root = Path(self._tmp.name)
        self.root = root
        self.modules_dir = root / "modules"
        self.config_dir = root / "config"
        self.modules_dir.mkdir()
        self.config_dir.mkdir()
        for family in ("rules", "skills", "settings"):
            (root / family).mkdir()

        alpha = self.modules_dir / "t" / "alpha"
        (alpha / "image").mkdir(parents=True)
        (alpha / "module.yaml").write_text(MODULE_ALPHA)
        (alpha / "image" / "install.sh").write_text("#!/bin/sh\n")
        (alpha / "compose.yaml").write_text("services: {}\n")

        beta = self.modules_dir / "t" / "beta"
        beta.mkdir(parents=True)
        (beta / "module.yaml").write_text(MODULE_BETA)

    def tearDown(self):
        if self._old_no_color is None:
            del os.environ["NO_COLOR"]
        else:
            os.environ["NO_COLOR"] = self._old_no_color
        self._tmp.cleanup()

    def list_args(self, with_config=True):
        return argparse.Namespace(
            config_dir=str(self.config_dir) if with_config else None,
            json=False,
            type="module",
            names=[],
        )

    def snap(self, with_config=True):
        return load_snapshot(
            self.list_args(with_config).config_dir,
            self.modules_dir,
            self.root / "skills", self.root / "rules", self.root / "settings")

    def test_tableau_avec_projet(self):
        mc.write_manifest(self.config_dir, mc.load_modules(self.modules_dir), {"t/alpha"})
        payload = asset_cli.cmd_list(self.list_args(), self.snap())
        lines = payload["lines"]
        self.assertEqual(
            lines[0].split(),
            ["ASSET", "TYPE", "SOURCE", "ÉTAT", "NATURE", "DÉPEND", "DE",
             "NOTES", "DESCRIPTION"])
        self.assertTrue(set(lines[1]) <= {"-", " "})
        self.assertIn("alpha", lines[2])
        self.assertIn("actif", lines[2])
        self.assertIn("rebuild image, restart, prérequis", lines[2])
        self.assertIn("beta", lines[3])
        self.assertIn("inactif", lines[3])
        self.assertEqual(lines[-1], "Modules actifs : t/alpha")
        self.assertNotIn("\x1b", "\n".join(lines))

    def test_sans_projet(self):
        payload = asset_cli.cmd_list(self.list_args(with_config=False),
                                     self.snap(with_config=False))
        self.assertEqual({r["state"] for r in payload["rows"]}, {"disponible"})
        self.assertEqual(payload["lines"][-1],
                         "(pas de projet : ajouter <projet> pour voir l'état d'activation)")

    def test_etat_infere(self):
        # Pas de manifeste : l'état est inféré du opencode.jsonc (absent ici).
        payload = asset_cli.cmd_list(self.list_args(), self.snap())
        self.assertEqual(payload["active"], {"module": []})
        self.assertEqual(payload["explicit"], {"module": False})
        self.assertIn("[état inféré du opencode.jsonc]", payload["lines"][-1])

    def test_payload_json_structure(self):
        mc.write_manifest(self.config_dir, mc.load_modules(self.modules_dir), {"t/alpha"})
        payload = asset_cli.cmd_list(self.list_args(), self.snap())
        self.assertEqual(sorted(payload), ["active", "explicit", "lines", "rows"])
        self.assertEqual(payload["rows"][0],
                         {"name": "t/alpha", "kind": "module", "source": "generique",
                          "state": "actif", "nature": "optionnel",
                          "depends": {"modules": [], "skills": [], "rules": [],
                                      "settings": []},
                          "notes": "rebuild image, restart, prérequis",
                          "description": "Module alpha de test"})
        self.assertEqual(payload["rows"][1],
                         {"name": "t/beta", "kind": "module", "source": "generique",
                          "state": "inactif", "nature": "optionnel",
                          "depends": {"modules": [], "skills": [], "rules": [],
                                      "settings": []},
                          "notes": "—",
                          "description": "Module beta de test"})

    def test_aucun_module(self):
        vide = self.root / "vide"
        vide.mkdir()
        payload = asset_cli.cmd_list(
            self.list_args(),
            load_snapshot(str(self.config_dir), vide, self.root / "skills",
                          self.root / "rules", self.root / "settings"))
        self.assertEqual(payload["lines"][0], "(aucun asset)")
        self.assertEqual(payload["rows"], [])


class ManifestSocleTest(unittest.TestCase):
    """Socle de modules : activé en permanence, désactivable sauf --force.

    Choix validé le 2026-11-23 (project-runner et host-runner au socle) :
    même sémantique que les règles — `(socle ∪ enabled) − disabled` — et
    migration de l'ancien manifeste plat `active:` (lu comme `enabled`).
    """

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        root = Path(self._tmp.name)
        self.config_dir = root / "config"
        self.config_dir.mkdir()
        self.modules_dir = root / "modules"
        self.modules_dir.mkdir()
        (self.modules_dir / "t" / "alpha").mkdir(parents=True)
        (self.modules_dir / "t" / "alpha" / "module.yaml").write_text(MODULE_ALPHA)
        (self.modules_dir / "t" / "gamma").mkdir(parents=True)
        (self.modules_dir / "t" / "gamma" / "module.yaml").write_text(MODULE_SOCLE)

    def tearDown(self):
        self._tmp.cleanup()

    def modules(self):
        return mc.load_modules(self.modules_dir)

    def test_socle_sans_manifeste(self):
        # L'inférence (opencode.jsonc absent) ne donne rien — le socle
        # rejoint quand même l'état : activé en permanence.
        self.assertEqual(mc.effective_active(self.config_dir, self.modules()),
                         ["t/gamma"])

    def test_socle_avec_manifeste(self):
        # L'état voulu contient toujours le socle (sauf `--force`) : écrire
        # l'état courant ne le retire pas. Écrire un état SANS le socle le
        # marque `disabled` (équivalent de `--force`) — voir le test suivant.
        mc.write_manifest(self.config_dir, self.modules(), {"t/alpha", "t/gamma"})
        self.assertEqual(mc.effective_active(self.config_dir, self.modules()),
                         ["t/alpha", "t/gamma"])

    def test_format_historique_active(self):
        # Migration : l'ancien manifeste plat `active:` est lu comme `enabled`.
        (self.config_dir / mc.MANIFEST).write_text(
            "# Modules actifs pour cette instance.\nactive:\n  - t/alpha\n")
        self.assertEqual(mc.effective_active(self.config_dir, self.modules()),
                         ["t/alpha", "t/gamma"])

    def test_force_disable_socle_stable(self):
        # Équivalent de `disable --force` : le socle retiré va dans
        # `disabled` et n'en revient pas aux écritures suivantes.
        mc.write_manifest(self.config_dir, self.modules(), {"t/alpha", "t/gamma"})
        mc.write_manifest(self.config_dir, self.modules(), {"t/alpha"})
        self.assertEqual(mc.effective_active(self.config_dir, self.modules()),
                         ["t/alpha"])
        _, disabled = mc.read_manifest(self.config_dir)
        self.assertEqual(disabled, ["t/gamma"])
        mc.write_manifest(self.config_dir, self.modules(), {"t/alpha"})
        self.assertEqual(mc.effective_active(self.config_dir, self.modules()),
                         ["t/alpha"])


class PluginsTest(unittest.TestCase):
    """Génération des entrées `plugins` et copie des plugins de modules."""

    MODULE_PLUG = """\
id: t/plug
description: Module avec plugin
plugins:
  - plugin/plugin-exemple
"""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        self.modules_dir = root / "modules"
        mod = self.modules_dir / "t" / "plug"
        (mod / "plugin" / "plugin-exemple").mkdir(parents=True)
        (mod / "module.yaml").write_text(self.MODULE_PLUG)
        (mod / "mcp.jsonc").write_text('{"test": {"type": "local", "command": ["true"]}}')
        (mod / "plugin" / "plugin-exemple" / "index.js").write_text("export default {}")
        self.config_dir = root / "config"
        self.config_dir.mkdir()
        (self.config_dir / "opencode.jsonc").write_text(
            '{\n  "instructions": [],\n  "mcp": { "servers": {} }\n}\n'
        )
        # Isoler les plugins cœur du dépôt : ces tests ne visent que les
        # plugins de modules (le comportement cœur est dans test_plugin_config).
        import plugin_config

        self._real_plugins_dir = plugin_config.PLUGINS_DIR
        plugin_config.PLUGINS_DIR = root / "plugins-vide"
        self.addCleanup(setattr, plugin_config, "PLUGINS_DIR", self._real_plugins_dir)

    def test_plugins_targets(self):
        mod = mc.load_modules(self.modules_dir)["t/plug"]
        self.assertEqual(mc.plugins_targets(mod), ["./modules/t/plug/plugin/plugin-exemple"])

    def test_generate_insere_plugins(self):
        mod = mc.load_modules(self.modules_dir)
        mc.generate(self.config_dir, mod, ["t/plug"])
        text = (self.config_dir / "opencode.jsonc").read_text()
        self.assertIn('"plugins"', text)
        self.assertIn("./modules/t/plug/plugin/plugin-exemple", text)
        self.assertIn('"mcp"', text)

    def test_generate_sans_plugin(self):
        text = mc.ensure_mcp_region('{"mcp": {"servers": {}}}', {"a": {}})
        self.assertNotIn('"plugins"', text)

    def test_sync_rules_copie_plugin(self):
        mod = mc.load_modules(self.modules_dir)
        mc.sync_rules(self.config_dir, mod, ["t/plug"])
        copied = self.config_dir / "modules" / "t" / "plug" / "plugin" / "plugin-exemple" / "index.js"
        self.assertTrue(copied.is_file())

    def test_sync_rules_retire_plugin_module_inactif(self):
        mod = mc.load_modules(self.modules_dir)
        mc.sync_rules(self.config_dir, mod, ["t/plug"])
        mc.sync_rules(self.config_dir, mod, [])
        self.assertFalse((self.config_dir / "modules" / "t" / "plug").exists())

    def test_generate_est_idempotent(self):
        mod = mc.load_modules(self.modules_dir)
        mc.generate(self.config_dir, mod, ["t/plug"])
        mc.generate(self.config_dir, mod, ["t/plug"])
        text = (self.config_dir / "opencode.jsonc").read_text()
        self.assertEqual(text.count('"plugins"'), 1)
        self.assertEqual(text.count("plugin-exemple"), 1)


class SyncOrphelinsTest(unittest.TestCase):
    """Copies orphelines de modules : retirées à la synchro.

    Non-régression (migration de la topologie modules/, 2026-12-18) :
    les anciens répertoires plats (`modules/gitlab/`…) restaient dans la
    config de l'instance après le renommage — inertes (les entrées
    `instructions` sont régénérées) mais trompeurs pour qui lit la
    config. Voir `sync_rules._prune_orphans`.
    """

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        self.modules_dir = root / "modules"
        mod = self.modules_dir / "t" / "plug"
        (mod / "rules").mkdir(parents=True)
        (mod / "module.yaml").write_text("id: t/plug\nrules:\n  - rules/usage.md\n")
        (mod / "rules" / "usage.md").write_text("# usage\n")
        self.config_dir = root / "config"
        self.config_dir.mkdir()

    def test_orphelins_retires_actif_conserve(self):
        base = self.config_dir / "modules"
        # Reste de l'ancienne topologie à plat, module retiré du
        # catalogue, répertoire d'auteur devenu vide.
        (base / "gitlab" / "rules").mkdir(parents=True)
        (base / "t" / "old").mkdir(parents=True)
        (base / "vide").mkdir(parents=True)
        mods = mc.load_modules(self.modules_dir)
        mc.sync_rules(self.config_dir, mods, ["t/plug"])
        self.assertTrue((base / "t" / "plug" / "rules" / "usage.md").is_file())
        self.assertFalse((base / "gitlab").exists())
        self.assertFalse((base / "t" / "old").exists())
        self.assertFalse((base / "vide").exists())


class ModuleNommageTest(unittest.TestCase):
    """Nommage auteur/bibliotheque : nom = chemin, `id:` doit le suivre.

    Non-régression (refonte de la topologie, 2026-12-18) : un `id:` qui
    diverge du chemin du répertoire laissait deux identités pour un même
    module (manifestes et chemins d'instance d'un côté, métadonnées de
    l'autre). La découverte est en profondeur 2 — un module à plat n'est
    plus du tout découvert.
    """

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.modules_dir = Path(self.tmp.name) / "modules"

    def _write(self, rel: str, meta: str) -> Path:
        d = self.modules_dir / rel
        d.mkdir(parents=True)
        (d / "module.yaml").write_text(meta)
        return d

    def test_nom_est_le_chemin_auteur_bibliotheque(self):
        self._write("zereight/mcp-gitlab", "id: zereight/mcp-gitlab\n")
        mods = mc.load_modules(self.modules_dir)
        self.assertEqual(list(mods), ["zereight/mcp-gitlab"])

    def test_id_divergent_refuse(self):
        self._write("zereight/mcp-gitlab", "id: gitlab\n")
        with self.assertRaises(ValueError) as ctx:
            mc.load_modules(self.modules_dir)
        self.assertIn("auteur/bibliotheque", str(ctx.exception))

    def test_module_a_plat_non_decouvert(self):
        self._write("gitlab", "id: gitlab\n")
        self.assertEqual(mc.load_modules(self.modules_dir), {})


class RegionBeginTest(unittest.TestCase):
    """Reconnaissance des marqueurs de région à la lecture.

    Non-régression (renommage de la commande en `boilersuit`, 2026-11-19) :
    les opencode.jsonc d'instances existantes portent les marqueurs des
    générations précédentes (`opencode-project-py asset`,
    `opencode-project module|rule`) ; sans leur reconnaissance, la
    resynchronisation dupliquerait les régions au lieu de les remplacer.
    """

    def test_marqueur_actuel_reconnu(self):
        self.assertEqual(region_begin(BEGIN_MCP + "\n", BEGIN_MCP), BEGIN_MCP)

    def test_toutes_les_generations_historiques_reconnues(self):
        for current, legacies in LEGACY_BEGINS.items():
            for legacy in legacies:
                with self.subTest(legacy=legacy):
                    self.assertEqual(region_begin(legacy + "\n", current),
                                     legacy)

    def test_marqueur_absent(self):
        self.assertIsNone(region_begin("texte sans marqueur", BEGIN_MCP))


if __name__ == "__main__":
    unittest.main()
