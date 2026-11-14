"""Commande `runtime` : choix persistant du mode d'exécution (checkout).

`runtime host|container` enregistre la préférence du checkout ; la
variable OPENCODE_PROJECT_RUNTIME reste le forçage ponctuel par
commande et prime sur le fichier (voir common/runtime.py).
"""

from __future__ import annotations

import os

from common import runtime as runtime_mod
from common.console import info, success, warn
from common.errors import CommandError
from common.paths import OUTILLAGE_IMAGE, PROG


def cmd_runtime(args: list[str]) -> int:
    action = args[0] if args else "status"
    rest = args[1:]

    if action == "status" and not rest:
        return _status()

    if action in (runtime_mod.MODE_HOST, runtime_mod.MODE_CONTAINER) and not rest:
        return _set(action)

    raise CommandError(f"Usage : {PROG} runtime [host|container|status]")


def _status() -> int:
    print(f"Mode d'exécution : {runtime_mod.runtime_mode()} "
          f"(source : {runtime_mod.runtime_source()})")
    if runtime_mod.RUNTIME_FILE.is_file():
        print(f"Préférence du checkout : {runtime_mod.RUNTIME_FILE}")
    return 0


def _set(mode: str) -> int:
    env = os.environ.get("OPENCODE_PROJECT_RUNTIME")
    runtime_mod.set_runtime_mode(mode)
    success(f"Mode d'exécution : {mode} (enregistré pour ce checkout).")
    if env and env != mode:
        warn(f"OPENCODE_PROJECT_RUNTIME={env} est défini dans cet environnement :")
        warn("il prime sur la préférence enregistrée pour les commandes de ce shell.")
    if mode == runtime_mod.MODE_CONTAINER:
        info(f"L'image doit exister : {PROG} outillage build ({OUTILLAGE_IMAGE}).")
    return 0
