"""Commande `plugin` : gestion des plugins cœur (récupération depuis la source).

Syntaxe :
  plugin pull <nom> [--ref <réf>] [--dev] [--install <projet>]

- sans `--dev` : la copie vendorisée (état normal, non gittée) ;
- avec `--dev` : la version de travail (clone git réel) à même
  `plugins/<nom>/` ;
- `--install <projet>` : copie propre dans l'instance du projet.
"""

from __future__ import annotations

from common.console import info
from common.errors import CommandError
from common.paths import PROG
from instance.aliases import resolve_project
from instance.envfile import write_env
from plugin_config import install as install_plugins
from plugin_config.pull import pull as pull_plugin


def cmd_plugin(args: list[str]) -> int:
    action = args[0] if args else ""
    rest = args[1:]

    if action != "pull":
        raise CommandError(
            f"Usage : {PROG} plugin pull <nom> [--ref <réf>] [--dev] [--install <projet>]"
        )

    name = ""
    ref: str | None = None
    dev = False
    install_arg: str | None = None
    it = iter(rest)
    for token in it:
        if token == "--ref":
            ref = next(it, None)
            if not ref:
                raise CommandError("--ref exige une valeur (branche, tag ou SHA).")
        elif token == "--dev":
            dev = True
        elif token == "--install":
            install_arg = next(it, None)
            if not install_arg:
                raise CommandError("--install exige un projet.")
        elif token.startswith("--"):
            raise CommandError(f"Option inconnue : {token}")
        elif not name:
            name = token
        else:
            raise CommandError(f"Argument inattendu : {token}")

    if not name:
        raise CommandError(
            f"Usage : {PROG} plugin pull <nom> [--ref <réf>] [--dev] [--install <projet>]"
        )

    pull_plugin(name, ref=ref, dev=dev)

    if install_arg is not None:
        project = resolve_project(install_arg)
        inst = write_env(project)
        names = install_plugins(inst.config_dir)
        info(f"Plugins installés dans l'instance : {', '.join(names)}")
    return 0
