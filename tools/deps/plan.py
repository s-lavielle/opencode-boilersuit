"""Plans d'activation/désactivation sur le graphe de dépendances.

Sémantique identique pour `module`, `skill` et `rule` :

- `enable` sans `--cascade` : erreur actionnable si une dépendance
  directe manque ; avec `--cascade`, la fermeture descendante est tirée ;
- `disable` sans `--cascade` : erreur si un actif dépend encore de ce
  qu'on retire ; avec `--cascade`, la fermeture montante est retirée.

Les arêtes vers `settings` (fragments de schéma) sont **souples** : ce
sont des dépendances de données, tirées par dérivation quand leur
consommateur est actif, jamais bloquantes ni cascadantes (voir
graph.closure_up et project_settings.state).

Les ensembles sont fournis par type (`module`, `skill`, `rule`,
`context`) : `wanted` (état voulu : manifeste) et `present` (actif ou
installé). Un cycle est toujours en erreur, `--cascade` ou pas.
"""

from __future__ import annotations

from .capabilities import COVERED_KEY, fmt_capability
from .graph import DepError, DepGraph, Node, fmt

KINDS = ("module", "skill", "rule", "settings")

# Commandes d'activation citées dans les messages d'erreur.
ENABLE_CMD = {
    "module": "asset enable --type module",
    "skill": "asset enable --type skill",
    "rule": "asset enable --type rule",
    "settings": "asset enable --type settings",
}


def _total(sets: dict[str, set[str]]) -> set[Node]:
    return {(kind, name) for kind in KINDS for name in sets.get(kind, set())}


def plan_enable(
    graph: DepGraph,
    wanted: dict[str, set[str]],
    present: dict[str, set[str]],
    requests: set[Node],
    cascade: bool,
) -> tuple[dict[str, set[str]], set[Node]]:
    """(nouvel état voulu par type, assets tirés hors requêtes).

    Sans `--cascade`, lève DepError si une dépendance directe d'une
    requête manque (hors requêtes co-activées). Avec `--cascade`, la
    fermeture descendante entière est ajoutée à l'état voulu.
    """
    graph.check_cycles(graph.closure_down(requests))
    present_total = _total(present)

    if not cascade:
        for node in sorted(requests):
            # Les dépendances `settings` sont tirées par dérivation au
            # moment où la requête devient active : elles ne bloquent
            # jamais (arêtes souples, voir graph.closure_up).
            missing = [
                d for d in sorted(graph.deps(node))
                if d[0] != "settings"
                and d not in present_total and d not in requests
            ]
            missing += [
                t for t in graph.unknown(node)
                if t not in present_total and t not in requests
            ]
            if missing:
                cmds = ", ".join(
                    f"`./boilersuit {ENABLE_CMD[d[0]]} <projet> {d[1]}`"
                    for d in missing
                )
                raise DepError(
                    f"refus : {fmt(node)} nécessite "
                    f"{', '.join(fmt(d) for d in missing)}"
                    f" — lancer {cmds}"
                    f" ou `./boilersuit {ENABLE_CMD[node[0]]} <projet> --cascade {node[1]}`"
                )

    pulled = graph.closure_down(requests) - present_total - requests
    new_wanted = {kind: set(wanted.get(kind, set())) for kind in KINDS}
    for kind, name in requests | pulled:
        new_wanted[kind].add(name)
    return new_wanted, pulled


def plan_disable(
    graph: DepGraph,
    wanted: dict[str, set[str]],
    present: dict[str, set[str]],
    requests: set[Node],
    cascade: bool,
) -> tuple[dict[str, set[str]], set[Node]]:
    """(nouvel état voulu par type, assets retirés hors requêtes).

    Sans `--cascade`, lève DepError si un actif dépend encore des
    requêtes. Avec `--cascade`, les dépendants voulus (actifs ou en
    attente) sont retirés aussi.
    """
    graph.check_cycles(graph.closure_up(requests))
    up = graph.closure_up(requests)
    blockers = sorted((up & _total(present)) - requests)
    if blockers and not cascade:
        raise DepError(
            "refus : encore requis par " + ", ".join(fmt(b) for b in blockers)
            + f" (utiliser `--cascade` pour désactiver aussi "
            + ", ".join(fmt(b) for b in blockers) + ")"
        )

    removed = (up & _total(wanted)) | requests
    new_wanted = {kind: set(wanted.get(kind, set())) for kind in KINDS}
    for kind, name in removed:
        new_wanted[kind].discard(name)
    return new_wanted, removed - requests


def resolvable(
    graph: DepGraph,
    kind: str,
    wanted: set[str],
    actives: dict[str, set[str]],
) -> tuple[set[Node], dict[Node, list[str]]]:
    """(installables, en attente -> causes) pour le type `kind`.

    `wanted` : noms voulus du type ; `actives` : ensembles actifs des
    autres types. Les dépendances de même type sont résolues en point
    fixe (ordre topologique) ; une cause est l'étiquette de la
    dépendance non satisfaite (« module zereight/mcp-gitlab », « skill socle »).
    """
    nodes = {(kind, name) for name in wanted}
    ok: set[Node] = set()
    pending: dict[Node, list[str]] = {}
    for node in graph.topo(nodes):
        causes = []
        for dep in sorted(graph.deps(node)):
            satisfied = dep in ok if dep[0] == kind else dep[1] in actives.get(dep[0], set())
            if not satisfied:
                causes.append(fmt(dep))
        for target in graph.unknown(node):
            # Hors catalogue : satisfaite si active (skill ou module perso…).
            if target[1] not in actives.get(target[0], set()):
                causes.append(fmt(target))
        for cap in graph.capability_needs(node):
            # Compétence : satisfaite si un fournisseur est actif (« OU »).
            if cap not in actives.get(COVERED_KEY, set()):
                causes.append(fmt_capability(cap))
        if causes:
            pending[node] = causes
        else:
            ok.add(node)
    return ok, pending
