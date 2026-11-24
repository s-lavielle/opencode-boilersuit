"""Ouverture d'URL : navigateur local, puis relais démon côté hôte.

Pourquoi : `boilersuit pair` propose d'ouvrir son lien, et les sessions
peuvent demander l'ouverture d'une page (builtin `boilersuit.web.open` →
`boilersuit open-url`). Or ces commandes s'exécutent parfois dans un
conteneur (mode container, image d'outillage) où il n'y a ni `xdg-open`
ni navigateur : seul l'hôte peut lancer le navigateur de l'utilisateur.

Le relais est un démon côté hôte (`tools/urlrelayd.sh`, démarré par le
lanceur `boilersuit start`) qui lit la file `opencode-home/url-relay/` et
appelle `xdg-open`. Protocole par fichiers, pas de FIFO bloquante :
chaque demande `<id>.url` reçoit une réponse `<id>.done` (« ok » ou
« ko <motif> ») — concurrence et reprise après crash triviales. Le
répertoire vit dans le checkout, monté au même chemin absolu dans les
conteneurs : client et démon voient la même file.
"""

from __future__ import annotations

import os
import subprocess
import time
from pathlib import Path

from common.paths import HOME_BASE

RELAY_DIR = HOME_BASE / "url-relay"

# Délais : le démon sonde la file toutes les 0,5 s et borne `xdg-open`
# à 5 s (certains restent bloqués sur le navigateur lancé).
REQUEST_TIMEOUT = 10.0


def open_in_browser(url: str) -> tuple[bool, str]:
    """Tente d'ouvrir l'URL dans le navigateur par défaut (`xdg-open`).

    Retourne (ok, cause) : cause vide si ok, sinon ce qui a échoué — le
    navigateur ne s'ouvre pas depuis n'importe quel environnement (runtime
    container sans `xdg-open`, session SSH sans affichage…). Un
    `xdg-open` toujours vivant après le délai est supposé avoir lancé le
    navigateur (certains restent bloqués dessus).
    """
    try:
        result = subprocess.run(
            ["xdg-open", url],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=5,
        )
    except subprocess.TimeoutExpired:
        return True, ""
    except FileNotFoundError:
        return False, "xdg-open absent de cet environnement"
    except OSError as exc:
        return False, f"xdg-open inexploitable : {exc}"
    if result.returncode == 0:
        return True, ""
    return False, f"xdg-open en échec (code {result.returncode})"


def request(url: str, timeout: float = REQUEST_TIMEOUT) -> tuple[bool, str]:
    """Demande l'ouverture au démon côté hôte. Retourne (ok, motif).

    Le motif donne la cause de l'échec (réponse du démon, ou absence de
    réponse : démon inactif). La demande est retirée de la file dans tous
    les cas : une réponse tardive ne doit pas ouvrir une page oubliée.
    """
    RELAY_DIR.mkdir(parents=True, exist_ok=True)
    request_id = f"{os.getpid()}-{time.time_ns()}"
    final = RELAY_DIR / f"{request_id}.url"
    pending = RELAY_DIR / f"{request_id}.tmp"
    answered = RELAY_DIR / f"{request_id}.done"

    # Écriture atomique : le démon ne doit jamais lire une demande à moitié
    # écrite (le nom .url n'apparaît qu'une fois le contenu complet).
    pending.write_text(url + "\n", encoding="utf-8")
    os.replace(pending, final)

    try:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if answered.exists():
                content = answered.read_text(encoding="utf-8").strip()
                if content == "ok":
                    return True, ""
                return False, content.removeprefix("ko").strip() or "relais en échec"
            time.sleep(0.1)
        return False, (
            f"relais sans réponse après {timeout:g} s (démon inactif ? "
            "un démarrage le relance : boilersuit start)"
        )
    finally:
        pending.unlink(missing_ok=True)
        final.unlink(missing_ok=True)
        answered.unlink(missing_ok=True)


def open_url(url: str) -> tuple[bool, str]:
    """Ouvre l'URL : navigateur local d'abord, puis relais démon côté hôte.

    Retourne (ok, détail) ; détail dit par quel chemin l'ouverture a eu
    lieu, ou cumule les causes de l'échec.
    """
    ok, cause = open_in_browser(url)
    if ok:
        return True, "navigateur local"

    ok, detail = request(url)
    if ok:
        return True, "relais hôte"

    return False, f"xdg-open local : {cause} ; {detail}"
