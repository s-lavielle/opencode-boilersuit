"""Squelette d'installation des assets dans l'instance.

Partagé par les familles à copies (règles, skills) : résolution des
dépendances, installation des actifs installables, purge des sortis de
l'état, rapport « en attente ». Les familles ne fournissent que les
deux gestes qui leur sont propres : `install` et `remove` d'un asset.

Graphe et résolution : mêmes règles que l'affichage (`_pending_map`
des commandes) — une dépendance hors catalogue est satisfaite si elle
est active (skill ou module personnel…), une dépendance de même
famille suit l'ordre topologique des actifs voulus.
"""

from __future__ import annotations

from pathlib import Path

from deps.graph import DepGraph
from deps.plan import resolvable

from .state import installed_names


def installable(kind: str, items, state: set[str],
                actives: dict[str, set[str]]) -> tuple[set[str], dict]:
    """(actifs installables, en attente -> causes) pour une famille.

    `actives` : ensembles actifs de toutes les familles (`present` de la
    snapshot). Un asset dont une dépendance n'est pas satisfaite n'est
    pas installé, mais n'est jamais supprimé s'il est déjà présent : il
    rejoint l'instance dès que la dépendance est satisfaite.
    """
    devices = {(kind, name): item.depends for name, item in items.items()}
    caps = {(kind, name): item.depends_capabilities
            for name, item in items.items()}
    graph = DepGraph(devices, capability_needs=caps)
    ok, pending_nodes = resolvable(graph, kind, set(state), actives)
    pending = {node[1]: causes for node, causes in pending_nodes.items()}
    wanted = {name for _, name in ok} & set(items)
    return wanted, pending


def sync_copies(kind: str, config_dir: Path, items, state: set[str],
                actives: dict[str, set[str]], install, remove,
                subdir: str, suffix: str | None = None) -> dict:
    """Installe les actifs installables, retire les sortis de l'état.

    `install(name, item, base)` écrit la copie ; `remove(name, base)`
    la retire. `suffix` précise la forme des copies installées (fichiers
    `*<suffix>`, sinon sous-répertoires). Les éléments hors catalogue
    ne sont jamais touchés.
    """
    base = config_dir / subdir
    base.mkdir(parents=True, exist_ok=True)
    wanted, pending = installable(kind, items, state, actives)

    for name in sorted(wanted):
        install(name, items[name], base)

    removed = sorted((installed_names(config_dir, subdir, suffix) & set(items)) - state)
    for name in removed:
        remove(name, base)

    return {"installed": sorted(wanted), "pending": pending, "removed": removed}
