"""Relais de commandes hôtes : exécution relocalisée sur l'hôte.

Pourquoi : en mode container, les alias s'exécutent dans l'image
d'outillage, où `ssh` refuse de démarrer (aucune entrée passwd pour
l'uid) et où l'identité de l'utilisateur (clés, agent) est hors de
portée. La commande relais `boilersuit.git.push` (canal `host`) relaie
donc son argv au démon
côté hôte (`tools/hostrelayd.sh`, démarré par le lanceur), qui
l'exécute sans shell avec les droits de l'utilisateur — un push SSH est
alors signé de son identité, comme depuis un terminal.

Confiance : la validation est en amont, dans le serveur host-runner
(alias et paramètres validés) et la commande déclarée bornée (argv fixe,
pas de paramètre libre). Le canal n'ajoute qu'un **jeton** — fichier 0600
hors des montages des conteneurs de session, créé par le démon sur
l'hôte — vérifié par le démon : sans lui, la file partagée serait une
porte d'exécution ouverte.

Le jeton se résout côté client dans l'ordre : variable d'environnement
`HOSTRELAY_TOKEN` (recours expert et tests), puis le fichier
`~/.config/opencode-boilersuit/host-relay.token` — celui-là même que le
démon détient, quand client et démon partagent le même `$HOME` (c'est le
patron du lanceur : le conteneur d'outillage reçoit `-e HOME` et le
montage de `$HOME`).

Protocole par fichiers (pas de FIFO bloquante) : demande `<id>.req`
(« v1 », jeton, délai, puis un argument par ligne), réponse `<id>.done`
(« ok » ou « ko <code> », puis la sortie bornée). Écritures atomiques ;
le client retire sa demande dans tous les cas : une réponse tardive ne
laisse rien traîner.
"""

from __future__ import annotations

import os
import time
from pathlib import Path

from common.paths import HOME_BASE

RELAY_DIR = HOME_BASE / "host-relay"

# Jeton du canal : variable d'environnement d'abord (recours expert et
# tests), puis fichier hors des montages des conteneurs de session —
# créé par le démon sur l'hôte (voir tools/hostrelayd.sh).
TOKEN_ENV = "HOSTRELAY_TOKEN"
TOKEN_FILE = Path.home() / ".config" / "opencode-boilersuit" / "host-relay.token"

PROTOCOL = "v1"
DEFAULT_TIMEOUT = 120

# Le démon borne l'exécution par `timeout` ; le client patiente un peu
# plus longtemps que le délai demandé (rotation de la file comprise).
WAIT_MARGIN = 30.0


def _token() -> str:
    token = os.environ.get(TOKEN_ENV, "").strip()
    if token:
        return token
    try:
        return TOKEN_FILE.read_text(encoding="utf-8").strip()
    except OSError:
        return ""


def _token_source() -> str:
    """D'où vient le jeton du client — pour les messages d'échec, jamais le jeton."""
    if os.environ.get(TOKEN_ENV, "").strip():
        return f"variable {TOKEN_ENV}"
    return f"fichier {TOKEN_FILE}"


def request(argv: list[str], timeout: int = DEFAULT_TIMEOUT) -> tuple[bool, str]:
    """Demande l'exécution de `argv` au démon côté hôte. Retourne (ok, détail).

    Le détail donne la sortie de la commande (bornée) ou la cause de
    l'échec : refus du démon (jeton, protocole), code de sortie non nul,
    ou absence de réponse (démon inactif).
    """
    token = _token()
    if not token:
        return False, (
            f"jeton de relais introuvable ({_token_source()}) : le démon hôte "
            "n'est pas configuré — un démarrage depuis l'hôte le fait : "
            "boilersuit start"
        )

    if not argv:
        return False, "argument inexploitable pour le relais : argv vide"

    for arg in argv:
        if not arg or "\n" in arg:
            return False, f"argument inexploitable pour le relais : {arg!r}"

    RELAY_DIR.mkdir(parents=True, exist_ok=True)
    request_id = f"{os.getpid()}-{time.time_ns()}"
    final = RELAY_DIR / f"{request_id}.req"
    pending = RELAY_DIR / f"{request_id}.tmp"
    answered = RELAY_DIR / f"{request_id}.done"

    body = "\n".join([PROTOCOL, token, str(int(timeout)), *argv]) + "\n"

    # Écriture atomique : le démon ne doit jamais lire une demande à
    # moitié écrite (le nom .req n'apparaît qu'une fois le contenu complet).
    pending.write_text(body, encoding="utf-8")
    os.replace(pending, final)

    try:
        deadline = time.monotonic() + timeout + WAIT_MARGIN
        while time.monotonic() < deadline:
            if answered.exists():
                lines = answered.read_text(encoding="utf-8").splitlines()
                status = lines[0].strip() if lines else ""
                output = "\n".join(lines[1:])
                if status == "ok":
                    return True, output
                if status == "ko jeton":
                    # Message de dépannage : un refus « jeton » opaque avait
                    # fait diagnostiquer un bug de déclaration de l'alias
                    # git.push alors que le démon tournait avec un autre
                    # jeton (incident de 2026-12). Nommer la source et la
                    # voie de remise en service — jamais le jeton lui-même.
                    return False, (
                        "jeton de relais refusé : le client et le démon hôte ne "
                        f"partagent pas le même jeton (côté client : {_token_source()}). "
                        "Un seul démon doit servir la file : redémarrez le relais "
                        "depuis l'hôte (boilersuit start)."
                    )
                return False, f"commande échouée ({status.removeprefix('ko').strip()}) :\n{output}"
            time.sleep(0.1)
        return False, (
            f"relais sans réponse après {timeout + WAIT_MARGIN:g} s "
            "(démon inactif ? un démarrage le relance : boilersuit start)"
        )
    finally:
        pending.unlink(missing_ok=True)
        final.unlink(missing_ok=True)
        answered.unlink(missing_ok=True)
