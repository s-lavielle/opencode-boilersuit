"""Gestion des modules activables d'une instance OpenCode (paquet).

Le code de tools/module_config.py est découpé ici : jsonc, regions, model,
render, requires, cli. La docstring historique de l'outil (règles, usage)
vit dans cli.py, dont argparse s'en sert pour --help.
"""

from project_context import load_yaml_file

from .cli import (
    cmd_active,
    cmd_check,
    cmd_disable,
    cmd_enable,
    cmd_generate,
    cmd_info,
    cmd_list,
    cmd_refresh_rules,
    cmd_servers,
    main,
)
from .jsonc import (
    _mask_comments,
    _scan,
    find_top_level_key,
    jsonc_to_json,
    load_jsonc,
    strip_jsonc,
)
from .model import (
    CFG,
    MANIFEST,
    Module,
    effective_active,
    generate,
    infer_active,
    load_modules,
    plugins_targets,
    read_manifest,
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
from .render import (
    COLORS,
    DESC_MAX,
    RESET,
    post_action,
    render_table,
    truncate,
    use_color,
)
from .requires import check_requires
