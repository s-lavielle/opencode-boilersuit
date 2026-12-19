"""Canal de relais `host` : exécute un argv sur l'hôte.

En mode classique, l'argv s'exécute sur la machine courante (qui est
l'hôte). En mode container, il est relayé au démon hôte
(`tools/hostrelay.py`) : dans l'image d'outillage, `ssh` refuse de
démarrer (aucune entrée passwd pour l'uid) et l'identité de
l'utilisateur est hors de portée — seul l'hôte exécute avec ses clés
SSH, comme depuis un terminal (voir
`agent/knowledge/project/host-runner.md`).

`check_argv` valide la **forme** de l'argv au chargement : le binaire est
nommé (jamais un placeholder). L'existence du binaire n'est pas
contrôlée : il vit sur l'hôte, pas forcément dans l'environnement
courant.
"""

from __future__ import annotations

import re
import subprocess

from common.runtime import MODE_CONTAINER, runtime_mode

MAX_OUTPUT = 100_000


def check_argv(argv: list[str]) -> None:
    """Forme exigée : argv non vide, premier élément = binaire nommé."""
    if not argv:
        raise ValueError("argv vide")
    if re.fullmatch(r"\{[a-z][a-z0-9_]*\}", argv[0] or "") is not None:
        raise ValueError(f"argv[0] (binaire) ne peut pas être un placeholder : {argv[0]!r}")


def request(argv: list[str], timeout: int) -> tuple[bool, str]:
    """Exécute argv sur l'hôte (relais démon en mode container)."""
    if runtime_mode() == MODE_CONTAINER:
        import hostrelay

        return hostrelay.request(argv, timeout=timeout)

    try:
        result = subprocess.run(
            argv,
            capture_output=True,
            text=True,
            check=False,
            timeout=timeout,
        )
    except FileNotFoundError:
        return False, f"binaire introuvable : {argv[0]}"
    except PermissionError:
        return False, f"binaire non exécutable : {argv[0]}"
    except subprocess.TimeoutExpired:
        return False, f"commande expirée après {timeout} s"

    output = ((result.stdout or "") + (result.stderr or ""))

    if len(output) > MAX_OUTPUT:
        output = output[:MAX_OUTPUT] + "\n[sortie tronquée]"

    if result.returncode != 0:
        return False, f"Commande échouée (code {result.returncode}) :\n{output}"

    return True, output or "(commande terminée sans sortie)"
