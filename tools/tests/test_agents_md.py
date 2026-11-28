"""Tests de module_config.agents_md (retrait de la région loaded-rules)."""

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
    remove_loaded_rules,
    resolve_local,
    strip_loaded_rules,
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


def region(*blocks: tuple[str, str]) -> str:
    """Une région `loaded-rules` complète, à l'ancienne."""
    parts = [f"<!-- source : {entry} -->\n\n{content}" for entry, content in blocks]
    return f"{BEGIN}\n\n" + "\n\n---\n\n".join(parts) + f"\n\n{END}"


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


class StripLoadedRulesTest(unittest.TestCase):
    def test_region_et_marqueurs_retires(self):
        text = f"# Noyau\n\n{region(('~/.x/a.md', 'règle alpha'))}\n"
        out = strip_loaded_rules(text)
        self.assertNotIn(BEGIN, out)
        self.assertNotIn(END, out)
        self.assertNotIn("règle alpha", out)
        self.assertTrue(out.startswith("# Noyau"))

    def test_hors_region_preserve(self):
        text = f"avant\n\n{region(('~/.x/a.md', 'règle alpha'))}\n\naprès\n"
        out = strip_loaded_rules(text)
        self.assertIn("avant", out)
        self.assertIn("après", out)

    def test_idempotent(self):
        text = f"# Noyau\n\n{region(('~/.x/a.md', 'règle alpha'))}\n"
        once = strip_loaded_rules(text)
        self.assertEqual(strip_loaded_rules(once), once)

    def test_sans_region_inchange(self):
        text = "# Noyau\n\njuste le noyau\n"
        self.assertEqual(strip_loaded_rules(text), text)

    def test_marqueurs_historiques_retires(self):
        # Non-régression (renommages successifs de la commande) : les
        # AGENTS.md d'instances anciennes portent les marqueurs des
        # générations précédentes ; ils partent avec leur région.
        for legacy in LEGACY_BEGINS:
            with self.subTest(legacy=legacy):
                text = f"# Noyau\n\n{legacy}\nancien contenu\n{END}\n"
                out = strip_loaded_rules(text)
                self.assertNotIn(legacy, out)
                self.assertNotIn("ancien contenu", out)
                self.assertNotIn(END, out)
                self.assertTrue(out.startswith("# Noyau"))

    def test_marqueur_fin_seul_ne_retire_rien(self):
        text = f"# Noyau\n\nun texte\n\n{END}\n"
        self.assertEqual(strip_loaded_rules(text), text)


class RemoveLoadedRulesTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.cfg = make_config_dir(Path(self.tmp.name))

    def test_region_retiree_du_fichier(self):
        (self.cfg / "AGENTS.md").write_text(
            f"# Noyau\n\n{region(('~/.config/opencode/rules/alpha.md', 'règle alpha'))}\n"
        )
        warnings = remove_loaded_rules(self.cfg)
        text = (self.cfg / "AGENTS.md").read_text()
        self.assertNotIn("règle alpha", text)
        self.assertNotIn(BEGIN, text)
        self.assertTrue(text.startswith("# Noyau"))
        # seule l'URL non résoluble est signalée, jamais inventée
        self.assertEqual(len(warnings), 1)
        self.assertIn("https://example.org/remote.md", warnings[0])

    def test_entrees_non_resolues_signalees(self):
        warnings = remove_loaded_rules(self.cfg)
        self.assertEqual(len(warnings), 1)
        self.assertIn("https://example.org/remote.md", warnings[0])

    def test_entree_absente_signalee(self):
        (self.cfg / "opencode.jsonc").write_text(
            '{"instructions": ["~/.config/opencode/rules/manquante.md"]}'
        )
        warnings = remove_loaded_rules(self.cfg)
        self.assertEqual(len(warnings), 1)
        self.assertIn("manquante.md", warnings[0])

    def test_agents_absent_sans_erreur(self):
        (self.cfg / "AGENTS.md").unlink(missing_ok=True)
        (self.cfg / "opencode.jsonc").write_text('{"instructions": []}')
        self.assertEqual(remove_loaded_rules(self.cfg), [])

    def test_hors_region_jamais_touche(self):
        (self.cfg / "AGENTS.md").write_text("# Noyau\n\ntexte du noyau\n")
        remove_loaded_rules(self.cfg)
        remove_loaded_rules(self.cfg)  # seconde passe : idempotent
        text = (self.cfg / "AGENTS.md").read_text()
        self.assertEqual(text, "# Noyau\n\ntexte du noyau\n")


if __name__ == "__main__":
    unittest.main()
