"""Cycle de vie des runners MCP (socket Unix + pid, deux par instance).

Un **relais** (socket_server.py, partagé) sert un serveur MCP par socket :

- `project-runner` : commandes dans le conteneur applicatif (`run`) ;
- `host-runner` : alias de commandes hôtes pré-déclarés (`host_run`).

Chaque relais a son socket, son pid et son log par instance. Deux backends
d'exécution, choisis par OPENCODE_PROJECT_RUNTIME (voir common/runtime.py) :

- `host` (défaut, mode classique) : `socket_server.py` lancé via le venv du
  package du serveur (`project-runner/.venv`, `host-runner/.venv`), suivi par
  son pid ;
- `container` (mode container) : même `socket_server.py`, mais exécuté dans
  l'image d'outillage (`Dockerfile.outillage`) avec le checkout et le projet
  montés aux mêmes chemins que sur l'hôte.

Un seul runner peut tenir un socket : `runner_running` considère les deux
formes (le backend container n'écrit pas de pid file, son état vient de
`docker inspect`) et `stop_runner` nettoie les deux (un arrêt après un
changement de mode ne laisse pas de conteneur orphelin).
"""

from __future__ import annotations

import os
import shutil
import signal
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path

from common.console import error, info, success
from common.paths import (
    HOST_RUNNER_SRC_DIR,
    HOST_RUNNER_VENV_PYTHON,
    OUTILLAGE_IMAGE,
    PROG,
    REPO_ROOT,
    RUNNER_SRC_DIR,
    RUNNER_VENV_PYTHON,
)
from common.runtime import MODE_CONTAINER, extra_mounts, runtime_mode
from instance.identity import Instance

SOCKET_WAIT_ATTEMPTS = 20
SOCKET_WAIT_DELAY = 0.1

# Relais socket ↔ serveur MCP, commun aux deux runners (le chemin du serveur
# MCP se passe en second argument ; voir project-runner/src/socket_server.py).
RELAY_SCRIPT = RUNNER_SRC_DIR / "socket_server.py"


@dataclass(frozen=True)
class Relay:
    """Un relais socket ↔ serveur MCP d'une instance (project/host-runner)."""

    socket: Path
    pid_file: Path
    log_file: Path
    mcp_server: Path | None  # None = server.py par défaut du relais (project-runner)
    venv_python: Path
    venv_hint: str
    container_name: str
    label: str

    @property
    def relay_command(self) -> list[str]:
        command = [str(RELAY_SCRIPT), str(self.socket)]
        if self.mcp_server is not None:
            command.append(str(self.mcp_server))
        return command


def _pid_alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except (ProcessLookupError, PermissionError):
        return False
    return True


def _remove_socket(socket_path: Path) -> None:
    """Nettoie le chemin du socket, y compris le piège du bind-mount Docker.

    Si le runner n'a jamais tourné quand le conteneur démarre, Docker crée
    un RÉPERTOIRE root-owned à la place du fichier socket attendu : il faut
    l'effacer avant de pouvoir créer le socket.
    """
    if socket_path.is_dir():
        shutil.rmtree(socket_path, ignore_errors=True)
    else:
        socket_path.unlink(missing_ok=True)


def _read_pid(pid_file) -> int | None:
    try:
        return int(pid_file.read_text(encoding="utf-8").strip())
    except (OSError, ValueError):
        return None


def _wait_socket(relay: Relay) -> bool:
    for _ in range(SOCKET_WAIT_ATTEMPTS):
        if relay.socket.exists():
            success(f"{relay.label[0].upper() + relay.label[1:]} disponible.")
            return True
        time.sleep(SOCKET_WAIT_DELAY)
    error(f"Le {relay.label} n'a pas créé son socket.")
    return False


# --- backends hôte et container, par relais ---


def _start_relay_host(relay: Relay) -> bool:
    info(f"Démarrage du {relay.label}...")

    log = relay.log_file.open("ab")
    try:
        process = subprocess.Popen(
            [str(relay.venv_python), *relay.relay_command],
            stdout=log,
            stderr=log,
            start_new_session=True,
        )
    except OSError as exc:
        log.close()
        error(f"Impossible de lancer le {relay.label} : {exc}")
        info(relay.venv_hint)
        return False
    relay.pid_file.write_text(f"{process.pid}\n", encoding="utf-8")

    return _wait_socket(relay)


def runner_container_name(instance_id: str) -> str:
    """Nom du conteneur du runner projet en mode container (par identifiant)."""
    return f"opencode-runner-{instance_id}"


def host_runner_container_name(instance_id: str) -> str:
    """Nom du conteneur du host-runner en mode container (par identifiant)."""
    return f"opencode-host-runner-{instance_id}"


def _container_running(name: str) -> bool:
    try:
        result = subprocess.run(
            ["docker", "inspect", "-f", "{{.State.Running}}", name],
            capture_output=True, text=True, check=False,
        )
    except OSError:
        return False
    return result.returncode == 0 and result.stdout.strip() == "true"


DOCKER_SOCKET = Path("/var/run/docker.sock")


def _docker_gid(socket_path: Path = DOCKER_SOCKET) -> str | None:
    """GID du groupe du socket Docker (droits typiques : root:<gid>, 660).

    En `--user uid:gid`, l'appartenance au groupe `docker` de l'hôte ne se
    transmet pas au conteneur : il faut ajouter ce groupe explicitement
    (--group-add), sinon tout appel docker sort en "permission denied".
    """
    try:
        return str(socket_path.stat().st_gid)
    except OSError:
        return None


def _container_start_command(
    instance: Instance, home: Path, docker_gid: str | None, relay: Relay | None = None,
) -> list[str]:
    """Commande `docker run` d'un relais en mode container (pure, testable)."""
    relay = relay or project_relay(instance)
    command = [
        "docker", "run", "-d",
        "--name", relay.container_name,
        "--user", f"{os.getuid()}:{os.getgid()}",
    ]
    if docker_gid is not None:
        command += ["--group-add", docker_gid]
    command += [
        "--network", "host",
        "-e", f"HOME={home}",
        "-e", "DISPLAY",
        "-e", "XAUTHORITY",
        "-e", "OPENCODE_PROJECT_RUNTIME=container",
        # Parité des chemins : le checkout (tools/, project-runner/,
        # host-runner/, .env.d/, opencode-home/) et le projet gardent leurs
        # chemins absolus, ceux-là mêmes que compose et docker exec utilisent.
        "-v", f"{REPO_ROOT}:{REPO_ROOT}",
        "-v", f"{instance.project_dir}:{instance.project_dir}",
        "-v", f"{home}:{home}",
        "-v", "/var/run/docker.sock:/var/run/docker.sock",
    ]
    for mount in extra_mounts():
        command += ["-v", mount]
    command += [OUTILLAGE_IMAGE, "python3", *relay.relay_command]
    return command


def _start_relay_container(instance: Instance, relay: Relay) -> bool:
    name = relay.container_name

    if _container_running(name):
        success(f"{relay.label[0].upper() + relay.label[1:]} déjà démarré.")
        return True

    # Restes d'un démarrage précédent : conteneur arrêté, socket orphelin.
    subprocess.run(["docker", "rm", "-f", name], capture_output=True, check=False)
    _remove_socket(relay.socket)
    info(f"Démarrage du {relay.label} (mode container)...")

    docker_gid = _docker_gid()
    if docker_gid is None:
        error("Groupe du socket Docker introuvable : les appels docker du runner risquent d'échouer.")

    try:
        result = subprocess.run(
            _container_start_command(instance, Path.home(), docker_gid, relay),
            capture_output=True, text=True, check=False,
        )
    except OSError as exc:
        error(f"Impossible de lancer le {relay.label} : {exc}")
        return False

    if result.returncode != 0:
        stderr = (result.stderr or "").strip()
        error(f"Impossible de lancer le {relay.label} : {stderr}")
        if "Unable to find image" in stderr or "No such image" in stderr:
            info(f"Construisez l'image d'outillage : {PROG} outillage build")
        return False

    return _wait_socket(relay)


# --- interface publique ---


def project_relay(instance: Instance) -> Relay:
    """Relais du runner projet (commandes dans le conteneur applicatif)."""
    return Relay(
        socket=instance.runner_socket,
        pid_file=instance.runner_pid_file,
        log_file=instance.home / "project-runner.log",
        mcp_server=None,
        venv_python=RUNNER_VENV_PYTHON,
        venv_hint=(
            "Créez son environnement : python3.13 -m venv project-runner/.venv"
            " puis project-runner/.venv/bin/pip install -e ./project-runner (INSTALL.md § 2.2)"
        ),
        container_name=runner_container_name(instance.instance_id),
        label="runner MCP",
    )


def host_relay(instance: Instance) -> Relay:
    """Relais du host-runner (alias de commandes hôtes pré-déclarés)."""
    return Relay(
        socket=instance.host_runner_socket,
        pid_file=instance.host_runner_pid_file,
        log_file=instance.home / "host-runner.log",
        mcp_server=HOST_RUNNER_SRC_DIR / "server.py",
        venv_python=HOST_RUNNER_VENV_PYTHON,
        venv_hint=(
            "Créez son environnement : python3.13 -m venv host-runner/.venv"
            " puis host-runner/.venv/bin/pip install -e ./host-runner (INSTALL.md § 2.2)"
        ),
        container_name=host_runner_container_name(instance.instance_id),
        label="runner hôtes (host-runner)",
    )


def runner_running(pid_file: Path, container_name: str) -> bool:
    """Vrai si un runner tient l'instance, backend hôte ou container.

    Les deux formes sont contrôlées sans regarder le mode courant : le
    backend container n'écrit pas de pid file (son état vient de
    `docker inspect`), et un changement de mode peut laisser tourner un
    runner de l'autre backend. Même règle que `stop_runner`, qui nettoie
    les deux formes.
    """
    pid = _read_pid(pid_file)
    if pid is not None and _pid_alive(pid):
        return True
    return _container_running(container_name)


def _start_relay(instance: Instance, relay: Relay) -> bool:
    """Démarre `socket_server.py` du relais si besoin ; attend le socket."""
    if runner_running(relay.pid_file, relay.container_name):
        success(f"{relay.label[0].upper() + relay.label[1:]} déjà démarré.")
        return True

    # Reste d'un démarrage précédent : pid périmé.
    relay.pid_file.unlink(missing_ok=True)

    if runtime_mode() == MODE_CONTAINER:
        return _start_relay_container(instance, relay)
    return _start_relay_host(relay)


def start_runner(instance: Instance) -> bool:
    """Démarre le runner projet (conteneur applicatif) si besoin."""
    return _start_relay(instance, project_relay(instance))


def start_host_runner(instance: Instance) -> bool:
    """Démarre le host-runner (alias de commandes hôtes) si besoin."""
    return _start_relay(instance, host_relay(instance))


def _stop_relay_container(relay: Relay) -> None:
    """Supprime le conteneur du relais s'il existe (silencieux sinon)."""
    try:
        subprocess.run(
            ["docker", "rm", "-f", relay.container_name],
            capture_output=True, check=False,
        )
    except OSError:
        pass


def _stop_relay(relay: Relay) -> None:
    """Arrête le relais (hôte ou container), puis nettoie pid + socket."""
    # Toujours tenter les deux formes : un arrêt après un changement de
    # mode ne doit laisser ni processus ni conteneur derrière lui.
    _stop_relay_container(relay)

    pid_file = relay.pid_file

    if not pid_file.is_file():
        _remove_socket(relay.socket)
        return

    pid = _read_pid(pid_file)
    if pid is not None and _pid_alive(pid):
        info(f"Arrêt du {relay.label}...")
        try:
            os.kill(pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
        for _ in range(SOCKET_WAIT_ATTEMPTS):
            if not _pid_alive(pid):
                break
            time.sleep(SOCKET_WAIT_DELAY)

    pid_file.unlink(missing_ok=True)
    _remove_socket(relay.socket)


def stop_runner(instance: Instance) -> None:
    """Arrête le runner projet (hôte ou container), puis nettoie pid + socket."""
    _stop_relay(project_relay(instance))


def stop_host_runner(instance: Instance) -> None:
    """Arrête le host-runner (hôte ou container), puis nettoie pid + socket."""
    _stop_relay(host_relay(instance))
