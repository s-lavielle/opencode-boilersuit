"""Commande `open-url` : ouverture d'une URL dans le navigateur de l'hôte.

Voie d'accès unique (builtin `boilersuit.web.open` pour les sessions,
`boilersuit pair` pour le lien d'appairage) : `xdg-open` local d'abord,
puis le relais démon côté hôte quand la commande tourne dans un conteneur.
"""

from __future__ import annotations

from common.console import error, success
from common.paths import PROG

import urlrelay


def cmd_open_url(args: list[str]) -> int:
    if len(args) != 1:
        error(f"usage : {PROG} open-url <url>")
        return 1

    ok, detail = urlrelay.open_url(args[0])

    if ok:
        success(f"URL ouverte ({detail}).")
        return 0

    error(f"Impossible d'ouvrir l'URL ({detail}).")
    return 1
