"""Allocation des ports d'instances (registre `opencode-home/.ports`).

Le registre associe `<chemin absolu du projet> <port>`. L'allocation
combine deux vérifications : le registre lui-même et l'état réel des
sockets TCP (`ss -ltn`), pour éviter de réattribuer un port déjà écouté
par un autre processus.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

from common.paths import BASE_PORT, PORTS_FILE


def _read_registry() -> list[tuple[str, int]]:
    """Lignes (projet, port) du registre. Format : `<projet> <port>`.

    Le chemin est lu par découpage sur le DERNIER espace : un chemin
    contenant des espaces reste lisible (le bash `awk '$1 == project'`
    échouait silencieusement sur ces chemins).
    """
    lines: list[tuple[str, int]] = []
    if not PORTS_FILE.is_file():
        return lines
    for raw in PORTS_FILE.read_text(encoding="utf-8").splitlines():
        raw = raw.strip()
        if not raw:
            continue
        path, sep, port = raw.rpartition(" ")
        if not sep or not port.isdigit():
            continue
        lines.append((path, int(port)))
    return lines


def lookup_port(project_dir: Path) -> int | None:
    project_dir = Path(project_dir).resolve()
    for path, port in _read_registry():
        if path == str(project_dir):
            return port
    return None


def _port_registered(port: int) -> bool:
    return any(p == port for _, p in _read_registry())


def _port_listening(port: int) -> bool:
    try:
        result = subprocess.run(
            ["ss", "-ltn", f"sport = :{port}"],
            capture_output=True,
            text=True,
            check=False,
        )
    except OSError:
        return False
    return "LISTEN" in result.stdout


def allocate_port(project_dir: Path) -> int:
    """Port du projet : réutilise l'entrée du registre, sinon premier libre."""
    project_dir = Path(project_dir).resolve()

    existing = lookup_port(project_dir)
    if existing is not None:
        return existing

    port = BASE_PORT
    while _port_registered(port) or _port_listening(port):
        port += 1

    with PORTS_FILE.open("a", encoding="utf-8") as fh:
        fh.write(f"{project_dir} {port}\n")
    return port


def forget_project(project_dir: Path) -> None:
    """Supprime l'entrée du registre (suppression littérale, pas regex)."""
    project_dir = Path(project_dir).resolve()
    if not PORTS_FILE.is_file():
        return
    kept = [
        raw
        for raw in PORTS_FILE.read_text(encoding="utf-8").splitlines()
        if not raw.startswith(f"{project_dir} ")
    ]
    PORTS_FILE.write_text("".join(f"{line}\n" for line in kept), encoding="utf-8")
