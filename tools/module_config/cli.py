"""Gestion des modules activables d'une instance OpenCode.

Un module (modules/<nom>/ du dépôt) porte ses MCP, ses règles, son
fragment Compose et son script d'installation image. Ce tool maintient,
pour une instance donnée :

- le manifeste d'activation  : <config-dir>/modules.yaml
- les régions générées du opencode.jsonc (bloc `mcp` + règles de modules),
  bornées par des marqueurs ;
- la copie des règles de modules : <config-dir>/modules/<nom>/rules/.

Règles :
- le contenu hors régions du opencode.jsonc n'est JAMAIS modifié ;
- l'absence de manifeste = tous les modules actifs (comportement
  historique) pour les consommateurs (generate, build, compose) ;
- enable/disable infèrent l'état initial depuis le bloc `mcp` existant
  puis écrivent le manifeste (migration implicite).

Usage :
  module_config.py list     --modules-dir D --config-dir C
  module_config.py info     --modules-dir D <nom>
  module_config.py enable   --modules-dir D --config-dir C [--json] <nom>...
  module_config.py disable  --modules-dir D --config-dir C [--cascade] [--json] <nom>...
  module_config.py generate --modules-dir D --config-dir C [--json]
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from .model import (
    Module,
    effective_active,
    generate,
    load_modules,
    read_manifest,
    resolve_depends,
    sync_rules,
    write_manifest,
)
from .agents_md import write_agents_rules
from .render import DESC_MAX, post_action, render_table, truncate, use_color
from .requires import check_requires

# ----------------------------------------------------------------- CLI


def cmd_list(args, modules: dict[str, Module]) -> dict:
    config_dir = Path(args.config_dir) if args.config_dir else None
    active = effective_active(config_dir, modules) if config_dir else None
    explicit = read_manifest(config_dir) is not None if config_dir else False
    state_color = {"actif": "vert", "inactif": "rouge", "disponible": "jaune"}
    rows = []
    table_rows = []
    for name, mod in modules.items():
        state = "disponible" if active is None else ("actif" if name in active else "inactif")
        action = post_action(mod)
        rows.append({"name": name, "state": state,
                     "post_action": action, "description": mod.description})
        table_rows.append([name, (state, state_color[state]),
                           action, truncate(mod.description, DESC_MAX)])
    lines = (
        render_table(["MODULE", "ÉTAT", "APRÈS ACTIVATION", "DESCRIPTION"],
                     table_rows, color=use_color() and not args.json)
        if rows else ["(aucun module)"]
    )
    lines.append("")
    if active is None:
        lines.append("(pas de projet : ajouter <projet> pour voir l'état d'activation)")
    else:
        lines.append(
            f"Actifs : {', '.join(active) if active else '(aucun)'}"
            + ("" if explicit else "  [état inféré du opencode.jsonc]")
        )
    return {"lines": lines, "rows": rows, "active": active or [], "explicit": explicit}


def cmd_info(args, modules: dict[str, Module]) -> dict:
    name = args.names[0]
    if name not in modules:
        raise SystemExit(f"module inconnu : {name}")
    mod = modules[name]
    lines = [f"Module : {mod.name}", f"  {mod.description}"]
    if mod.depends:
        lines.append(f"  dépend de : {', '.join(mod.depends)}")
    if mod.requires_env:
        lines.append(f"  variables attendues : {', '.join(mod.requires_env)}")
    if mod.requires_files:
        lines.append(f"  fichiers hôte : {', '.join(mod.requires_files)}")
    if mod.requires_bins:
        lines.append(f"  binaires (image) : {', '.join(mod.requires_bins)}")
    lines.append(f"  image : {mod.image or '(aucune — rien à builder)'}")
    lines.append(f"  MCP : {', '.join(mod.servers)}")
    lines.append(f"  règles : {', '.join(mod.rules)}")
    return {"lines": lines}


def cmd_enable(args, modules: dict[str, Module]) -> dict:
    config_dir = Path(args.config_dir)
    active = effective_active(config_dir, modules)
    missing = [n for n in args.names if n not in modules]
    if missing:
        raise SystemExit(f"module(s) inconnu(s) : {', '.join(missing)}")
    wanted = resolve_depends(modules, active + args.names)
    warnings = []
    for name in wanted:
        warnings += check_requires(modules[name], Path.home())
    write_manifest(config_dir, wanted)
    generate(config_dir, modules, wanted)
    to_build = [n for n in wanted if modules[n].install_file]
    lines = [f"Modules actifs : {', '.join(wanted)}"]
    lines += [f"AVERTISSEMENT {w}" for w in warnings]
    if to_build:
        lines.append(
            "NOTE modules avec installation image : "
            + ", ".join(to_build)
            + " — un rebuild est nécessaire (`opencode-project build <projet>`)."
        )
    return {"lines": lines, "active": wanted, "warnings": warnings, "build": to_build}


def cmd_disable(args, modules: dict[str, Module]) -> dict:
    config_dir = Path(args.config_dir)
    active = effective_active(config_dir, modules)
    missing = [n for n in args.names if n not in modules]
    if missing:
        raise SystemExit(f"module(s) inconnu(s) : {', '.join(missing)}")
    removed = set(args.names)
    dependents = [
        n for n in active
        if n not in removed and not set(resolve_depends(modules, [n])).isdisjoint(removed)
    ]
    if dependents and not args.cascade:
        raise SystemExit(
            "refus : encore requis par " + ", ".join(dependents)
            + " (utiliser --cascade pour désactiver aussi ces modules)"
        )
    kept = [n for n in active if n not in removed and n not in dependents]
    write_manifest(config_dir, kept)
    generate(config_dir, modules, kept)
    return {"lines": [f"Modules actifs : {', '.join(kept) if kept else '(aucun)'}"],
            "active": kept, "removed": sorted(removed | set(dependents))}


def cmd_generate(args, modules: dict[str, Module]) -> dict:
    config_dir = Path(args.config_dir)
    active = effective_active(config_dir, modules)
    generate(config_dir, modules, active)
    return {"lines": [f"Régénéré ({', '.join(active) if active else 'aucun module'})"]} \
        if not args.json else {"active": active}


def cmd_active(args, modules: dict[str, Module]) -> dict:
    """Liste brute des modules actifs (consommée par le script shell)."""
    config_dir = Path(args.config_dir) if args.config_dir else None
    active = effective_active(config_dir, modules) if config_dir else list(modules)
    return {"lines": active, "active": active}


def cmd_refresh_rules(args, modules: dict[str, Module]) -> dict:
    """Re-copie les règles des modules actifs et réassemble le AGENTS.md."""
    config_dir = Path(args.config_dir)
    active = effective_active(config_dir, modules)
    sync_rules(config_dir, modules, active)
    warnings = write_agents_rules(config_dir)
    return {"lines": [f"Règles resynchronisées ({', '.join(active) if active else 'aucun module'})"]
            + [f"AVERTISSEMENT {w}" for w in warnings],
            "active": active}


def cmd_servers(args, modules: dict[str, Module]) -> dict:
    """Noms des serveurs MCP des modules actifs, un par ligne."""
    config_dir = Path(args.config_dir) if args.config_dir else None
    active = effective_active(config_dir, modules) if config_dir else list(modules)
    names: list[str] = []
    for name in active:
        names.extend(modules[name].servers)
    return {"lines": names, "servers": names}


def cmd_check(args, modules: dict[str, Module]) -> dict:
    """Vérifie les prérequis des modules actifs (diagnostic)."""
    config_dir = Path(args.config_dir)
    active = effective_active(config_dir, modules)
    problems = 0
    lines = []
    for name in active:
        mod = modules[name]
        warnings = check_requires(mod, Path.home())
        if warnings:
            problems += len(warnings)
            lines += [f"PROBLEME {w}" for w in warnings]
        else:
            reqs = mod.requires_files + mod.requires_env + mod.requires_bins
            lines.append(f"OK {name}" + (f" ({', '.join(reqs)})" if reqs else ""))
    return {"lines": lines, "problems": problems}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("action",
                    choices=["list", "info", "enable", "disable", "generate",
                             "active", "servers", "check", "refresh-rules"])
    ap.add_argument("--modules-dir", required=True)
    ap.add_argument("--config-dir")
    ap.add_argument("--cascade", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("names", nargs="*")
    args = ap.parse_intermixed_args(argv)

    modules = load_modules(Path(args.modules_dir))

    if args.action == "info":
        payload = cmd_info(args, modules)
    elif args.action == "list":
        payload = cmd_list(args, modules)
    elif args.action == "enable":
        payload = cmd_enable(args, modules)
    elif args.action == "disable":
        payload = cmd_disable(args, modules)
    elif args.action == "active":
        payload = cmd_active(args, modules)
    elif args.action == "servers":
        payload = cmd_servers(args, modules)
    elif args.action == "check":
        payload = cmd_check(args, modules)
    elif args.action == "refresh-rules":
        payload = cmd_refresh_rules(args, modules)
    else:
        payload = cmd_generate(args, modules)

    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        for line in payload.get("lines", []):
            print(line)
    return 1 if payload.get("problems") else 0
