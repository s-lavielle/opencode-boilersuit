"""Synchronisation des règles du noyau dans l'instance."""

from __future__ import annotations

from pathlib import Path

from deps.graph import KEYS, Node, graph_with_leaves
from deps.plan import resolvable
from module_config.agents_md import write_agents_rules
from module_config.model import CFG
from module_config.regions import (
    BEGIN_CORE_RULES,
    END_CORE_RULES,
    ensure_rules_region,
    strip_legacy_rule_entries,
)

from .catalog import Rule, SUFFIX, strip_frontmatter
from .state import RULES_SUBDIR, installed_names

# ------------------------------------------------------------- synchro


def sync_rules(config_dir: Path, rules: dict[str, Rule], state: set[str],
               actives: dict[str, set[str]]) -> dict:
    """Copie les règles installables dans l'instance, retire les inactives.

    `actives` : ensembles actifs des autres types (« module », « skill »).
    Le frontmatter est retiré à la copie : la règle livrée reste du texte
    pur. Une règle dont une dépendance n'est pas satisfaite n'est pas
    copiée mais n'est jamais supprimée si elle est déjà installée. Les
    fichiers hors catalogue ne sont jamais touchés.
    """
    base = config_dir / RULES_SUBDIR
    base.mkdir(parents=True, exist_ok=True)

    devices: dict[Node, dict[str, list[str]]] = {
        ("rule", name): rule.depends for name, rule in rules.items()
    }
    graph = graph_with_leaves(devices, actives)
    installable, pending_nodes = resolvable(graph, "rule", set(state), actives)
    pending = {node[1]: causes for node, causes in pending_nodes.items()}
    wanted = {name for _, name in installable} & set(rules)

    for name in sorted(wanted):
        text = rules[name].file.read_text()
        (base / f"{name}{SUFFIX}").write_text(strip_frontmatter(text))

    removed = sorted((installed_names(config_dir) & set(rules)) - state)
    for name in removed:
        (base / f"{name}{SUFFIX}").unlink()

    return {"installed": sorted(wanted), "pending": pending, "removed": removed}


def generate(config_dir: Path, rules: dict[str, Rule], state: set[str],
             actives: dict[str, set[str]]) -> dict:
    """Synchronise les copies puis la région `instructions` et le AGENTS.md.

    La région générée liste les règles installées ; les entrées
    manuscrites « ~/.config/opencode/rules/<fichier> » sont retirées
    (hors régions) pour éviter tout double chargement.
    """
    result = sync_rules(config_dir, rules, state, actives)
    path = config_dir / CFG
    if not path.is_file():
        # Instance non initialisée : rien à régénérer (copie seule).
        return result
    text = path.read_text()
    targets = [f"~/.config/opencode/rules/{name}{SUFFIX}" for name in result["installed"]]
    text = ensure_rules_region(text, targets, BEGIN_CORE_RULES, END_CORE_RULES)
    text = strip_legacy_rule_entries(text, {f"{n}{SUFFIX}" for n in rules})
    path.write_text(text)
    result["warnings"] = write_agents_rules(config_dir)
    return result
