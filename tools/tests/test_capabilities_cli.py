#!/usr/bin/env python3
"""Tests du modèle « compétences » côté commande.

Couvre : résolution d'une compétence en son fournisseur, refus motivé
des conflits (socle, hors interaction), substitution validée avec impact
et migration des consommateurs `depends.modules`, « en attente » par
compétence. Dictionnaire et satisfaction : test_capabilities.py.

Lancement :
    python3 -m unittest discover -s tools -p 'test_*.py'
"""

import argparse
import contextlib
import io
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from assets import cli as asset_cli  # noqa: E402
from deps.apply import load_snapshot  # noqa: E402
from deps.capabilities import CapabilityError, impact_lines, migrate_depends  # noqa: E402
from tests.test_assets_cli import make_module  # noqa: E402
from tests.test_capabilities import write_caps  # noqa: E402


def make_cap_skill(root: Path, name: str, caps=(), modules=(), default=False):
    """Skill consommateur : `depends.capabilities` et/ou `depends.modules`."""
    dep = "depends:\n"
    if caps:
        dep += "  capabilities:\n" + "".join(f"    - {c}\n" for c in caps)
    if modules:
        dep += "  modules:\n" + "".join(f"    - {m}\n" for m in modules)
    d = root / name
    d.mkdir(parents=True)
    (d / "SKILL.md").write_text(
        f"---\nname: {name}\ndescription: Skill de test\n---\n\n# {name}\n",
        encoding="utf-8")
    (d / "skill.yaml").write_text(
        f"id: {name}\ndefault: {'true' if default else 'false'}\n{dep}",
        encoding="utf-8")
    return d


class BaseTest(unittest.TestCase):
    """Catalogue : deux « mailer » alternatives (+ agenda), un socle nu."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        root = Path(self._tmp.name)
        for fam in ("modules", "skills", "rules", "settings"):
            (root / fam).mkdir()
        write_caps(root, {"mailer": "Mail.", "agenda": "Agendas.",
                          "radar": "Radars."})
        make_module(root / "modules", "t/mail-imap", capabilities=["mailer"])
        make_module(root / "modules", "t/thunderbird",
                    capabilities=["mailer", "agenda"])
        make_module(root / "modules", "t/runner", default=True)
        self.config_dir = root / "config"
        self.config_dir.mkdir()
        self.root = root

    def tearDown(self):
        self._tmp.cleanup()

    def snap(self):
        return load_snapshot(str(self.config_dir), self.root / "modules",
                             self.root / "skills", self.root / "rules",
                             self.root / "settings")

    def args(self, *names, type="all", cascade=False):
        return argparse.Namespace(config_dir=str(self.config_dir), json=False,
                                  cascade=cascade, names=list(names), type=type)

    def enable(self, *names, answers=()):
        """cmd_enable « interactif » : `answers` alimente les prompts."""
        queue = list(answers)
        with mock.patch("common.prompt.interactive", return_value=True), \
                mock.patch("common.prompt.ask",
                           side_effect=lambda _q: queue.pop(0) if queue else None):
            return asset_cli.cmd_enable(self.args(*names), self.snap())

    def enable_quiet(self, *names):
        """cmd_enable hors interaction (stdin non TTY en test)."""
        return asset_cli.cmd_enable(self.args(*names), self.snap())


class ResolutionTest(BaseTest):
    """Une compétence demandée se résout en son module fournisseur."""

    def test_candidat_unique_auto(self):
        # « agenda » n'a qu'un fournisseur : l'activation est automatique.
        self.enable("agenda")
        self.assertIn("t/thunderbird", self.snap().wanted["module"])

    def test_plusieurs_candidats_sans_interaction(self):
        with self.assertRaises(SystemExit) as ctx:
            self.enable_quiet("mailer")
        msg = str(ctx.exception)
        self.assertIn("mailer", msg)
        self.assertIn("t/mail-imap", msg)
        self.assertIn("t/thunderbird", msg)

    def test_plusieurs_candidats_question_posée(self):
        self.enable("mailer", answers=["t/mail-imap"])
        wanted = self.snap().wanted["module"]
        self.assertIn("t/mail-imap", wanted)
        self.assertNotIn("t/thunderbird", wanted)

    def test_compétence_hors_dictionnaire(self):
        # Ni asset ni compétence : le message d'inconnu habituel.
        with self.assertRaises(SystemExit) as ctx:
            self.enable("fantome")
        self.assertIn("fantome", str(ctx.exception))

    def test_compétence_sans_fournisseur(self):
        with self.assertRaises(SystemExit) as ctx:
            self.enable("radar")
        self.assertIn("aucun fournisseur", str(ctx.exception))


class ConflitTest(BaseTest):
    """Deux modules couvrant la même compétence : jamais ensemble."""

    def test_conflit_refuse_sans_interaction(self):
        self.enable_quiet("t/mail-imap")
        with self.assertRaises(SystemExit) as ctx:
            self.enable_quiet("t/thunderbird")
        msg = str(ctx.exception)
        self.assertIn("t/mail-imap", msg)
        self.assertIn("mailer", msg)
        self.assertIn("alternatives", msg)

    def test_conflit_avec_socle_refuse(self):
        # Le socle n'est pas substituable : le refus le dit et suggère la voie.
        make_module(self.root / "modules", "t/socle-mail", default=True,
                    capabilities=["mailer"])
        with self.assertRaises(SystemExit) as ctx:
            self.enable("t/mail-imap", answers=["r"])
        msg = str(ctx.exception)
        self.assertIn("socle", msg)
        self.assertIn("disable <projet> --force t/socle-mail", msg)

    def test_substitution_validée(self):
        self.enable_quiet("t/mail-imap")
        report = self.enable("t/thunderbird", answers=["r"])
        self.assertTrue(any("substitution" in l and "t/mail-imap" in l
                            and "t/thunderbird" in l for l in report["lines"]))
        wanted = self.snap().wanted["module"]
        self.assertIn("t/thunderbird", wanted)
        self.assertNotIn("t/mail-imap", wanted)

    def test_substitution_refusée(self):
        self.enable_quiet("t/mail-imap")
        with self.assertRaises(SystemExit) as ctx:
            self.enable("t/thunderbird", answers=["a"])
        self.assertIn("activation annulée", str(ctx.exception))
        self.assertIn("t/mail-imap", self.snap().wanted["module"])

    def test_détails_avant_décision(self):
        # [d]étails montre l'impact (agenda sans fournisseur), puis [a]nnuler.
        self.enable_quiet("t/thunderbird")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            with self.assertRaises(SystemExit):
                self.enable("t/mail-imap", answers=["d", "a"])
        self.assertIn("agenda", out.getvalue())
        self.assertIn("sans fournisseur actif", out.getvalue())

    def test_détails_puis_remplacement(self):
        self.enable_quiet("t/thunderbird")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.enable("t/mail-imap", answers=["d", "r"])
        self.assertIn("t/mail-imap", self.snap().wanted["module"])


class ImpactTest(BaseTest):
    """Impact d'une substitution : ce qui reste couvert ou non."""

    def test_sans_fournisseur_restant(self):
        self.enable_quiet("t/mail-imap")
        snap = self.snap()
        self.assertEqual(
            impact_lines(snap, "t/thunderbird", "t/mail-imap"),
            ["t/thunderbird couvre aussi agenda, qui resterait sans "
             "fournisseur actif"])

    def test_reste_couvert(self):
        # État de dérive de catalogue (deux fournisseurs coexistants),
        # inaccessible par `enable` — forcé par le manifeste.
        make_module(self.root / "modules", "t/autre-agenda",
                    capabilities=["agenda"])
        (self.config_dir / "modules.yaml").write_text(
            "# Modules actifs pour cette instance.\n"
            "# Géré par `boilersuit asset enable|disable` — ne pas éditer"
            " à la main.\nenabled:\n  - t/thunderbird\n  - t/autre-agenda\n"
            "disabled:\n",
            encoding="utf-8")
        snap = self.snap()
        self.assertEqual(
            impact_lines(snap, "t/thunderbird", "t/mail-imap"),
            ["t/thunderbird couvre aussi agenda, resté couvert par "
             "t/autre-agenda"])


class MigrationTest(BaseTest):
    """Consommateurs `depends.modules` : migration proposée, jamais imposée."""

    def test_migration_appliquée(self):
        # Skill de socle : voulu d'office — il compte comme consommateur.
        make_cap_skill(self.root / "skills", "lecture", modules=["t/mail-imap"],
                       default=True)
        self.enable_quiet("t/mail-imap")
        report = self.enable("t/thunderbird", answers=["r", "o"])
        self.assertTrue(any("migration : skill lecture" in l
                            for l in report["lines"]))
        skill = self.snap().skills["lecture"]
        self.assertEqual(skill.depends["modules"], [])
        self.assertEqual(skill.depends_capabilities, ["mailer"])
        text = (self.root / "skills" / "lecture" / "skill.yaml").read_text()
        self.assertNotIn("t/mail-imap", text)

    def test_migration_refusée_annule(self):
        make_cap_skill(self.root / "skills", "lecture", modules=["t/mail-imap"],
                       default=True)
        self.enable_quiet("t/mail-imap")
        with self.assertRaises(SystemExit) as ctx:
            self.enable("t/thunderbird", answers=["r", "n"])
        self.assertIn("substitution annulée", str(ctx.exception))
        self.assertIn("skill lecture", str(ctx.exception))
        # Le fichier du consommateur n'a pas bougé.
        text = (self.root / "skills" / "lecture" / "skill.yaml").read_text()
        self.assertIn("t/mail-imap", text)
        self.assertIn("t/mail-imap", self.snap().wanted["module"])

    def test_migrate_depends_sur_regle(self):
        rules = self.root / "rules"
        (rules / "revue.md").write_text(
            "---\ndescription: Règle de test\ndefault: 'false'\n"
            "depends:\n  modules:\n    - t/mail-imap\n---\n\n# revue\n",
            encoding="utf-8")
        rule = self.snap().rules["revue"]
        migrate_depends(rule, "t/mail-imap", ["mailer"])
        text = (rules / "revue.md").read_text()
        self.assertNotIn("    - t/mail-imap", text)
        self.assertIn("    - mailer", text)
        self.assertIn("# revue", text)  # corps intact
        self.assertEqual(self.snap().rules["revue"].depends_capabilities,
                         ["mailer"])

    def test_migrate_depends_module_inconnu(self):
        make_cap_skill(self.root / "skills", "lecture", modules=["t/mail-imap"])
        skill = self.snap().skills["lecture"]
        with self.assertRaises(CapabilityError):
            migrate_depends(skill, "autre", ["mailer"])


class EnAttenteTest(BaseTest):
    """Une compétence non couverte met l'asset « en attente », ni plus ni moins."""

    def test_en_attente_puis_debloque(self):
        make_cap_skill(self.root / "skills", "lecture", caps=["mailer"],
                       default=True)
        check = asset_cli.cmd_check(self.args(), self.snap())
        self.assertTrue(any("EN ATTENTE skill lecture" in l
                            and "compétence mailer" in l
                            for l in check["lines"]))
        self.enable_quiet("t/mail-imap")
        check = asset_cli.cmd_check(self.args(), self.snap())
        self.assertTrue(any("OK skill lecture" in l for l in check["lines"]))


class VueDictionnaireTest(BaseTest):
    """`asset capabilities` : dictionnaire, fournisseurs, actif."""

    def test_sans_projet(self):
        out = asset_cli.cmd_capabilities(self.args(), self.snap())
        text = "\n".join(out["lines"])
        self.assertIn("mailer", text)
        self.assertIn("t/mail-imap, t/thunderbird", text)

    def test_avec_projet_actif(self):
        self.enable_quiet("t/mail-imap")
        out = asset_cli.cmd_capabilities(self.args(), self.snap())
        rows = {r["name"]: r for r in out["rows"]}
        self.assertEqual(rows["mailer"]["active"], ["t/mail-imap"])
        self.assertEqual(rows["agenda"]["active"], [])

    def test_info_fournit_et_necessite(self):
        make_cap_skill(self.root / "skills", "lecture", caps=["mailer"],
                       default=True)
        out = asset_cli.cmd_info(self.args("t/mail-imap"), self.snap())
        self.assertTrue(any("fournit : mailer" in l for l in out["lines"]))
        out = asset_cli.cmd_info(self.args("lecture"), self.snap())
        self.assertTrue(any("nécessite compétence : mailer" in l
                            for l in out["lines"]))


if __name__ == "__main__":
    unittest.main()
