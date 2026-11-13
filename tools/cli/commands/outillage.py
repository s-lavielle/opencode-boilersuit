"""Commande `outillage` : image d'exécution du mode container.

Le mode container exécute la CLI et le runner MCP dans l'image
`Dockerfile.outillage` (Python 3.13 + dépendances), le code restant
exécuté depuis le checkout monté. Le mode classique (hôte) reste le
défaut tant que le mode container n'est pas stabilisé.
"""

from __future__ import annotations

from common.console import error, info, success
from common.errors import CommandError
from common.paths import OUTILLAGE_IMAGE, PROG
from compose.client import build_outillage


def cmd_outillage(args: list[str]) -> int:
    action = args[0] if args else ""
    rest = args[1:]

    if action != "build" or rest:
        raise CommandError(f"Usage : {PROG} outillage build")

    info("Construction de l'image d'outillage...")
    result = build_outillage()
    if result.returncode != 0:
        if result.stderr:
            error(result.stderr.strip())
        return result.returncode

    print()
    success("Image d'outillage construite.")
    info(f"Image : {OUTILLAGE_IMAGE}")
    print()
    return 0
