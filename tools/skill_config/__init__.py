"""Gestion des skills activables d'une instance OpenCode (paquet).

Le code de tools/skill_config.py est découpé ici : catalog, state, sync,
cli. La docstring historique de l'outil (règles, usage) vit dans cli.py,
dont argparse s'en sert pour --help.
"""

from module_config import (
    DESC_MAX,
    effective_active,
    load_modules,
    render_table,
    truncate,
    use_color,
)
from project_context import YamlError, load_yaml_file, parse_yaml

from .catalog import (
    TRUE,
    Skill,
    frontmatter_description,
    load_skills,
    socle_names,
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
    SKILLS_SUBDIR,
    active_module_names,
    effective_state,
    infer_state,
    installed_names,
    missing_modules,
    read_manifest,
    split_state,
    write_manifest,
)
from .sync import sync_skills
