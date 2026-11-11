"""Catalogue des skills (code déplacé de tools/skill_config.py)."""

from __future__ import annotations

from pathlib import Path

from deps.graph import parse_depends  # noqa: E402  (vocabulaire `depends`)
from project_context import YamlError, load_yaml_file, parse_yaml  # noqa: E402

# ------------------------------------------------------------- catalogue

TRUE = ("true", "yes", "1")


def frontmatter_description(path: Path) -> str:
    """Description du skill : champ `description` du frontmatter de SKILL.md."""
    if not path.is_file():
        return ""
    text = path.read_text()
    if not text.startswith("---"):
        return ""
    end = text.find("\n---", 3)
    if end == -1:
        return ""
    try:
        meta = parse_yaml(text[3:end]) or {}
    except YamlError:
        return ""
    return str(meta.get("description") or "")


class Skill:
    def __init__(self, root: Path, name: str):
        self.name = name
        self.dir = root / name
        meta_path = self.dir / "skill.yaml"
        meta = (load_yaml_file(meta_path) or {}) if meta_path.is_file() else {}
        self.id = str(meta.get("id") or name)
        # Le parseur YAML minimal renvoie des chaînes : le booléen est
        # normalisé ici, `default: false` reste donc bien falsy.
        self.is_default = str(meta.get("default") or "").strip().lower() in TRUE
        # Vocabulaire unifié `depends` (forme historique : requires.modules).
        self.depends = parse_depends(meta, "skill", f"skill {name}")
        self.description = frontmatter_description(self.dir / "SKILL.md")

    @property
    def type(self) -> str:
        return "socle" if self.is_default else "optionnel"


def load_skills(root: Path) -> dict[str, Skill]:
    """Skills du catalogue : répertoires portant un SKILL.md."""
    out: dict[str, Skill] = {}
    if not root.is_dir():
        return out
    for d in sorted(p for p in root.iterdir() if p.is_dir() and (p / "SKILL.md").is_file()):
        out[d.name] = Skill(root, d.name)
    return out


def socle_names(skills: dict[str, Skill]) -> set[str]:
    return {n for n, s in skills.items() if s.is_default}
