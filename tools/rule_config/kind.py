"""Famille « règle » : implémente le protocole `assets.kind.Kind`."""

from __future__ import annotations

from pathlib import Path

from assets.kind import Kind, check_state

from .catalog import Rule, load_rules
from .state import (
    MANIFEST,
    RULES_SUBDIR,
    effective_state,
    has_manifest,
    infer_state,
    installed_names,
    read_manifest,
    split_state,
    write_manifest,
)
from .sync import generate


class RuleKind(Kind):
    key = "rule"
    label = "règle"
    plural = "règles"
    title = "Règle"
    caption_active = "Règles actives"
    none_word = "(aucune)"
    unknown_one = "règle inconnue"
    unknown_many = "règle(s) inconnue(s)"
    no_manifest_note = "[sans manifeste : socle et règles installées]"
    attr = "rules"

    def load(self, roots) -> dict[str, Rule]:
        return load_rules(roots)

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
        result = generate(config_dir, items, state, actives)
        return {
            "active": result["installed"],
            "pending": result["pending"],
            "warnings": result.get("warnings", []),
            "notes": [],
        }

    def info_lines(self, item, snap):
        prefix = "" if item.source in ("", "generique") else f"{item.source}/"
        return [f"  fichier : {prefix}rules/{item.name}.md"]

    def check(self, snap):
        return check_state(self, snap)


RULE_KIND = RuleKind()
