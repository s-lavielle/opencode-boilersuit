"""Contexte projet d'une instance (fichier `project-settings.yaml`).

Quatre gestes, repris du bash :
- `init_project_settings` : copie l'exemple si le contexte est absent ;
- `sync_agent_context` : duplique contexte + état vers `<projet>/agent/context/`
  (l'agent n'a pas accès au HOME d'instance) ;
- `show_context_state` : affiche le résumé et régénère le fichier d'état ;
  jamais bloquant ;
- `validate_settings_report` : rapport détaillé, propage le code du
  validateur (0 complet, 1 incomplet, 2 absent, 3 erreur).
"""

from __future__ import annotations

import shutil

from common.console import info, warn
from common.errors import CommandError
from common.paths import CONFIG_TEMPLATE_DIR, SETTINGS_DIR
from instance.identity import Instance
from project_settings.cli import main as settings_main

CONTEXT_SCHEMA = CONFIG_TEMPLATE_DIR / "project-settings.schema.json"
CONTEXT_EXAMPLE = CONFIG_TEMPLATE_DIR / "project-settings.example.yaml"


def init_project_settings(instance: Instance) -> bool:
    """Crée le squelette du contexte s'il n'existe pas encore."""
    if instance.settings_file.is_file() or not CONTEXT_EXAMPLE.is_file():
        return False
    instance.settings_file.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(CONTEXT_EXAMPLE, instance.settings_file)
    info(f"Contexte projet initialisé : {instance.settings_file}")
    return True


def sync_agent_context(instance: Instance) -> None:
    """Copie contexte + état vers `<projet>/agent/context/` (duplication assumée)."""
    agent_dir = instance.project_dir / "agent" / "settings"
    agent_dir.mkdir(parents=True, exist_ok=True)
    if instance.settings_status_file.is_file():
        shutil.copyfile(instance.settings_status_file, agent_dir / "project-settings.status")
    if instance.settings_file.is_file():
        shutil.copyfile(instance.settings_file, agent_dir / "project-settings.yaml")


def show_context_state(instance: Instance) -> None:
    """Résumé + fichier d'état. Jamais bloquant : un contexte absent n'arrête rien."""
    try:
        settings_main([
            "--settings", str(instance.settings_file),
            "--config-dir", str(instance.config_dir),
            "--status-file", str(instance.settings_status_file),
            "--summary",
        ])
    except SystemExit:  # argparse du validateur
        pass
    except Exception as exc:  # noqa: BLE001 — informatif uniquement
        warn(f"Contexte projet : validation ignorée ({exc}).")


def validate_settings_report(instance: Instance) -> int:
    """Rapport détaillé. Retourne 0 complet, 1 incomplet, 2 absent, 3 erreur.

    Le schéma est assemblé depuis les fragments du catalogue (`contexts/`),
    selon l'état de l'instance (manifeste `settings.yaml`) — voir
    project_settings/assembly.py.
    """
    if not SETTINGS_DIR.is_dir():
        raise CommandError(
            f"Catalogue de fragments introuvable : {SETTINGS_DIR}", exit_code=3)
    try:
        return settings_main([
            "--settings", str(instance.settings_file),
            "--config-dir", str(instance.config_dir),
            "--status-file", str(instance.settings_status_file),
        ])
    except SystemExit as exc:  # argparse du validateur
        code = exc.code
        if code is None:
            return 0
        if isinstance(code, int):
            return code
        return 3  # SystemExit(message) : erreur, jamais un crash
    except Exception as exc:  # noqa: BLE001
        raise CommandError(str(exc), exit_code=3) from exc
