"""État du conteneur applicatif (service `app`) de la stack Docker du projet.

Source unique partagée par le runner (server.py, webtest.py) et la CLI
boilersuit (start, status, diagnose). Le conteneur applicatif est le mode
nominal ; son absence ne bloque jamais rien : le poste fonctionne alors
en mode dégradé (git, fichiers, verrou d'essai) sans exécution dans `app`.

Par convention le service Compose s'appelle `app` et les commandes
s'exécutent avec l'utilisateur `app` (`docker exec -u app`). Un projet dont
la stack nomme autrement son service (ou son utilisateur d'exécution) le
déclare dans ses settings (`app_container.service` / `app_container.user`) :
la valeur est propagée dans `.env.d/<id>.env` par `write_env` (clés
`APP_SERVICE` / `APP_USER`) et lue ici via `projects.project_env`.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

import projects

# États normalisés du service `app`.
RUNNING = "running"
STOPPED = "stopped"
ABSENT = "absent"
UNAVAILABLE = "unavailable"

# Libellés humains, alignés sur le vocabulaire des autres états de la CLI.
LABELS = {
    RUNNING: "EN MARCHE",
    STOPPED: "ARRÊTÉ",
    ABSENT: "ABSENT",
    UNAVAILABLE: "DOCKER INDISPONIBLE",
}

# Fichiers de configuration Compose reconnus (noms historiques inclus).
COMPOSE_FILES = (
    "compose.yaml",
    "compose.yml",
    "docker-compose.yml",
    "docker-compose.yaml",
)

# Convention par défaut : service Compose `app`, utilisateur d'exécution `app`.
DEFAULT_SERVICE = "app"
DEFAULT_USER = "app"

# Clés de `.env.d/<id>.env` alimentées par `write_env` depuis les settings
# du projet (`app_container.service` / `app_container.user`).
ENV_SERVICE = "APP_SERVICE"
ENV_USER = "APP_USER"


def service_name(repo: Path) -> str:
    """Nom du service Compose du conteneur applicatif de `repo`."""
    value = projects.project_env(repo).get(ENV_SERVICE, "").strip()
    return value or DEFAULT_SERVICE


def exec_user(repo: Path) -> str:
    """Utilisateur d'exécution des commandes dans le conteneur de `repo`."""
    value = projects.project_env(repo).get(ENV_USER, "").strip()
    return value or DEFAULT_USER


def compose_env_args(repo: Path) -> list[str]:
    """Arguments `--env-file` de Compose pour l'interpolation des variables.

    Compose interpole avec le `.env` à la racine du projet ; la stack du
    poste de travail n'en a pas — ses variables vivent dans
    `.env.d/<id>.env`, que le lanceur bash source avant d'appeler Compose.
    Sans ce repli, la sonde casse sur une erreur d'interpolation
    (`invalid spec: ... empty section between colons`) et affiche
    DOCKER INDISPONIBLE au lieu de l'état réel de la stack.

    Un `.env` à la racine fait foi (interpolation autonome du projet) :
    `--env-file` le remplacerait, on ne le passe alors pas.
    """
    if (repo / ".env").is_file():
        return []

    env_file = projects.find_env_file(repo)

    return ["--env-file", str(env_file)] if env_file else []


def has_compose_file(repo: Path) -> bool:
    """True si la stack Compose du projet est déclarée dans `repo`."""
    return any((repo / name).is_file() for name in COMPOSE_FILES)


def app_container_state(repo: Path) -> tuple[str, str]:
    """(état, détail) du service applicatif de la stack du projet `repo`.

    - RUNNING     : conteneur en marche, détail = son id ;
    - STOPPED     : service existant mais arrêté (created/exited) ;
    - ABSENT      : aucune stack Compose, ou aucun service applicatif ;
    - UNAVAILABLE : Docker ou Compose injoignable, détail = cause.

    Jamais bloquant : l'état est une information, l'appelant décide du
    mode dégradé. Ne modifie rien (lecture seule, `docker compose ps`).
    """
    service = service_name(repo)

    if not has_compose_file(repo):
        return ABSENT, f"aucune stack Compose dans {repo}"

    try:
        running = subprocess.run(
            ["docker", "compose", *compose_env_args(repo), "ps", "-q", service],
            cwd=repo,
            capture_output=True,
            text=True,
            check=False,
            timeout=30,
        )
    except FileNotFoundError:
        return UNAVAILABLE, "docker est introuvable"
    except (OSError, subprocess.SubprocessError) as exc:
        return UNAVAILABLE, f"docker compose injoignable : {exc}"

    if running.returncode != 0:
        error = running.stderr.strip()

        # Compose récent refuse d'interroger un service inconnu
        # (« no such service ») : c'est un ABSENT, pas une indisponibilité
        # de Docker — sinon la sonde crie DOCKER INDISPONIBLE à tort sur
        # une stack qui tourne (constaté le 2026-11-26 sur la stack du
        # poste d'opencode-boilersuit).
        if "no such service" in error:
            return ABSENT, f"aucun service {service} dans la stack"

        return UNAVAILABLE, (error or "erreur Compose inconnue")

    container_id = running.stdout.strip()

    if container_id:
        return RUNNING, container_id

    # Pas de conteneur en marche : distinguer « service arrêté » de
    # « service absent » avec la liste tous états confondus.
    try:
        all_states = subprocess.run(
            ["docker", "compose", *compose_env_args(repo), "ps", "-a", "-q", service],
            cwd=repo,
            capture_output=True,
            text=True,
            check=False,
            timeout=30,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return UNAVAILABLE, f"docker compose injoignable : {exc}"

    if all_states.returncode != 0:
        return UNAVAILABLE, (all_states.stderr.strip() or "erreur Compose inconnue")

    if all_states.stdout.strip():
        return STOPPED, f"service {service} arrêté"

    return ABSENT, f"aucun service {service} dans la stack"


def describe(state: str, detail: str = "") -> str:
    """Ligne humaine : « EN MARCHE (abc123) » / « ARRÊTÉ (service app arrêté) »."""
    label = LABELS.get(state, state)
    return f"{label} ({detail})" if detail else label


def degraded_message(state: str, detail: str = "", service: str = DEFAULT_SERVICE) -> str:
    """Message de `run()` quand le conteneur applicatif n'est pas exécutable.

    Explique l'état, ce qui reste possible (mode dégradé) et la voie de
    retour au mode nominal. L'agent ne démarre jamais la stack lui-même :
    c'est à l'utilisateur de le décider (règle : aucun fichier de stack
    Docker du projet n'est modifié).
    """
    return (
        f"Le conteneur applicatif ({service}) n'est pas exécutable — état : {describe(state, detail)}.\n"
        "Commande non exécutée. Mode dégradé : la session reste utilisable "
        "(git, fichiers, verrou d'essai webtest) mais aucune exécution dans le conteneur.\n"
        "Pour revenir au mode nominal, demandez à l'utilisateur de démarrer la stack : "
        f"docker compose up -d {service} (il l'exécute lui-même ; ne modifiez jamais les "
        "fichiers de la stack Docker du projet)."
    )
