#!/usr/bin/env python3
"""Tests d'application des plans sur une instance réelle (tools/deps/apply).

Lancement :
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


MODULE_YAML = """\
id: t/m
description: Module de test
depends:
requires:
"""

MCP_JSONC = '{"servers": {"m": {"type": "local", "command": ["true"]}}}'

SKILL_MD = """\
---
name: s1
description: Skill de test
---

# s1
"""

SKILL_YAML = """\
id: s1
default: true
depends:
  modules:
    - t/m
"""

RULE_MD = """\
---
description: Règle de test
default: true
bundle: true
depends:
  skills:
    - s1
---

# r1
"""

OPENCODE_JSONC = """\
{
  "instructions": [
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


class ApplyTest(unittest.TestCase):
    """Application d'un plan sur une instance réelle (3 catalogues)."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        root = Path(self._tmp.name)
        self.modules_dir = root / "modules"
        self.skills_dir = root / "skills"
        self.rules_dir = root / "rules"
        self.config_dir = root / "config"
        for d in (self.modules_dir / "t" / "m", self.skills_dir / "s1",
                  self.rules_dir, self.config_dir):
            d.mkdir(parents=True)
        (self.modules_dir / "t" / "m" / "module.yaml").write_text(MODULE_YAML)
        (self.modules_dir / "t" / "m" / "mcp.jsonc").write_text(MCP_JSONC)
        (self.skills_dir / "s1" / "SKILL.md").write_text(SKILL_MD)
        (self.skills_dir / "s1" / "skill.yaml").write_text(SKILL_YAML)
        (self.rules_dir / "r1.md").write_text(RULE_MD)
        (self.config_dir / "opencode.jsonc").write_text(OPENCODE_JSONC)

    def tearDown(self):
        self._tmp.cleanup()

    def snap(self):
        return load_snapshot(self.config_dir, self.modules_dir,
                             self.skills_dir, self.rules_dir)

    def test_enable_cascade_tire_module_et_skill(self):
        report = apply_enable(self.snap(), {("rule", "r1")}, cascade=True)
        self.assertEqual(report["pulled"], {("module", "t/m"), ("skill", "s1")})
        self.assertIn("- t/m", (self.config_dir / "modules.yaml").read_text())
        self.assertTrue((self.config_dir / "skills" / "s1" / "SKILL.md").is_file())
        # Règle copiée SANS frontmatter.
        copie = (self.config_dir / "rules" / "r1.md").read_text()
        self.assertTrue(copie.startswith("# r1"))
        self.assertIn('"~/.config/opencode/rules/r1.md"',
                      (self.config_dir / "opencode.jsonc").read_text())

    def test_enable_sans_cascade_refus_sans_effet(self):
        with self.assertRaises(DepError):
            apply_enable(self.snap(), {("rule", "r1")}, cascade=False)
        self.assertFalse((self.config_dir / "skills.yaml").exists())
        self.assertFalse((self.config_dir / "rules" / "r1.md").exists())

    def test_disable_cascade_desactive_les_dependants(self):
        snap = self.snap()
        apply_enable(snap, {("rule", "r1")}, cascade=True)
        report = apply_disable(self.snap(), {("module", "t/m")}, cascade=True)
        self.assertEqual(report["removed"], {("skill", "s1"), ("rule", "r1")})
        self.assertFalse((self.config_dir / "skills" / "s1").exists())
        self.assertFalse((self.config_dir / "rules" / "r1.md").exists())


if __name__ == "__main__":
    unittest.main()
