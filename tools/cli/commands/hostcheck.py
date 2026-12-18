"""Commande `hostcheck` : validation du catalogue `host-commands.yaml`.

Contrôle administrateur du catalogue d'alias de commandes hôtes du projet
(module boilersuit/host-runner) : même validation que le chargement côté serveur
(structure, validateurs de paramètres, binaires, noms réservés) — un
catalogue invalide est refusé en totalité par host_run, mieux vaut le
savoir avant.
"""

from __future__ import annotations

import sys
from pathlib import Path

from common.console import error, info, success
from common.paths import HOST_RUNNER_SRC_DIR

if str(HOST_RUNNER_SRC_DIR) not in sys.path:
    sys.path.insert(0, str(HOST_RUNNER_SRC_DIR))

from builtin import BUILTIN  # noqa: E402
from catalog import CATALOG_FILENAME, CatalogError, load_catalog  # noqa: E402


def cmd_hostcheck(project_dir: Path) -> int:
    path = project_dir / CATALOG_FILENAME

    if not path.is_file():
        success(f"Aucun catalogue {CATALOG_FILENAME} dans {project_dir} — rien à valider.")
        return 0

    try:
        aliases = load_catalog(project_dir, reserved=tuple(BUILTIN), check_binary=True)
    except CatalogError as exc:
        error(f"{path} : catalogue invalide.")
        for line in str(exc).splitlines():
            error(line)
        return 1

    success(f"{path} : catalogue valide ({len(aliases)} commande(s)).")

    for name in sorted(aliases):
        alias = aliases[name]
        lock = " — verrou de test exigé" if alias.requires_lock else ""
        info(f"  {name} — {alias.description}{lock}")

    return 0
