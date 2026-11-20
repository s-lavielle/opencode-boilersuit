"""Pré-check de démarrage : dépendances d'assets non satisfaites.

`start` et `restart` signalent, avant d'agir, les assets « en attente »
de l'instance — ceux dont une dépendance n'est pas satisfaite. Ces
assets ne sont jamais copiés dans l'instance (`assets.sync.installable`)
et leur absence ne se lisait que dans `asset check <projet>`, souvent
découverte trop tard (skill non invoquable en session, module muet).
Origine : friction du 2026-11-20 (montée de version OpenCode), où
`asset check` sans projet répond « OK » — trompeur.

Comportement : interaction possible -> [c]ontinuer / [i]nterrompre /
[d]étails ; sans TTY (script, CI, sous-agent) -> avertissement puis
continuation, pour ne casser aucune automatisation.
"""

from __future__ import annotations

import sys
from pathlib import Path

from common.console import info, warn
from common.paths import PROG

# Réponses acceptées par le prompt.
CONTINUE = ("c", "continuer")
INTERRUPT = ("i", "interrompre")
DETAILS = ("d", "detail", "details", "détail", "détails")


def _pending(config_dir: Path, sources=None) -> dict[tuple[str, str], list[str]]:
    """Assets en attente de l'instance -> causes manquantes.

    Même calcul que `asset check` (`Kind.pending_map`) : un asset dont
    une dépendance n'est pas satisfaite n'est pas installé. Clé :
    (famille, nom), dans l'ordre des couches puis alphabétique.
    `sources` (modules, skills, rules, contexts) est réservé aux tests :
    par défaut, les catalogues du dépôt.
    """
    from assets.kinds import KINDS, ORDER
    from common.sources import family_sources
    from deps.apply import load_snapshot

    if sources is None:
        sources = (family_sources("modules"), family_sources("skills"),
                   family_sources("rules"), family_sources("contexts"))
    snap = load_snapshot(config_dir, *sources)
    out: dict[tuple[str, str], list[str]] = {}
    for key in ORDER:
        for name, causes in sorted(KINDS[key].pending_map(snap).items()):
            out[(key, name)] = causes
    return out


def _ask() -> str | None:
    """Réponse de l'utilisateur (minuscules, sans espaces), None si pas d'interaction."""
    if not sys.stdin.isatty():
        return None
    try:
        return input("Que faire ? [c]ontinuer / [i]nterrompre / [d]étails "
                     ).strip().lower()
    except EOFError:
        return None


def _show_details(pending: dict[tuple[str, str], list[str]]) -> None:
    from deps.graph import fmt

    print()
    for node, causes in pending.items():
        info(f"EN ATTENTE {fmt(node)} : nécessite : {', '.join(causes)}")
    info(f"Résolution : {PROG} asset enable <projet> <dépendance>… "
         "(puis rebuild/restart selon la famille).")
    print()


def confirm_dependencies(project_dir: Path) -> bool:
    """Contrôle les dépendances non satisfaites avant start/restart.

    Retourne False si l'utilisateur interrompt la commande. Sans TTY
    (ou EOF), avertit du compte puis laisse continuer : le pré-check ne
    bloque aucune automatisation.
    """
    from instance.identity import make_instance

    config_dir = make_instance(Path(project_dir), 0).config_dir
    pending = _pending(config_dir)
    if not pending:
        return True

    count = len(pending)
    plural = count > 1
    dep = ("dépendances ne sont pas satisfaites" if plural
           else "dépendance n'est pas satisfaite")
    assets = (f"{count} assets en attente seront absents de l'instance" if plural
              else f"{count} asset en attente sera absent de l'instance")
    print()
    warn(f"{count} {dep} : {assets}.")

    while True:
        answer = _ask()
        if answer is None:  # non-TTY ou EOF : prévenir (ci-dessus) et continuer
            info(f"Détail : {PROG} asset check {project_dir}")
            return True
        if answer in INTERRUPT:
            return False
        if answer in CONTINUE:
            return True
        if answer in DETAILS:
            _show_details(pending)
            continue
        info("Répondre [c]ontinuer, [i]nterrompre ou [d]étails.")
