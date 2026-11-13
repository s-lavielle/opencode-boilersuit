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

MODE_HOST = "host"
MODE_CONTAINER = "container"

# Montages supplémentaires du mode container pour les projets hors de
# $HOME, du checkout et de /tmp : liste d'arguments `-v src:dst` espacés
# (le lanceur bash les réutilise tels quels).
EXTRA_MOUNTS_ENV = "OPENCODE_TOOLS_MOUNTS"


def runtime_mode() -> str:
    """Mode d'exécution demandé : `host` (défaut) ou `container`."""
    mode = os.environ.get("OPENCODE_PROJECT_RUNTIME") or MODE_HOST
    if mode not in (MODE_HOST, MODE_CONTAINER):
        raise CommandError(
            f"OPENCODE_PROJECT_RUNTIME doit valoir host ou container (reçu : {mode})"
        )
    return mode


def in_outillage() -> bool:
    """Vrai si l'exécution a déjà lieu dans l'image d'outillage."""
    return os.environ.get("OPENCODE_OUTILLAGE") == "1"


def extra_mounts() -> list[str]:
    """Montages additionnels (`-v src:dst` espacés) du mode container."""
    raw = os.environ.get(EXTRA_MOUNTS_ENV, "")
    return [item for item in raw.split() if item]
