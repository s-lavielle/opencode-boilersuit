"""Appel d'un alias hôte depuis la CLI : client MCP du socket host-runner.

Pourquoi : `boilersuit` doit parfois faire exécuter sur l'hôte une action
que son propre environnement ne peut pas faire — en mode container, ouvrir
le navigateur par défaut, par exemple. Le host-runner est le relais de
confiance déjà en place pour cela (alias pré-déclarés, exécution sans
shell, journalisée) et c'est aussi la voie des sessions (MCP `host_run`) :
ce client parle donc le protocole MCP sur le socket Unix de l'instance —
JSON-RPC, messages délimités par un saut de ligne, comme le proxy Node
des sessions (project-runner/src/socket_server.py relaie tels quels).

Client minimal volontaire : handshake `initialize`, puis un seul
`tools/call`. Tout échec de relais remonte en `HostCallError` : l'appelant
choisit son repli (ex. ouverture manuelle du lien).
"""

from __future__ import annotations

import json
import socket
from pathlib import Path

PROTOCOL_VERSION = "2025-06-18"
CLIENT_INFO = {"name": "boilersuit", "version": "1"}

# Préfixes des réponses de host_run (host-runner/src/server.py) qui
# signent un échec, même quand le protocole MCP est satisfait : le serveur
# rapporte les refus en texte. L'appelant doit les distinguer d'une
# exécution réussie.
FAILURE_PREFIXES = (
    "Commande échouée",
    "Refusé",
    "Alias inconnu",
    "Projet non enregistré",
    "Verrou de test requis",
    "Catalogue",
)


class HostCallError(Exception):
    """Le relais host-runner est injoignable ou a répondu hors protocole."""


def call_host_run(
    socket_path: Path | str,
    name: str,
    project_dir: str,
    params: dict[str, str] | None = None,
    timeout: float = 20.0,
) -> tuple[bool, str]:
    """Invoque `host_run` sur le socket host-runner. Retourne (ok, texte).

    `ok` distingue l'exécution réussie du refus ou de l'échec rapporté en
    texte par le serveur ; `texte` est la sortie de l'alias ou le motif du
    refus. Un relais injoignable ou hors protocole lève `HostCallError`.
    """
    path = Path(socket_path)

    if not path.exists():
        raise HostCallError(
            f"socket host-runner absent ({path}) : module boilersuit/host-runner inactif "
            "ou non démarré"
        )

    sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    sock.settimeout(timeout)

    try:
        sock.connect(str(path))
    except OSError as exc:
        sock.close()
        raise HostCallError(f"connexion au host-runner impossible : {exc}") from None

    try:
        reader = sock.makefile("r", encoding="utf-8")
        writer = sock.makefile("w", encoding="utf-8")

        def send(message: dict) -> None:
            writer.write(json.dumps(message) + "\n")
            writer.flush()

        def recv(request_id: int) -> dict:
            """Le message de réponse à `request_id` (les autres sont sautés)."""
            while True:
                line = reader.readline()
                if not line:
                    raise HostCallError("le host-runner a clos la connexion")
                message = json.loads(line)
                if message.get("id") == request_id:
                    return message

        send({
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {},
                "clientInfo": CLIENT_INFO,
            },
        })
        recv(1)
        send({"jsonrpc": "2.0", "method": "notifications/initialized"})
        send({
            "jsonrpc": "2.0",
            "id": 2,
            "method": "tools/call",
            "params": {
                "name": "host_run",
                "arguments": {
                    "name": name,
                    "project_dir": project_dir,
                    "params": dict(params or {}),
                },
            },
        })
        response = recv(2)
    except socket.timeout:
        raise HostCallError(
            f"host-runner sans réponse après {timeout:g} s"
        ) from None
    except json.JSONDecodeError:
        raise HostCallError(
            "réponse illisible du host-runner (JSON invalide)"
        ) from None
    finally:
        sock.close()

    if "error" in response:
        detail = response["error"].get("message", response["error"])
        raise HostCallError(f"erreur MCP du host-runner : {detail}")

    result = response.get("result") or {}
    text = "".join(
        item.get("text", "")
        for item in result.get("content") or []
        if item.get("type") == "text"
    )

    if result.get("isError"):
        return False, text
    return not text.startswith(FAILURE_PREFIXES), text
