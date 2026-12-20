"""Affichage console (couleurs ANSI), fidèle au format historique du bash.

Les préfixes `[INFO]`, `[OK]`, `[WARN]`, `[ERROR]` et leurs couleurs sont
repris à l'identique pour que les sorties des deux commandes restent
comparables pendant la transition. Les couleurs ne sortent que sur un
terminal (jamais si `NO_COLOR` est défini) : les sorties pipées ou
capturées restent déterministes.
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


def _emit(tag: str, color: str, msg: str, file=None) -> None:
    """Étiquette entre crochets + message, à la couleur du flux si possible."""
    file = file or sys.stdout
    prefix = f"{color}[{tag}]{NC} " if use_color(file) else f"[{tag}] "
    print(f"{prefix}{msg}", file=file)


def info(msg: str) -> None:
    _emit("INFO", BLUE, msg)


def success(msg: str) -> None:
    _emit("OK", GREEN, msg)


def warn(msg: str) -> None:
    _emit("WARN", YELLOW, msg)


def error(msg: str) -> None:
    _emit("ERROR", RED, msg, file=sys.stderr)


# Préfixes de statut des diagnostics (« OK module x », « EN ATTENTE … »,
# « AVERTISSEMENT … », « PROBLEME … », « ERREUR … ») et l'étiquette
# console qui les rend : le mot-statut nu devient son étiquette, à la
# couleur du statut.
STATUS_TAGS = (
    ("OK ", "OK", GREEN),
    ("EN ATTENTE ", "WARN", YELLOW),
    ("AVERTISSEMENT ", "WARN", YELLOW),
    ("PROBLEME ", "ERROR", RED),
    ("ERREUR ", "ERROR", RED),
)


def status_line(line: str) -> None:
    """Affiche une ligne de diagnostic au format console.

    Le préfixe de statut nu devient son étiquette entre crochets :
    « OK module x » → « [OK] module x » (vert) ; « EN ATTENTE module x :
    nécessite : y » → « [WARN] module x : nécessite : y » (jaune) ;
    « PROBLEME … » et « ERREUR … » → « [ERROR] … » (rouge). Le texte
    après le préfixe ne change pas ; toute autre ligne est imprimée telle
    quelle.

    La traduction se fait à l'affichage : les rapports (payloads `lines`,
    sortie `--json`) gardent leurs lignes nues, lisibles par machine.
    Les lignes restent sur stdout, quel que soit le statut : le flux du
    rapport ne se scinde pas.
    """
    for prefix, tag, color in STATUS_TAGS:
        if line.startswith(prefix):
            _emit(tag, color, line[len(prefix):])
            return
    print(line)
