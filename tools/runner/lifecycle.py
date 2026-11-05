"""Cycle de vie du runner MCP (socket Unix + pid, un par instance)."""

from __future__ import annotations

import os
import signal
import subprocess
import time

from common.console import error, info, success
from common.paths import RUNNER_SRC_DIR, RUNNER_VENV_PYTHON
from instance.identity import Instance

SOCKET_WAIT_ATTEMPTS = 20
SOCKET_WAIT_DELAY = 0.1


def _pid_alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except (ProcessLookupError, PermissionError):
        return False
    return True


def _read_pid(pid_file) -> int | None:
    try:
        return int(pid_file.read_text(encoding="utf-8").strip())
    except (OSError, ValueError):
        return None


def start_runner(instance: Instance) -> bool:
    """Démarre `socket_server.py` si besoin ; attend que le socket existe."""
    pid_file = instance.runner_pid_file

    if pid_file.is_file():
        pid = _read_pid(pid_file)
        if pid is not None and _pid_alive(pid):
            success("Runner MCP déjà démarré.")
            return True
        pid_file.unlink(missing_ok=True)

    instance.runner_socket.unlink(missing_ok=True)
    info("Démarrage du runner MCP...")

    log = (instance.home / "project-runner.log").open("ab")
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
    pid_file.write_text(f"{process.pid}\n", encoding="utf-8")

    for _ in range(SOCKET_WAIT_ATTEMPTS):
        if instance.runner_socket.exists():
            success("Runner MCP disponible.")
            return True
        time.sleep(SOCKET_WAIT_DELAY)

    error("Le runner MCP n'a pas créé son socket.")
    return False


def stop_runner(instance: Instance) -> None:
    """Arrête le runner s'il tourne, puis nettoie pid + socket."""
    pid_file = instance.runner_pid_file

    if not pid_file.is_file():
        instance.runner_socket.unlink(missing_ok=True)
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
    instance.runner_socket.unlink(missing_ok=True)
