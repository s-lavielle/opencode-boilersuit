"""Gestion des règles enfichables d'une instance OpenCode (paquet).

Le code de tools/rule_config.py est découpé ici : catalog, state, sync,
cli. La docstring historique de l'outil (règles, usage) vit dans cli.py,
dont argparse s'en sert pour --help.
"""

from .catalog import (
    SUFFIX,
    Rule,
    frontmatter,
    load_rules,
    socle_names,
    strip_frontmatter,
)
from .cli import (
    COMMANDS,
    cmd_active,
    cmd_check,
    cmd_disable,
    cmd_enable,
    cmd_generate,
    cmd_info,
    cmd_list,
    main,
)
from .state import (
    MANIFEST,
    RULES_SUBDIR,
    effective_state,
    infer_state,
    installed_names,
    read_manifest,
    split_state,
    write_manifest,
)
from .sync import generate, sync_rules
