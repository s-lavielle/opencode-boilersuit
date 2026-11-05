"""Synchronisation des skills dans l'instance (code déplacé de tools/skill_config.py)."""

from __future__ import annotations

import shutil
from pathlib import Path

from .catalog import Skill
from .state import SKILLS_SUBDIR, installed_names, missing_modules

# ------------------------------------------------------------- synchro


def sync_skills(config_dir: Path, skills: dict[str, Skill], state: set[str],
                active_modules: set[str]) -> dict:
    """Copie les skills actifs de l'instance, retire les inactifs.

    Un skill bloqué (dépendance module non satisfaite) n'est pas copié,
    mais n'est jamais supprimé s'il est déjà installé : il rejoint
    l'instance dès que le module est actif. Les répertoires hors
    catalogue ne sont jamais touchés."""
    base = config_dir / SKILLS_SUBDIR
    base.mkdir(parents=True, exist_ok=True)

    pending: dict[str, list[str]] = {}
    wanted: set[str] = set()
    for name in sorted(state):
        if name not in skills:
            continue
        missing = missing_modules(skills[name], active_modules)
        if missing:
            pending[name] = missing
        else:
            wanted.add(name)

    for name in sorted(wanted):
        dest = base / name
        if dest.is_dir():
            shutil.rmtree(dest)
        shutil.copytree(skills[name].dir, dest)

    removed = sorted((installed_names(config_dir) & set(skills)) - state)
    for name in removed:
        shutil.rmtree(base / name)

    return {"installed": sorted(wanted), "pending": pending, "removed": removed}
