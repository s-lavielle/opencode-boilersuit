"""Choix du runtime d'exécution : hôte (classique) ou container.

Transition : le mode classique (Python de l'hôte) reste le défaut ; le
mode container exécute la CLI et le runner dans l'image d'outillage
(`Dockerfile.outillage`). `OPENCODE_PROJECT_RUNTIME` choisit le mode ;
`OPENCODE_OUTILLAGE=1` (posé par l'image) indique qu'on exécute déjà
dans l'image — le lanceur s'en sert pour éviter la récursion docker.
"""

from __future__ import annotations

import os

from common.errors import CommandError
from common.paths import HOME_BASE

MODE_HOST = "host"
MODE_CONTAINER = "container"

# Préférence enregistrée du checkout (commande `runtime`) : même espace
# d'état que `.ports` (opencode-home/). La variable
# OPENCODE_PROJECT_RUNTIME reste le forçage ponctuel par commande.
RUNTIME_FILE = HOME_BASE / ".runtime"

# Montages supplémentaires du mode container pour les projets hors de
# $HOME, du checkout et de /tmp : liste d'arguments `-v src:dst` espacés
# (le lanceur bash les réutilise tels quels).
EXTRA_MOUNTS_ENV = "OPENCODE_TOOLS_MOUNTS"


def _file_mode() -> str | None:
    """Préférence enregistrée du checkout, absente si le fichier est vide."""
    try:
        value = RUNTIME_FILE.read_text(encoding="utf-8").strip()
    except OSError:
        return None
    return value or None


def runtime_mode() -> str:
    """Mode d'exécution effectif : `host` (défaut) ou `container`.

    Précédence : variable OPENCODE_PROJECT_RUNTIME (forcage par commande),
    puis préférence du checkout (commande `runtime`), puis défaut.
    """
    mode = os.environ.get("OPENCODE_PROJECT_RUNTIME") or _file_mode() or MODE_HOST
    if mode not in (MODE_HOST, MODE_CONTAINER):
        raise CommandError(
            f"OPENCODE_PROJECT_RUNTIME doit valoir host ou container (reçu : {mode})"
        )
    return mode


def runtime_source() -> str:
    """D'où vient le mode effectif : `env`, `fichier` ou `défaut`."""
    if os.environ.get("OPENCODE_PROJECT_RUNTIME"):
        return "env"
    if _file_mode():
        return "fichier"
    return "défaut"


def set_runtime_mode(mode: str) -> None:
    """Enregistre la préférence du checkout (commande `runtime`)."""
    if mode not in (MODE_HOST, MODE_CONTAINER):
        raise CommandError(
            f"Le mode doit valoir host ou container (reçu : {mode})"
        )
    RUNTIME_FILE.parent.mkdir(parents=True, exist_ok=True)
    RUNTIME_FILE.write_text(f"{mode}\n", encoding="utf-8")


def in_outillage() -> bool:
    """Vrai si l'exécution a déjà lieu dans l'image d'outillage."""
    return os.environ.get("OPENCODE_OUTILLAGE") == "1"


def extra_mounts() -> list[str]:
    """Montages additionnels (`-v src:dst` espacés) du mode container."""
    raw = os.environ.get(EXTRA_MOUNTS_ENV, "")
    return [item for item in raw.split() if item]
