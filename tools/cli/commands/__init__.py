"""Implémentation des commandes `opencode-project`."""

from __future__ import annotations

from common.console import error


def run_shim(func, argv: list[str]) -> int:
    """Appelle une CLI de catalogue, en forme de code retour.

    Un `SystemExit(message)` des outils de catalogue est un arrêt
    utilisateur : le message est affiché en [ERROR] et le code de sortie
    est 1 — le comportement de `SystemExit(message)` en processus. Un
    code entier est rendu tel quel, `SystemExit()` rend 0.

    Non-régression : un conflit de sources (`SourceError`) sortait en
    traceback — `int(exc.code)` sur le message texte.
    """
    try:
        return func(argv)
    except SystemExit as exc:
        code = exc.code
        if code is None:
            return 0
        if isinstance(code, int):
            return code
        if code:
            error(str(code))
        return 1
