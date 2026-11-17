"""État des règles d'une instance : manifeste `rules.yaml`.

Politique d'absence de manifeste : l'état déjà installé (migration),
le socle si le répertoire est vide (instance neuve). Le reste —
manifeste, éclatement socle/optionnel — est commun (`assets.state`).
"""

from __future__ import annotations

from pathlib import Path

import assets.state as state

from .catalog import Rule, SUFFIX

MANIFEST = "rules.yaml"
RULES_SUBDIR = "rules"

TITLE = "# Règles actives pour cette instance."
HINT = "# Géré par `opencode-project-py asset enable|disable` — ne pas éditer à la main."


# ------------------------------------------------------------ manifeste


def read_manifest(config_dir: Path) -> tuple[list[str], list[str]] | None:
    """(enabled, disabled), ou None si pas de manifeste (migration)."""
    return state.read_manifest(config_dir, MANIFEST)


def has_manifest(config_dir: Path | None) -> bool:
    return config_dir is not None and read_manifest(config_dir) is not None


def write_manifest(config_dir: Path, enabled: list[str], disabled: list[str]) -> None:
    state.write_manifest(config_dir, MANIFEST, TITLE, HINT, enabled, disabled)


def split_state(rules: dict[str, Rule], state_set: set[str]) -> tuple[list[str], list[str]]:
    """Éclate un état en (enabled, disabled) : optionnelles actives, socle retiré."""
    return state.split_state(rules, state_set)


# ---------------------------------------------------------------- état


def installed_names(config_dir: Path) -> set[str]:
    return state.installed_names(config_dir, RULES_SUBDIR, SUFFIX)


def infer_state(config_dir: Path, rules: dict[str, Rule]) -> set[str]:
    """État sans manifeste : règles déjà installées, socle si vide."""
    return state.infer_installed(config_dir, rules, RULES_SUBDIR, SUFFIX)


def effective_state(config_dir: Path | None, rules: dict[str, Rule]) -> set[str]:
    """(socle ∪ enabled) − disabled, ou état inféré sans manifeste."""
    if config_dir is None:
        return set()
    return state.effective_state(config_dir, rules, MANIFEST, infer_state)
