"""Canal de relais `host` : exécute un argv sur l'hôte.

L'argv est relayé au démon hôte (`tools/hostrelay.py`) : dans l'image
d'outillage, `ssh` refuse de démarrer (aucune entrée passwd pour l'uid)
et l'identité de l'utilisateur est hors de portée — seul l'hôte exécute
avec ses clés SSH, comme depuis un terminal (voir
`agent/knowledge/project/host-runner.md`).

`check_argv` valide la **forme** de l'argv au chargement : le binaire est
nommé (jamais un placeholder). L'existence du binaire n'est pas
contrôlée : il vit sur l'hôte, pas forcément dans l'environnement
courant.
"""

from __future__ import annotations

import re


def check_argv(argv: list[str]) -> None:
    """Forme exigée : argv non vide, premier élément = binaire nommé."""
    if not argv:
        raise ValueError("argv vide")
    if re.fullmatch(r"\{[a-z][a-z0-9_]*\}", argv[0] or "") is not None:
        raise ValueError(f"argv[0] (binaire) ne peut pas être un placeholder : {argv[0]!r}")


def request(argv: list[str], timeout: int) -> tuple[bool, str]:
    """Exécute argv sur l'hôte, via le démon relais."""
    import hostrelay

    return hostrelay.request(argv, timeout=timeout)
