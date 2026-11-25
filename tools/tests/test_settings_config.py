#!/usr/bin/env python3
"""Tests de la CLI `context` et de la cohérence du catalogue de fragments.

Lancement :
    python3 -m unittest discover -s tools -p 'test_*.py'
ou
    python3 tools/tests/test_settings_config.py
"""

import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from common.paths import MODULES_DIR  # noqa: E402
from assets.cli import main as asset_main  # noqa: E402
from deps.apply import apply_enable, load_snapshot  # noqa: E402
from project_settings import assembly, catalog  # noqa: E402
from project_settings.state import read_manifest, write_manifest  # noqa: E402
from tests.test_settings_fragments import make_fragment  # noqa: E402


def make_context_fragment(root: Path, name: str, schema: dict,
                          depends=(), default=False) -> None:
    """Fragment avec fragment.yaml (depends.settings, socle)."""
    meta = [f"id: {name}", f"description: Fragment {name}",
            "default: %s" % ("true" if default else "false")]
    if depends:
        meta.append("depends:")
        meta.append("  settings:")
        meta += [f"    - {d}" for d in depends]
    make_fragment(root, name, schema, "\n".join(meta) + "\n")


class CheckFragmentsTest(unittest.TestCase):
    """check_fragments : cohérence du catalogue."""

    def test_catalogue_reel_coherent(self):
        self.assertEqual(assembly.check_fragments(catalog.load_fragments()), [])

    def test_dependance_inconnue(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            make_context_fragment(root, "a", {}, depends=("ghost",))
            problems = assembly.check_fragments(catalog.load_fragments(root))
        self.assertTrue(any("inconnue" in p for p in problems), problems)

    def test_extension_orpheline(self):
        """Une extension sans dépendance qui porte sa section est signalée."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            make_context_fragment(root, "a", {
                "properties": {"people": {"items": {
                    "properties": {"gitlab_username": {}}}}}})
            problems = assembly.check_fragments(catalog.load_fragments(root))
        self.assertTrue(any("people" in p for p in problems), problems)

    def test_chemin_x_inconnu(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            make_context_fragment(root, "a", {"x-required": ["section.absente"]})
            problems = assembly.check_fragments(catalog.load_fragments(root))
        self.assertTrue(any("section.absente" in p for p in problems), problems)

    def test_cycle(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            make_context_fragment(root, "a", {}, depends=("b",))
            make_context_fragment(root, "b", {}, depends=("a",))
            problems = assembly.check_fragments(catalog.load_fragments(root))
        self.assertTrue(any("cycle" in p for p in problems), problems)


class CmdTest(unittest.TestCase):
    """Commandes enable/disable/generate/check sur une instance temporaire."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        base = Path(self._tmp.name)
        self.settings_dir = base / "settings"
        self.settings_dir.mkdir()
        make_context_fragment(self.settings_dir, "base",
                              {"properties": {"base": {"type": ["object", "null"]}}},
                              default=True)
        make_context_fragment(self.settings_dir, "extra",
                              {"properties": {"extra": {"type": ["object", "null"]}}},
                              depends=("base",))
        make_context_fragment(self.settings_dir, "top",
                              {"properties": {"top": {"type": ["object", "null"]}}},
                              depends=("extra",))
        self.config_dir = base / "config"
        self.config_dir.mkdir()
        (base / "skills").mkdir()
        (base / "rules").mkdir()
        # Manifeste explicite : socle seul actif (sinon : tous actifs).
        write_manifest(self.config_dir, [], [])

    def tearDown(self):
        self._tmp.cleanup()

    def run_cmd(self, *args, config_dir=True):
        base = Path(self._tmp.name)
        argv = [args[0], "--type", "settings",
                "--settings-dir", str(self.settings_dir),
                "--modules-dir", str(MODULES_DIR),
                # Catalogues voisins vides : isoler le test des vrais
                # skills/règles du dépôt.
                "--skills-dir", str(base / "skills"),
                "--rules-dir", str(base / "rules")]
        if config_dir:
            argv += ["--config-dir", str(self.config_dir)]
        argv += list(args[1:])
        out = io.StringIO()
        with redirect_stdout(out):
            code = asset_main(argv)
        return code, out.getvalue()

    def test_enable_ecrit_le_manifeste(self):
        self.run_cmd("enable", "extra")
        self.assertEqual(read_manifest(self.config_dir), (["extra"], []))

    def test_enable_sans_cascade_refuse_dependance_manquante(self):
        with self.assertRaises(SystemExit):
            self.run_cmd("enable", "top")
        self.assertEqual(read_manifest(self.config_dir), ([], []))

    def test_enable_cascade_tire_la_dependance(self):
        self.run_cmd("enable", "--cascade", "top")
        self.assertEqual(read_manifest(self.config_dir), (["extra", "top"], []))

    def test_disable_cascade_retire_les_dependants(self):
        self.run_cmd("enable", "--cascade", "top")
        with self.assertRaises(SystemExit):
            self.run_cmd("disable", "extra")
        self.run_cmd("disable", "--cascade", "extra")
        self.assertEqual(read_manifest(self.config_dir), ([], []))

    def test_generate_ecrit_le_schema(self):
        self.run_cmd("enable", "extra")
        self.run_cmd("generate")
        path = self.config_dir / "project-settings.schema.json"
        schema = json.loads(path.read_text())
        self.assertIn("type", schema["properties"]["base"])      # actif : validé
        self.assertIn("type", schema["properties"]["extra"])     # actif : validé
        self.assertEqual(schema["properties"]["top"], {})        # inactif : toléré

    def test_check_et_list(self):
        code, out = self.run_cmd("check", config_dir=False)
        self.assertEqual(code, 0)
        self.assertIn("OK fragment base", out)
        code, out = self.run_cmd("list")
        self.assertIn("extra", out)


class CascadeTest(unittest.TestCase):
    """Un asset qui déclare `depends.settings` tire ses fragments."""

    def test_skill_enable_tire_ses_fragments(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            settings_dir = base / "settings"
            settings_dir.mkdir()
            make_context_fragment(settings_dir, "git-base", {
                "properties": {"repository": {"type": ["object", "null"]}}})
            make_context_fragment(settings_dir, "git-tags", {
                "properties": {"tickets": {"type": ["object", "null"]}}},
                depends=("git-base",))
            skills_dir = base / "skills"
            skills_dir.mkdir()
            skill_dir = skills_dir / "outil"
            skill_dir.mkdir()
            (skill_dir / "SKILL.md").write_text(
                "---\nname: outil\ndescription: Outil de test\n---\n")
            (skill_dir / "skill.yaml").write_text(
                "id: outil\ndefault: false\ndepends:\n"
                "  settings:\n    - git-tags\n")
            rules_dir = base / "rules"
            rules_dir.mkdir()
            config_dir = base / "config"
            config_dir.mkdir()
            # État explicite : aucun fragment actif, sinon le défaut
            # « sans manifeste : tous actifs » masquerait le tirage.
            write_manifest(config_dir, [], [])

            snap = load_snapshot(config_dir, MODULES_DIR,
                                 [("generique", skills_dir)],
                                 [("generique", rules_dir)],
                                 [("generique", settings_dir)])
            report = apply_enable(snap, {("skill", "outil")}, cascade=True)
            self.assertEqual(report["new_wanted"]["settings"], {"git-base", "git-tags"})
            self.assertEqual(
                read_manifest(config_dir),
                (["git-base", "git-tags"], []))
