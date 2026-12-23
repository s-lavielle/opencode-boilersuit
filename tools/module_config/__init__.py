"""Famille « module » : catalogue, état, génération de la config.

Adaptateur de la famille sur le moteur commun (`assets/`) ; la
commande `module` s'exécute sur le moteur (`assets.cli`). Ce module
conserve la mécanique propre aux modules : parseur JSONC, régions
générées du opencode.jsonc (`regions`), assemblage du AGENTS.md
(`agents_md`), prérequis (`requires`).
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
from .regions import (
    BEGIN_CORE_RULES,
    BEGIN_MCP,
    BEGIN_MODULE_RULES,
    END_CORE_RULES,
    END_MCP,
    END_MODULE_RULES,
    ensure_mcp_region,
    ensure_rules_region,
    has_markers,
    render_mcp_block,
    render_rules_lines,
    splice,
    strip_legacy_rule_entries,
)
from .requires import check_requires

KIND = MODULE_KIND

__all__ = [
    "BEGIN_CORE_RULES",
    "BEGIN_MCP",
    "BEGIN_MODULE_RULES",
    "CFG",
    "END_CORE_RULES",
    "END_MCP",
    "END_MODULE_RULES",
    "KIND",
    "MANIFEST",
    "Module",
    "_mask_comments",
    "_scan",
    "check_requires",
    "effective_active",
    "ensure_mcp_region",
    "ensure_rules_region",
    "find_top_level_key",
    "generate",
    "generated_config",
    "has_manifest",
    "has_markers",
    "infer_active",
    "jsonc_to_json",
    "load_jsonc",
    "load_modules",
    "plugins_targets",
    "post_action",
    "read_manifest",
    "render_mcp_block",
    "render_rules_lines",
    "rules_targets",
    "splice",
    "strip_jsonc",
    "strip_legacy_rule_entries",
    "sync_rules",
    "remove_loaded_rules",
    "write_manifest",
]
