"""Commande `sync` + orchestration de la synchronisation commune.

`sync_common_config` est appelé par `sync`, `start` et `restart` :
- copie le template AGENTS.md dans l'instance ;
- resynchronise les modules actifs depuis le catalogue (`asset generate
  --type module` : régions générées du `opencode.jsonc` — serveurs MCP,
  plugins, règles de modules dans `instructions` —, copies
  règles/plugins, installation des plugins cœur) ;
- exécute le hook `config.d/hooks/post-sync` s'il existe (couture
  d'extension : un outil externe y branche sa génération de config).

Jamais touché : `opencode.jsonc` local hors régions générées,
`service.json`.
"""

from __future__ import annotations

import io
import os
import shutil
import subprocess
from contextlib import redirect_stdout
from pathlib import Path

from assets.cli import main as asset_main
from common.console import info, success
from common.gitinfo import template_check_branch
from common.paths import CONFIG_TEMPLATE_DIR, POST_SYNC_HOOK, REPO_ROOT
from common.sources import asset_flags
from instance.envfile import write_env
from instance.home import init_project_home
from instance.identity import Instance


def _run_bested_effort(func, argv: list[str]) -> None:
    """Équivalent du `... || true` bash (sortie visible, jamais bloquant)."""
    try:
        func(argv)
    except (SystemExit, Exception):  # noqa: BLE001 — jamais bloquant
        pass


def run_post_sync_hook(instance: Instance) -> None:
    """Exécute `config.d/hooks/post-sync` si présent — jamais bloquant.

    Le hook reçoit l'identité de l'instance en environnement
    (OPENCODE_PROJECT, OPENCODE_HOME, OPENCODE_PORT, OPENCODE_CONFIG_DIR) ;
    il est libre de générer ce qu'il veut dans la config de l'instance.
    Aucun hook par défaut : le socle n'en exécute aucun.
    """
    if not (POST_SYNC_HOOK.is_file() and os.access(POST_SYNC_HOOK, os.X_OK)):
        return
    env = {
        **os.environ,
        "OPENCODE_PROJECT": str(instance.project_dir),
        "OPENCODE_HOME": str(instance.home),
        "OPENCODE_PORT": str(instance.port),
        "OPENCODE_CONFIG_DIR": str(instance.config_dir),
    }
    try:
        result = subprocess.run(
            [str(POST_SYNC_HOOK)], cwd=REPO_ROOT, env=env, check=False
        )
    except OSError:
        return
    if result.returncode != 0:
        info(f"Hook post-sync : terminé avec le code {result.returncode} (non bloquant).")


def sync_common_config(instance: Instance) -> None:
    config_dir = instance.config_dir
    template_check_branch()

    # Le template d'instance d'ABORD (idempotent) : la génération des
    # régions a besoin du `opencode.jsonc` pour y écrire. Sans cet ordre,
    # un premier `start` d'instance neuve lançait la génération avant la
    # copie du template — « instance non initialisée : rien à régénérer »
    # — puis copiait un template à la région `mcp` vide : le serveur
    # démarrait sans aucun MCP (« No MCP servers configured », constaté
    # le 2026-12-18 sur un test réel).
    init_project_home(instance)

    shutil.copyfile(CONFIG_TEMPLATE_DIR / "AGENTS.md", config_dir / "AGENTS.md")

    # Modules : région mcp+plugins, région `module-rules` du champ
    # `instructions`, copies règles/plugins des modules actifs, plugins
    # cœur installés, orphelins purgés.
    _run_bested_effort(asset_main, [
        "generate", "--type", "module",
        *asset_flags(),
        "--config-dir", str(config_dir),
    ])

    # Couture d'extension : un outil externe peut générer sa config ici.
    run_post_sync_hook(instance)

    success("Configuration commune synchronisée.")


def cmd_sync(project_dir: Path) -> int:
    inst = write_env(project_dir)
    sync_common_config(inst)
    return 0
