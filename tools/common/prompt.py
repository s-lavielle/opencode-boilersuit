"""Saisie interactive — patron partagé des commandes.

`ask` retourne la réponse de l'utilisateur, ou `None` quand l'entrée
n'est pas interactive (script, CI, sous-agent) ou est fermée (EOF) : la
commande bascule alors sur son repli non interactif, jamais bloquant.
Le prompt n'est affiché qu'en interaction — hors TTY, aucune sortie
parasite.
"""

from __future__ import annotations

import sys


def interactive() -> bool:
    """True si l'entrée standard accepte une saisie utilisateur."""
    return sys.stdin.isatty()


def ask(question: str) -> str | None:
    """Réponse de l'utilisateur, None si pas d'interaction (ni prompt)."""
    if not sys.stdin.isatty():
        return None
    try:
        return input(question)
    except EOFError:
        return None
