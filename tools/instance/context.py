"""Contexte projet d'une instance (fichier `project-context.yaml`).

Quatre gestes, repris du bash :
- `init_project_context` : copie l'exemple si le contexte est absent ;
- `sync_agent_context` : duplique contexte + état vers `<projet>/agent/context/`
  (l'agent n'a pas accès au HOME d'instance) ;
- `show_context_state` : affiche le résumé et régénère le fichier d'état ;
  jamais bloquant ;
- `validate_context_report` : rapport détaillé, propage le code du
  validateur (0 complet, 1 incomplet, 2 absent, 3 erreur).
"""

from __future__ import annotations

import shutil

from common.console import info, warn
from common.errors import CommandError
from common.paths import CONFIG_TEMPLATE_DIR, CONTEXTS_DIR
from instance.identity import Instance
from project_context.cli import main as context_main

CONTEXT_SCHEMA = CONFIG_TEMPLATE_DIR / "project-context.schema.json"
CONTEXT_EXAMPLE = CONFIG_TEMPLATE_DIR / "project-context.example.yaml"


def init_project_context(instance: Instance) -> bool:
    """Crée le squelette du contexte s'il n'existe pas encore."""
    if instance.context_file.is_file() or not CONTEXT_EXAMPLE.is_file():
        return False
    instance.context_file.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(CONTEXT_EXAMPLE, instance.context_file)
    info(f"Contexte projet initialisé : {instance.context_file}")
    return True


def sync_agent_context(instance: Instance) -> None:
    """Copie contexte + état vers `<projet>/agent/context/` (duplication assumée)."""
    agent_dir = instance.project_dir / "agent" / "context"
    agent_dir.mkdir(parents=True, exist_ok=True)
    if instance.context_status_file.is_file():
        shutil.copyfile(instance.context_status_file, agent_dir / "project-context.status")
    if instance.context_file.is_file():
        shutil.copyfile(instance.context_file, agent_dir / "project-context.yaml")


def show_context_state(instance: Instance) -> None:
    """Résumé + fichier d'état. Jamais bloquant : un contexte absent n'arrête rien."""
    try:
        context_main([
            "--context", str(instance.context_file),
            "--config-dir", str(instance.config_dir),
            "--status-file", str(instance.context_status_file),
            "--summary",
        ])
    except SystemExit:  # argparse du validateur
        pass
    except Exception as exc:  # noqa: BLE001 — informatif uniquement
        warn(f"Contexte projet : validation ignorée ({exc}).")


def validate_context_report(instance: Instance) -> int:
    """Rapport détaillé. Retourne 0 complet, 1 incomplet, 2 absent, 3 erreur.

    Le schéma est assemblé depuis les fragments du catalogue (`contexts/`),
    selon l'état de l'instance (manifeste `contexts.yaml`) — voir
    project_context/assembly.py.
    """
    if not CONTEXTS_DIR.is_dir():
        raise CommandError(
            f"Catalogue de fragments introuvable : {CONTEXTS_DIR}", exit_code=3)
    try:
        return context_main([
            "--context", str(instance.context_file),
            "--config-dir", str(instance.config_dir),
            "--status-file", str(instance.context_status_file),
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
