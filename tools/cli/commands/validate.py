"""Commande `validate-settings` : rapport détaillé des settings du projet.

L'ancien nom `validate-context` reste accepté une version (alias
déprécié, voir parser.py)."""

from __future__ import annotations

from pathlib import Path

from instance.settings import validate_settings_report
from instance.envfile import write_env


def cmd_validate(project_dir: Path) -> int:
    inst = write_env(project_dir)
    return validate_settings_report(inst)
