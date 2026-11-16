"""Gestion des skills activables d'une instance OpenCode.

Un skill (skills/<nom>/ du dépôt) porte un SKILL.md (frontmatter
name/description) et ses fichiers annexes. Ce tool maintient, pour une
instance donnée :

- le manifeste d'activation : <config-dir>/skills.yaml ;
- la copie des skills actifs : <config-dir>/skills/<nom>/.

État effectif : (socle ∪ enabled) − disabled
- socle : skills marqués `default: true` (skill.yaml) ;
- enabled / disabled : choix explicites du manifeste.

Règles :
- l'absence de manifeste = état inféré des skills déjà installés
  (migration) ; socle pur si le répertoire est vide (instance neuve) ;
- dépendances (vocabulaire `depends` : modules, skills — voir
  tools/deps/) : un skill non satisfait n'est PAS installé, signalé
  « en attente » ; il s'installe dès que la dépendance est satisfaite ;
- sémantique `--cascade` : sans le flag, une dépendance manquante
  (enable) ou un dépendant actif (disable) lève une erreur actionnable ;
  avec le flag, la fermeture est propagée (y compris vers les modules
  et les règles) ;
- les répertoires hors catalogue ne sont jamais modifiés.

Usage :
  skill_config.py list     --skills-dir S [--skills-dir id=S2] --modules-dir M [--config-dir C]
  skill_config.py info     --skills-dir S --modules-dir M <nom>
  skill_config.py enable   --skills-dir S --modules-dir M --config-dir C [--cascade] [--json] <nom>...
  skill_config.py disable  --skills-dir S --modules-dir M --config-dir C [--cascade] [--json] <nom>...
  skill_config.py generate --skills-dir S --modules-dir M --config-dir C [--json]
  skill_config.py active   --skills-dir S --modules-dir M [--config-dir C]
  skill_config.py check    --skills-dir S --modules-dir M --config-dir C

Catalogues multi-sources : chaque `--skills-dir` / `--rules-dir` est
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

from module_config import (  # noqa: E402  (état des modules, rendu des tableaux)
    DESC_MAX,
    render_table,
    truncate,
    use_color,
)

from .state import (
    installed_names,
    read_manifest,
)
from .sync import sync_skills


# ----------------------------------------------------------------- aide


def _pending_map(snap: Snapshot, kind: str) -> dict[str, list[str]]:
    """En attente du type : nom -> causes (« module gitlab »…)."""
    actives = {k: snap.present[k] for k in KINDS}
    _, pending_nodes = resolvable(snap.graph, kind, snap.wanted[kind], actives)
    return {node[1]: causes for node, causes in pending_nodes.items()}


# ----------------------------------------------------------------- CLI


def cmd_list(args, snap: Snapshot) -> dict:
    config_dir = snap.config_dir
    skills = snap.skills
    state = snap.wanted["skill"] if config_dir else None
    explicit = read_manifest(config_dir) is not None if config_dir else False
    pending = _pending_map(snap, "skill") if config_dir else {}

    state_color = {"actif": "vert", "en attente": "jaune", "inactif": "rouge",
                   "disponible": "jaune"}
    rows = []
    table_rows = []
    for name, sk in skills.items():
        if state is None:
            status = "disponible"
        elif name not in state:
            status = "inactif"
        elif name in pending:
            status = "en attente"
        else:
            status = "actif"
        deps = ", ".join(fmt_depends(sk.depends)) or "—"
        rows.append({"name": name, "source": sk.source, "state": status,
                     "type": sk.type,
                     "depends": fmt_depends(sk.depends), "description": sk.description})
        table_rows.append([name, sk.source or "—", (status, state_color[status]),
                           sk.type, deps,
                           truncate(sk.description, DESC_MAX)])
    lines = (
        render_table(["SKILL", "SOURCE", "ÉTAT", "TYPE", "DÉPENDANCES", "DESCRIPTION"],
                     table_rows, color=use_color() and not args.json)
        if rows else ["(aucun skill)"]
    )
    lines.append("")
    if state is None:
        lines.append("(pas de projet : ajouter <projet> pour voir l'état d'activation)")
    else:
        actifs = sorted(n for n in state if n in skills and n not in pending)
        lines.append(
            "Actifs : " + (", ".join(actifs) if actifs else "(aucun)")
            + ("" if explicit else "  [sans manifeste : socle et skills installés]")
        )
        for name in sorted(n for n in state if n in skills):
            if name in pending:
                lines.append(f"En attente : {name} (nécessite : {', '.join(pending[name])})")
        hors = sorted(installed_names(config_dir) - set(skills)) if config_dir else []
        if hors:
            lines.append("Hors catalogue : " + ", ".join(hors) + " (non gérés par la synchro)")
    return {"lines": lines, "rows": rows, "active": sorted(state or []),
            "explicit": explicit}


def cmd_info(args, snap: Snapshot) -> dict:
    name = args.names[0]
    if name not in snap.skills:
        raise SystemExit(f"skill inconnu : {name}")
    sk = snap.skills[name]
    lines = [f"Skill : {sk.name}", f"  {sk.description}", f"  type : {sk.type}",
             f"  source : {sk.source or '—'}"]
    deps = fmt_depends(sk.depends)
    if deps:
        lines.append(f"  nécessite : {', '.join(deps)}")
    fichiers = sorted(p.name for p in sk.dir.iterdir())
    lines.append(f"  fichiers : {', '.join(fichiers)}")
    return {"lines": lines}


def cmd_enable(args, snap: Snapshot) -> dict:
    unknown = [n for n in args.names if n not in snap.skills]
    if unknown:
        raise SystemExit(f"skill(s) inconnu(s) : {', '.join(unknown)}")
    if not args.names:
        raise SystemExit("nom de skill requis")
    try:
        report = apply_enable(snap, {("skill", n) for n in args.names}, args.cascade)
    except DepError as exc:
        raise SystemExit(str(exc))
    active = sorted(n for n in report["new_wanted"]["skill"] if n in snap.skills)
    lines = [f"Skills actifs : {', '.join(active)}"]
    lines += report_lines(report)
    return {"lines": lines, "active": active}


def cmd_disable(args, snap: Snapshot) -> dict:
    unknown = [n for n in args.names if n not in snap.skills]
    if unknown:
        raise SystemExit(f"skill(s) inconnu(s) : {', '.join(unknown)}")
    if not args.names:
        raise SystemExit("nom de skill requis")
    try:
        report = apply_disable(snap, {("skill", n) for n in args.names}, args.cascade)
    except DepError as exc:
        raise SystemExit(str(exc))
    active = sorted(n for n in report["new_wanted"]["skill"] if n in snap.skills)
    lines = [f"Skills actifs : {', '.join(active) if active else '(aucun)'}"]
    lines += report_lines(report)
    return {"lines": lines, "active": active}


def cmd_generate(args, snap: Snapshot) -> dict:
    result = sync_skills(snap.config_dir, snap.skills, snap.wanted["skill"],
                         {"module": snap.wanted["module"]})
    connus = sorted(n for n in result["installed"] if n in snap.skills)
    lines = [f"Skills actifs : {', '.join(connus) if connus else '(aucun)'}"]
    for name in sorted(result["pending"]):
        lines.append(f"EN ATTENTE {name} : nécessite : {', '.join(result['pending'][name])}")
    return {"lines": lines, "active": connus, "pending": result["pending"]}


def cmd_active(args, snap: Snapshot) -> dict:
    """Skills actifs et installables, un par ligne (consommé par les scripts)."""
    if snap.config_dir is None:
        names = sorted(snap.skills)
    else:
        pending = _pending_map(snap, "skill")
        names = sorted(n for n in snap.wanted["skill"] if n in snap.skills and n not in pending)
    return {"lines": names, "active": names}


def cmd_check(args, snap: Snapshot) -> dict:
    """État des skills voulus — les dépendances manquantes sont informatives."""
    pending = _pending_map(snap, "skill")
    lines = []
    for name in sorted(n for n in snap.wanted["skill"] if n in snap.skills):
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
    ap.add_argument("--skills-dir", required=True, action="append",
                    help="catalogue des skills, « id=chemin » (répétable ; "
                         "chemin nu = source generique)")
    ap.add_argument("--modules-dir", required=True)
    ap.add_argument("--rules-dir", action="append",
                    help="catalogues des règles, « id=chemin » (répétable ; "
                         "défaut : <skills-dir>/../rules)")
    ap.add_argument("--config-dir")
    ap.add_argument("--cascade", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("names", nargs="*")
    args = ap.parse_intermixed_args(argv)

    if args.action in ("enable", "disable", "generate", "check") and not args.config_dir:
        raise SystemExit(f"{args.action} exige --config-dir")
    if args.action in ("info", "enable", "disable") and not args.names:
        raise SystemExit("nom de skill requis")

    try:
        skills_sources = parse_sources(args.skills_dir)
        rules_sources = (parse_sources(args.rules_dir)
                         if args.rules_dir
                         else sibling_sources(skills_sources, "rules"))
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
