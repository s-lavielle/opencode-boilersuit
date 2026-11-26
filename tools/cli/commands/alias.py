"""Commande `alias` : noms courts pour les chemins de projet.

Le registre (`opencode-home/aliases.yaml`) est géré par cette commande et
résolu par `instance.aliases.resolve_project` dans toutes les commandes qui
prennent un `<projet>` ou un `<repo>`.
"""

from __future__ import annotations

from common.console import error, info, success, warn
from common.errors import CommandError
from common.paths import ALIASES_FILE, PROG
from instance.aliases import add_alias, load_aliases, remove_alias

USAGE = f"{PROG} alias list | add <nom> <chemin> | remove <nom>"


def cmd_alias(args: list[str]) -> int:
    action = args[0] if args else ""
    rest = args[1:]

    if action == "list":
        if rest:
            raise CommandError(f"Usage : {USAGE}")
        aliases = load_aliases()
        if not aliases:
            info(f"Aucun alias enregistré ({ALIASES_FILE}).")
            return 0
        width = max(len(name) for name in aliases)
        for name in sorted(aliases):
            print(f"{name.ljust(width)}  {aliases[name]}")
        return 0

    if action == "add":
        if len(rest) != 2:
            raise CommandError(f"Usage : {USAGE}")
        name, target = rest
        if name in load_aliases():
            warn(f"Alias « {name} » remplacé.")
        recorded = add_alias(name, target)
        success(f"Alias « {name} » → {recorded}")
        return 0

    if action == "remove":
        if len(rest) != 1:
            raise CommandError(f"Usage : {USAGE}")
        if not remove_alias(rest[0]):
            raise CommandError(f"Alias inconnu : {rest[0]}")
        success(f"Alias « {rest[0]} » supprimé.")
        return 0

    error(f"Sous-commande alias inconnue : {action or '<vide>'}")
    print()
    print(f"Usage : {USAGE}")
    return 1
