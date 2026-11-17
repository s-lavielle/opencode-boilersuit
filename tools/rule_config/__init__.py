"""Famille « règle » : catalogue, état, installation.

Adaptateur de la famille sur le moteur commun (`assets/`) ; la
commande unique est `assets.cli` (`asset … --type rule`). Ce module
conserve la mécanique propre aux règles : frontmatter retiré à la
copie, région `instructions`, assemblage du AGENTS.md.
"""

from .catalog import (
    SUFFIX,
    Rule,
    frontmatter,
    load_rules,
    strip_frontmatter,
)
from .kind import RULE_KIND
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
from .sync import generate, sync_rules

KIND = RULE_KIND

__all__ = [
    "KIND",
    "MANIFEST",
    "RULES_SUBDIR",
    "SUFFIX",
    "Rule",
    "effective_state",
    "frontmatter",
    "generate",
    "has_manifest",
    "infer_state",
    "installed_names",
    "load_rules",
    "read_manifest",
    "split_state",
    "strip_frontmatter",
    "sync_rules",
    "write_manifest",
]
