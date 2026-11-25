"""Commande `sync` + orchestration de la synchronisation commune.

`sync_common_config` est appelé par `sync`, `start` et `restart` :
- copie AGENTS.md, génère le schéma de contexte assemblé ;
- resynchronise les assets actifs depuis les catalogues (`asset
  generate` par famille, `asset refresh-rules` pour les modules).

Jamais touché : `opencode.jsonc` local (hors régions générées),
`project-settings.yaml`, `modules.yaml`, `skills.yaml`, `rules.yaml`,
`settings.yaml`, `service.json`.
"""

from __future__ import annotations

import io
import shutil
from contextlib import redirect_stdout
from pathlib import Path

from assets.cli import main as asset_main
from common.console import success
from common.gitinfo import template_check_branch
from common.paths import CONFIG_TEMPLATE_DIR
from common.sources import asset_flags
from instance.settings import init_project_settings, show_settings_state, sync_agent_settings
from instance.envfile import write_env
from instance.identity import Instance
from profile_config.cli import main as profile_main

from .profiles import base_flags as profile_base_flags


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
        CONFIG_TEMPLATE_DIR / "project-settings.example.yaml",
        config_dir / "project-settings.example.yaml",
    )
    # Le schéma YAML (listes de chemins) a été remplacé par le JSON
    # Schema : retirer l'ancienne copie des instances existantes.
    (config_dir / "project-settings.schema.yaml").unlink(missing_ok=True)

    def argv(action: str, family: str) -> list[str]:
        return [action, "--type", family, *asset_flags(),
                "--config-dir", str(config_dir)]

    # Schéma de contexte : généré depuis le catalogue de fragments
    # `contexts/` selon l'état de l'instance (manifeste settings.yaml),
    # pour l'édition (IDE) et au plus près de la validation.
    _run_bested_effort(asset_main, argv("generate", "settings"))

    # Skills : seuls les skills actifs de l'instance sont copiés depuis le
    # catalogue `skills/` du dépôt. L'état est piloté par le manifeste
    # skills.yaml ; les skills dont une dépendance n'est pas satisfaite
    # sont signalés à chaque synchro.
    _run_bested_effort(asset_main, argv("generate", "skill"))

    # Modules : région mcp+plugins (plugins cœur + plugins de modules),
    # copies règles/plugins des modules actifs, règles assemblées.
    # `generate module` est un sur-ensemble de `refresh-rules module`.
    _run_bested_effort(asset_main, argv("generate", "module"))

    # Règles du noyau : seules les règles actives de l'instance sont
    # copiées depuis le catalogue `rules/` (frontmatter retiré) ; la
    # région `instructions` du opencode.jsonc et le AGENTS.md suivent.
    # L'état est piloté par le manifeste rules.yaml.
    _run_bested_effort(asset_main, argv("generate", "rule"))

    # Plugin profiles : installé (copie propre) et alimenté — fermetures
    # de profils précalculées et table de masquage des serveurs MCP.
    _run_bested_effort(profile_main, ["generate", *profile_base_flags(),
                                      "--config-dir", str(config_dir)])

    success("Configuration commune synchronisée.")


def cmd_sync(project_dir: Path) -> int:
    inst = write_env(project_dir)
    sync_common_config(inst)
    init_project_settings(inst)
    show_settings_state(inst)
    sync_agent_settings(inst)
    return 0
