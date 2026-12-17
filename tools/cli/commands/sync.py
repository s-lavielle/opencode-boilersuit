"""Commande `sync` + orchestration de la synchronisation commune.

`sync_common_config` est appelé par `sync`, `start` et `restart` :
- copie le template AGENTS.md dans l'instance ;
- installe les plugins cœur (`plugins/`) dans l'instance ;
- exécute le hook `config.d/hooks/post-sync` s'il existe (couture
  d'extension : un outil externe y branche sa génération de config).

Jamais touché : `opencode.jsonc` local (initialisé une fois par
`init_project_home`), `service.json`.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

from common.console import info, success
from common.gitinfo import template_check_branch
from common.paths import CONFIG_TEMPLATE_DIR, POST_SYNC_HOOK, REPO_ROOT
from instance.envfile import write_env
from instance.identity import Instance
from instance.plugins import install as install_plugins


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

    shutil.copyfile(CONFIG_TEMPLATE_DIR / "AGENTS.md", config_dir / "AGENTS.md")

    # Plugins cœur : copie propre dans l'instance, orphelins purgés.
    install_plugins(config_dir)

    # Couture d'extension : un outil externe peut générer sa config ici.
    run_post_sync_hook(instance)

    success("Configuration commune synchronisée.")


def cmd_sync(project_dir: Path) -> int:
    inst = write_env(project_dir)
    sync_common_config(inst)
    return 0
