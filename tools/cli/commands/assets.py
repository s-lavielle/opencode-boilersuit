"""Commande `asset` : les quatre familles, un seul jeu de commandes.

Sous-commandes :
  asset list [<projet>] [--type T] [--json]
  asset info <nom> [--type T] [--json]
  asset enable <projet> <nom>... [--type T] [--cascade] [--review] [--json]
  asset disable <projet> <nom>... [--type T] [--cascade] [--force] [--json]
  asset generate <projet> [--type T] [--json]
  asset check [<projet>] [--type T] [--json]
  asset active [<projet>] [--type T]
  asset servers [<projet>]
  asset refresh-rules <projet>

`enable` demande en plus les données project-settings **manquantes** des
fragments apportés par l'asset (saisie interactive obligatoire ; sans
TTY, un requis manquant refuse l'activation avant tout changement d'état
— l'automatisation pré-remplit project-settings.yaml). Les valeurs déjà
renseignées sont signalées avec leur valeur, jamais demandées ;
`--review` les repasse toutes (assistant complet).

--type : rule | skill | module | context | all (défaut : all).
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

TYPE_VALUES = ("rule", "skill", "module", "settings", "all")

NEEDS_PROJECT = {
    "enable", "disable", "generate", "refresh-rules",
}
NEEDS_NAME = {"info", "enable", "disable"}
USAGE = {
    "list": f"{PROG} asset list [<projet>] [--type T]",
    "info": f"{PROG} asset info <nom> [--type T]",
    "enable": f"{PROG} asset enable <projet> <nom>... [--type T] [--cascade] [--review]",
    "disable": f"{PROG} asset disable <projet> <nom>... [--type T] [--cascade] [--force]",
    "generate": f"{PROG} asset generate <projet> [--type T]",
    "check": f"{PROG} asset check [<projet>] [--type T]",
    "active": f"{PROG} asset active [<projet>] [--type T]",
    "servers": f"{PROG} asset servers [<projet>]",
    "refresh-rules": f"{PROG} asset refresh-rules <projet>",
}


def _split_flags(argv: list[str]) -> tuple[dict, list[str]]:
    """Sépare les options (--type, --cascade, --json) des positionnels.

    Les options sont acceptées partout ; `--type` en exige une valeur.
    """
    flags: dict = {}
    pos: list[str] = []
    i = 0
    while i < len(argv):
        arg = argv[i]
        if arg == "--type":
            if i + 1 >= len(argv):
                raise CommandError("--type exige une valeur "
                                   f"({' | '.join(TYPE_VALUES)})")
            flags["type"] = argv[i + 1]
            i += 2
            continue
        if arg.startswith("--type="):
            flags["type"] = arg.split("=", 1)[1]
            i += 1
            continue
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
    if "type" in flags:
        argv += ["--type", flags["type"]]
    if flags.get("cascade"):
        argv += ["--cascade"]
    if flags.get("review"):
        argv += ["--review"]
    if flags.get("force"):
        argv += ["--force"]
    if flags.get("json"):
        argv += ["--json"]
    return argv + list(names)


def _check_type(flags: dict) -> None:
    value = flags.get("type")
    if value is not None and value not in TYPE_VALUES:
        raise CommandError(
            f"--type invalide : {value} (attendu : {' | '.join(TYPE_VALUES)})")


def cmd_asset(args: list[str]) -> int:
    flags, pos = _split_flags(args)
    _check_type(flags)
    action = pos[0] if pos else ""
    rest = pos[1:]
    if action not in USAGE:
        error(f"Sous-commande asset inconnue : {action or '<vide>'}")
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
        success("Assets de l'instance mis à jour.")
        info(f"Redémarrez l'instance pour appliquer : {PROG} restart {project_arg}")
    elif action == "refresh-rules":
        success("Règles des modules resynchronisées.")
    if action == "enable":
        # L'activation peut avoir renseigné les settings du projet : régénérer
        # l'état et resynchroniser la copie lisible par l'agent.
        from instance.settings import show_settings_state, sync_agent_settings

        if not flags.get("json"):
            show_settings_state(inst)
        sync_agent_settings(inst)
    return 0
