"""Commande `capability` : le dictionnaire des compétences.

Sous-commandes :
  capability list [<projet>] [--json]

Affiche les compétences du dictionnaire (`capabilities.yaml`, un par
source), leurs modules fournisseurs et — avec un projet — le fournisseur
actif. Modèle « compétences » (2026-11-24) : deux modules couvrant la
même compétence sont des alternatives, jamais activés ensemble — voir
agent/knowledge/project/systeme-dependances.md.
"""

from __future__ import annotations

from pathlib import Path

from assets.cli import main as asset_main
from common.errors import CommandError
from common.paths import PROG
from common.sources import asset_flags
from instance.envfile import write_env

from . import run_shim

USAGE = f"{PROG} capability list [<projet>] [--json]"


def cmd_capability(args: list[str]) -> int:
    """`boilersuit capability list [<projet>] [--json]` — lecture seule."""
    flags: dict = {}
    pos: list[str] = []
    for arg in args:
        if arg == "--json":
            flags["json"] = True
        elif arg.startswith("-"):
            raise CommandError(f"Option inconnue : {arg}")
        else:
            pos.append(arg)
    if not pos or pos[0] != "list" or len(pos) > 2:
        raise CommandError(f"Usage : {USAGE}")

    config_dir = None
    if len(pos) == 2:
        project = Path(pos[1]).resolve()
        if not project.is_dir():
            raise CommandError(f"Le projet n'existe pas : {pos[1]}")
        inst = write_env(project)
        config_dir = str(inst.config_dir)

    argv = ["capabilities", *asset_flags()]
    if config_dir:
        argv += ["--config-dir", config_dir]
    if flags.get("json"):
        argv += ["--json"]
    return run_shim(asset_main, argv)
