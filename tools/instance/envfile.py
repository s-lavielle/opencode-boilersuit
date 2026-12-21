"""Fichier d'environnement d'instance (`.env.d/<id>.env`).

Le fichier est réécrit intégralement à chaque `write_env` (le bash le
faisait déjà) mais deux clés existantes sont TOUJOURS préservées : le
`OPENCODE_PASSWORD` et la surcharge du conteneur applicatif
(`APP_SERVICE` / `APP_USER`). Le contenu n'est jamais exécuté (`source`),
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

# Fichier unique de variables (usage recommandé) : toutes les paires
# NOM=valeur des jetons et clés, lu une seule fois —
# docs/utilisateur/variables-environnement.md.
UNIQUE_ENV_FILE = "~/.config/opencode/boilersuit.env"

# Fichiers par famille (schéma historique) : toujours lus, à côté du
# fichier unique. Une variable doit vivre à un seul endroit.
FAMILY_ENV_FILES = (
    "~/.config/opencode/mimo-token-plan.env",
    "~/.config/opencode/ovh-ai-endpoints.env",
)

# Conteneur applicatif du projet : service Compose exécuté par le runner
# (`project-runner`) et utilisateur d'exécution des commandes. Convention
# par défaut `app` / `app` ; un projet dont la stack nomme autrement son
# service (ou son utilisateur) surcharge les clés APP_SERVICE / APP_USER
# de `.env.d/<id>.env` (préservées à la réécriture).
DEFAULT_APP_SERVICE = "app"
DEFAULT_APP_USER = "app"

# Clés préservées à la réécriture (jamais écrasées si déjà présentes).
PRESERVED_KEYS = ("APP_SERVICE", "APP_USER")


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


def expand_user_path(path: str, home: Path) -> Path:
    """`~/x` résolu depuis `home` (paramètre, pour les tests) ; sinon chemin tel quel."""
    return Path(path.replace("~", str(home), 1)) if path.startswith("~") else Path(path)


def declared_variables(paths, home: Path) -> dict[str, str]:
    """Variables déclarées par les fichiers donnés (chemins `~` ou Path) — lecture seule.

    L'ordre des chemins fait foi en cas de doublon : le dernier l'emporte,
    comme pour les `env_file` de Compose.
    """
    values: dict[str, str] = {}
    for p in paths:
        target = expand_user_path(p, home) if isinstance(p, str) else p
        if target.is_file():
            values.update(read_env_file(target))
    return values


def _existing(env_file: Path, key: str) -> str | None:
    value = read_env_file(env_file).get(key)
    return value if value else None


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

    existing = read_env_file(head.env_file)
    password = existing.get(OPENCODE_PASSWORD_KEY) or generate_password()
    app_service = existing.get("APP_SERVICE") or DEFAULT_APP_SERVICE
    app_user = existing.get("APP_USER") or DEFAULT_APP_USER

    inst = Instance(
        project_dir=head.project_dir,
        name=head.name,
        hash6=head.hash6,
        port=head.port,
        password=password,
    )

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
