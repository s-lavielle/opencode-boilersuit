"""Gestion des profils de session (catalogue `profiles.yaml`).

Un profil (profiles.yaml du dépôt) regroupe des assets (modules,
skills, règles, fragments de contexte) chargés ensemble quand il est
choisi en début de session. Ce tool maintient, pour une instance donnée :

- le manifeste de disponibilité : <config-dir>/profiles.yaml ;
- le détail de ce qu'un profil charge (fermeture de dépendances).

État effectif : (socle ∪ enabled) − disabled
- socle : profils marqués `default: true` (profiles.yaml du dépôt) ;
- enabled / disabled : choix explicites du manifeste ;
- **sans manifeste, tous les profils sont disponibles** (comme les
  fragments de contexte) : le projet ne change pas de comportement
  avant le premier `profile enable|disable`.

Un profil n'est pas un nœud du graphe de dépendances : c'est un
ensemble nommé de graines. La fermeture du profil est donc calculée
depuis ses assets (`closure_down`, tools/deps/) ; un asset
listé absent des catalogues est signalé « inconnu », et un asset
dont une dépendance manque est signalé « en attente » (vocabulaire des
assets enfichables).

Usage :
  profile_config.py list    --profiles-file P --skills-dir S --modules-dir M
                            [--config-dir C] [--json]
  profile_config.py info    --profiles-file P --skills-dir S --modules-dir M
                            [--config-dir C] [--json] <nom>
  profile_config.py enable  --profiles-file P --skills-dir S --modules-dir M
                            --config-dir C [--json] <nom>...
  profile_config.py disable --profiles-file P --skills-dir S --modules-dir M
                            --config-dir C [--json] <nom>...
  profile_config.py generate --profiles-file P --skills-dir S --modules-dir M
                            --config-dir C [--json]
                              installe le plugin profiles et génère ses données

Catalogues multi-sources : chaque `--profiles-file` / `--skills-dir` /
`--rules-dir` est répétable et vaut « id=chemin » (un chemin nu est
rattaché à la source `generique`) — voir common/sources.py.
"""

from __future__ import annotations

import argparse
import json

from common.sources import SourceError, parse_sources, sibling_sources
from deps.apply import Snapshot, load_snapshot
from deps.graph import DepError, Node, fmt
from deps.plan import KINDS

from common.render import (  # noqa: E402  (rendu des tableaux)
    DESC_MAX,
    render_table,
    truncate,
    use_color,
)

from .catalog import Profile, load_profiles
from .state import effective_state, read_manifest, split_state, write_manifest


# ----------------------------------------------------------------- état


def profile_status(snap: Snapshot, profile: Profile) -> dict:
    """Ce que le profil charge : fermeture, inconnus, en attente.

    - `unknown` : assets listés absents des catalogues (faute de
      frappe, asset pas encore créé) ;
    - `closure` : graines connues et dépendances transitives ;
    - `pending` : assets de la closure dont une dépendance manque
      (hors catalogue et non active dans le projet) ;
    - `inactive` : modules de la closure non actifs dans le projet —
      leurs outils restent hors de portée de la session.
    """
    seeds = profile.nodes()
    known = seeds & set(snap.graph.devices)
    closure = snap.graph.closure_down(known)
    actives = {
        kind: {n for (k, n) in closure if k == kind} | snap.present[kind]
        for kind in KINDS
    }
    pending: dict[Node, list[str]] = {}
    for node in sorted(closure):
        causes = [fmt(dep) for dep in snap.graph.unknown(node)
                  if dep[1] not in actives.get(dep[0], set())]
        if causes:
            pending[node] = causes
    inactive = sorted(
        (n for (k, n) in closure if k == "module" and n not in snap.present["module"]),
    ) if snap.config_dir else []
    return {"closure": closure, "unknown": sorted(seeds - known),
            "pending": pending, "inactive": inactive}


# ----------------------------------------------------------------- CLI


def cmd_list(args, snap: Snapshot, profiles: dict[str, Profile]) -> dict:
    state = (effective_state(snap.config_dir, profiles)
             if snap.config_dir else None)
    explicit = read_manifest(snap.config_dir) is not None if snap.config_dir else False

    state_color = {"actif": "vert", "disponible": "jaune", "inactif": "rouge"}
    rows = []
    table_rows = []
    for name, prof in profiles.items():
        if state is None:
            status = "disponible"
        elif name in state:
            status = "actif"
        else:
            status = "inactif"
        includes = ", ".join(prof.fmt_includes()) or "—"
        rows.append({"name": name, "source": prof.source, "state": status,
                     "type": prof.type, "includes": includes,
                     "description": prof.description})
        table_rows.append([name, prof.source or "—", (status, state_color[status]),
                           prof.type, includes,
                           truncate(prof.description, DESC_MAX)])
    lines = (
        render_table(["PROFIL", "SOURCE", "ÉTAT", "TYPE", "CHARGE", "DESCRIPTION"],
                     table_rows, color=use_color() and not args.json)
        if rows else ["(aucun profil)"]
    )
    lines.append("")
    if state is None:
        lines.append("(pas de projet : ajouter <projet> pour voir la disponibilité)")
    else:
        actifs = sorted(n for n in state if n in profiles)
        lines.append(
            "Disponibles : " + (", ".join(actifs) if actifs else "(aucun)")
            + ("" if explicit else "  [sans manifeste : tous disponibles]")
        )
    return {"lines": lines, "rows": rows, "active": sorted(state or []),
            "explicit": explicit}


def cmd_info(args, snap: Snapshot, profiles: dict[str, Profile]) -> dict:
    name = args.names[0]
    if name not in profiles:
        raise SystemExit(f"profil inconnu : {name}")
    prof = profiles[name]
    status = profile_status(snap, prof)

    lines = [f"Profil : {prof.name}",
             f"  {prof.description}",
             f"  type : {prof.type}",
             f"  source : {prof.source or '—'}"]
    includes = prof.fmt_includes()
    lines.append("  charge : " + (", ".join(includes) if includes else "—"))

    extra = status["closure"] - prof.nodes()
    if extra:
        lines.append("  tire aussi (dépendances) :")
        for kind in KINDS:
            names = [n for (k, n) in sorted(extra) if k == kind]
            if names:
                lines.append(f"    {kind}s : " + ", ".join(names))
    if status["unknown"]:
        lines.append("  INCONNUS : " + ", ".join(status["unknown"])
                     + " (absents des catalogues)")
    for node, causes in status["pending"].items():
        lines.append(f"  EN ATTENTE {fmt(node)} : nécessite : {', '.join(causes)}")
    if status["inactive"]:
        lines.append("  NON ACTIFS dans le projet : "
                     + ", ".join(f"module {n}" for n in status["inactive"]))
    return {"lines": lines,
            "closure": sorted(fmt(n) for n in status["closure"]),
            "unknown": status["unknown"],
            "pending": {fmt(n): c for n, c in status["pending"].items()},
            "inactive": status["inactive"]}


def _update(args, snap: Snapshot, profiles: dict[str, Profile], enable: bool) -> dict:
    unknown = [n for n in args.names if n not in profiles]
    if unknown:
        raise SystemExit(f"profil(s) inconnu(s) : {', '.join(unknown)}")
    if not args.names:
        raise SystemExit("nom de profil requis")
    state = effective_state(args.config_dir, profiles)
    if enable:
        state |= set(args.names)
    else:
        state -= set(args.names)
    enabled, disabled = split_state(profiles, state)
    write_manifest(args.config_dir, enabled, disabled)
    # La disponibilité change : les données du plugin suivent, s'il est installé.
    from . import sync as profile_sync

    profile_sync.sync_data(snap.config_dir, profiles, snap)
    actifs = sorted(n for n in state if n in profiles)
    lines = ["Profils disponibles : " + (", ".join(actifs) if actifs else "(aucun)")]
    return {"lines": lines, "active": actifs}


def cmd_enable(args, snap: Snapshot, profiles: dict[str, Profile]) -> dict:
    return _update(args, snap, profiles, enable=True)


def cmd_disable(args, snap: Snapshot, profiles: dict[str, Profile]) -> dict:
    return _update(args, snap, profiles, enable=False)


def cmd_generate(args, snap: Snapshot, profiles: dict[str, Profile]) -> dict:
    from . import sync as profile_sync

    dest = profile_sync.install(snap.config_dir, profiles, snap)
    actifs = sorted(profiles)
    lines = [
        f"Plugin profiles installé : {dest.parent}",
        f"Données générées : {len(actifs)} profil(s) — "
        + (", ".join(actifs) if actifs else "(aucun)"),
    ]
    for name in profile_sync.orphan_rules(profiles, snap):
        lines.append(f"AVERTISSEMENT règle {name} : ni `bundle: true` ni portée "
                     "par un profil — son texte ne sera chargé nulle part")
    return {"lines": lines, "active": actifs}


COMMANDS = {
    "list": cmd_list,
    "info": cmd_info,
    "enable": cmd_enable,
    "disable": cmd_disable,
    "generate": cmd_generate,
}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("action", choices=sorted(COMMANDS))
    ap.add_argument("--profiles-file", required=True, action="append",
                    help="catalogue des profils, « id=chemin » (répétable ; "
                         "chemin nu = source generique ; un répertoire vaut "
                         "<répertoire>/profiles.yaml)")
    ap.add_argument("--modules-dir", required=True)
    ap.add_argument("--skills-dir", required=True, action="append",
                    help="catalogue des skills, « id=chemin » (répétable)")
    ap.add_argument("--rules-dir", action="append",
                    help="catalogues des règles, « id=chemin » (répétable ; "
                         "défaut : <skills-dir>/../rules)")
    ap.add_argument("--config-dir")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("names", nargs="*")
    args = ap.parse_intermixed_args(argv)

    if args.action in ("enable", "disable", "generate") and not args.config_dir:
        raise SystemExit(f"{args.action} exige --config-dir")
    if args.action in ("info", "enable", "disable") and not args.names:
        raise SystemExit("nom de profil requis")

    try:
        skills_sources = parse_sources(args.skills_dir)
        rules_sources = (parse_sources(args.rules_dir)
                         if args.rules_dir
                         else sibling_sources(skills_sources, "rules"))
        profiles = load_profiles(args.profiles_file)
        snap = load_snapshot(
            args.config_dir,
            args.modules_dir,
            skills_sources,
            rules_sources,
        )
    except (SourceError, DepError) as exc:
        raise SystemExit(str(exc))
    payload = COMMANDS[args.action](args, snap, profiles)

    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        for line in payload.get("lines", []):
            print(line)
    return 0
