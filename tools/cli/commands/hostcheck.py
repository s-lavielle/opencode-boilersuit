"""Commande `hostcheck` : validation des commandes hôtes du projet.

Contrôle administrateur des commandes hôtes (module
boilersuit/host-runner) : même validation que le chargement côté serveur
(structure, validateurs de paramètres, canaux de relais, binaires,
réserve du préfixe `boilersuit.`) — une source invalide est refusée en
totalité par host_run, mieux vaut le savoir avant. Le socle livré
(builtin.py + host-runner/commands/) est validé au passage.
"""

from __future__ import annotations

import sys
from pathlib import Path

from common.console import error, info, success
from common.paths import HOST_RUNNER_SRC_DIR

if str(HOST_RUNNER_SRC_DIR) not in sys.path:
    sys.path.insert(0, str(HOST_RUNNER_SRC_DIR))

import sources  # noqa: E402
from catalog import Alias, CatalogError  # noqa: E402


def _report(aliases: dict[str, Alias]) -> None:
    for name in sorted(aliases):
        alias = aliases[name]
        marks = []
        if alias.relay:
            marks.append(f"canal {alias.relay}")
        if alias.requires_lock:
            marks.append("verrou de test exigé")
        suffix = f" — {', '.join(marks)}" if marks else ""
        info(f"  {name} — {alias.description}{suffix}")


def cmd_hostcheck(project_dir: Path) -> int:
    try:
        socle_raw = sources.load_socle()
    except CatalogError as exc:
        error("socle (builtin.py + host-runner/commands/) : invalide.")
        for line in str(exc).splitlines():
            error(line)
        return 1

    try:
        project_raw = sources.load_project(Path(project_dir), socle_raw)
    except CatalogError as exc:
        error(f"{project_dir} : commandes du projet invalides.")
        for line in str(exc).splitlines():
            error(line)
        return 1

    loaded = sources.merge(socle_raw, project_raw)

    success(
        f"{project_dir} : commandes hôtes valides "
        f"({len(loaded.aliases())} active(s), {len(loaded.retired)} retirée(s))."
    )

    info("socle :")
    _report(loaded.socle)
    info("projet :")
    _report(loaded.project)

    if loaded.retired:
        info("retirées : " + ", ".join(sorted(loaded.retired)))

    return 0
