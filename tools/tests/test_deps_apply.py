#!/usr/bin/env python3
"""Tests d'application des plans sur une instance réelle (tools/deps/apply).

Le socle ne porte que la famille module : la chaîne testée est
module → module. Lancement :
    python3 -m unittest discover -s tools -p 'test_*.py'
"""

import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from deps.apply import apply_disable, apply_enable, load_snapshot  # noqa: E402
from deps.graph import DepError  # noqa: E402


def module_yaml(name: str, depends: list[str] | None = None,
                rules: list[str] | None = None) -> str:
    lines = [f"id: {name}", f"description: Module de test {name}"]
    if depends:
        lines.append("depends:")
        lines.append("  modules:")
        lines += [f"    - {d}" for d in depends]
    if rules:
        lines.append("rules:")
        lines += [f"  - {r}" for r in rules]
    return "\n".join(lines) + "\n"


def mcp_jsonc(name: str) -> str:
    return ('{"%s": {"type": "local", "command": ["true"]}}' % name)


OPENCODE_JSONC = """\
{
  "instructions": [
    // BEGIN module-rules — généré par `boilersuit module` (ne pas éditer)
    // END module-rules
  ],
  // BEGIN modules — généré par `boilersuit module` (ne pas éditer)
  "mcp": {
    "servers": {}
  },
  // END modules
}
"""


class ApplyTest(unittest.TestCase):
    """Application d'un plan sur une instance réelle (catalogue de modules)."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        root = Path(self._tmp.name)
        self.modules_dir = root / "modules"
        self.config_dir = root / "config"
        self.config_dir.mkdir(parents=True)
        for name, depends in (("t/m", None), ("t/s1", ["t/m"]),
                              ("t/r1", ["t/s1"])):
            d = self.modules_dir / name
            (d / "rules").mkdir(parents=True)
            (d / "module.yaml").write_text(
                module_yaml(name, depends,
                            rules=["rules/r1.md"] if name == "t/r1" else None))
            (d / "mcp.jsonc").write_text(mcp_jsonc(name))
        (self.modules_dir / "t" / "r1" / "rules" / "r1.md").write_text("# r1\n")
        (self.config_dir / "opencode.jsonc").write_text(OPENCODE_JSONC)

    def tearDown(self):
        self._tmp.cleanup()

    def snap(self):
        return load_snapshot(self.config_dir, self.modules_dir)

    def test_enable_cascade_tire_la_chaine(self):
        report = apply_enable(self.snap(), {("module", "t/r1")}, cascade=True)
        self.assertEqual(report["pulled"], {("module", "t/m"), ("module", "t/s1")})
        manifest = (self.config_dir / "modules.yaml").read_text()
        self.assertIn("- t/m", manifest)
        self.assertIn("- t/s1", manifest)
        self.assertIn("- t/r1", manifest)
        # Règle du module copiée telle quelle, puis livrée par le champ
        # `instructions` du opencode.jsonc.
        copie = self.config_dir / "modules" / "t" / "r1" / "rules" / "r1.md"
        self.assertTrue(copie.is_file())
        self.assertIn('"~/.config/opencode/modules/t/r1/rules/r1.md"',
                      (self.config_dir / "opencode.jsonc").read_text())

    def test_enable_sans_cascade_refus_sans_effet(self):
        with self.assertRaises(DepError):
            apply_enable(self.snap(), {("module", "t/r1")}, cascade=False)
        self.assertFalse((self.config_dir / "modules.yaml").exists())
        self.assertFalse(
            (self.config_dir / "modules" / "t" / "r1").exists())

    def test_disable_cascade_desactive_les_dependants(self):
        snap = self.snap()
        apply_enable(snap, {("module", "t/r1")}, cascade=True)
        report = apply_disable(self.snap(), {("module", "t/m")}, cascade=True)
        self.assertEqual(report["removed"],
                         {("module", "t/s1"), ("module", "t/r1")})
        self.assertFalse((self.config_dir / "modules" / "t" / "r1").exists())
        self.assertFalse((self.config_dir / "modules" / "t" / "s1").exists())


if __name__ == "__main__":
    unittest.main()
