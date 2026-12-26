"""Cycle de vie des runners MCP (socket Unix, deux par instance).

Un **relais** (socket_server.py, partagé) sert un serveur MCP par socket :

- `project-runner` : commandes dans le conteneur applicatif (`run`) ;
- `host-runner` : alias de commandes hôtes pré-déclarés (`host_run`).

Chaque relais a son socket et son log par instance. Mode d'exécution
nominal unique : `socket_server.py` s'exécute dans l'image d'outillage
(`Dockerfile.outillage`), le checkout et le projet montés aux mêmes
chemins absolus que sur l'hôte ; l'état d'un relais vient de
`docker inspect`.
"""

from __future__ import annotations

import os
import shutil
import stat
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path
from typing import NamedTuple

from common.console import error, info, success
from common.paths import (
    HOST_RUNNER_SRC_DIR,
    OUTILLAGE_IMAGE,
    PROG,
    REPO_ROOT,
    RUNNER_SRC_DIR,
)
from instance.identity import Instance

SOCKET_WAIT_ATTEMPTS = 20
SOCKET_WAIT_DELAY = 0.1

# Relais socket ↔ serveur MCP, commun aux deux runners (le chemin du serveur
# MCP se passe en second argument ; voir project-runner/src/socket_server.py).
RELAY_SCRIPT = RUNNER_SRC_DIR / "socket_server.py"


class RelayStart(NamedTuple):
    """Résultat d'un démarrage de relais.

    - `ok` : le relais sert un socket montable ;
    - `started` : il a fallu le (re)lancer — le socket est donc **neuf**, et
      un conteneur OpenCode déjà en marche garde ses bind mounts d'origine
      (l'ancien inode) : il devra être recréé pour les remonter (voir
      `cli.commands.lifecycle.cmd_start`, même angle mort que `restart` le
      2026-11-26).
    """

    ok: bool
    started: bool


@dataclass(frozen=True)
class Relay:
    """Un relais socket ↔ serveur MCP d'une instance (project/host-runner)."""

    socket: Path
    log_file: Path
    mcp_server: Path | None  # None = server.py par défaut du relais (project-runner)
    container_name: str
    label: str

    @property
    def relay_command(self) -> list[str]:
        command = [str(RELAY_SCRIPT), str(self.socket)]
        if self.mcp_server is not None:
            command.append(str(self.mcp_server))
        return command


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


def socket_mount_problem(socket_path: Path) -> str | None:
    """Pourquoi ce chemin n'est pas montable comme socket Unix, sinon None.

    Un vrai socket est attendu : le proxy MCP du conteneur s'y connecte.
    Le piège du bind-mount Docker (voir `_remove_socket`) y fabrique un
    répertoire root-owned quand le socket est absent à la création du
    conteneur — et la connexion échoue alors en « connect EACCES » dans le
    conteneur : le noyau teste le droit d'écriture de l'inode avant de
    constater que ce n'est pas un socket. Décrit l'écart pour guider la
    réparation avant le montage (voir
    cli.commands.lifecycle._check_runner_sockets).
    """
    try:
        mode = socket_path.lstat().st_mode
    except OSError:
        return "n'existe pas"
    if stat.S_ISSOCK(mode):
        return None
    if stat.S_ISDIR(mode):
        return "est un répertoire (piège du bind-mount Docker)"
    return "n'est pas un socket"


def _wait_socket(relay: Relay) -> bool:
    for _ in range(SOCKET_WAIT_ATTEMPTS):
        if socket_mount_problem(relay.socket) is None:
            success(f"{relay.label[0].upper() + relay.label[1:]} disponible.")
            return True
        time.sleep(SOCKET_WAIT_DELAY)
    # Un vrai socket est attendu : `exists()` suffisait, et un répertoire
    # (piège du bind-mount) passait le test — le montage échouait plus loin.
    problem = socket_mount_problem(relay.socket) or "n'est pas un socket"
    error(f"Le {relay.label} n'a pas créé son socket ({relay.socket} {problem}).")
    return False


# --- démarrage du relais, par instance ---


def extra_mounts() -> list[str]:
    """Montages additionnels (`-v src:dst` espacés) de l'image d'outillage."""
    raw = os.environ.get("OPENCODE_TOOLS_MOUNTS", "")
    return [item for item in raw.split() if item]


def runner_container_name(instance_id: str) -> str:
    """Nom du conteneur du runner projet (par identifiant)."""
    return f"opencode-runner-{instance_id}"


def host_runner_container_name(instance_id: str) -> str:
    """Nom du conteneur du host-runner (par identifiant)."""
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
    """Commande `docker run` d'un relais (pure, testable)."""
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


# --- interface publique ---


def project_relay(instance: Instance) -> Relay:
    """Relais du runner projet (commandes dans le conteneur applicatif)."""
    return Relay(
        socket=instance.runner_socket,
        log_file=instance.home / "project-runner.log",
        mcp_server=None,
        container_name=runner_container_name(instance.instance_id),
        label="runner MCP",
    )


def host_relay(instance: Instance) -> Relay:
    """Relais du host-runner (alias de commandes hôtes pré-déclarés)."""
    return Relay(
        socket=instance.host_runner_socket,
        log_file=instance.home / "host-runner.log",
        mcp_server=HOST_RUNNER_SRC_DIR / "server.py",
        container_name=host_runner_container_name(instance.instance_id),
        label="runner hôtes (host-runner)",
    )


def runner_running(container_name: str) -> bool:
    """Vrai si le conteneur du relais est en marche (`docker inspect`)."""
    return _container_running(container_name)


def _start_relay(instance: Instance, relay: Relay) -> RelayStart:
    """Démarre `socket_server.py` du relais si besoin ; attend le socket."""
    name = relay.container_name
    running = runner_running(name)
    problem = socket_mount_problem(relay.socket)

    if running and problem is None:
        success(f"{relay.label[0].upper() + relay.label[1:]} déjà démarré.")
        return RelayStart(True, False)

    # Relais périmé : conteneur arrêté avec socket orphelin, ou conteneur en
    # marche sans socket montable. Le relais ne recrée jamais son socket
    # (socket_server.py binde une fois au démarrage) : un fichier effacé
    # derrière lui — nettoyage du piège du bind-mount, stop interrompu, rm
    # manuel — ne renaît pas de lui-même, et attendre ne ferait qu'ajouter
    # un délai avant le même échec. Le relais est relancé : le socket renaît
    # au bind. Constaté le 2026-12-26 (instance test-c6bdf2) : les deux
    # relais « déjà démarré » sans aucun socket, le garde-fou de montage
    # forçait un stop/start manuel.
    if running:
        info(f"{relay.label[0].upper() + relay.label[1:]} en marche sans socket "
             f"montable ({problem}) : redémarrage.")
    subprocess.run(["docker", "rm", "-f", name], capture_output=True, check=False)
    _remove_socket(relay.socket)
    info(f"Démarrage du {relay.label}...")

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
        return RelayStart(False, False)

    if result.returncode != 0:
        stderr = (result.stderr or "").strip()
        error(f"Impossible de lancer le {relay.label} : {stderr}")
        if "Unable to find image" in stderr or "No such image" in stderr:
            info(f"Construisez l'image d'outillage : {PROG} outillage build")
        return RelayStart(False, False)

    return RelayStart(_wait_socket(relay), True)


def start_runner(instance: Instance) -> RelayStart:
    """Démarre le runner projet (conteneur applicatif) si besoin."""
    return _start_relay(instance, project_relay(instance))


def start_host_runner(instance: Instance) -> RelayStart:
    """Démarre le host-runner (alias de commandes hôtes) si besoin."""
    return _start_relay(instance, host_relay(instance))


def _stop_relay(relay: Relay) -> None:
    """Supprime le conteneur du relais s'il existe, puis nettoie le socket."""
    try:
        subprocess.run(
            ["docker", "rm", "-f", relay.container_name],
            capture_output=True, check=False,
        )
    except OSError:
        pass
    _remove_socket(relay.socket)


def stop_runner(instance: Instance) -> None:
    """Supprime le conteneur du runner projet, puis nettoie le socket."""
    _stop_relay(project_relay(instance))


def stop_host_runner(instance: Instance) -> None:
    """Supprime le conteneur du host-runner, puis nettoie le socket."""
    _stop_relay(host_relay(instance))
