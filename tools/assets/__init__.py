"""Moteur commun des assets enfichables.

Un **asset enfichable** — règle, skill, module ou fragment de contexte —
se gère de la même façon : catalogue multi-sources, manifeste
d'activation, installation dans l'instance, dépendances. Ce paquet
porte le modèle commun (`catalog`), les manifestes (`state`), le
squelette d'installation (`sync`), le rendu des tableaux (`render`) et
la commande unique `asset` (`cli`).

Les familles gardent leurs spécificités dans leurs paquets
(`rule_config`, `skill_config`, `module_config`, `project_settings`) :
classe d'asset, stratégie de copie, artefacts de génération.
"""

from .catalog import (
    TRUE,
    Asset,
    frontmatter,
    frontmatter_description,
    is_true,
    load_entries,
    socle_names,
    strip_frontmatter,
)
from .state import (
    installed_names,
    read_active_manifest,
    read_manifest,
    split_state,
    write_active_manifest,
    write_manifest,
)

__all__ = [
    "TRUE",
    "Asset",
    "frontmatter",
    "frontmatter_description",
    "installed_names",
    "is_true",
    "load_entries",
    "read_active_manifest",
    "read_manifest",
    "socle_names",
    "split_state",
    "strip_frontmatter",
    "write_active_manifest",
    "write_manifest",
]
