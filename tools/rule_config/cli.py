"""Gestion des règles enfichables d'une instance OpenCode.

Une règle (rules/<nom>.md du dépôt) est un fichier Markdown unique à
frontmatter YAML (description, default, depends). Ce tool maintient,
pour une instance donnée :

- le manifeste d'activation : <config-dir>/rules.yaml ;
- la copie des règles actives : <config-dir>/rules/<nom>.md (frontmatter
  retiré) ;
- la région générée « rules » du champ `instructions` du opencode.jsonc,
  et l'assemblage correspondant du AGENTS.md.

État effectif : (socle ∪ enabled) − disabled
- socle : règles marquées `default: true` (frontmatter) ;
- enabled / disabled : choix explicites du manifeste.

Règles :
- l'absence de manifeste = état inféré des règles déjà installées
  (migration) ; socle pur si le répertoire est vide (instance neuve) ;
- dépendances (vocabulaire `depends` : modules, skills, règles — voir
  tools/deps/) : une règle non satisfaite n'est PAS installée, signalée
  « en attente » ; elle s'installe dès que la dépendance est satisfaite ;
- sémantique `--cascade` : sans le flag, une dépendance manquante
  (enable) ou un dépendant actif (disable) lève une erreur actionnable ;
  avec le flag, la fermeture est propagée (y compris vers les skills
  et les modules) ;
- les fichiers hors catalogue ne sont jamais modifiés.

Usage :
  rule_config.py list     --rules-dir R [--rules-dir id=R2] --modules-dir M [--config-dir C]
  rule_config.py info     --rules-dir R --modules-dir M <nom>
  rule_config.py enable   --rules-dir R --modules-dir M --config-dir C [--cascade] [--json] <nom>...
  rule_config.py disable  --rules-dir R --modules-dir M --config-dir C [--cascade] [--json] <nom>...
  rule_config.py generate --rules-dir R --modules-dir M --config-dir C [--json]
  rule_config.py active   --rules-dir R --modules-dir M [--config-dir C]
  rule_config.py check    --rules-dir R --modules-dir M --config-dir C

Catalogues multi-sources : chaque `--rules-dir` / `--skills-dir` est
répétable et vaut « id=chemin » (un chemin nu est rattaché à la source
`generique`) — voir common/sources.py.
"""

from __future__ import annotations

import argparse
import json

from common.sources import SourceError, parse_sources, sibling_sources
from deps.apply import Snapshot, apply_disable, apply_enable, load_snapshot, report_lines
from deps.graph import DepError, fmt_depends
from deps.plan import KINDS, resolvable

from module_config import (  # noqa: E402  (rendu des tableaux)
    DESC_MAX,
    render_table,
    truncate,
    use_color,
)

from .state import (
    installed_names,
    read_manifest,
)
from .sync import generate, sync_rules


# ----------------------------------------------------------------- aide


def _pending_map(snap: Snapshot, kind: str) -> dict[str, list[str]]:
    """En attente du type : nom -> causes (« module gitlab »…)."""
    actives = {k: snap.present[k] for k in KINDS}
    _, pending_nodes = resolvable(snap.graph, kind, snap.wanted[kind], actives)
    return {node[1]: causes for node, causes in pending_nodes.items()}


# ----------------------------------------------------------------- CLI


def cmd_list(args, snap: Snapshot) -> dict:
    config_dir = snap.config_dir
    rules = snap.rules
    state = snap.wanted["rule"] if config_dir else None
    explicit = read_manifest(config_dir) is not None if config_dir else False
    pending = _pending_map(snap, "rule") if config_dir else {}

    state_color = {"actif": "vert", "en attente": "jaune", "inactif": "rouge",
                   "disponible": "jaune"}
    rows = []
    table_rows = []
    for name, rule in rules.items():
        if state is None:
            status = "disponible"
        elif name not in state:
            status = "inactif"
        elif name in pending:
            status = "en attente"
        else:
            status = "actif"
        deps = ", ".join(fmt_depends(rule.depends)) or "—"
        rows.append({"name": name, "source": rule.source, "state": status,
                     "type": rule.type,
                     "depends": fmt_depends(rule.depends),
                     "description": rule.description})
        table_rows.append([name, rule.source or "—", (status, state_color[status]),
                           rule.type, deps,
                           truncate(rule.description, DESC_MAX)])
    lines = (
        render_table(["RÈGLE", "SOURCE", "ÉTAT", "TYPE", "DÉPENDANCES", "DESCRIPTION"],
                     table_rows, color=use_color() and not args.json)
        if rows else ["(aucune règle)"]
    )
    lines.append("")
    if state is None:
        lines.append("(pas de projet : ajouter <projet> pour voir l'état d'activation)")
    else:
        actives = sorted(n for n in state if n in rules and n not in pending)
        lines.append(
            "Actives : " + (", ".join(actives) if actives else "(aucune)")
            + ("" if explicit else "  [sans manifeste : socle et règles installées]")
        )
        for name in sorted(n for n in state if n in rules):
            if name in pending:
                lines.append(f"En attente : {name} (nécessite : {', '.join(pending[name])})")
        hors = sorted(installed_names(config_dir) - set(rules)) if config_dir else []
        if hors:
            lines.append("Hors catalogue : " + ", ".join(hors) + " (non gérées par la synchro)")
    return {"lines": lines, "rows": rows, "active": sorted(state or []),
            "explicit": explicit}


def cmd_info(args, snap: Snapshot) -> dict:
    name = args.names[0]
    if name not in snap.rules:
        raise SystemExit(f"règle inconnue : {name}")
    rule = snap.rules[name]
    lines = [f"Règle : {rule.name}", f"  {rule.description}", f"  type : {rule.type}",
             f"  source : {rule.source or '—'}"]
    deps = fmt_depends(rule.depends)
    if deps:
        lines.append(f"  nécessite : {', '.join(deps)}")
    prefix = "" if rule.source in ("", "generique") else f"{rule.source}/"
    lines.append(f"  fichier : {prefix}rules/{rule.name}.md")
    return {"lines": lines}


def cmd_enable(args, snap: Snapshot) -> dict:
    unknown = [n for n in args.names if n not in snap.rules]
    if unknown:
        raise SystemExit(f"règle(s) inconnue(s) : {', '.join(unknown)}")
    if not args.names:
        raise SystemExit("nom de règle requis")
    try:
        report = apply_enable(snap, {("rule", n) for n in args.names}, args.cascade)
    except DepError as exc:
        raise SystemExit(str(exc))
    active = sorted(n for n in report["new_wanted"]["rule"] if n in snap.rules)
    lines = [f"Règles actives : {', '.join(active)}"]
    lines += report_lines(report)
    return {"lines": lines, "active": active}


def cmd_disable(args, snap: Snapshot) -> dict:
    unknown = [n for n in args.names if n not in snap.rules]
    if unknown:
        raise SystemExit(f"règle(s) inconnue(s) : {', '.join(unknown)}")
    if not args.names:
        raise SystemExit("nom de règle requis")
    try:
        report = apply_disable(snap, {("rule", n) for n in args.names}, args.cascade)
    except DepError as exc:
        raise SystemExit(str(exc))
    active = sorted(n for n in report["new_wanted"]["rule"] if n in snap.rules)
    lines = [f"Règles actives : {', '.join(active) if active else '(aucune)'}"]
    lines += report_lines(report)
    return {"lines": lines, "active": active}


def cmd_generate(args, snap: Snapshot) -> dict:
    result = generate(snap.config_dir, snap.rules, snap.wanted["rule"],
                      {"module": snap.wanted["module"],
                       "skill": snap.present["skill"]})
    connus = [n for n in result["installed"] if n in snap.rules]
    lines = [f"Règles actives : {', '.join(connus) if connus else '(aucune)'}"]
    for name in sorted(result["pending"]):
        lines.append(f"EN ATTENTE {name} : nécessite : {', '.join(result['pending'][name])}")
    lines += [f"AVERTISSEMENT {w}" for w in result.get("warnings", [])]
    return {"lines": lines, "active": connus, "pending": result["pending"]}


def cmd_active(args, snap: Snapshot) -> dict:
    """Règles actives et installables, une par ligne (consommé par les scripts)."""
    if snap.config_dir is None:
        names = sorted(snap.rules)
    else:
        pending = _pending_map(snap, "rule")
        names = sorted(n for n in snap.wanted["rule"] if n in snap.rules and n not in pending)
    return {"lines": names, "active": names}


def cmd_check(args, snap: Snapshot) -> dict:
    """État des règles voulues — les dépendances manquantes sont informatives."""
    pending = _pending_map(snap, "rule")
    lines = []
    for name in sorted(n for n in snap.wanted["rule"] if n in snap.rules):
        if name in pending:
            lines.append(f"EN ATTENTE {name} : nécessite : {', '.join(pending[name])}")
        else:
            lines.append(f"OK {name}")
    return {"lines": lines, "pending": pending}


COMMANDS = {
    "list": cmd_list,
    "info": cmd_info,
    "enable": cmd_enable,
    "disable": cmd_disable,
    "generate": cmd_generate,
    "active": cmd_active,
    "check": cmd_check,
}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("action", choices=sorted(COMMANDS))
    ap.add_argument("--rules-dir", required=True, action="append",
                    help="catalogue des règles, « id=chemin » (répétable ; "
                         "chemin nu = source generique)")
    ap.add_argument("--modules-dir", required=True)
    ap.add_argument("--skills-dir", action="append",
                    help="catalogues des skills, « id=chemin » (répétable ; "
                         "défaut : <rules-dir>/../skills)")
    ap.add_argument("--config-dir")
    ap.add_argument("--cascade", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("names", nargs="*")
    args = ap.parse_intermixed_args(argv)

    if args.action in ("enable", "disable", "generate", "check") and not args.config_dir:
        raise SystemExit(f"{args.action} exige --config-dir")
    if args.action in ("info", "enable", "disable") and not args.names:
        raise SystemExit("nom de règle requis")

    try:
        rules_sources = parse_sources(args.rules_dir)
        skills_sources = (parse_sources(args.skills_dir)
                          if args.skills_dir
                          else sibling_sources(rules_sources, "skills"))
        snap = load_snapshot(
            args.config_dir,
            args.modules_dir,
            skills_sources,
            rules_sources,
        )
    except SourceError as exc:
        raise SystemExit(str(exc))
    payload = COMMANDS[args.action](args, snap)

    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        for line in payload.get("lines", []):
            print(line)
    return 0
