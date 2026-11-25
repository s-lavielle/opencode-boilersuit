"""HOME d'instance (`opencode-home/<id>/`) et configuration dérivée."""

from __future__ import annotations

import shutil
from pathlib import Path

from common.paths import CONFIG_TEMPLATE_DIR, SERVICE_PORT_OFFSET
from instance.identity import Instance


def service_port(port: int) -> int:
    """Port du service managé OpenCode v2, unique par instance."""
    return port + SERVICE_PORT_OFFSET


def write_service_config(instance: Instance) -> None:
    """Écrit `<config-dir>/service.json` pour le service managé OpenCode v2."""
    instance.config_dir.mkdir(parents=True, exist_ok=True)
    (instance.config_dir / "service.json").write_text(
        f'{{"port": {service_port(instance.port)}}}\n', encoding="utf-8"
    )


def init_project_home(instance: Instance) -> bool:
    """Initialise la config de l'instance au premier démarrage.

    Idempotent : le témoin est la présence de `opencode.jsonc` dans la
    copie locale. Renvoie True si l'initialisation a eu lieu.

    Attention : `opencode.jsonc` et `project-settings.yaml` locaux ne sont
    JAMAIS écrasés ensuite (la synchro ne les touche pas).
    """
    config_dir = instance.config_dir
    if (config_dir / "opencode.jsonc").is_file():
        return False

    config_dir.mkdir(parents=True, exist_ok=True)
    (instance.home / ".local" / "share" / "opencode").mkdir(parents=True, exist_ok=True)

    shutil.copytree(CONFIG_TEMPLATE_DIR, config_dir, dirs_exist_ok=True, symlinks=True)
    write_service_config(instance)
    return True
