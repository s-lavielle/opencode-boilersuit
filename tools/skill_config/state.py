"""État des skills d'une instance : manifeste `skills.yaml`.

Politique d'absence de manifeste : l'état déjà installé (migration),
le socle si le répertoire est vide (instance neuve). Le reste est
commun (`assets.state`).
"""

from __future__ import annotations

from pathlib import Path

import assets.state as state

from .catalog import Skill

MANIFEST = "skills.yaml"
SKILLS_SUBDIR = "skills"

TITLE = "# Skills actifs pour cette instance."
HINT = "# Géré par `opencode-project-py asset enable|disable` — ne pas éditer à la main."


# ------------------------------------------------------------ manifeste


def read_manifest(config_dir: Path) -> tuple[list[str], list[str]] | None:
    """(enabled, disabled), ou None si pas de manifeste (migration)."""
    return state.read_manifest(config_dir, MANIFEST)


def has_manifest(config_dir: Path | None) -> bool:
    return config_dir is not None and read_manifest(config_dir) is not None


def write_manifest(config_dir: Path, enabled: list[str], disabled: list[str]) -> None:
    state.write_manifest(config_dir, MANIFEST, TITLE, HINT, enabled, disabled)


def split_state(skills: dict[str, Skill], state_set: set[str]) -> tuple[list[str], list[str]]:
    """Éclate un état en (enabled, disabled) : optionnels actifs, socle retiré."""
    return state.split_state(skills, state_set)


# ---------------------------------------------------------------- état


def installed_names(config_dir: Path) -> set[str]:
    return state.installed_names(config_dir, SKILLS_SUBDIR)


def infer_state(config_dir: Path, skills: dict[str, Skill]) -> set[str]:
    """État sans manifeste : skills déjà installés, socle si vide."""
    return state.infer_installed(config_dir, skills, SKILLS_SUBDIR)


def effective_state(config_dir: Path | None, skills: dict[str, Skill]) -> set[str]:
    """(socle ∪ enabled) − disabled, ou état inféré sans manifeste."""
    if config_dir is None:
        return set()
    return state.effective_state(config_dir, skills, MANIFEST, infer_state)
