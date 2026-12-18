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


def make_module(root: Path, name: str, default=False, settings=()) -> None:
    """Module de test (module.yaml + mcp.jsonc minimal).

    Copie locale du helper de test_assets_cli : les deux fichiers
    s'importent mutuellement via leurs helpers, il ne faut pas de cycle.
    """
    dep = ""
    if settings:
        dep = "depends:\n  settings:\n" + "".join(f"    - {s}\n" for s in settings)
    d = root / name
    d.mkdir(parents=True)
    (d / "module.yaml").write_text(
        f"id: {name}\ndescription: Module {name}\n"
        f"default: {'true' if default else 'false'}\n{dep}", encoding="utf-8")
    (d / "mcp.jsonc").write_text(
        '{"srv": {"type": "local", "command": ["echo"]}}', encoding="utf-8")


def make_settings_fragment(root: Path, name: str, schema: dict,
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
            make_settings_fragment(root, "a", {}, depends=("ghost",))
            problems = assembly.check_fragments(catalog.load_fragments(root))
        self.assertTrue(any("inconnue" in p for p in problems), problems)

    def test_extension_orpheline(self):
        """Une extension sans dépendance qui porte sa section est signalée."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            make_settings_fragment(root, "a", {
                "properties": {"people": {"items": {
                    "properties": {"gitlab_username": {}}}}}})
            problems = assembly.check_fragments(catalog.load_fragments(root))
        self.assertTrue(any("people" in p for p in problems), problems)

    def test_chemin_x_inconnu(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            make_settings_fragment(root, "a", {"x-required": ["section.absente"]})
            problems = assembly.check_fragments(catalog.load_fragments(root))
        self.assertTrue(any("section.absente" in p for p in problems), problems)

    def test_cycle(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            make_settings_fragment(root, "a", {}, depends=("b",))
            make_settings_fragment(root, "b", {}, depends=("a",))
            problems = assembly.check_fragments(catalog.load_fragments(root))
        self.assertTrue(any("cycle" in p for p in problems), problems)


class CmdTest(unittest.TestCase):
    """Commandes enable/disable/generate/check sur une instance temporaire."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        base = Path(self._tmp.name)
        self.settings_dir = base / "settings"
        self.settings_dir.mkdir()
        make_settings_fragment(self.settings_dir, "base",
                              {"properties": {"base": {"type": ["object", "null"]}}},
                              default=True)
        make_settings_fragment(self.settings_dir, "extra",
                              {"properties": {"extra": {"type": ["object", "null"]}}},
                              depends=("base",))
        make_settings_fragment(self.settings_dir, "top",
                              {"properties": {"top": {"type": ["object", "null"]}}},
                              depends=("extra",))
        self.config_dir = base / "config"
        self.config_dir.mkdir()
        (base / "skills").mkdir()
        (base / "rules").mkdir()
        # Manifeste explicite : socle seul, le reste dérivé (sinon, sans
        # manifeste, l'état dérivé masquerait les écritures du manifeste).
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
        """Le manifeste porte le socle listé et l'ajout explicite."""
        self.run_cmd("enable", "extra")
        self.assertEqual(read_manifest(self.config_dir), (["base", "extra"], []))

    def test_enable_sans_cascade_tire_par_derivation(self):
        """Les dépendances `settings` ne bloquent jamais : elles dérivent.

        Pourquoi : un fragment est une dépendance de données, pas de
        fonctionnement — exiger `--cascade` imposait une incantation sans
        effet réel (la dérivation tire le fragment de toute façon).
        """
        self.run_cmd("enable", "top")
        self.assertEqual(read_manifest(self.config_dir), (["base", "top"], []))

    def test_enable_cascade_ne_fige_pas_les_derives(self):
        """--cascade tire les dépendances sans les écrire au manifeste.

        Seul l'ajout explicite est un écart ; les fragments tirés
        (extra, via top) suivent leur consommateur, pas le manifeste.
        """
        self.run_cmd("enable", "--cascade", "top")
        self.assertEqual(read_manifest(self.config_dir), (["base", "top"], []))

    def test_disable_derogation_meme_avec_consommateur(self):
        """Un fragment peut être retiré alors qu'un actif le tire encore.

        C'est la dérogation (cas refonte-stgs : gitlab tire git-base) :
        l'arête `settings` ne cascade jamais vers les consommateurs et ne
        bloque pas le retrait. Le manifeste garde le retrait explicite.
        """
        self.run_cmd("enable", "--cascade", "top")
        self.run_cmd("disable", "extra")  # plus de refus : top tire pourtant extra
        self.assertEqual(
            read_manifest(self.config_dir), (["base", "top"], ["extra"]))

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
        # Garde-fou dérivé : `top` n'a pas de consommateur ni de socle.
        self.assertIn("AVERTISSEMENT settings:top", out)
        code, out = self.run_cmd("list")
        self.assertIn("extra", out)


class CascadeTest(unittest.TestCase):
    """Un asset qui déclare `depends.settings` tire ses fragments."""

    def test_skill_enable_tire_ses_fragments(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            settings_dir = base / "settings"
            settings_dir.mkdir()
            make_settings_fragment(settings_dir, "git-base", {
                "properties": {"repository": {"type": ["object", "null"]}}})
            make_settings_fragment(settings_dir, "git-tags", {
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
            # Manifeste vierge : rendre visibles les écritures du manifeste
            # (sinon read_manifest rendrait None, sans manifeste).
            write_manifest(config_dir, [], [])

            snap = load_snapshot(config_dir, MODULES_DIR,
                                 [("generique", skills_dir)],
                                 [("generique", rules_dir)],
                                 [("generique", settings_dir)])
            report = apply_enable(snap, {("skill", "outil")}, cascade=True)
            # L'état effectif tire les fragments du skill...
            self.assertEqual(report["new_wanted"]["settings"],
                             {"git-base", "git-tags"})
            # ... mais le manifeste ne les fige pas : ils suivent le skill,
            # ils ne sont pas des choix de l'utilisateur.
            self.assertEqual(read_manifest(config_dir), ([], []))


class DerivationTest(unittest.TestCase):
    """Un fragment ne suit que ses consommateurs réellement actifs.

    Non-régression (refonte-stgs, 2026-11-23) : sans manifeste, l'ancienne
    politique « tous actifs » faisait exiger `repository.github.url` sur
    un projet dont le module github n'était pourtant pas actif. La
    dérivation ne demande que les données des outils actifs — et ne fige
    jamais les fragments tirés dans le manifeste.
    """

    def test_fragment_suit_son_module(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            settings_dir = base / "settings"
            settings_dir.mkdir()
            make_settings_fragment(settings_dir, "github-base", {
                "properties": {"repository": {"type": ["object", "null"]}}})
            modules_dir = base / "modules"
            modules_dir.mkdir()
            make_module(modules_dir, "t/github", default=False,
                        settings=("github-base",))
            skills_dir = base / "skills"
            skills_dir.mkdir()
            rules_dir = base / "rules"
            rules_dir.mkdir()
            config_dir = base / "config"
            config_dir.mkdir()
            # Pas de manifeste : cas des instances antérieures (legacy).

            snap = load_snapshot(config_dir, modules_dir,
                                 [("generique", skills_dir)],
                                 [("generique", rules_dir)],
                                 [("generique", settings_dir)])
            # Module inactif : github-base n'est ni actif ni exigé.
            self.assertNotIn("github-base", snap.wanted["settings"])

            # Activation du module : le fragment suit, sans être figé.
            report = apply_enable(snap, {("module", "t/github")}, cascade=True)
            self.assertIn("github-base", report["new_wanted"]["settings"])
            self.assertEqual(read_manifest(config_dir), ([], []))

            # Désactivation : le fragment repart avec lui.
            from deps.apply import apply_disable
            snap2 = load_snapshot(config_dir, modules_dir,
                                  [("generique", skills_dir)],
                                  [("generique", rules_dir)],
                                  [("generique", settings_dir)])
            report2 = apply_disable(snap2, {("module", "t/github")}, cascade=True)
            self.assertNotIn("github-base", report2["new_wanted"]["settings"])
