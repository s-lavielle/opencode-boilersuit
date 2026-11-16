"""Commande `module` : délégation à `tools/module_config/` (CLI identique)."""

from __future__ import annotations

from pathlib import Path

from common.console import error, info, success
from common.errors import CommandError
from common.paths import MODULES_DIR, PROG
from common.sources import source_flags
from instance.envfile import write_env
from module_config.cli import main as module_main

from . import run_shim


def _run(argv: list[str]) -> int:
    return run_shim(module_main, argv)


def cmd_module(args: list[str]) -> int:
    action = args[0] if args else ""
    rest = args[1:]

    if action == "info":
        if not rest:
            raise CommandError(f"Usage : {PROG} module info <nom>")
        return _run(["info", "--modules-dir", str(MODULES_DIR), *rest])

    if action == "list":
        # module list [<projet>] : sans projet, état des modules du dépôt.
        if rest:
            project = Path(rest[0]).resolve()
            if not project.is_dir():
                raise CommandError(f"Le projet n'existe pas : {rest[0]}")
            inst = write_env(project)
            return _run([
                "list", "--modules-dir", str(MODULES_DIR),
                "--config-dir", str(inst.config_dir),
            ])
        return _run(["list", "--modules-dir", str(MODULES_DIR)])

    if action in ("enable", "disable", "generate"):
        if not rest:
            raise CommandError(f"Usage : {PROG} module {action} <projet> [nom...]")
        project_arg, names = rest[0], rest[1:]
        project = Path(project_arg).resolve()
        if not project.is_dir():
            raise CommandError(f"Le projet n'existe pas : {project_arg}")

        inst = write_env(project)
        if not (inst.config_dir / "opencode.jsonc").is_file():
            raise CommandError(
                f"Instance non initialisée : lancez d'abord {PROG} start {project_arg}"
            )

        rc = _run([
            action, "--modules-dir", str(MODULES_DIR),
            *source_flags("--skills-dir", "skills"),
            *source_flags("--rules-dir", "rules"),
            "--config-dir", str(inst.config_dir), *names,
        ])
        if rc:
            return rc

        success("Configuration de l'instance mise à jour.")
        info(f"Redémarrez l'instance pour appliquer : {PROG} restart {project_arg}")
        return 0

    error(f"Sous-commande module inconnue : {action or '<vide>'}")
    print()
    print("Sous-commandes : list, info, enable, disable, generate [--cascade]")
    return 1
