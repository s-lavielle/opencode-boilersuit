"""Gestion des fragments de schéma du contexte projet d'une instance.

Un fragment (contexts/<nom>/ du dépôt) porte un `fragment.yaml`
(description, `default`, `depends.contexts`) et un `schema.json`
(contribution partielle au schéma de validation de
`project-context.yaml`). Ce tool maintient, pour une instance donnée :

- le manifeste d'activation : <config-dir>/contexts.yaml ;
- le schéma assemblé : <config-dir>/project-context.schema.json (IDE).

État effectif : (socle ∪ enabled) − disabled
- socle : fragments marqués `default: true` (fragment.yaml) ;
- enabled / disabled : choix explicites du manifeste ;
- **sans manifeste : tous les fragments sont actifs** (migration,
  équivalent du schéma monolithique historique).

Règles :
- dépendances (vocabulaire `depends` : contexts — voir tools/deps/) :
  consommateur -> fragment (`module`/`skill`/`rule` déclare les fragments
  qu'il exploite) et fragment -> fragment ; sémantique `--cascade`
  identique aux skills et aux règles ;
- les sections des fragments inactifs sont tolérées dans
  `project-context.yaml` mais **non validées** (avertissement du
  validateur) ;
- `check` contrôle la cohérence du catalogue (conflits de fusion,
  extensions orphelines, chemins x-*).

Usage :
  context_config.py list     --contexts-dir S [--contexts-dir id=S2] --modules-dir M [--config-dir C]
  context_config.py info     --contexts-dir S --modules-dir M <nom>
  context_config.py enable   --contexts-dir S --modules-dir M --config-dir C [--cascade] [--json] <nom>...
  context_config.py disable  --contexts-dir S --modules-dir M --config-dir C [--cascade] [--json] <nom>...
  context_config.py generate --contexts-dir S --modules-dir M --config-dir C [--json]
  context_config.py check    --contexts-dir S --modules-dir M [--config-dir C]

Catalogues multi-sources : chaque `--contexts-dir` / `--skills-dir` /
`--rules-dir` est répétable et vaut « id=chemin » (un chemin nu est
rattaché à la source `generique`) — voir common/sources.py.
"""

from __future__ import annotations

import argparse
import json

from common.sources import SourceError, parse_sources, sibling_sources
from deps.apply import Snapshot, apply_disable, apply_enable, load_snapshot, report_lines
from deps.graph import DepError, fmt, fmt_depends
from deps.plan import KINDS, resolvable
from project_context.assembly import check_fragments, leaf_paths
from project_context.state import read_manifest

from module_config import (  # noqa: E402  (état des modules, rendu des tableaux)
    DESC_MAX,
    render_table,
    truncate,
    use_color,
)

from .sync import generate_contexts


# ----------------------------------------------------------------- aide


def _pending_map(snap: Snapshot, kind: str) -> dict[str, list[str]]:
    """En attente du type : nom -> causes (« fragment git-base »…)."""
    actives = {k: snap.present[k] for k in KINDS}
    _, pending_nodes = resolvable(snap.graph, kind, snap.wanted[kind], actives)
    return {node[1]: causes for node, causes in pending_nodes.items()}


def _consumers(snap: Snapshot, name: str) -> list[str]:
    """Dispositifs qui exploitent le fragment (arêtes inverses du graphe)."""
    return sorted(
        fmt(node) for node in snap.graph.devices
        if ("context", name) in snap.graph.deps(node)
    )


# ----------------------------------------------------------------- CLI


def cmd_list(args, snap: Snapshot) -> dict:
    config_dir = snap.config_dir
    fragments = snap.contexts
    state = snap.wanted["context"] if config_dir else None
    explicit = config_dir is not None and read_manifest(config_dir) is not None
    pending = _pending_map(snap, "context") if config_dir else {}

    state_color = {"actif": "vert", "en attente": "jaune", "inactif": "rouge",
                   "disponible": "jaune"}
    rows = []
    table_rows = []
    for name, frag in fragments.items():
        if state is None:
            status = "disponible"
        elif name not in state:
            status = "inactif"
        elif name in pending:
            status = "en attente"
        else:
            status = "actif"
        deps = ", ".join(fmt_depends(frag.depends)) or "—"
        consumers = ", ".join(_consumers(snap, name)) or "—"
        rows.append({"name": name, "source": frag.source, "state": status,
                     "type": frag.type, "depends": fmt_depends(frag.depends),
                     "consumers": _consumers(snap, name),
                     "description": frag.description})
        table_rows.append([name, frag.source or "—", (status, state_color[status]),
                           frag.type, deps, consumers,
                           truncate(frag.description, DESC_MAX)])
    lines = (
        render_table(["FRAGMENT", "SOURCE", "ÉTAT", "TYPE", "DÉPEND DE",
                      "CONSOMMÉ PAR", "DESCRIPTION"],
                     table_rows, color=use_color() and not args.json)
        if rows else ["(aucun fragment)"]
    )
    lines.append("")
    if state is None:
        lines.append("(pas de projet : ajouter <projet> pour voir l'état d'activation)")
    else:
        actifs = sorted(n for n in state if n in fragments and n not in pending)
        lines.append(
            "Actifs : " + (", ".join(actifs) if actifs else "(aucun)")
            + ("" if explicit else "  [sans manifeste : tous actifs]")
        )
        for name in sorted(n for n in state if n in fragments):
            if name in pending:
                lines.append(
                    f"En attente : {name} (nécessite : {', '.join(pending[name])})")
    return {"lines": lines, "rows": rows, "active": sorted(state or []),
            "explicit": explicit}


def cmd_info(args, snap: Snapshot) -> dict:
    name = args.names[0]
    if name not in snap.contexts:
        raise SystemExit(f"fragment inconnu : {name}")
    frag = snap.contexts[name]
    lines = [f"Fragment : {frag.name}", f"  {frag.description}",
             f"  type : {frag.type}", f"  source : {frag.source or '—'}"]
    deps = fmt_depends(frag.depends)
    if deps:
        lines.append(f"  nécessite : {', '.join(deps)}")
    consumers = _consumers(snap, name)
    if consumers:
        lines.append(f"  consommé par : {', '.join(consumers)}")
    lines.append("  apporte : " + (", ".join(leaf_paths(frag.contribution)) or "—"))
    fichiers = sorted(p.name for p in frag.dir.iterdir())
    lines.append(f"  fichiers : {', '.join(fichiers)}")
    return {"lines": lines}


def cmd_enable(args, snap: Snapshot) -> dict:
    unknown = [n for n in args.names if n not in snap.contexts]
    if unknown:
        raise SystemExit(f"fragment(s) inconnu(s) : {', '.join(unknown)}")
    if not args.names:
        raise SystemExit("nom de fragment requis")
    try:
        report = apply_enable(snap, {("context", n) for n in args.names},
                              args.cascade)
    except DepError as exc:
        raise SystemExit(str(exc))
    active = sorted(n for n in report["new_wanted"]["context"]
                    if n in snap.contexts)
    lines = [f"Fragments actifs : {', '.join(active)}"]
    lines += report_lines(report)
    return {"lines": lines, "active": active}


def cmd_disable(args, snap: Snapshot) -> dict:
    unknown = [n for n in args.names if n not in snap.contexts]
    if unknown:
        raise SystemExit(f"fragment(s) inconnu(s) : {', '.join(unknown)}")
    if not args.names:
        raise SystemExit("nom de fragment requis")
    try:
        report = apply_disable(snap, {("context", n) for n in args.names},
                               args.cascade)
    except DepError as exc:
        raise SystemExit(str(exc))
    active = sorted(n for n in report["new_wanted"]["context"]
                    if n in snap.contexts)
    lines = [f"Fragments actifs : {', '.join(active) if active else '(aucun)'}"]
    lines += report_lines(report)
    return {"lines": lines, "active": active}


def cmd_generate(args, snap: Snapshot) -> dict:
    result = generate_contexts(snap.config_dir, snap.contexts,
                               snap.wanted["context"])
    lines = [f"Schéma assemblé : {result['schema']}"]
    lines.append("Fragments actifs : " + (", ".join(result["active"]) or "(aucun)"))
    return {"lines": lines, "active": result["active"]}


def cmd_check(args, snap: Snapshot) -> dict:
    """Cohérence du catalogue + état des fragments voulus."""
    problems = check_fragments(snap.contexts)
    pending = _pending_map(snap, "context") if snap.config_dir else {}
    lines = [f"ERREUR {p}" for p in problems]
    for name in sorted(snap.wanted["context"] if snap.config_dir else snap.contexts):
        if name in pending:
            lines.append(f"EN ATTENTE {name} : nécessite : {', '.join(pending[name])}")
        else:
            lines.append(f"OK {name}")
    return {"lines": lines, "problems": problems, "pending": pending}


COMMANDS = {
    "list": cmd_list,
    "info": cmd_info,
    "enable": cmd_enable,
    "disable": cmd_disable,
    "generate": cmd_generate,
    "check": cmd_check,
}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("action", choices=sorted(COMMANDS))
    ap.add_argument("--contexts-dir", required=True, action="append",
                    help="catalogue des fragments, « id=chemin » (répétable ; "
                         "chemin nu = source generique)")
    ap.add_argument("--modules-dir", required=True)
    ap.add_argument("--skills-dir", action="append",
                    help="catalogues des skills, « id=chemin » (répétable ; "
                         "défaut : <contexts-dir>/../skills)")
    ap.add_argument("--rules-dir", action="append",
                    help="catalogues des règles, « id=chemin » (répétable ; "
                         "défaut : <contexts-dir>/../rules)")
    ap.add_argument("--config-dir")
    ap.add_argument("--cascade", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("names", nargs="*")
    args = ap.parse_intermixed_args(argv)

    if args.action in ("enable", "disable", "generate") and not args.config_dir:
        raise SystemExit(f"{args.action} exige --config-dir")
    if args.action == "info" and not args.names:
        raise SystemExit("nom de fragment requis")

    try:
        contexts_sources = parse_sources(args.contexts_dir)
        skills_sources = (parse_sources(args.skills_dir)
                          if args.skills_dir
                          else sibling_sources(contexts_sources, "skills"))
        rules_sources = (parse_sources(args.rules_dir)
                         if args.rules_dir
                         else sibling_sources(contexts_sources, "rules"))
        snap = load_snapshot(
            args.config_dir,
            args.modules_dir,
            skills_sources,
            rules_sources,
            contexts_sources,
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
