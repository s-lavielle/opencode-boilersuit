"""Cycle de vie du runner MCP (socket Unix + pid, un par instance).

Deux backends d'exécution, choisis par OPENCODE_PROJECT_RUNTIME
(voir common/runtime.py) :

- `host` (défaut, mode classique) : `socket_server.py` lancé via le venv
  du runner (`project-runner/.venv`), suivi par son pid ;
- `container` (mode container) : même `socket_server.py`, mais exécuté
  dans l'image d'outillage (`Dockerfile.outillage`) avec le checkout et
  le projet montés aux mêmes chemins que sur l'hôte.

Un seul runner peut tenir le socket : `runner_running` considère les deux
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
from pathlib import Path

from common.console import error, info, success
from common.paths import OUTILLAGE_IMAGE, PROG, REPO_ROOT, RUNNER_SRC_DIR, RUNNER_VENV_PYTHON
from common.runtime import MODE_CONTAINER, extra_mounts, runtime_mode
from instance.identity import Instance

SOCKET_WAIT_ATTEMPTS = 20
SOCKET_WAIT_DELAY = 0.1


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


def _wait_socket(instance: Instance) -> bool:
    for _ in range(SOCKET_WAIT_ATTEMPTS):
        if instance.runner_socket.exists():
            success("Runner MCP disponible.")
            return True
        time.sleep(SOCKET_WAIT_DELAY)
    error("Le runner MCP n'a pas créé son socket.")
    return False


# --- backend hôte (mode classique) ---


def _start_runner_host(instance: Instance) -> bool:
    info("Démarrage du runner MCP...")

    log = (instance.home / "project-runner.log").open("ab")
    try:
        process = subprocess.Popen(
            [
                str(RUNNER_VENV_PYTHON),
                str(RUNNER_SRC_DIR / "socket_server.py"),
                str(instance.runner_socket),
            ],
            stdout=log,
            stderr=log,
            start_new_session=True,
        )
    except OSError as exc:
        log.close()
        error(f"Impossible de lancer le runner MCP : {exc}")
        info("Créez son environnement : python3.13 -m venv project-runner/.venv"
             " puis project-runner/.venv/bin/pip install -e ./project-runner (INSTALL.md § 2.2)")
        return False
    instance.runner_pid_file.write_text(f"{process.pid}\n", encoding="utf-8")

    return _wait_socket(instance)


# --- backend container (mode container) ---


def runner_container_name(instance_id: str) -> str:
    """Nom du conteneur du runner en mode container (par identifiant d'instance)."""
    return f"opencode-runner-{instance_id}"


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
    instance: Instance, home: Path, docker_gid: str | None,
) -> list[str]:
    """Commande `docker run` du runner en mode container (pure, testable)."""
    command = [
        "docker", "run", "-d",
        "--name", runner_container_name(instance.instance_id),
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
        # .env.d/, opencode-home/) et le projet gardent leurs chemins
        # absolus, ceux-là mêmes que compose et docker exec utilisent.
        "-v", f"{REPO_ROOT}:{REPO_ROOT}",
        "-v", f"{instance.project_dir}:{instance.project_dir}",
        "-v", f"{home}:{home}",
        "-v", "/var/run/docker.sock:/var/run/docker.sock",
    ]
    for mount in extra_mounts():
        command += ["-v", mount]
    command += [
        OUTILLAGE_IMAGE,
        "python3", str(RUNNER_SRC_DIR / "socket_server.py"), str(instance.runner_socket),
    ]
    return command


def _start_runner_container(instance: Instance) -> bool:
    name = runner_container_name(instance.instance_id)

    if _container_running(name):
        success("Runner MCP déjà démarré.")
        return True

    # Restes d'un démarrage précédent : conteneur arrêté, socket orphelin.
    subprocess.run(["docker", "rm", "-f", name], capture_output=True, check=False)
    _remove_socket(instance.runner_socket)
    info("Démarrage du runner MCP (mode container)...")

    docker_gid = _docker_gid()
    if docker_gid is None:
        error("Groupe du socket Docker introuvable : les appels docker du runner risquent d'échouer.")

    try:
        result = subprocess.run(
            _container_start_command(instance, Path.home(), docker_gid),
            capture_output=True, text=True, check=False,
        )
    except OSError as exc:
        error(f"Impossible de lancer le runner MCP : {exc}")
        return False

    if result.returncode != 0:
        stderr = (result.stderr or "").strip()
        error(f"Impossible de lancer le runner MCP : {stderr}")
        if "Unable to find image" in stderr or "No such image" in stderr:
            info(f"Construisez l'image d'outillage : {PROG} outillage build")
        return False

    return _wait_socket(instance)


# --- interface publique ---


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


def start_runner(instance: Instance) -> bool:
    """Démarre `socket_server.py` si besoin ; attend que le socket existe."""
    if runner_running(instance.runner_pid_file, runner_container_name(instance.instance_id)):
        success("Runner MCP déjà démarré.")
        return True

    # Reste d'un démarrage précédent : pid périmé.
    instance.runner_pid_file.unlink(missing_ok=True)

    if runtime_mode() == MODE_CONTAINER:
        return _start_runner_container(instance)
    return _start_runner_host(instance)


def _stop_runner_container(instance: Instance) -> None:
    """Supprime le conteneur du runner s'il existe (silencieux sinon)."""
    try:
        subprocess.run(
            ["docker", "rm", "-f", runner_container_name(instance.instance_id)],
            capture_output=True, check=False,
        )
    except OSError:
        pass


def stop_runner(instance: Instance) -> None:
    """Arrête le runner (hôte ou container), puis nettoie pid + socket."""
    # Toujours tenter les deux formes : un arrêt après un changement de
    # mode ne doit laisser ni processus ni conteneur derrière lui.
    _stop_runner_container(instance)

    pid_file = instance.runner_pid_file

    if not pid_file.is_file():
        _remove_socket(instance.runner_socket)
        return

    pid = _read_pid(pid_file)
    if pid is not None and _pid_alive(pid):
        info("Arrêt du runner MCP...")
        try:
            os.kill(pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
        for _ in range(SOCKET_WAIT_ATTEMPTS):
            if not _pid_alive(pid):
                break
            time.sleep(SOCKET_WAIT_DELAY)

    pid_file.unlink(missing_ok=True)
    _remove_socket(instance.runner_socket)
