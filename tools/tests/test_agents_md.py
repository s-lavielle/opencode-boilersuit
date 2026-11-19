"""Tests de module_config.agents_md (assemblage des règles dans AGENTS.md)."""

import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from module_config.agents_md import (  # noqa: E402
    BEGIN,
    END,
    LEGACY_BEGINS,
    render_loaded_rules,
    resolve_local,
    write_agents_rules,
)

CFG = """\
{
  "instructions": [
    "~/.config/opencode/rules/alpha.md",
    "~/.config/opencode/modules/beta/rules/gamma.md",
    "https://example.org/remote.md",
  ],
}
"""


def make_config_dir(root: Path) -> Path:
    cfg = root / ".config" / "opencode"
    (cfg / "rules").mkdir(parents=True)
    (cfg / "modules" / "beta" / "rules").mkdir(parents=True)
    (cfg / "opencode.jsonc").write_text(CFG)
    (cfg / "rules" / "alpha.md").write_text("# Alpha\n\nrègle alpha\n")
    (cfg / "modules" / "beta" / "rules" / "gamma.md").write_text("# Gamma\n\nrègle gamma\n")
    return cfg


class ResolveLocalTest(unittest.TestCase):
    def test_prefixe_home(self):
        cfg = Path("/x/.config/opencode")
        self.assertEqual(
            resolve_local(cfg, "~/.config/opencode/rules/a.md"),
            cfg / "rules" / "a.md",
        )

    def test_chemin_absolu(self):
        self.assertEqual(resolve_local(Path("/x/y"), "/tmp/a.md"), Path("/tmp/a.md"))

    def test_non_resoluble(self):
        for entry in ("https://e.org/a.md", "docs/*.md", "a.md", ""):
            self.assertIsNone(resolve_local(Path("/x/y"), entry), entry)


class WriteAgentsRulesTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.cfg = make_config_dir(Path(self.tmp.name))

    def test_assemble_les_regles_resolubles(self):
        warnings = write_agents_rules(self.cfg)
        text = (self.cfg / "AGENTS.md").read_text()
        self.assertIn("règle alpha", text)
        self.assertIn("règle gamma", text)
        self.assertIn(BEGIN, text)
        self.assertIn(END, text)
        # l'URL non résoluble est signalée, jamais inventée
        self.assertEqual(len(warnings), 1)
        self.assertIn("https://example.org/remote.md", warnings[0])

    def test_ordre_suivi_instructions(self):
        write_agents_rules(self.cfg)
        text = (self.cfg / "AGENTS.md").read_text()
        self.assertLess(text.index("règle alpha"), text.index("règle gamma"))

    def test_idempotent(self):
        write_agents_rules(self.cfg)
        write_agents_rules(self.cfg)
        text = (self.cfg / "AGENTS.md").read_text()
        self.assertEqual(text.count(BEGIN), 1)
        self.assertEqual(text.count("règle alpha"), 1)

    def test_hors_region_preserve(self):
        (self.cfg / "AGENTS.md").write_text("# Noyau\n\ntexte du noyau\n")
        write_agents_rules(self.cfg)
        write_agents_rules(self.cfg)  # seconde passe : région remplacée
        text = (self.cfg / "AGENTS.md").read_text()
        self.assertTrue(text.startswith("# Noyau\n\ntexte du noyau\n"))
        self.assertEqual(text.count("texte du noyau"), 1)

    def test_regles_maj_apres_changement(self):
        write_agents_rules(self.cfg)
        (self.cfg / "rules" / "alpha.md").write_text("# Alpha\n\nversion deux\n")
        write_agents_rules(self.cfg)
        text = (self.cfg / "AGENTS.md").read_text()
        self.assertIn("version deux", text)
        self.assertNotIn("règle alpha", text)

    def test_fichier_absent_ignore_et_signale(self):
        (self.cfg / "opencode.jsonc").write_text(
            '{"instructions": ["~/.config/opencode/rules/manquante.md"]}'
        )
        warnings = write_agents_rules(self.cfg)
        self.assertEqual(len(warnings), 1)
        self.assertIn("manquante.md", warnings[0])
        self.assertIn("aucune règle active", (self.cfg / "AGENTS.md").read_text())

    def test_sans_instructions(self):
        (self.cfg / "opencode.jsonc").write_text("{}")
        warnings = write_agents_rules(self.cfg)
        self.assertEqual(warnings, [])
        self.assertIn("aucune règle active", (self.cfg / "AGENTS.md").read_text())

    def test_marqueurs_historiques_remplaces(self):
        # Non-régression (renommage de la commande en `boilersuit`,
        # 2026-11-19) : les AGENTS.md d'instances existantes portent les
        # marqueurs des générations précédentes (`opencode-project-py
        # asset`, `opencode-project`) ; la région doit y être remplacée au
        # marqueur présent, jamais dupliquée.
        for legacy in LEGACY_BEGINS:
            with self.subTest(legacy=legacy):
                base = f"# Noyau\n\n{legacy}\nancien contenu\n{END}\n"
                (self.cfg / "AGENTS.md").write_text(base)
                write_agents_rules(self.cfg)
                text = (self.cfg / "AGENTS.md").read_text()
                self.assertIn(BEGIN, text)
                self.assertNotIn(legacy, text)
                self.assertNotIn("ancien contenu", text)
                self.assertEqual(text.count(END), 1)
                self.assertEqual(text.count("règle alpha"), 1)


class RenderTest(unittest.TestCase):
    def test_marqueurs_inclus(self):
        region = render_loaded_rules([("~/.x/a.md", "contenu")])
        self.assertTrue(region.startswith(BEGIN))
        self.assertTrue(region.endswith(END))
        self.assertIn("<!-- source : ~/.x/a.md -->", region)
        self.assertIn("contenu", region)


if __name__ == "__main__":
    unittest.main()
