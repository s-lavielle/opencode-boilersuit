"""Famille « module » : catalogue, état, génération de la config.

Adaptateur de la famille sur le moteur commun (`assets/`) ; la
commande `module` s'exécute sur le moteur (`assets.cli`). Ce module
conserve la mécanique propre aux modules : parseur JSONC, édition
ciblée de la base du gabarit (`regions`), assemblage du AGENTS.md
(`agents_md`), prérequis (`requires`). La résolution de la config
d'instance (base ⊕ modules ⊕ surcharge) vit dans `config_resolve`.
"""

from .agents_md import remove_loaded_rules
from .jsonc import (
    _mask_comments,
    _scan,
    find_top_level_key,
    jsonc_to_json,
    load_jsonc,
    strip_jsonc,
)
from .kind import MODULE_KIND
from .model import (
    CFG,
    MANIFEST,
    Module,
    effective_active,
    generate,
    generated_config,
    infer_active,
    load_modules,
    plugins_targets,
    post_action,
    read_manifest,
    has_manifest,
    rules_targets,
    sync_rules,
    write_manifest,
)
from .requires import check_requires

KIND = MODULE_KIND

__all__ = [
    "CFG",
    "KIND",
    "MANIFEST",
    "Module",
    "_mask_comments",
    "_scan",
    "check_requires",
    "effective_active",
    "find_top_level_key",
    "generate",
    "generated_config",
    "has_manifest",
    "infer_active",
    "jsonc_to_json",
    "load_jsonc",
    "load_modules",
    "plugins_targets",
    "post_action",
    "read_manifest",
    "rules_targets",
    "strip_jsonc",
    "sync_rules",
    "remove_loaded_rules",
    "write_manifest",
]
