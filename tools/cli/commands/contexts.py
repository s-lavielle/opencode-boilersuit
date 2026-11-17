"""Commande `context` : délégation à `tools/context_config/` (CLI identique)."""

from __future__ import annotations

from pathlib import Path

from common.console import error, info, success
from common.errors import CommandError
from common.paths import MODULES_DIR, PROG
from common.sources import source_flags
from context_config.cli import main as context_main
from instance.envfile import write_env

from . import run_shim


def _run(argv: list[str]) -> int:
    return run_shim(context_main, argv)


def _base() -> list[str]:
    # context_py préfixe toujours les catalogues (toutes sources) et modules.
    return [*source_flags("--contexts-dir", "contexts"),
            "--modules-dir", str(MODULES_DIR),
            *source_flags("--skills-dir", "skills"),
            *source_flags("--rules-dir", "rules")]


def cmd_context(args: list[str]) -> int:
    action = args[0] if args else ""
    rest = args[1:]

    if action == "info":
        if not rest:
            raise CommandError(f"Usage : {PROG} context info <nom>")
        return _run([*_base(), "info", *rest])

    if action == "list":
        # context list [<projet>] : sans projet, état des fragments du dépôt.
        if rest:
            project = Path(rest[0]).resolve()
            if not project.is_dir():
                raise CommandError(f"Le projet n'existe pas : {rest[0]}")
            inst = write_env(project)
            return _run([*_base(), "list", "--config-dir", str(inst.config_dir)])
        return _run([*_base(), "list"])

    if action == "check":
        # context check [<projet>] : cohérence du catalogue (+ état si projet).
        if rest:
            project = Path(rest[0]).resolve()
            if not project.is_dir():
                raise CommandError(f"Le projet n'existe pas : {rest[0]}")
            inst = write_env(project)
            return _run([*_base(), "check", "--config-dir", str(inst.config_dir)])
        return _run([*_base(), "check"])

    if action in ("enable", "disable", "generate"):
        if not rest:
            raise CommandError(f"Usage : {PROG} context {action} <projet> [nom...]")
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

        success("Fragments de contexte de l'instance mis à jour.")
        info(f"Redémarrez l'instance pour appliquer : {PROG} restart {project_arg}")
        return 0

    error(f"Sous-commande context inconnue : {action or '<vide>'}")
    print()
    print("Sous-commandes : list, info, enable, disable, generate, check [--cascade]")
    return 1
