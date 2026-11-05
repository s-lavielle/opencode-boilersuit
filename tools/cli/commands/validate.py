"""Commande `validate-context` : rapport détaillé du contexte projet."""

from __future__ import annotations

from pathlib import Path

from instance.context import validate_context_report
from instance.envfile import write_env


def cmd_validate(project_dir: Path) -> int:
    inst = write_env(project_dir)
    return validate_context_report(inst)
