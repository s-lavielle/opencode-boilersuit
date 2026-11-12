"""Validation déterministe du contexte projet OpenCode (paquet).

Le code de tools/project_context.py est découpé ici : yaml (parseur
sous-ensemble), schema (presence x-required/x-recommended + conformite
JSON Schema), report (sorties) et cli (argparse, execution). La
docstring historique de l'outil vit dans cli.py.
"""

from .cli import (
    EXIT_ABSENT,
    EXIT_COMPLETE,
    EXIT_ERROR,
    EXIT_INCOMPLETE,
    main,
    run,
)
from .report import (
    STATE_ABSENT,
    STATE_COMPLETE,
    STATE_INCOMPLETE,
    STATE_INVALID,
    print_report,
    print_summary,
    write_status_file,
)
from .schema import (
    check_paths,
    check_schema,
    is_present,
    load_schema,
    project_label,
    resolve_path,
)
from .yaml import (
    FORBIDDEN_SCALAR_STARTS,
    YamlError,
    _is_mapping_start,
    _is_sequence_item,
    _parse_block,
    _parse_map,
    _parse_scalar,
    _parse_sequence,
    _scan_key_end,
    _significant_lines,
    _split_key,
    _strip_comment,
    load_yaml_file,
    parse_yaml,
)
