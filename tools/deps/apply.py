"""Application des plans de dépendances sur une instance.

Au sommet de la pile d'imports : module_config <- skill_config <-
rule_config <- deps.apply. Les catalogues sont importés en différé
dans les fonctions pour ne pas créer de cycle.

Un appel écrit les manifestes des types dont l'état voulu change,
puis resynchronise les copies et régions : les éléments « en attente »
débloqués par l'opération s'installent tout de suite.
"""

from __future__ import annotations

from pathlib import Path

from .graph import DepGraph, Node, fmt
from .plan import KINDS, plan_disable, plan_enable


class Snapshot:
    """Catalogues, états et graphe des quatre types de dispositifs."""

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

    skills_dir / rules_dir : répertoire seul, valeurs « id=chemin » ou
    paires (id, répertoire) — catalogues multi-sources (common/sources).
    contexts_dir : idem pour les fragments de schéma (défaut : catalogue
    du dépôt). config_dir=None : catalogue seul (aucun état), pour les
    commandes sans projet (`list`, `info`).
    """
    from module_config import effective_active, load_modules
    from project_context.catalog import load_fragments
    from project_context.state import effective_state as context_state
    from rule_config import (
        effective_state as rule_state,
        installed_names as rule_installed,
        load_rules,
    )
    from skill_config import (
        effective_state as skill_state,
        installed_names as skill_installed,
        load_skills,
    )

    modules = load_modules(Path(modules_dir))
    skills = load_skills(skills_dir)
    rules = load_rules(rules_dir)
    contexts = load_fragments(contexts_dir)
    if config_dir is None:
        wanted = {kind: set() for kind in KINDS}
        return Snapshot(None, modules, skills, rules, contexts, wanted,
                        {kind: set() for kind in KINDS})

    config_dir = Path(config_dir)
    wanted = {
        "module": set(effective_active(config_dir, modules)),
        "skill": set(skill_state(config_dir, skills)),
        "rule": set(rule_state(config_dir, rules)),
        "context": set(context_state(config_dir, contexts)),
    }
    present = {
        "module": set(wanted["module"]),
        # Installé = actif, y compris hors catalogue (skills/règles perso).
        "skill": skill_installed(config_dir),
        "rule": rule_installed(config_dir),
        # Un fragment n'a pas de copie installée : actif = voulu.
        "context": set(wanted["context"]),
    }
    return Snapshot(config_dir, modules, skills, rules, contexts, wanted, present)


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
    changed = [kind for kind in KINDS if new_wanted[kind] != snap.wanted[kind]]
    if "module" in changed:
        _commit_modules(snap, new_wanted["module"])
    if "skill" in changed:
        _commit_skills(snap, new_wanted["skill"])
    if "rule" in changed:
        _commit_rules(snap, new_wanted["rule"])
    if "context" in changed:
        _commit_contexts(snap, new_wanted["context"])

    # Resynchronise les copies : les « en attente » débloqués par
    # l'opération s'installent, les sortis de l'état sont purgés.
    skill_result = _sync_skills(snap, new_wanted)
    rule_result = _generate_rules(snap, new_wanted)
    context_result = _sync_contexts(snap, new_wanted)
    notes, build = _module_notes(snap, set(note_nodes))

    report = {
        "changed": changed,
        "new_wanted": new_wanted,
        "pulled": pulled,
        "removed": removed,
        "requests": requests,
        "skill_result": skill_result,
        "rule_result": rule_result,
        "context_result": context_result,
        "module_notes": notes,
        "build": build,
    }
    return report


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
    for key in ("skill_result", "rule_result", "context_result"):
        result = report.get(key) or {}
        for name, causes in sorted((result.get("pending") or {}).items()):
            lines.append(f"EN ATTENTE {name} : nécessite : {', '.join(causes)}")
    return lines


# ------------------------------------------------------------- écritures


def _commit_modules(snap: Snapshot, active: set[str]) -> None:
    from module_config import generate, write_manifest

    write_manifest(snap.config_dir, sorted(active))
    generate(snap.config_dir, snap.modules, sorted(active))


def _commit_skills(snap: Snapshot, state: set[str]) -> None:
    from skill_config import split_state, write_manifest as write_skill_manifest

    enabled, disabled = split_state(snap.skills, state)
    write_skill_manifest(snap.config_dir, enabled, disabled)


def _commit_rules(snap: Snapshot, state: set[str]) -> None:
    from rule_config import split_state as rule_split
    from rule_config import write_manifest as write_rule_manifest

    enabled, disabled = rule_split(snap.rules, state)
    write_rule_manifest(snap.config_dir, enabled, disabled)


def _commit_contexts(snap: Snapshot, state: set[str]) -> None:
    from project_context.state import split_state as context_split
    from project_context.state import write_manifest as write_context_manifest

    enabled, disabled = context_split(snap.contexts, state)
    write_context_manifest(snap.config_dir, enabled, disabled)


def _sync_skills(snap: Snapshot, new_wanted: dict[str, set[str]]) -> dict:
    from skill_config import sync_skills

    return sync_skills(
        snap.config_dir, snap.skills, new_wanted["skill"],
        {"module": new_wanted["module"]},
    )


def _generate_rules(snap: Snapshot, new_wanted: dict[str, set[str]]) -> dict:
    from rule_config import generate as rule_generate
    from skill_config import installed_names as skill_installed

    actives = {
        "module": new_wanted["module"],
        "skill": skill_installed(snap.config_dir),
    }
    return rule_generate(snap.config_dir, snap.rules, new_wanted["rule"], actives)


def _sync_contexts(snap: Snapshot, new_wanted: dict[str, set[str]]) -> dict:
    from project_context.assembly import generate_schema

    from .plan import KINDS as PLAN_KINDS
    from .plan import resolvable

    result = generate_schema(snap.config_dir, snap.contexts,
                             new_wanted["context"])
    actives = {k: snap.present[k] for k in PLAN_KINDS}
    _, pending = resolvable(snap.graph, "context", new_wanted["context"],
                            actives)
    result["pending"] = {node[1]: causes for node, causes in pending.items()}
    return result


def _module_notes(snap: Snapshot, nodes: set[Node]) -> tuple[list[str], list[str]]:
    """(notes, modules à rebuilder) pour les modules touchés par une activation."""
    from module_config.render import post_action
    from module_config.requires import check_requires

    lines = []
    build = []
    for kind, name in sorted(nodes):
        if kind != "module" or name not in snap.modules:
            continue
        mod = snap.modules[name]
        lines.append(f"NOTE module {name} : {post_action(mod)}")
        for warning in check_requires(mod, Path.home()):
            lines.append(f"AVERTISSEMENT {warning}")
        if mod.install_file:
            build.append(name)
    return lines, build
