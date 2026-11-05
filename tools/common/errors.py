"""Erreurs typées de la commande.

Le bash s'arrêtait via `error "..."; exit 1` : chaque commande Python
capture ces exceptions, affiche le message via console.error et rend le
code de sortie porté par l'exception (1 par défaut).
"""

from __future__ import annotations


class CommandError(Exception):
    """Erreur utilisateur : message affichable + code de sortie.

    Le message peut contenir des retours à la ligne : chaque ligne est
    affichée avec le préfixe [ERROR].
    """

    def __init__(self, message: str, exit_code: int = 1):
        super().__init__(message)
        self.exit_code = exit_code


class SilentExit(Exception):
    """Arrêt demandé après affichage : ne print rien, rend le code."""

    def __init__(self, exit_code: int = 1):
        super().__init__(f"exit {exit_code}")
        self.exit_code = exit_code


class UsageError(CommandError):
    """Mauvaise invocation : message + aide, code 1."""

    def __init__(self, message: str = ""):
        super().__init__(message, exit_code=1)
