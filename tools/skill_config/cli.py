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
- un skill dont `requires.modules` n'est pas satisfait n'est PAS
  installé : signalé « en attente », il s'installe dès que le module
  est actif (réévalué à chaque synchro) ;
- `enable` refuse un skill dont la dépendance module n'est pas satisfaite ;
- les répertoires hors catalogue ne sont jamais modifiés.

Usage :
  skill_config.py list     --skills-dir S --modules-dir M [--config-dir C]
  skill_config.py info     --skills-dir S --modules-dir M <nom>
  skill_config.py enable   --skills-dir S --modules-dir M --config-dir C [--json] <nom>...
  skill_config.py disable  --skills-dir S --modules-dir M --config-dir C [--json] <nom>...
  skill_config.py generate --skills-dir S --modules-dir M --config-dir C [--json]
  skill_config.py active   --skills-dir S --modules-dir M [--config-dir C]
  skill_config.py check    --skills-dir S --modules-dir M --config-dir C
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from module_config import (  # noqa: E402  (état des modules, rendu des tableaux)
    DESC_MAX,
    render_table,
    truncate,
    use_color,
)

from .catalog import Skill, load_skills
from .state import (
    active_module_names,
    effective_state,
    installed_names,
    missing_modules,
    read_manifest,
    split_state,
    write_manifest,
)
from .sync import sync_skills

# ----------------------------------------------------------------- CLI


def cmd_list(args, skills: dict[str, Skill], active_modules: set[str]) -> dict:
    config_dir = Path(args.config_dir) if args.config_dir else None
    state = effective_state(config_dir, skills) if config_dir else None
    explicit = read_manifest(config_dir) is not None if config_dir else False

    state_color = {"actif": "vert", "en attente": "jaune", "inactif": "rouge",
                   "disponible": "jaune"}
    rows = []
    table_rows = []
    for name, sk in skills.items():
        if state is None:
            status = "disponible"
        elif name not in state:
            status = "inactif"
        elif missing_modules(sk, active_modules):
            status = "en attente"
        else:
            status = "actif"
        deps = ", ".join(sk.requires_modules) or "—"
        rows.append({"name": name, "state": status, "type": sk.type,
                     "depends": sk.requires_modules, "description": sk.description})
        table_rows.append([name, (status, state_color[status]), sk.type, deps,
                           truncate(sk.description, DESC_MAX)])
    lines = (
        render_table(["SKILL", "ÉTAT", "TYPE", "DÉPENDANCES", "DESCRIPTION"],
                     table_rows, color=use_color() and not args.json)
        if rows else ["(aucun skill)"]
    )
    lines.append("")
    if state is None:
        lines.append("(pas de projet : ajouter <projet> pour voir l'état d'activation)")
    else:
        actifs = sorted(n for n in state
                        if n in skills and not missing_modules(skills[n], active_modules))
        lines.append(
            "Actifs : " + (", ".join(actifs) if actifs else "(aucun)")
            + ("" if explicit else "  [sans manifeste : socle et skills installés]")
        )
        for name in sorted(n for n in state if n in skills):
            missing = missing_modules(skills[name], active_modules)
            if missing:
                lines.append(f"En attente : {name} (nécessite : {', '.join(missing)})")
        hors = sorted(installed_names(config_dir) - set(skills)) if config_dir else []
        if hors:
            lines.append("Hors catalogue : " + ", ".join(hors) + " (non gérés par la synchro)")
    return {"lines": lines, "rows": rows, "active": sorted(state or []),
            "explicit": explicit}


def cmd_info(args, skills: dict[str, Skill], active_modules: set[str]) -> dict:
    name = args.names[0]
    if name not in skills:
        raise SystemExit(f"skill inconnu : {name}")
    sk = skills[name]
    lines = [f"Skill : {sk.name}", f"  {sk.description}", f"  type : {sk.type}"]
    if sk.requires_modules:
        lines.append(f"  nécessite les modules : {', '.join(sk.requires_modules)}")
    fichiers = sorted(p.name for p in sk.dir.iterdir())
    lines.append(f"  fichiers : {', '.join(fichiers)}")
    return {"lines": lines}


def cmd_enable(args, skills: dict[str, Skill], active_modules: set[str]) -> dict:
    config_dir = Path(args.config_dir)
    unknown = [n for n in args.names if n not in skills]
    if unknown:
        raise SystemExit(f"skill(s) inconnu(s) : {', '.join(unknown)}")
    if not args.names:
        raise SystemExit("nom de skill requis")

    refused = {n: missing_modules(skills[n], active_modules) for n in args.names
               if missing_modules(skills[n], active_modules)}
    if refused:
        raise SystemExit("\n".join(
            f"refus : skill {n} : nécessite le module {', '.join(m)}"
            f" — lancez ./opencode-project module enable <projet> {' '.join(m)}"
            " puis recommencez"
            for n, m in refused.items()))

    state = effective_state(config_dir, skills) | set(args.names)
    enabled, disabled = split_state(skills, state)
    write_manifest(config_dir, enabled, disabled)
    result = sync_skills(config_dir, skills, state, active_modules)
    lines = [f"Skills actifs : {', '.join(sorted(state))}"]
    return {"lines": lines, "active": sorted(state), "pending": result["pending"]}


def cmd_disable(args, skills: dict[str, Skill], active_modules: set[str]) -> dict:
    config_dir = Path(args.config_dir)
    unknown = [n for n in args.names if n not in skills]
    if unknown:
        raise SystemExit(f"skill(s) inconnu(s) : {', '.join(unknown)}")
    if not args.names:
        raise SystemExit("nom de skill requis")

    state = effective_state(config_dir, skills) - set(args.names)
    enabled, disabled = split_state(skills, state)
    write_manifest(config_dir, enabled, disabled)
    result = sync_skills(config_dir, skills, state, active_modules)
    lines = [f"Skills actifs : {', '.join(sorted(state)) if state else '(aucun)'}"]
    return {"lines": lines, "active": sorted(state), "pending": result["pending"]}


def cmd_generate(args, skills: dict[str, Skill], active_modules: set[str]) -> dict:
    config_dir = Path(args.config_dir)
    state = effective_state(config_dir, skills)
    result = sync_skills(config_dir, skills, state, active_modules)
    connus = sorted(n for n in state if n in skills)
    lines = [f"Skills actifs : {', '.join(connus) if connus else '(aucun)'}"]
    for name in sorted(result["pending"]):
        missing = result["pending"][name]
        lines.append(f"EN ATTENTE {name} : nécessite le module {', '.join(missing)}"
                     f" — ./opencode-project module enable <projet> {' '.join(missing)}")
    return {"lines": lines, "active": connus, "pending": result["pending"]}


def cmd_active(args, skills: dict[str, Skill], active_modules: set[str]) -> dict:
    """Skills actifs et installables, un par ligne (consommé par les scripts)."""
    config_dir = Path(args.config_dir) if args.config_dir else None
    state = effective_state(config_dir, skills) if config_dir else set(skills)
    names = sorted(n for n in state
                   if n in skills and not missing_modules(skills[n], active_modules))
    return {"lines": names, "active": names}


def cmd_check(args, skills: dict[str, Skill], active_modules: set[str]) -> dict:
    """État des skills actifs — les dépendances manquantes sont informatives."""
    config_dir = Path(args.config_dir)
    state = effective_state(config_dir, skills)
    lines = []
    pending: dict[str, list[str]] = {}
    for name in sorted(n for n in state if n in skills):
        missing = missing_modules(skills[name], active_modules)
        if missing:
            pending[name] = missing
            lines.append(f"EN ATTENTE {name} : nécessite le module {', '.join(missing)}"
                         f" — ./opencode-project module enable <projet> {' '.join(missing)}")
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
    ap.add_argument("--skills-dir", required=True)
    ap.add_argument("--modules-dir", required=True)
    ap.add_argument("--config-dir")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("names", nargs="*")
    args = ap.parse_intermixed_args(argv)

    if args.action in ("enable", "disable", "generate", "check") and not args.config_dir:
        raise SystemExit(f"{args.action} exige --config-dir")
    if args.action in ("info", "enable", "disable") and not args.names:
        raise SystemExit("nom de skill requis")

    skills = load_skills(Path(args.skills_dir))
    active_modules = (active_module_names(args.config_dir, args.modules_dir)
                      if args.config_dir else set())
    payload = COMMANDS[args.action](args, skills, active_modules)

    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        for line in payload.get("lines", []):
            print(line)
    return 0
