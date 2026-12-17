"""Diagnostics d'exécution : serveur OpenCode et serveurs MCP.

État des MCP donné par `opencode mcp list` DANS le conteneur ; les
serveurs attendus sont ceux du socle (les deux runners) — un outil
d'extension qui ajoute des serveurs MCP gère lui-même ses vérifications.
"""

from __future__ import annotations

import re
import time
import urllib.error
import urllib.request

from common.console import error, info, success, warn
from common.paths import PROG
from compose.client import Compose
from instance.identity import Instance

SERVER_WAIT_ATTEMPTS = 30
MCP_WAIT_ATTEMPTS = 20

# Délai de grâce par MCP avant de conclure « n'est pas connecté » : les
# serveurs se connectent en asynchrone après le démarrage du serveur
# (~1 à 5 s), une photo unique au premier coup d'œil criait trop tôt.
MCP_GRACE_ATTEMPTS = 5
MCP_GRACE_DELAY = 1.0

# Serveurs MCP du socle : les deux runners, câblés nativement dans le
# template `config/opencode.jsonc` (proxys Node vers les sockets Unix).
EXPECTED_MCP_SERVERS = ("project-runner", "host-runner")


def _http_ok(url: str, timeout: float = 2.0) -> bool:
    try:
        with urllib.request.urlopen(url, timeout=timeout) as response:
            return response.status < 400
    except (urllib.error.URLError, OSError, ValueError):
        return False


def wait_for_server(instance: Instance, compose: Compose) -> bool:
    info("Attente du serveur OpenCode...")
    url = f"http://127.0.0.1:{instance.port}"
    for _ in range(SERVER_WAIT_ATTEMPTS):
        if _http_ok(url):
            success(f"Serveur OpenCode disponible sur le port {instance.port}.")
            return True
        time.sleep(1)

    error(f"Le serveur OpenCode ne répond pas après {SERVER_WAIT_ATTEMPTS} secondes.")
    print()
    info("Derniers logs du conteneur :")
    result = compose.logs_tail(50)
    if result.stdout:
        print(result.stdout, end="")
    if result.stderr:
        print(result.stderr, end="")
    return False


# ============================================================
# MCP
# ============================================================

def mcp_list_output(compose: Compose) -> str:
    """Sortie de `opencode mcp list` (stdout+stderr, jamais bloquant)."""
    result = compose.exec_opencode("mcp", "list", capture_output=True, text=True)
    return (result.stdout or "") + (result.stderr or "")


def mcp_status_line(output: str, name: str) -> str:
    """Lignes de l'état MCP mentionnant `name` (regex, insensible à la casse)."""
    return "\n".join(
        line for line in output.splitlines() if re.search(name, line, re.IGNORECASE)
    )


def mcp_needs_auth(status_line: str) -> bool:
    return bool(re.search(r"needs authentication", status_line, re.IGNORECASE))


def mcp_connected(status_line: str) -> bool:
    # Le mot "connected" doit être un mot entier : le motif '<nom>.*connected'
    # matcherait aussi "disconnected".
    return bool(re.search(r"(^|\s)connected(\s|$)", status_line))


def check_mcp(instance: Instance, compose: Compose) -> int:
    """Diagnostic des serveurs MCP du socle. Retourne 0 (OK) ou 1 (problèmes)."""
    problems = 0

    # Au démarrage, le service répond en HTTP avant d'avoir connecté les
    # MCP (~1 à 5 s) : un `mcp list` précoce renvoie "No MCP servers
    # configured". On patiente que les serveurs apparaissent.
    out = ""
    for _ in range(MCP_WAIT_ATTEMPTS):
        out = mcp_list_output(compose)
        if out and "no mcp servers configured" not in out.lower():
            break
        time.sleep(1)

    if re.search(r"NotFound|spawn", out, re.IGNORECASE):
        error("Un binaire de serveur MCP est absent du conteneur.")
        info("L'image Docker a changé sans être reconstruite :")
        info(f"  {PROG} build {instance.project_dir}")
        info(f"  {PROG} restart {instance.project_dir}")
        problems = 1

    for name in EXPECTED_MCP_SERVERS:
        line = ""
        fresh = out
        for attempt in range(MCP_GRACE_ATTEMPTS):
            fresh = mcp_list_output(compose)
            line = mcp_status_line(fresh, name)
            if mcp_connected(line) or mcp_needs_auth(line):
                break
            if not re.search(name, fresh, re.IGNORECASE):
                break  # absent de la configuration : inutile d'attendre
            if attempt < MCP_GRACE_ATTEMPTS - 1:
                time.sleep(MCP_GRACE_DELAY)

        if mcp_connected(line):
            success(f"MCP {name} connecté.")
        elif not re.search(name, fresh, re.IGNORECASE):
            error(f"Le serveur MCP '{name}' est absent de la configuration chargée.")
            info("Vérifiez le `opencode.jsonc` de l'instance "
                 f"({instance.config_dir}/opencode.jsonc).")
            problems = 1
        elif mcp_needs_auth(line):
            error(f"MCP {name} en attente d'authentification.")
            info(f"Authentifiez-le depuis l'interface : /mcps, puis {name}.")
            problems = 1
        else:
            warn(f"MCP {name} n'est pas connecté.")
            info("État MCP :")
            print("\n".join(f"    {ln}" for ln in fresh.splitlines()))
            problems = 1

    return problems
