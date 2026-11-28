#!/usr/bin/env python3
"""Tests unaires de tools/rule_config/ (règles enfichables).

Lancement :
    python3 -m unittest discover -s tools -p 'test_*.py'
"""

import argparse
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import rule_config as rc  # noqa: E402
from assets import cli as asset_cli  # noqa: E402
from deps.apply import Snapshot  # noqa: E402
from module_config.agents_md import BEGIN as AGENTS_BEGIN  # noqa: E402
from module_config.agents_md import END as AGENTS_END  # noqa: E402

RULE_MD = """\
---
description: Règle de test
default: {default}
bundle: {bundle}
{depends}---
# {name}

Corps de la règle.
"""

OPENCODE_JSONC = """\
{
  "instructions": [
    "~/.config/opencode/rules/socle.md",
    "~/.config/opencode/rules/legacy.md",
    // BEGIN module-rules — généré par `opencode-project module` (ne pas éditer)
    // END module-rules
  ],
  // BEGIN modules — généré par `opencode-project module` (ne pas éditer)
  "mcp": {
    "servers": {}
  },
  // END modules
}
"""


def make_rule(root: Path, name: str, description="Règle de test",
              default=True, bundle=False, modules=(), skills=(), rules=(),
              settings=()):
    dep = ""
    if modules or skills or rules or settings:
        dep = "depends:\n"
        if modules:
            dep += "  modules:\n" + "".join(f"    - {m}\n" for m in modules)
        if skills:
            dep += "  skills:\n" + "".join(f"    - {s}\n" for s in skills)
        if rules:
            dep += "  rules:\n" + "".join(f"    - {r}\n" for r in rules)
        if settings:
            dep += "  settings:\n" + "".join(f"    - {c}\n" for c in settings)
    text = RULE_MD.format(name=name, default="true" if default else "false",
                          bundle="true" if bundle else "false",
                          depends=dep).replace("description: Règle de test",
                                               f'description: "{description}"')
    (root / f"{name}.md").write_text(text, encoding="utf-8")
    return root / f"{name}.md"


def make_snap(config_dir, rules, wanted=(), present=(), skills=(), modules=()):
    wanted_all = {"module": set(modules), "skill": set(skills),
                  "rule": set(wanted), "settings": set()}
    present_all = {"module": set(modules), "skill": set(skills),
                   "rule": set(present), "settings": set()}
    return Snapshot(config_dir, {}, {}, rules, {}, wanted_all, present_all)


class CatalogTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.rules_dir = Path(self._tmp.name) / "rules"
        self.rules_dir.mkdir()
        make_rule(self.rules_dir, "socle", description="De socle", default=True)
        make_rule(self.rules_dir, "opt", description="Optionnelle",
                  default=False, skills=("socle",))

    def tearDown(self):
        self._tmp.cleanup()

    def test_frontmatter(self):
        rules = rc.load_rules(self.rules_dir)
        self.assertEqual(rules["socle"].description, "De socle")
        self.assertTrue(rules["socle"].is_default)
        self.assertFalse(rules["opt"].is_default)
        self.assertEqual(rules["opt"].depends["skills"], ["socle"])
        self.assertEqual(rules["socle"].depends["rules"], [])

    def test_type(self):
        rules = rc.load_rules(self.rules_dir)
        self.assertEqual(rules["socle"].type, "socle")
        self.assertEqual(rules["opt"].type, "optionnel")

    def test_sans_frontmatter(self):
        (self.rules_dir / "nu.md").write_text("# nu\n", encoding="utf-8")
        rules = rc.load_rules(self.rules_dir)
        self.assertFalse(rules["nu"].is_default)
        self.assertEqual(rules["nu"].description, "")

    def test_strip_frontmatter(self):
        rules = rc.load_rules(self.rules_dir)
        text = rc.strip_frontmatter(rules["socle"].file.read_text())
        self.assertTrue(text.startswith("# socle"))
        self.assertNotIn("description:", text)
        self.assertEqual(rc.strip_frontmatter("sans frontmatter\n"),
                         "sans frontmatter\n")

    def test_dependance_vers_une_regle_autorisee(self):
        make_rule(self.rules_dir, "derivee", rules=("socle",))
        rules = rc.load_rules(self.rules_dir)
        self.assertEqual(rules["derivee"].depends["rules"], ["socle"])


class StateTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.config_dir = Path(self._tmp.name)
        self.rules_dir = Path(self._tmp.name) / "catalogue"
        self.rules_dir.mkdir()
        make_rule(self.rules_dir, "socle", default=True)
        make_rule(self.rules_dir, "autre", default=True)
        make_rule(self.rules_dir, "opt", default=False)
        self.rules = rc.load_rules(self.rules_dir)

    def tearDown(self):
        self._tmp.cleanup()

    def test_manifeste(self):
        rc.write_manifest(self.config_dir, ["opt"], ["autre"])
        self.assertEqual(rc.read_manifest(self.config_dir), (["opt"], ["autre"]))
        self.assertEqual(rc.effective_state(self.config_dir, self.rules),
                         {"socle", "opt"})

    def test_split_state(self):
        enabled, disabled = rc.split_state(self.rules, {"opt"})
        self.assertEqual(enabled, ["opt"])
        self.assertEqual(disabled, ["autre", "socle"])

    def test_sans_manifeste_socle_pur(self):
        self.assertEqual(rc.effective_state(self.config_dir, self.rules),
                         {"socle", "autre"})

    def test_sans_manifeste_inference_migration(self):
        dest = self.config_dir / "rules"
        dest.mkdir()
        (dest / "opt.md").write_text("x")
        self.assertEqual(rc.effective_state(self.config_dir, self.rules),
                         {"opt", "socle", "autre"})

    def test_sans_manifeste_socle_nouveau_atterrit(self):
        """Non-régression : le piège d'inférence figée du socle.

        Protège le cas constaté deux fois sur refonte-stgs : un socle
        ajouté au catalogue après la première synchro (ex. la règle
        `profils-session`, 2026-11-17) n'était jamais installé, car
        l'état sans manifeste s'inférait des seules copies présentes.
        Le socle doit toujours faire partie de l'état inféré.
        """
        dest = self.config_dir / "rules"
        dest.mkdir()
        (dest / "opt.md").write_text("x")  # règle hors socle déjà installée
        state = rc.effective_state(self.config_dir, self.rules)
        self.assertIn("socle", state)     # socle présent au catalogue
        self.assertIn("autre", state)     # deuxième socle, jamais installé
        self.assertIn("opt", state)       # l'existant est conservé


class SyncTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.config_dir = Path(self._tmp.name) / "config"
        self.rules_dir = Path(self._tmp.name) / "catalogue"
        self.config_dir.mkdir()
        self.rules_dir.mkdir()
        make_rule(self.rules_dir, "socle", default=True)
        make_rule(self.rules_dir, "opt", default=False, modules=("gitlab",))
        self.rules = rc.load_rules(self.rules_dir)
        self.dest = self.config_dir / "rules"

    def tearDown(self):
        self._tmp.cleanup()

    def test_copie_sans_frontmatter(self):
        result = rc.sync_rules(self.config_dir, self.rules, {"socle", "opt"},
                               {"module": {"gitlab"}, "skill": set()})
        self.assertEqual(result["installed"], ["opt", "socle"])
        copie = (self.dest / "socle.md").read_text()
        self.assertTrue(copie.startswith("# socle"))
        self.assertNotIn("---", copie)

    def test_en_attente_puis_debloquee(self):
        result = rc.sync_rules(self.config_dir, self.rules, {"socle", "opt"},
                               {"module": set(), "skill": set()})
        self.assertEqual(result["installed"], ["socle"])
        self.assertEqual(result["pending"], {"opt": ["module gitlab"]})
        self.assertFalse((self.dest / "opt.md").exists())
        # La règle bloquée déjà installée est conservée.
        rc.sync_rules(self.config_dir, self.rules, {"socle", "opt"},
                      {"module": {"gitlab"}, "skill": set()})
        result = rc.sync_rules(self.config_dir, self.rules, {"socle", "opt"},
                               {"module": set(), "skill": set()})
        self.assertTrue((self.dest / "opt.md").is_file())

    def test_purge_et_hors_catalogue(self):
        self.dest.mkdir(parents=True)
        (self.dest / "perso.md").write_text("perso")
        rc.sync_rules(self.config_dir, self.rules, {"socle", "opt"},
                      {"module": {"gitlab"}, "skill": set()})
        result = rc.sync_rules(self.config_dir, self.rules, {"socle"},
                               {"module": {"gitlab"}, "skill": set()})
        self.assertEqual(result["removed"], ["opt"])
        self.assertFalse((self.dest / "opt.md").exists())
        self.assertTrue((self.dest / "perso.md").is_file())


class GenerateTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.config_dir = Path(self._tmp.name) / "config"
        self.rules_dir = Path(self._tmp.name) / "catalogue"
        self.config_dir.mkdir()
        self.rules_dir.mkdir()
        make_rule(self.rules_dir, "socle", default=True, bundle=True)
        make_rule(self.rules_dir, "opt", default=False)
        self.rules = rc.load_rules(self.rules_dir)
        (self.config_dir / "opencode.jsonc").write_text(OPENCODE_JSONC)

    def tearDown(self):
        self._tmp.cleanup()

    def test_seules_les_regles_bundle_vont_a_instructions(self):
        """Pourquoi : le bundle ne porte que l'ouverture.

        Les règles de travail sont livrées par les entrées de profil
        (charge du plugin `profiles`) — la session ne porte que le
        contexte du profil choisi. Une règle active mais sans `bundle:
        true` ne figure donc jamais dans `instructions`, seul canal de
        chargement (rien n'est assemblé dans le AGENTS.md).
        """
        make_rule(self.rules_dir, "travail", default=True)  # active, sans bundle
        rules = rc.load_rules(self.rules_dir)
        rc.generate(self.config_dir, rules, {"socle", "travail"},
                    {"module": set(), "skill": set()})
        text = (self.config_dir / "opencode.jsonc").read_text()
        self.assertIn('"~/.config/opencode/rules/socle.md"', text)
        self.assertNotIn("travail.md", text)

    def test_region_generee_et_entrees_legacy_retirees(self):
        result = rc.generate(self.config_dir, self.rules, {"socle"},
                             {"module": set(), "skill": set()})
        self.assertEqual(result["installed"], ["socle"])
        text = (self.config_dir / "opencode.jsonc").read_text()
        self.assertIn("// BEGIN rules", text)
        # L'entrée manuscrite d'une règle du catalogue est retirée puis
        # réécrite par la région : une seule occurrence.
        self.assertEqual(text.count('"~/.config/opencode/rules/socle.md"'), 1)
        self.assertNotIn("opt.md", text)
        # Hors catalogue : jamais touchée.
        self.assertIn("legacy.md", text)

    def test_agents_md_ne_porte_plus_la_region(self):
        """Retour arrière (2026-11-28) : OpenCode charge `instructions`,
        la région `loaded-rules` est retirée du AGENTS.md — elle
        rechargeait les mêmes textes (double injection)."""
        (self.config_dir / "AGENTS.md").write_text(
            f"# Noyau\n\n{AGENTS_BEGIN}\n\nCorps de la règle.\n\n{AGENTS_END}\n"
        )
        rc.generate(self.config_dir, self.rules, {"socle"},
                    {"module": set(), "skill": set()})
        agents = (self.config_dir / "AGENTS.md").read_text()
        self.assertNotIn(AGENTS_BEGIN, agents)
        self.assertNotIn("Corps de la règle.", agents)
        self.assertTrue(agents.startswith("# Noyau"))

    def test_idempotent(self):
        rc.generate(self.config_dir, self.rules, {"socle"},
                    {"module": set(), "skill": set()})
        premier = (self.config_dir / "opencode.jsonc").read_text()
        rc.generate(self.config_dir, self.rules, {"socle"},
                    {"module": set(), "skill": set()})
        self.assertEqual((self.config_dir / "opencode.jsonc").read_text(), premier)

    def test_sans_opencode_jsonc(self):
        (self.config_dir / "opencode.jsonc").unlink()
        result = rc.generate(self.config_dir, self.rules, {"socle"},
                             {"module": set(), "skill": set()})
        self.assertEqual(result["installed"], ["socle"])


class CmdTest(unittest.TestCase):
    def setUp(self):
        self._old_no_color = os.environ.get("NO_COLOR")
        os.environ["NO_COLOR"] = "1"
        self._tmp = tempfile.TemporaryDirectory()
        root = Path(self._tmp.name)
        self.rules_dir = root / "catalogue"
        self.config_dir = root / "config"
        self.rules_dir.mkdir()
        self.config_dir.mkdir()
        make_rule(self.rules_dir, "socle", description="De socle", default=True)
        make_rule(self.rules_dir, "opt", description="Optionnelle",
                  default=False, skills=("socle",))
        self.rules = rc.load_rules(self.rules_dir)

    def tearDown(self):
        if self._old_no_color is None:
            del os.environ["NO_COLOR"]
        else:
            os.environ["NO_COLOR"] = self._old_no_color
        self._tmp.cleanup()

    def args(self, *names, cascade=False):
        return argparse.Namespace(config_dir=str(self.config_dir), json=False,
                                  cascade=cascade, names=list(names),
                                  type="rule")

    def snap(self, wanted=(), present=(), skills=()):
        # Les skills actifs du fixture sont aussi installés dans l'instance
        # (présent = installé, comme en production).
        for name in skills:
            d = self.config_dir / "skills" / name
            d.mkdir(parents=True, exist_ok=True)
            (d / "SKILL.md").write_text("x")
        return make_snap(self.config_dir, self.rules, wanted, present, skills)

    def test_enable_et_liste(self):
        asset_cli.cmd_enable(self.args("opt"), self.snap(wanted={"socle"}, skills={"socle"}))
        self.assertEqual(rc.read_manifest(self.config_dir), (["opt"], []))
        self.assertTrue((self.config_dir / "rules" / "opt.md").is_file())
        payload = asset_cli.cmd_list(self.args(),
                              self.snap(wanted={"socle", "opt"}, skills={"socle"}))
        self.assertEqual(
            payload["lines"][0].split(),
            ["ASSET", "TYPE", "SOURCE", "ÉTAT", "NATURE", "DÉPEND", "DE",
             "NOTES", "DESCRIPTION"])
        self.assertIn("Règles actives : opt, socle", payload["lines"][-1])

    def test_enable_refuse_dependance_manquante(self):
        with self.assertRaises(SystemExit) as ctx:
            asset_cli.cmd_enable(self.args("opt"), self.snap(wanted={"socle"}))
        self.assertIn("nécessite skill socle", str(ctx.exception))
        self.assertIn("asset enable --type skill", str(ctx.exception))
        self.assertIsNone(rc.read_manifest(self.config_dir))

    def test_list_en_attente(self):
        payload = asset_cli.cmd_list(self.args(), self.snap(wanted={"opt"}))
        self.assertIn("En attente : règle opt (nécessite : skill socle)", payload["lines"])

    def test_info(self):
        payload = asset_cli.cmd_info(self.args("opt"), self.snap())
        sortie = "\n".join(payload["lines"])
        self.assertIn("nature : optionnel", sortie)
        self.assertIn("nécessite : skill socle", sortie)


if __name__ == "__main__":
    unittest.main()
