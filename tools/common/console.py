"""Affichage console (couleurs ANSI), fidèle au format historique du bash.

Les préfixes `[INFO]`, `[OK]`, `[WARN]`, `[ERROR]` et leurs couleurs sont
repris à l'identique pour que les sorties des deux commandes restent
comparables pendant la transition.
"""

from __future__ import annotations

import os
import sys

RED = "\033[0;31m"
GREEN = "\033[0;32m"
YELLOW = "\033[1;33m"
BLUE = "\033[0;34m"
NC = "\033[0m"


def use_color(stream=None) -> bool:
    """True si le flux accepte les couleurs (TTY et pas de NO_COLOR)."""
    stream = stream or sys.stdout
    return hasattr(stream, "isatty") and stream.isatty() and not os.environ.get("NO_COLOR")


def info(msg: str) -> None:
    print(f"{BLUE}[INFO]{NC} {msg}")


def success(msg: str) -> None:
    print(f"{GREEN}[OK]{NC} {msg}")


def warn(msg: str) -> None:
    print(f"{YELLOW}[WARN]{NC} {msg}")


def error(msg: str) -> None:
    print(f"{RED}[ERROR]{NC} {msg}", file=sys.stderr)
