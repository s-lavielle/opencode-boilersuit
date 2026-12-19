"""Commande `module` : les modules du socle, un jeu de commandes.

Sous-commandes :
  module list [<projet>] [--json]
  module info <nom> [--json]
  module enable <projet> <nom>... [--cascade] [--review] [--json]
  module disable <projet> <nom>... [--cascade] [--force] [--json]
  module generate <projet> [--json]
  module check [<projet>] [--json]
  module active [<projet>]
  module servers [<projet>]
  module refresh-rules <projet>

Le socle ne gère qu'une famille d'assets — les modules. Les familles
skill, rule et settings vivent dans l'outillage complémentaire
(hors socle).
"""

from __future__ import annotations

from pathlib import Path

from assets.cli import main as asset_main
from common.console import error, info, success
from common.errors import CommandError
from common.paths import PROG
from common.sources import asset_flags
from instance.aliases import resolve_project
from instance.envfile import write_env

from . import run_shim

NEEDS_PROJECT = {
    "enable", "disable", "generate", "refresh-rules",
}
NEEDS_NAME = {"info", "enable", "disable"}
USAGE = {
    "list": f"{PROG} module list [<projet>]",
    "info": f"{PROG} module info <nom>",
    "enable": f"{PROG} module enable <projet> <nom>... [--cascade] [--review]",
    "disable": f"{PROG} module disable <projet> <nom>... [--cascade] [--force]",
    "generate": f"{PROG} module generate <projet>",
    "check": f"{PROG} module check [<projet>]",
    "active": f"{PROG} module active [<projet>]",
    "servers": f"{PROG} module servers [<projet>]",
    "refresh-rules": f"{PROG} module refresh-rules <projet>",
}


def _split_flags(argv: list[str]) -> tuple[dict, list[str]]:
    """Sépare les options (--cascade, --json) des positionnels.

    Les options sont acceptées partout.
    """
    flags: dict = {}
    pos: list[str] = []
    i = 0
    while i < len(argv):
        arg = argv[i]
        if arg == "--cascade":
            flags["cascade"] = True
            i += 1
            continue
        if arg == "--review":
            flags["review"] = True
            i += 1
            continue
        if arg == "--force":
            flags["force"] = True
            i += 1
            continue
        if arg == "--json":
            flags["json"] = True
            i += 1
            continue
        if arg.startswith("-"):
            raise CommandError(f"Option inconnue : {arg}")
        pos.append(arg)
        i += 1
    return flags, pos


def _engine_argv(action: str, flags: dict, names: list[str],
                 config_dir: str | None) -> list[str]:
    argv = [action, *asset_flags()]
    if config_dir:
        argv += ["--config-dir", config_dir]
    if flags.get("cascade"):
        argv += ["--cascade"]
    if flags.get("review"):
        argv += ["--review"]
    if flags.get("force"):
        argv += ["--force"]
    if flags.get("json"):
        argv += ["--json"]
    return argv + list(names)


def cmd_module(args: list[str]) -> int:
    flags, pos = _split_flags(args)
    action = pos[0] if pos else ""
    rest = pos[1:]
    if action not in USAGE:
        error(f"Sous-commande module inconnue : {action or '<vide>'}")
        print()
        print("Sous-commandes : list, info, enable, disable, generate, "
              "check, active, servers, refresh-rules")
        return 1

    # Répartition projet / noms selon l'action.
    project_arg = ""
    names: list[str] = []
    if action in ("list", "check", "active", "servers"):
        if rest:
            project_arg, names = rest[0], rest[1:]
    elif action in ("info",):
        names = list(rest)
    else:  # enable, disable, generate, refresh-rules
        if rest:
            project_arg, names = rest[0], rest[1:]

    if action in NEEDS_NAME and not names:
        raise CommandError(f"Usage : {USAGE[action]}")
    if action in ("info",) and len(names) > 1:
        raise CommandError(f"Usage : {USAGE[action]}")
    if action in NEEDS_PROJECT and not project_arg:
        raise CommandError(f"Usage : {USAGE[action]}")
    if action == "list" and names:
        raise CommandError(f"Usage : {USAGE[action]}")

    config_dir = None
    if project_arg:
        project = resolve_project(project_arg)
        inst = write_env(project)
        config_dir = str(inst.config_dir)
        if action in NEEDS_PROJECT and not (inst.config_dir / "opencode.jsonc").is_file():
            raise CommandError(
                f"Instance non initialisée : lancez d'abord {PROG} start {project_arg}")

    rc = run_shim(asset_main, _engine_argv(action, flags, names, config_dir))
    if rc:
        return rc

    if action in ("enable", "disable", "generate"):
        success("Modules de l'instance mis à jour.")
        info(f"Redémarrez l'instance pour appliquer : {PROG} restart {project_arg}")
    elif action == "refresh-rules":
        success("Règles des modules resynchronisées.")
    return 0
