"""Catalogue des skills : un répertoire SKILL.md et ses annexes.

Un skill (skills/<nom>/) porte un `skill.yaml` (id, default, depends)
et son SKILL.md (description au frontmatter). Le modèle commun et le
chargement multi-sources vivent dans `assets.catalog`.
"""

from __future__ import annotations

from pathlib import Path

from assets.catalog import (
    Asset,
    frontmatter_description,
    load_entries,
)

SKILL_MD = "SKILL.md"
SKILL_YAML = "skill.yaml"


class Skill(Asset):
    kind = "skill"

    def __init__(self, root: Path, name: str, source: str = ""):
        super().__init__(root, name, source)
        self.dir = root / name
        meta_path = self.dir / SKILL_YAML
        meta = (self._load_meta_file(meta_path)) if meta_path.is_file() else {}
        self.id = str(meta.get("id") or name)
        self.load_meta(meta, "skill", meta_path)
        self.description = frontmatter_description(self.dir / SKILL_MD)

    @staticmethod
    def _load_meta_file(path: Path) -> dict:
        from project_settings.yaml import load_yaml_file

        return load_yaml_file(path) or {}

    @property
    def location(self) -> Path:
        return self.dir


def _names(root: Path) -> list[str]:
    return [d.name for d in root.iterdir()
            if d.is_dir() and (d / SKILL_MD).is_file()]


def load_skills(roots) -> dict[str, Skill]:
    """Skills du catalogue : répertoires portant un SKILL.md, par source.

    `roots` : répertoire seul, valeurs « id=chemin », ou paires
    (id, répertoire) — voir common/sources.py. Un nom présent dans
    deux sources lève SourceError.
    """
    return load_entries(roots, _names, Skill, "skill")


__all__ = ["SKILL_MD", "SKILL_YAML", "Skill", "load_skills"]
