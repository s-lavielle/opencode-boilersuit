"""Application des plans de dépendances sur une instance.

Au sommet de la pile d'imports : les familles d'assets sont importées
en différé dans les fonctions pour ne pas créer de cycle. Un appel
écrit les manifestes des familles dont l'état voulu change, puis
ressynchronise les copies et artefacts de toutes les familles : les
éléments « en attente » débloqués par l'opération s'installent tout de
suite.
"""

from __future__ import annotations

from pathlib import Path

from .graph import DepGraph, Node, fmt
from .plan import KINDS, plan_disable, plan_enable

# Ordre de resynchronisation : les familles basses d'abord, la règle en
# dernier pour que son AGENTS.md assemble une config déjà complète.
RESYNC_ORDER = ("module", "skill", "rule", "context")


class Snapshot:
    """Catalogues, états et graphe des quatre familles d'assets."""

    def __init__(self, config_dir, modules, skills, rules, contexts, wanted, present):
        self.config_dir = config_dir
        self.modules = modules
        self.skills = skills
        self.rules = rules
        self.contexts = contexts
        self.wanted = wanted    # type -> noms voulus (manifeste)
        self.present = present  # type -> noms actifs ou installés
        devices: dict[Node, dict[str, list[str]]] = {}
        for name, mod in modules.items():
            devices[("module", name)] = mod.depends
        for name, sk in skills.items():
            devices[("skill", name)] = sk.depends
        for name, rule in rules.items():
            devices[("rule", name)] = rule.depends
        for name, frag in contexts.items():
            devices[("context", name)] = frag.depends
        self.graph = DepGraph(devices)


def load_snapshot(config_dir, modules_dir, skills_dir, rules_dir,
                  contexts_dir=None) -> Snapshot:
    """Charge les quatre catalogues et l'état de l'instance.

    skills_dir / rules_dir / contexts_dir : répertoire seul, valeurs
    « id=chemin » ou paires (id, répertoire) — catalogues multi-sources
    (common/sources). config_dir=None : catalogue seul (aucun état),
    pour les commandes sans projet (`list`, `info`).
    """
    from assets.kinds import KINDS as FAMILIES

    roots = {"module": modules_dir, "skill": skills_dir,
             "rule": rules_dir, "context": contexts_dir}
    items = {key: fam.load(roots[key]) for key, fam in FAMILIES.items()}
    modules, skills = items["module"], items["skill"]
    rules, contexts = items["rule"], items["context"]
    if config_dir is None:
        wanted = {kind: set() for kind in KINDS}
        return Snapshot(None, modules, skills, rules, contexts, wanted,
                        {kind: set() for kind in KINDS})

    config_dir = Path(config_dir)
    wanted = {key: fam.effective_state(config_dir, items[key])
              for key, fam in FAMILIES.items()}
    present = _present(config_dir, items, wanted)
    return Snapshot(config_dir, modules, skills, rules, contexts, wanted, present)


def _present(config_dir, items, wanted) -> dict[str, set[str]]:
    """Ensembles actifs ou installés, par famille.

    Les familles à copies (règles, skills) voient leurs copies
    installées — y compris hors catalogue (personnelles) — ; les autres
    suivent leur état voulu.
    """
    from assets.kinds import KINDS as FAMILIES

    out: dict[str, set[str]] = {}
    for key, fam in FAMILIES.items():
        installed = fam.installed(config_dir)
        out[key] = set(installed) if installed is not None else set(wanted[key])
    return out


def apply_enable(snap: Snapshot, requests: set[Node], cascade: bool) -> dict:
    """Active les requêtes (et, avec `--cascade`, leurs dépendances)."""
    new_wanted, pulled = plan_enable(
        snap.graph, snap.wanted, snap.present, requests, cascade
    )
    return _apply(snap, new_wanted, requests, pulled=pulled,
                  note_nodes=pulled | requests)


def apply_disable(snap: Snapshot, requests: set[Node], cascade: bool) -> dict:
    """Désactive les requêtes (et, avec `--cascade`, leurs dépendants)."""
    new_wanted, removed = plan_disable(
        snap.graph, snap.wanted, snap.present, requests, cascade
    )
    return _apply(snap, new_wanted, requests, removed=removed)


def _apply(
    snap: Snapshot,
    new_wanted: dict[str, set[str]],
    requests: set[Node],
    pulled: set[Node] = frozenset(),
    removed: set[Node] = frozenset(),
    note_nodes: set[Node] = frozenset(),
) -> dict:
    from assets.kinds import KINDS as FAMILIES

    changed = [kind for kind in KINDS if new_wanted[kind] != snap.wanted[kind]]
    for key in changed:
        FAMILIES[key].write_state(snap.config_dir, _items(snap, key),
                                  new_wanted[key])

    # Resynchronise copies et artefacts : les « en attente » débloqués par
    # l'opération s'installent, les sortis de l'état sont purgés.
    results = {}
    for key in RESYNC_ORDER:
        results[key] = FAMILIES[key].generate(
            snap.config_dir, _items(snap, key), new_wanted[key],
            _present(snap.config_dir, _items_all(snap), new_wanted))
    notes, build = _module_notes(snap, set(note_nodes))

    return {
        "changed": changed,
        "new_wanted": new_wanted,
        "pulled": pulled,
        "removed": removed,
        "requests": requests,
        "results": results,
        "module_notes": notes,
        "build": build,
    }


def _items(snap: Snapshot, key: str) -> dict:
    from assets.kinds import KINDS as FAMILIES

    return getattr(snap, FAMILIES[key].attr)


def _items_all(snap: Snapshot) -> dict[str, dict]:
    return {key: _items(snap, key) for key in KINDS}


def report_lines(report: dict) -> list[str]:
    """Lignes communes de rapport : tirages, cascade, notes modules, en attente."""
    lines = []
    pulled = report.get("pulled") or set()
    if pulled:
        lines.append(
            "dépendances tirées : " + ", ".join(fmt(n) for n in sorted(pulled))
        )
    removed = report.get("removed") or set()
    if removed:
        lines.append(
            "retirés en cascade : " + ", ".join(fmt(n) for n in sorted(removed))
        )
    lines += report.get("module_notes", [])
    if report.get("build"):
        lines.append(
            "NOTE modules avec installation image : "
            + ", ".join(report["build"])
            + " — un rebuild est nécessaire (`opencode-project build <projet>`)."
        )
    for key, result in sorted((report.get("results") or {}).items()):
        for name, causes in sorted((result.get("pending") or {}).items()):
            lines.append(f"EN ATTENTE {fmt((key, name))} : nécessite : {', '.join(causes)}")
    return lines


def _module_notes(snap: Snapshot, nodes: set[Node]) -> tuple[list[str], list[str]]:
    """(notes, modules à rebuilder) pour les modules touchés par une activation."""
    from module_config.model import post_action
    from module_config.requires import check_requires

    lines = []
    build = []
    for kind, name in sorted(nodes):
        if kind != "module" or name not in snap.modules:
            continue
        mod = snap.modules[name]
        lines.append(f"NOTE module {name} : {post_action(mod)}")
        for detail in check_requires(mod, Path.home()):
            lines.append(f"AVERTISSEMENT module {name} : {detail}")
        if mod.install_file:
            build.append(name)
    return lines, build
