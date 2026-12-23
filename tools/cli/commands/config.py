"""Commande `config` : résolution et diagnostic de la configuration.

La configuration d'instance (`opencode.jsonc` du config-dir) est un
artefact dérivé : base du dépôt ⊕ modules actifs ⊕ surcharge
(`opencode.surcharge.jsonc`), résolu à chaque amorçage (`start`/
`restart`) et à chaque changement d'état (module, provider). Le
fonctionnement courant ne demande **aucune commande** : ces
sous-commandes servent au diagnostic et aux vérifications ponctuelles.

Sous-commandes :
  config resolve <projet>   Résout et écrit la config de l'instance
                            (ce que font start/restart à l'amorçage)
  config explain <projet>   Provenance de chaque clé du fichier résolu
                            (base / modules / surcharge)
"""

from __future__ import annotations

from common.console import info, success
from common.errors import CommandError
from common.paths import PROG
from common.sources import family_sources
from config_resolve import (
    ARTIFACT,
    explain_lines,
    load_base,
    load_surcharge,
    resolve,
    resolve_and_write,
)
from instance.aliases import resolve_project
from instance.envfile import write_env
from module_config.model import effective_active, generated_config, load_modules

USAGE = {
    "resolve": f"{PROG} config resolve <projet>",
    "explain": f"{PROG} config explain <projet>",
}


def cmd_config(args: list[str]) -> int:
    action = args[0] if args else ""
    rest = args[1:]
    if action not in USAGE or len(rest) != 1:
        raise CommandError("Usage : " + " | ".join(USAGE.values()))

    project = resolve_project(rest[0])
    inst = write_env(project)
    if not (inst.config_dir / "AGENTS.md").is_file():
        raise CommandError(
            f"Instance non initialisée : lancez d'abord {PROG} start {rest[0]}")

    modules = load_modules(family_sources("modules"))
    active = effective_active(inst.config_dir, modules)
    generated = generated_config(modules, active)

    if action == "resolve":
        resolve_and_write(inst.config_dir, load_base(), generated)
        success(f"Configuration résolue : {inst.config_dir / ARTIFACT}")
        info(f"Redémarrez l'instance pour appliquer : {PROG} restart {rest[0]}")
        return 0

    config, trace = resolve(load_base(), generated, load_surcharge(inst.config_dir))
    for line in explain_lines(trace, config):
        print(line)
    return 0
