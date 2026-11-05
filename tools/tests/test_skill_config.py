#!/usr/bin/env python3
"""Tests unaires de tools/skill_config.py.

Lancement :
    python3 -m unittest discover -s tools -p 'test_*.py'
ou
    python3 tools/test_skill_config.py
"""

import argparse
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import skill_config as sc  # noqa: E402

SKILL_MD = """\
---
name: {name}
description: {description}
---

# {name}

Corps du skill.
"""

SKILL_YAML = """\
id: {name}
default: {default}
{requires}"""


def make_skill(root: Path, name: str, description="Description de " + "x",
               default=False, modules=()):
    d = root / name
    d.mkdir(parents=True)
    (d / "SKILL.md").write_text(
        SKILL_MD.format(name=name, description=description), encoding="utf-8")
    req = ""
    if modules:
        req = "requires:\n  modules:\n" + "".join(f"    - {m}\n" for m in modules)
    (d / "skill.yaml").write_text(
        SKILL_YAML.format(name=name,
                          default="true" if default else "false",
                          requires=req),
        encoding="utf-8")
    return d


class SkillTest(unittest.TestCase):
    """Chargement du catalogue et métadonnées."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.skills_dir = Path(self._tmp.name) / "skills"
        self.skills_dir.mkdir()
        make_skill(self.skills_dir, "socle", description="Skill de socle", default=True)
        make_skill(self.skills_dir, "opt", description="Skill optionnel",
                   modules=("gitlab",))

    def tearDown(self):
        self._tmp.cleanup()

    def test_description_depuis_le_frontmatter(self):
        skills = sc.load_skills(self.skills_dir)
        self.assertEqual(skills["socle"].description, "Skill de socle")

    def test_default_normalise_en_booleen(self):
        skills = sc.load_skills(self.skills_dir)
        self.assertTrue(skills["socle"].is_default)
        self.assertFalse(skills["opt"].is_default)  # `default: false` n'est pas truthy

    def test_requires_modules(self):
        skills = sc.load_skills(self.skills_dir)
        self.assertEqual(skills["socle"].requires_modules, [])
        self.assertEqual(skills["opt"].requires_modules, ["gitlab"])

    def test_type(self):
        skills = sc.load_skills(self.skills_dir)
        self.assertEqual(skills["socle"].type, "socle")
        self.assertEqual(skills["opt"].type, "optionnel")

    def test_sans_skill_yaml(self):
        d = self.skills_dir / "nu"
        d.mkdir()
        (d / "SKILL.md").write_text(SKILL_MD.format(name="nu", description="Nu"),
                                   encoding="utf-8")
        skills = sc.load_skills(self.skills_dir)
        self.assertFalse(skills["nu"].is_default)
        self.assertEqual(skills["nu"].requires_modules, [])

    def test_sans_skill_md_ignore(self):
        (self.skills_dir / "pas-un-skill").mkdir()
        skills = sc.load_skills(self.skills_dir)
        self.assertNotIn("pas-un-skill", skills)


class ManifestTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.config_dir = Path(self._tmp.name)
        self.skills_dir = Path(self._tmp.name) / "catalogue"
        self.skills_dir.mkdir()
        make_skill(self.skills_dir, "socle", default=True)
        make_skill(self.skills_dir, "opt")

    def tearDown(self):
        self._tmp.cleanup()

    def test_lecture_ecriture(self):
        sc.write_manifest(self.config_dir, ["opt"], ["socle"])
        self.assertEqual(sc.read_manifest(self.config_dir), (["opt"], ["socle"]))

    def test_listes_vides(self):
        sc.write_manifest(self.config_dir, [], [])
        self.assertEqual(sc.read_manifest(self.config_dir), ([], []))

    def test_absent(self):
        self.assertIsNone(sc.read_manifest(self.config_dir))

    def test_split_state(self):
        skills = sc.load_skills(self.skills_dir)
        enabled, disabled = sc.split_state(skills, {"socle", "opt"})
        self.assertEqual(enabled, ["opt"])
        self.assertEqual(disabled, [])
        enabled, disabled = sc.split_state(skills, {"opt"})
        self.assertEqual(enabled, ["opt"])
        self.assertEqual(disabled, ["socle"])


class EffectiveStateTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.config_dir = Path(self._tmp.name)
        self.skills_dir = Path(self._tmp.name) / "catalogue"
        self.skills_dir.mkdir()
        make_skill(self.skills_dir, "socle", default=True)
        make_skill(self.skills_dir, "autre", default=True)
        make_skill(self.skills_dir, "opt")
        self.skills = sc.load_skills(self.skills_dir)

    def tearDown(self):
        self._tmp.cleanup()

    def test_sans_manifeste_reduit_vide_socle_pur(self):
        # Instance neuve : rien d'installé -> socle.
        self.assertEqual(sc.effective_state(self.config_dir, self.skills),
                         {"socle", "autre"})

    def test_sans_manifeste_inference_migration(self):
        # Instance existante : l'état est inféré des skills déjà installés.
        dest = self.config_dir / "skills" / "opt"
        dest.mkdir(parents=True)
        (dest / "SKILL.md").write_text("x")
        self.assertEqual(sc.effective_state(self.config_dir, self.skills), {"opt"})

    def test_manifeste_prioritaire(self):
        sc.write_manifest(self.config_dir, ["opt"], ["autre"])
        self.assertEqual(sc.effective_state(self.config_dir, self.skills),
                         {"socle", "opt"})

    def test_manifeste_sans_les_noms_inconnus(self):
        sc.write_manifest(self.config_dir, ["fantome"], [])
        self.assertEqual(sc.effective_state(self.config_dir, self.skills),
                         {"socle", "autre", "fantome"})


class SyncSkillsTest(unittest.TestCase):
    """Copie/purge dans l'instance, respect du hors-catalogue."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.config_dir = Path(self._tmp.name) / "config"
        self.skills_dir = Path(self._tmp.name) / "catalogue"
        self.config_dir.mkdir()
        self.skills_dir.mkdir()
        make_skill(self.skills_dir, "socle", default=True)
        make_skill(self.skills_dir, "opt", modules=("gitlab",))
        self.skills = sc.load_skills(self.skills_dir)
        self.dest = self.config_dir / "skills"

    def tearDown(self):
        self._tmp.cleanup()

    def test_copie_des_actifs(self):
        result = sc.sync_skills(self.config_dir, self.skills,
                                {"socle", "opt"}, {"gitlab"})
        self.assertEqual(result["installed"], ["opt", "socle"])
        self.assertEqual(result["pending"], {})
        self.assertTrue((self.dest / "socle" / "SKILL.md").is_file())
        self.assertTrue((self.dest / "opt" / "skill.yaml").is_file())

    def test_dependance_non_satisfaite_en_attente(self):
        result = sc.sync_skills(self.config_dir, self.skills, {"socle", "opt"}, set())
        self.assertEqual(result["installed"], ["socle"])
        self.assertEqual(result["pending"], {"opt": ["gitlab"]})
        self.assertFalse((self.dest / "opt").exists())

    def test_bloque_deja_installe_conserve(self):
        sc.sync_skills(self.config_dir, self.skills, {"socle", "opt"}, {"gitlab"})
        result = sc.sync_skills(self.config_dir, self.skills, {"socle", "opt"}, set())
        self.assertEqual(result["pending"], {"opt": ["gitlab"]})
        self.assertTrue((self.dest / "opt" / "SKILL.md").is_file())

    def test_purge_des_sortis_de_letat(self):
        sc.sync_skills(self.config_dir, self.skills, {"socle", "opt"}, {"gitlab"})
        result = sc.sync_skills(self.config_dir, self.skills, {"socle"}, {"gitlab"})
        self.assertEqual(result["removed"], ["opt"])
        self.assertFalse((self.dest / "opt").exists())
        self.assertTrue((self.dest / "socle" / "SKILL.md").is_file())

    def test_hors_catalogue_intact(self):
        perso = self.dest / "mon-skill-perso"
        perso.mkdir(parents=True)
        (perso / "SKILL.md").write_text("perso")
        sc.sync_skills(self.config_dir, self.skills, {"socle"}, set())
        self.assertTrue((perso / "SKILL.md").is_file())
        result = sc.sync_skills(self.config_dir, self.skills, set(), set())
        self.assertTrue((perso / "SKILL.md").is_file())
        self.assertEqual(result["removed"], ["socle"])


class CmdTest(unittest.TestCase):
    def setUp(self):
        self._old_no_color = os.environ.get("NO_COLOR")
        os.environ["NO_COLOR"] = "1"
        self._tmp = tempfile.TemporaryDirectory()
        root = Path(self._tmp.name)
        self.skills_dir = root / "catalogue"
        self.config_dir = root / "config"
        self.skills_dir.mkdir()
        self.config_dir.mkdir()
        make_skill(self.skills_dir, "socle", description="De socle", default=True)
        make_skill(self.skills_dir, "opt", description="Optionnel", modules=("gitlab",))
        self.skills = sc.load_skills(self.skills_dir)

    def tearDown(self):
        if self._old_no_color is None:
            del os.environ["NO_COLOR"]
        else:
            os.environ["NO_COLOR"] = self._old_no_color
        self._tmp.cleanup()

    def args(self, *names):
        return argparse.Namespace(config_dir=str(self.config_dir), json=False,
                                  names=list(names))

    def test_enable_ecrit_le_manifeste(self):
        sc.cmd_enable(self.args("opt"), self.skills, {"gitlab"})
        self.assertEqual(sc.read_manifest(self.config_dir), (["opt"], []))
        self.assertTrue((self.config_dir / "skills" / "opt" / "SKILL.md").is_file())

    def test_enable_refuse_dependance_non_satisfaite(self):
        with self.assertRaises(SystemExit) as ctx:
            sc.cmd_enable(self.args("opt"), self.skills, set())
        self.assertIn("nécessite le module gitlab", str(ctx.exception))
        self.assertIn("module enable", str(ctx.exception))
        # Rien n'est installé ni enregistré.
        self.assertIsNone(sc.read_manifest(self.config_dir))
        self.assertFalse((self.config_dir / "skills" / "opt").exists())

    def test_enable_skill_inconnu(self):
        with self.assertRaises(SystemExit) as ctx:
            sc.cmd_enable(self.args("fantome"), self.skills, set())
        self.assertIn("inconnu", str(ctx.exception))

    def test_disable_du_socle(self):
        sc.cmd_disable(self.args("socle"), self.skills, set())
        self.assertEqual(sc.read_manifest(self.config_dir), ([], ["socle"]))
        self.assertFalse((self.config_dir / "skills" / "socle").exists())

    def test_list_avec_projet(self):
        sc.cmd_enable(self.args("opt"), self.skills, {"gitlab"})
        payload = sc.cmd_list(self.args(), self.skills, {"gitlab"})
        lines = payload["lines"]
        self.assertEqual(lines[0].split(),
                         ["SKILL", "ÉTAT", "TYPE", "DÉPENDANCES", "DESCRIPTION"])
        self.assertIn("Actifs : opt, socle", lines[-1])
        self.assertNotIn("\x1b", "\n".join(lines))

    def test_list_signale_les_en_attente(self):
        sc.write_manifest(self.config_dir, ["opt"], [])
        payload = sc.cmd_list(self.args(), self.skills, set())
        self.assertIn("En attente : opt (nécessite : gitlab)", payload["lines"])

    def test_list_hors_catalogue(self):
        perso = self.config_dir / "skills" / "mon-skill-perso"
        perso.mkdir(parents=True)
        payload = sc.cmd_list(self.args(), self.skills, set())
        self.assertIn("Hors catalogue : mon-skill-perso",
                      "\n".join(payload["lines"]))

    def test_generate_signale_les_en_attente(self):
        sc.write_manifest(self.config_dir, ["opt"], [])
        payload = sc.cmd_generate(self.args(), self.skills, set())
        self.assertIn("EN ATTENTE opt : nécessite le module gitlab", payload["lines"][1])
        self.assertEqual(payload["pending"], {"opt": ["gitlab"]})

    def test_check(self):
        sc.write_manifest(self.config_dir, ["opt"], [])
        payload = sc.cmd_check(self.args(), self.skills, {"gitlab"})
        self.assertEqual(payload["lines"], ["OK opt", "OK socle"])
        self.assertEqual(payload["pending"], {})

    def test_info(self):
        payload = sc.cmd_info(self.args("opt"), self.skills, set())
        sortie = "\n".join(payload["lines"])
        self.assertIn("type : optionnel", sortie)
        self.assertIn("nécessite les modules : gitlab", sortie)


if __name__ == "__main__":
    unittest.main()
