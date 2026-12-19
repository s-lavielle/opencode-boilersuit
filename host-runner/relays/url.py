"""Canal de relais `url` : ouvre une URL dans le navigateur de l'hôte.

La cible est une URL http(s), unique : `xdg-open` local d'abord, puis le
relais démon côté hôte quand la commande tourne dans un conteneur
(`tools/urlrelay.py`, voie d'accès unique — `boilersuit pair` l'utilise
aussi en interne).

`check_argv` valide la forme au chargement : exactement un élément, un
placeholder — l'URL vient donc toujours d'un paramètre validé
(pattern http(s) côté catalogue), jamais d'une valeur littérale.
"""

from __future__ import annotations

import re

import urlrelay

PLACEHOLDER_RE = re.compile(r"^\{[a-z][a-z0-9_]*\}$")


def check_argv(argv: list[str]) -> None:
    """Forme exigée : un seul élément, un placeholder d'URL."""
    if len(argv) != 1 or PLACEHOLDER_RE.fullmatch(argv[0] or "") is None:
        raise ValueError(
            "le canal url attend un unique placeholder d'URL, ex. [\"{url}\"]"
        )


def request(argv: list[str], timeout: int) -> tuple[bool, str]:
    """Ouvre l'URL portée par argv (timeout : sans objet, le relais borné)."""
    return urlrelay.open_url(argv[0])
