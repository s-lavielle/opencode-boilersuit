"""Commande `skill` : délégation à `tools/skill_config/` (CLI identique)."""

from __future__ import annotations

from pathlib import Path

from common.console import error, info, success
from common.errors import CommandError
from common.paths import MODULES_DIR, PROG, RULES_DIR, SKILLS_DIR
from instance.envfile import write_env
from skill_config.cli import main as skill_main


def _run(argv: list[str]) -> int:
    try:
        return skill_main(argv)
    except SystemExit as exc:
        return int(exc.code or 0)


def _base() -> list[str]:
    # skill_py préfixe toujours les répertoires catalogue et modules.
    return ["--skills-dir", str(SKILLS_DIR), "--modules-dir", str(MODULES_DIR),
            "--rules-dir", str(RULES_DIR)]


def cmd_skill(args: list[str]) -> int:
    action = args[0] if args else ""
    rest = args[1:]

    if action == "info":
        if not rest:
            raise CommandError(f"Usage : {PROG} skill info <nom>")
        return _run([*_base(), "info", *rest])

    if action == "list":
        # skill list [<projet>] : sans projet, état des skills du dépôt.
        if rest:
            project = Path(rest[0]).resolve()
            if not project.is_dir():
                raise CommandError(f"Le projet n'existe pas : {rest[0]}")
            inst = write_env(project)
            return _run([*_base(), "list", "--config-dir", str(inst.config_dir)])
        return _run([*_base(), "list"])

    if action in ("enable", "disable", "generate"):
        if not rest:
            raise CommandError(f"Usage : {PROG} skill {action} <projet> [nom...]")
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

        success("Skills de l'instance mis à jour.")
        info(f"Redémarrez l'instance pour appliquer : {PROG} restart {project_arg}")
        return 0

    error(f"Sous-commande skill inconnue : {action or '<vide>'}")
    print()
    print("Sous-commandes : list, info, enable, disable, generate [--cascade]")
    return 1
