#!/usr/bin/env python3
"""Tests unaires de tools/common/sources.py (catalogues multi-sources).

Le chargement fusionne plusieurs racines de catalogue avec provenance ;
un nom présent dans deux sources est refusé : les manifestes étant
indexés par nom, l'état doit rester univoque (SourceError).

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
import skill_config as sc  # noqa: E402
from common.sources import (  # noqa: E402
    SourceError,
    as_sources,
    asset_flags,
    parse_sources,
    sibling_sources,
    source_flags,
)
from tests.test_rule_config import make_rule, make_snap  # noqa: E402

RULE_NU = """\
---
description: Règle de test
default: false
---
# {name}
"""

SKILL_MD = """\
---
name: {name}
description: Skill de test
---
# {name}
"""


def make_skill(root: Path, name: str) -> Path:
    d = root / name
    d.mkdir(parents=True)
    (d / "SKILL.md").write_text(SKILL_MD.format(name=name), encoding="utf-8")
    return d


class ParseTest(unittest.TestCase):
    def test_valeur_id_chemin(self):
        self.assertEqual(parse_sources(["generique=/a/rules", "entreprise=/b/rules"]),
                         [("generique", Path("/a/rules")),
                          ("entreprise", Path("/b/rules"))])

    def test_chemin_nu_rattache_a_generique(self):
        self.assertEqual(parse_sources(["/a/rules"]),
                         [("generique", Path("/a/rules"))])

    def test_chemin_contenant_un_egal(self):
        # Seul un id sans séparateur de chemin ouvre la forme « id=chemin ».
        self.assertEqual(parse_sources(["/a=b/rules"]),
                         [("generique", Path("/a=b/rules"))])

    def test_valeur_illisible(self):
        for valeur in ("=chemin", "id="):
            with self.assertRaises(SourceError):
                parse_sources([valeur])

    def test_id_declare_deux_fois(self):
        with self.assertRaises(SourceError) as ctx:
            parse_sources(["a=/x", "a=/y"])
        self.assertIn("déclarée deux fois", str(ctx.exception))

    def test_as_sources_normalise(self):
        self.assertEqual(as_sources(None), [])
        self.assertEqual(as_sources("/a/rules"), [("generique", Path("/a/rules"))])
        self.assertEqual(as_sources([("entreprise", "/b/rules")]),
                         [("entreprise", Path("/b/rules"))])
        with self.assertRaises(SourceError):
            as_sources([("a", "/x"), ("a", "/y")])

    def test_sources_voisines(self):
        # Défaut historique « <rules-dir>/../skills », conservé par id.
        self.assertEqual(sibling_sources([("generique", Path("/r/rules"))], "skills"),
                         [("generique", Path("/r/skills"))])
        self.assertEqual(
            sibling_sources([("entreprise", Path("/r/entreprise/rules"))], "skills"),
            [("entreprise", Path("/r/entreprise/skills"))])

    def test_source_flags(self):
        args = source_flags("--rules-dir", "rules")
        self.assertEqual(args[::2], ["--rules-dir"] * 2)
        self.assertTrue(args[1].startswith("generique="))
        self.assertTrue(args[3].startswith("entreprise="))


class MultiSourceTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        base = Path(self._tmp.name)
        self.gen = base / "gen"
        self.ent = base / "ent"
        self.gen.mkdir()
        self.ent.mkdir()

    def tearDown(self):
        self._tmp.cleanup()

    def test_fusion_avec_provenance(self):
        make_rule(self.gen, "commits", default=False)
        (self.ent / "gitlab-interne.md").write_text(
            RULE_NU.format(name="gitlab-interne"), encoding="utf-8")
        rules = rc.load_rules([("generique", self.gen), ("entreprise", self.ent)])
        self.assertEqual(sorted(rules), ["commits", "gitlab-interne"])
        self.assertEqual(rules["commits"].source, "generique")
        self.assertEqual(rules["gitlab-interne"].source, "entreprise")

    def test_source_absente_ignoree(self):
        make_rule(self.gen, "commits", default=False)
        rules = rc.load_rules([("generique", self.gen),
                               ("entreprise", Path(self._tmp.name) / "absent")])
        self.assertEqual(sorted(rules), ["commits"])

    def test_nom_en_conflit_refuse(self):
        make_rule(self.gen, "commits", default=False)
        (self.ent / "commits.md").write_text(RULE_NU.format(name="commits"),
                                            encoding="utf-8")
        with self.assertRaises(SourceError) as ctx:
            rc.load_rules([("generique", self.gen), ("entreprise", self.ent)])
        self.assertIn("commits", str(ctx.exception))
        self.assertIn("deux sources", str(ctx.exception))

    def test_skills_fusion_et_conflit(self):
        make_skill(self.gen, "sauve-context")
        make_skill(self.ent, "mail-interne")
        skills = sc.load_skills([("generique", self.gen), ("entreprise", self.ent)])
        self.assertEqual(sorted(skills), ["mail-interne", "sauve-context"])
        self.assertEqual(skills["sauve-context"].source, "generique")
        self.assertEqual(skills["mail-interne"].source, "entreprise")

        make_skill(self.ent, "sauve-context")
        with self.assertRaises(SourceError):
            sc.load_skills([("generique", self.gen), ("entreprise", self.ent)])

    def test_list_affiche_la_source(self):
        make_rule(self.gen, "commits", default=False)
        (self.ent / "gitlab-interne.md").write_text(
            RULE_NU.format(name="gitlab-interne"), encoding="utf-8")
        rules = rc.load_rules([("generique", self.gen), ("entreprise", self.ent)])
        snap = make_snap(None, rules)
        payload = asset_cli.cmd_list(
            argparse.Namespace(json=True, names=[], type="rule"), snap)
        self.assertEqual(
            payload["lines"][0].split(),
            ["ASSET", "TYPE", "SOURCE", "ÉTAT", "NATURE", "DÉPEND", "DE",
             "NOTES", "DESCRIPTION"])
        self.assertEqual({r["name"]: r["source"] for r in payload["rows"]},
                         {"commits": "generique", "gitlab-interne": "entreprise"})


class AssetFlagsTest(unittest.TestCase):
    """`asset_flags()` : chaque flag de famille pointe son vrai sous-répertoire.

    Non-régression du renommage « settings du projet » → « settings »
    (2026-11-25) : `--settings-dir` avait d'abord gardé l'ancien
    sous-répertoire `contexts`, et le catalogue settings se chargeait
    **vide** dans les commandes projet (`asset`, `sync`, `inspect`) — les
    tests unitaires ne le voyaient pas, eux qui passent leurs répertoires
    en direct.
    """

    ATTENDUS = {"--modules-dir": "modules", "--rules-dir": "rules",
                "--skills-dir": "skills", "--settings-dir": "settings"}

    def test_flag_et_sous_repertoire_alignes(self):
        it = iter(asset_flags())
        for flag, value in zip(it, it):
            _sid, path = value.split("=", 1)
            self.assertEqual(Path(path).name, self.ATTENDUS[flag],
                             f"{flag} pointe {path}")

    def test_catalogue_generique_en_place(self):
        from common.paths import SOURCES

        root = dict(SOURCES)["generique"]
        for sub in self.ATTENDUS.values():
            self.assertTrue((root / sub).is_dir(),
                            f"{sub}/ absent de la source générique")


if __name__ == "__main__":
    unittest.main()
