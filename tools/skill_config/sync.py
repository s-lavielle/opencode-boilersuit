"""Synchronisation des skills dans l'instance (code déplacé de tools/skill_config.py)."""

from __future__ import annotations

import shutil
from pathlib import Path

from deps.graph import DepGraph, KEYS, Node, graph_with_leaves
from deps.plan import resolvable

from .catalog import Skill
from .state import SKILLS_SUBDIR, installed_names

# ------------------------------------------------------------- synchro


def sync_skills(config_dir: Path, skills: dict[str, Skill], state: set[str],
                actives: dict[str, set[str]]) -> dict:
    """Copie les skills installables de l'instance, retire les inactifs.

    `actives` : ensembles actifs des autres types (« module »…). Un skill
    dont une dépendance (module ou skill) n'est pas satisfaite n'est pas
    copié, mais n'est jamais supprimé s'il est déjà installé : il rejoint
    l'instance dès que la dépendance est satisfaite. Les répertoires hors
    catalogue ne sont jamais touchés.
    """
    base = config_dir / SKILLS_SUBDIR
    base.mkdir(parents=True, exist_ok=True)

    devices: dict[Node, dict[str, list[str]]] = {
        ("skill", name): sk.depends for name, sk in skills.items()
    }
    graph = graph_with_leaves(devices, actives)
    installable, pending_nodes = resolvable(graph, "skill", set(state), actives)
    pending = {node[1]: causes for node, causes in pending_nodes.items()}
    wanted = {name for _, name in installable} & set(skills)

    for name in sorted(wanted):
        dest = base / name
        if dest.is_dir():
            shutil.rmtree(dest)
        shutil.copytree(skills[name].dir, dest)

    removed = sorted((installed_names(config_dir) & set(skills)) - state)
    for name in removed:
        shutil.rmtree(base / name)

    return {"installed": sorted(wanted), "pending": pending, "removed": removed}
