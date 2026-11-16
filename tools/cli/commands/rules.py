"""Commande `rule` : délégation à `tools/rule_config/` (CLI identique)."""

from __future__ import annotations

from pathlib import Path

from common.console import error, info, success
from common.errors import CommandError
from common.paths import MODULES_DIR, PROG
from common.sources import source_flags
from instance.envfile import write_env
from rule_config.cli import main as rule_main

from . import run_shim


def _run(argv: list[str]) -> int:
    return run_shim(rule_main, argv)


def _base() -> list[str]:
    # rule_py préfixe toujours les catalogues (toutes sources) et modules.
    return [*source_flags("--rules-dir", "rules"),
            "--modules-dir", str(MODULES_DIR),
            *source_flags("--skills-dir", "skills")]


def cmd_rule(args: list[str]) -> int:
    action = args[0] if args else ""
    rest = args[1:]

    if action == "info":
        if not rest:
            raise CommandError(f"Usage : {PROG} rule info <nom>")
        return _run([*_base(), "info", *rest])

    if action == "list":
        # rule list [<projet>] : sans projet, état des règles du dépôt.
        if rest:
            project = Path(rest[0]).resolve()
            if not project.is_dir():
                raise CommandError(f"Le projet n'existe pas : {rest[0]}")
            inst = write_env(project)
            return _run([*_base(), "list", "--config-dir", str(inst.config_dir)])
        return _run([*_base(), "list"])

    if action in ("enable", "disable", "generate"):
        if not rest:
            raise CommandError(f"Usage : {PROG} rule {action} <projet> [nom...]")
        project_arg, names = rest[0], rest[1:]
        project = Path(project_arg).resolve()
        if not project.is_dir():
            raise CommandError(f"Le projet n'existe pas : {project_arg}")

        inst = write_env(project)
        if not (inst.config_dir / "opencode.jsonc").is_file():
            raise CommandError(
                f"Instance non initialisée : lancez d'abord {PROG} start {project_arg}"
            )

        rc = _run([*_base(), action, "--config-dir", str(inst.config_dir), *names])
        if rc:
            return rc

        success("Règles de l'instance mises à jour.")
        info(f"Redémarrez l'instance pour appliquer : {PROG} restart {project_arg}")
        return 0

    error(f"Sous-commande rule inconnue : {action or '<vide>'}")
    print()
    print("Sous-commandes : list, info, enable, disable, generate [--cascade]")
    return 1
