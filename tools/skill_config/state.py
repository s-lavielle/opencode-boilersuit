"""Manifeste et état d'activation des skills (code déplacé de tools/skill_config.py)."""

from __future__ import annotations

from pathlib import Path

from project_context import load_yaml_file  # noqa: E402

from module_config import (  # noqa: E402  (état des modules, rendu des tableaux)
    effective_active,
    load_modules,
)

from .catalog import Skill, socle_names

MANIFEST = "skills.yaml"
SKILLS_SUBDIR = "skills"

# ------------------------------------------------------------ manifeste


def read_manifest(config_dir: Path) -> tuple[list[str], list[str]] | None:
    """(enabled, disabled), ou None si pas de manifeste (migration)."""
    path = config_dir / MANIFEST
    if not path.is_file():
        return None
    data = load_yaml_file(path) or {}
    return ([str(n) for n in (data.get("enabled") or [])],
            [str(n) for n in (data.get("disabled") or [])])


def write_manifest(config_dir: Path, enabled: list[str], disabled: list[str]) -> None:
    lines = [
        "# Skills actifs pour cette instance.",
        "# Géré par `opencode-project skill enable|disable` — ne pas éditer à la main.",
        "enabled:",
    ]
    lines += [f"  - {n}" for n in enabled] if enabled else []
    lines.append("disabled:")
    lines += [f"  - {n}" for n in disabled] if disabled else []
    (config_dir / MANIFEST).write_text("\n".join(lines) + "\n")


def split_state(skills: dict[str, Skill], state: set[str]) -> tuple[list[str], list[str]]:
    """Éclate un état en (enabled, disabled) : optionnels actifs, socle retiré."""
    socle = socle_names(skills)
    return sorted(state - socle), sorted(socle - state)


# ---------------------------------------------------------------- état


def installed_names(config_dir: Path) -> set[str]:
    base = config_dir / SKILLS_SUBDIR
    if not base.is_dir():
        return set()
    return {p.name for p in base.iterdir() if p.is_dir()}


def infer_state(config_dir: Path, skills: dict[str, Skill]) -> set[str]:
    """État sans manifeste : les skills déjà installés (migration),
    le socle si le répertoire est vide (instance neuve)."""
    installed = installed_names(config_dir) & set(skills)
    return installed or socle_names(skills)


def effective_state(config_dir: Path, skills: dict[str, Skill]) -> set[str]:
    """(socle ∪ enabled) − disabled, ou état inféré sans manifeste."""
    manifest = read_manifest(config_dir)
    if manifest is None:
        return infer_state(config_dir, skills)
    enabled, disabled = manifest
    return (socle_names(skills) | set(enabled)) - set(disabled)


# ------------------------------------------------------- dépendances


def active_module_names(config_dir: Path, modules_dir: Path) -> set[str]:
    modules = load_modules(Path(modules_dir))
    return set(effective_active(Path(config_dir), modules))


def missing_modules(skill: Skill, active_modules: set[str]) -> list[str]:
    return [m for m in skill.requires_modules if m not in active_modules]
