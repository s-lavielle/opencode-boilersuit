"""Commande `sync` + orchestration de la synchronisation commune.

`sync_common_config` est appelé par `sync`, `start` et `restart` :
- copie AGENTS.md, génère le schéma de contexte assemblé ;
- resynchronise les skills actifs depuis le catalogue (`skill_config`) ;
- recopie les règles des modules actifs (`module_config`) ;
- resynchronise les règles actives du noyau (`rule_config`).

Jamais touché : `opencode.jsonc` local (hors régions générées),
`project-context.yaml`, `modules.yaml`, `skills.yaml`, `rules.yaml`,
`contexts.yaml`, `service.json`.
"""

from __future__ import annotations

import io
import shutil
from contextlib import redirect_stdout
from pathlib import Path

from common.console import success
from common.gitinfo import template_check_branch
from common.paths import CONFIG_TEMPLATE_DIR, MODULES_DIR
from common.sources import source_flags
from context_config.cli import main as context_main
from instance.context import init_project_context, show_context_state, sync_agent_context
from instance.envfile import write_env
from instance.identity import Instance
from module_config.cli import main as module_main
from rule_config.cli import main as rule_main
from skill_config.cli import main as skill_main


def _run_silenced(func, argv: list[str]) -> None:
    """Équivalent du `... >/dev/null || true` bash (sortie avalée, jamais bloquante)."""
    try:
        with redirect_stdout(io.StringIO()):
            func(argv)
    except (SystemExit, Exception):  # noqa: BLE001 — jamais bloquant
        pass


def _run_bested_effort(func, argv: list[str]) -> None:
    """Équivalent du `... || true` bash (sortie visible, jamais bloquant)."""
    try:
        func(argv)
    except (SystemExit, Exception):  # noqa: BLE001 — jamais bloquant
        pass


def sync_common_config(instance: Instance) -> None:
    config_dir = instance.config_dir
    template_check_branch()

    (config_dir / "skills").mkdir(parents=True, exist_ok=True)
    (config_dir / "rules").mkdir(parents=True, exist_ok=True)

    shutil.copyfile(CONFIG_TEMPLATE_DIR / "AGENTS.md", config_dir / "AGENTS.md")
    shutil.copyfile(
        CONFIG_TEMPLATE_DIR / "project-context.example.yaml",
        config_dir / "project-context.example.yaml",
    )
    # Le schéma YAML (listes de chemins) a été remplacé par le JSON
    # Schema : retirer l'ancienne copie des instances existantes.
    (config_dir / "project-context.schema.yaml").unlink(missing_ok=True)

    # Schéma de contexte : généré depuis le catalogue de fragments
    # `contexts/` selon l'état de l'instance (manifeste contexts.yaml),
    # pour l'édition (IDE) et au plus près de la validation.
    _run_bested_effort(context_main, [
        "generate",
        *source_flags("--contexts-dir", "contexts"),
        "--modules-dir", str(MODULES_DIR),
        *source_flags("--skills-dir", "skills"),
        *source_flags("--rules-dir", "rules"),
        "--config-dir", str(config_dir),
    ])

    # Skills : seuls les skills actifs de l'instance sont copiés depuis le
    # catalogue `skills/` du dépôt. L'état est piloté par le manifeste
    # skills.yaml ; les skills dont une dépendance n'est pas satisfaite
    # sont signalés à chaque synchro.
    _run_bested_effort(skill_main, [
        "generate",
        *source_flags("--skills-dir", "skills"),
        "--modules-dir", str(MODULES_DIR),
        *source_flags("--rules-dir", "rules"),
        "--config-dir", str(config_dir),
    ])

    # Règles des modules actifs : re-copiées depuis les définitions du
    # dépôt à chaque synchro (sortie avalée, comme le bash).
    _run_silenced(module_main, [
        "refresh-rules",
        "--modules-dir", str(MODULES_DIR),
        "--config-dir", str(config_dir),
    ])

    # Règles du noyau : seules les règles actives de l'instance sont
    # copiées depuis le catalogue `rules/` (frontmatter retiré) ; la
    # région `instructions` du opencode.jsonc et le AGENTS.md suivent.
    # L'état est piloté par le manifeste rules.yaml.
    _run_bested_effort(rule_main, [
        "generate",
        *source_flags("--rules-dir", "rules"),
        "--modules-dir", str(MODULES_DIR),
        *source_flags("--skills-dir", "skills"),
        "--config-dir", str(config_dir),
    ])

    success("Configuration commune synchronisée.")


def cmd_sync(project_dir: Path) -> int:
    inst = write_env(project_dir)
    sync_common_config(inst)
    init_project_context(inst)
    show_context_state(inst)
    sync_agent_context(inst)
    return 0
