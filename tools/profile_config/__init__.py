"""Gestion des profils de session (paquet).

Le catalogue `profiles.yaml` (racine du dépôt, entreprise/) décrit les
profils : ensembles de dispositifs chargés ensemble selon le travail
demandé en session. Code découpé ici : catalog, state, cli. La
docstring de l'outil (règles, usage) vit dans cli.py, dont argparse
s'en sert pour --help.
"""

from .catalog import (
    TRUE,
    Profile,
    ProfileError,
    load_profiles,
    socle_names,
)
from .cli import (
    COMMANDS,
    cmd_disable,
    cmd_enable,
    cmd_info,
    cmd_list,
    main,
    profile_status,
)
from .state import (
    MANIFEST,
    effective_state,
    read_manifest,
    split_state,
    write_manifest,
)
