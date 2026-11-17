"""Commande `profile` : délégation à `tools/profile_config/` (CLI identique)."""

from __future__ import annotations

from pathlib import Path

from common.console import error, info, success
from common.errors import CommandError
from common.paths import MODULES_DIR, PROG
from common.sources import source_flags
from instance.envfile import write_env
from profile_config.cli import main as profile_main

from . import run_shim


def _run(argv: list[str]) -> int:
    return run_shim(profile_main, argv)


def base_flags() -> list[str]:
    # profile_py préfixe toujours les catalogues (toutes sources) et modules.
    return [*source_flags("--profiles-file", "profiles.yaml"),
            "--modules-dir", str(MODULES_DIR),
            *source_flags("--skills-dir", "skills"),
            *source_flags("--rules-dir", "rules")]


def cmd_profile(args: list[str]) -> int:
    action = args[0] if args else ""
    rest = args[1:]

    if action == "info":
        if not rest:
            raise CommandError(f"Usage : {PROG} profile info <nom>")
        return _run([*base_flags(), "info", *rest])

    if action == "list":
        # profile list [<projet>] : sans projet, catalogue des profils.
        if rest:
            project = Path(rest[0]).resolve()
            if not project.is_dir():
                raise CommandError(f"Le projet n'existe pas : {rest[0]}")
            inst = write_env(project)
            return _run([*base_flags(), "list", "--config-dir", str(inst.config_dir)])
        return _run([*base_flags(), "list"])

    if action in ("enable", "disable", "generate"):
        if not rest:
            raise CommandError(f"Usage : {PROG} profile {action} <projet> [nom...]")
        project_arg, names = rest[0], rest[1:]
        project = Path(project_arg).resolve()
        if not project.is_dir():
            raise CommandError(f"Le projet n'existe pas : {project_arg}")

        inst = write_env(project)
        if not (inst.config_dir / "opencode.jsonc").is_file():
            raise CommandError(
                f"Instance non initialisée : lancez d'abord {PROG} start {project_arg}"
            )

        rc = _run([*base_flags(), action, "--config-dir", str(inst.config_dir), *names])
        if rc:
            return rc

        if action == "generate":
            success("Plugin profiles installé et données générées.")
            info("Disponible dès la prochaine session.")
        else:
            success("Profils de l'instance mis à jour.")
            info("Disponibles dès la prochaine session.")
        return 0

    error(f"Sous-commande profile inconnue : {action or '<vide>'}")
    print()
    print("Sous-commandes : list, info, enable, disable")
    return 1
