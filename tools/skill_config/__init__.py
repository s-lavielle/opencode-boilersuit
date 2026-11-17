"""Famille « skill » : catalogue, état, installation.

Adaptateur de la famille sur le moteur commun (`assets/`) ; la
commande unique est `assets.cli` (`asset … --type skill`). Ce module
conserve la mécanique propre aux skills : copie de l'arborescence.
"""

from .catalog import (
    SKILL_MD,
    SKILL_YAML,
    Skill,
    load_skills,
)
from .kind import SKILL_KIND
from .state import (
    MANIFEST,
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

KIND = SKILL_KIND

__all__ = [
    "KIND",
    "MANIFEST",
    "SKILLS_SUBDIR",
    "SKILL_MD",
    "SKILL_YAML",
    "Skill",
    "effective_state",
    "has_manifest",
    "infer_state",
    "installed_names",
    "load_skills",
    "read_manifest",
    "split_state",
    "sync_skills",
    "write_manifest",
]
