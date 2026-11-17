"""Installation des skills dans l'instance : copie de l'arborescence.

Un skill actif est copié tel quel dans `<config-dir>/skills/<nom>/`.
Le squelette de synchro est commun (`assets.sync`).
"""

from __future__ import annotations

import shutil
from pathlib import Path

from assets.sync import sync_copies

from .catalog import Skill
from .state import SKILLS_SUBDIR


def _install(name: str, skill: Skill, base: Path) -> None:
    dest = base / name
    if dest.is_dir():
        shutil.rmtree(dest)
    shutil.copytree(skill.dir, dest)


def _remove(name: str, base: Path) -> None:
    shutil.rmtree(base / name)


def sync_skills(config_dir: Path, skills: dict[str, Skill], state: set[str],
                actives: dict[str, set[str]]) -> dict:
    """Copie les skills installables, retire les sortis de l'état.

    `actives` : ensembles actifs des familles (« module »…). Un skill
    dont une dépendance n'est pas satisfaite n'est pas copié, mais
    n'est jamais supprimé s'il est déjà installé : il rejoint
    l'instance dès que la dépendance est satisfaite. Les répertoires
    hors catalogue ne sont jamais touchés.
    """
    return sync_copies("skill", config_dir, skills, state, actives,
                       _install, _remove, SKILLS_SUBDIR)
