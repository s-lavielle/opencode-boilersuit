"""Résolution des dépendances d'installation des assets.

Partagé par les familles à copies (règles, skills) : `installable`
distingue les actifs installables de ceux « en attente » (dépendances
non satisfaites), pour l'installation comme pour l'affichage.

Graphe et résolution : mêmes règles que l'affichage (`_pending_map`
des commandes) — une dépendance hors catalogue est satisfaite si elle
est active (skill ou module personnel…), une dépendance de même
famille suit l'ordre topologique des actifs voulus.
"""

from __future__ import annotations

from deps.graph import DepGraph
from deps.plan import resolvable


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
