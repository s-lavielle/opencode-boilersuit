"""Fichier d'environnement d'instance (`.env.d/<id>.env`).

Le fichier est réécrit intégralement à chaque `write_env` (le bash le
faisait déjà) mais le `OPENCODE_PASSWORD` existant est TOUJOURS conservé :
il est relu avant réécriture. Le contenu n'est jamais exécuté (`source`),
uniquement analysé ligne par ligne.
"""

from __future__ import annotations

import os
import secrets
from pathlib import Path

from common.paths import ENV_DIR, HOME_BASE, SKILL_DISTILLER_PORT_OFFSET
from instance import ports as ports_mod
from instance.home import write_service_config
from instance.identity import Instance, make_instance

OPENCODE_PASSWORD_KEY = "OPENCODE_PASSWORD"

# Conteneur applicatif du projet : service Compose exécuté par le runner
# (`project-runner`) et utilisateur d'exécution des commandes. Convention
# par défaut `app` / `app` ; les settings du projet (`app_container.service`
# / `app_container.user`) peuvent la dépasser pour une stack qui nomme
# autrement son service. Propagés vers `.env.d/<id>.env` (clés
# APP_SERVICE / APP_USER) pour que le runner les lise sans YAML.
DEFAULT_APP_SERVICE = "app"
DEFAULT_APP_USER = "app"


def _app_container_settings(instance: Instance) -> tuple[str, str]:
    """(service, utilisateur) du conteneur applicatif déclarés dans les settings.

    Lit le settings de l'instance, avec repli sur son miroir
    `<projet>/agent/settings/`. Valeurs absentes ou settings illisible :
    défauts `app` / `app`, jamais bloquant — la propagation doit toujours
    produire des clés lisibles par le runner.
    """
    candidates = (
        instance.settings_file,
        instance.project_dir / "agent" / "settings" / "project-settings.yaml",
    )

    for candidate in candidates:
        if not candidate.is_file():
            continue

        try:
            from project_settings.yaml import load_yaml_file

            data = load_yaml_file(candidate) or {}
        except Exception:  # noqa: BLE001 — settings illisible : défauts
            break

        node = data.get("app_container")

        if isinstance(node, dict):
            service = str(node.get("service") or "").strip() or DEFAULT_APP_SERVICE
            user = str(node.get("user") or "").strip() or DEFAULT_APP_USER
            return service, user

    return DEFAULT_APP_SERVICE, DEFAULT_APP_USER


def generate_password() -> str:
    return secrets.token_urlsafe(32)


def read_env_file(path: Path) -> dict[str, str]:
    """Analyse `CLE=valeur` ligne par ligne — le fichier n'est jamais exécuté."""
    values: dict[str, str] = {}
    if not path.is_file():
        return values
    for raw in path.read_text(encoding="utf-8").splitlines():
        if "=" not in raw:
            continue
        key, _, value = raw.partition("=")
        values[key] = value
    return values


def _existing_password(env_file: Path) -> str | None:
    password = read_env_file(env_file).get(OPENCODE_PASSWORD_KEY)
    return password if password else None


def write_env(project_dir: Path) -> Instance:
    """Écrit l'environnement de l'instance (équivalent `write_env` bash).

    Prérequis remplis ici : registres créés, port alloué, HOME créé,
    mot de passe préservé ou généré, `service.json` écrit.
    """
    project_dir = Path(project_dir).resolve()

    ENV_DIR.mkdir(parents=True, exist_ok=True)
    HOME_BASE.mkdir(parents=True, exist_ok=True)

    port = ports_mod.allocate_port(project_dir)
    head = make_instance(project_dir, port=port)
    head.home.mkdir(parents=True, exist_ok=True)

    password = _existing_password(head.env_file) or generate_password()
    inst = Instance(
        project_dir=head.project_dir,
        name=head.name,
        hash6=head.hash6,
        port=head.port,
        password=password,
    )

    app_service, app_user = _app_container_settings(inst)

    content = (
        f"UID={os.getuid()}\n"
        f"GID={os.getgid()}\n"
        f"OPENCODE_PROJECT={inst.project_dir}\n"
        f"OPENCODE_PORT={inst.port}\n"
        f"OPENCODE_HOME={inst.home}\n"
        f"RUNNER_SOCKET={inst.runner_socket}\n"
        f"HOST_RUNNER_SOCKET={inst.host_runner_socket}\n"
        f"APP_SERVICE={app_service}\n"
        f"APP_USER={app_user}\n"
        f"SKILL_DISTILLER_MCP_PORT={inst.port + SKILL_DISTILLER_PORT_OFFSET}\n"
        f"OPENCODE_PASSWORD={inst.password}\n"
    )
    inst.env_file.write_text(content, encoding="utf-8")

    write_service_config(inst)
    return inst
