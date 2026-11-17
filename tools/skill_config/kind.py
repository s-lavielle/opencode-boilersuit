"""Famille « skill » : implémente le protocole `assets.kind.Kind`."""

from __future__ import annotations

from assets.kind import Kind, check_state

from .catalog import Skill, load_skills
from .state import (
    SKILLS_SUBDIR,
    effective_state,
    has_manifest,
    infer_state,
    installed_names,
    read_manifest,
    split_state,
    write_manifest,
)
from .sync import sync_skills


class SkillKind(Kind):
    key = "skill"
    label = "skill"
    plural = "skills"
    title = "Skill"
    caption_active = "Skills actifs"
    none_word = "(aucun)"
    unknown_one = "skill inconnu"
    unknown_many = "skill(s) inconnu(s)"
    no_manifest_note = "[sans manifeste : socle et skills installés]"
    attr = "skills"

    def load(self, roots) -> dict[str, Skill]:
        return load_skills(roots)

    def effective_state(self, config_dir, items):
        return effective_state(config_dir, items)

    def has_manifest(self, config_dir):
        return has_manifest(config_dir)

    def installed(self, config_dir):
        return installed_names(config_dir) if config_dir else set()

    def write_state(self, config_dir, items, state):
        enabled, disabled = split_state(items, state)
        write_manifest(config_dir, enabled, disabled)

    def generate(self, config_dir, items, state, actives):
        result = sync_skills(config_dir, items, state, actives)
        return {
            "active": result["installed"],
            "pending": result["pending"],
            "warnings": [],
            "notes": [],
        }

    def info_lines(self, item, snap):
        fichiers = sorted(p.name for p in item.dir.iterdir())
        return [f"  fichiers : {', '.join(fichiers)}"]

    def check(self, snap):
        return check_state(self, snap)


SKILL_KIND = SkillKind()
