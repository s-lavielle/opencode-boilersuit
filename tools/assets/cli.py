"""Commande unique `asset` : les quatre familles, un seul jeu de commandes.

Usage (moteur — la couche `cli/commands/assets.py` traduit <projet>) :
  asset_config.py <action> --modules-dir M [--rules-dir R]...
      [--skills-dir S]... [--settings-dir C]... [--config-dir C]
      [--type rule|skill|module|settings|all] [--cascade] [--review] [--json]
      [noms...]

Actions :
  list           état des assets (tableau, une colonne TYPE)
  info <nom>     détail d'un asset (résolution de nom si --type all)
  enable <nom>…  active (--cascade : + dépendances) et demande les
                 données project-settings **manquantes** des fragments
                 apportés (x-required / x-recommended) — les valeurs déjà
                 renseignées sont signalées, jamais demandées ; --review
                 les repasse toutes (assistant complet) ; sans interaction,
                 un requis manquant refuse l'activation avant tout
                 changement d'état
  disable <nom>… désactive (--cascade : + dépendants)
  generate       synchronise copies et artefacts
  check          diagnostic (état, en attente, prérequis)
  active         noms actifs, un par ligne (consommé par les scripts)
  capabilities   dictionnaire des compétences, fournisseurs et actif
  servers        noms des serveurs MCP des modules actifs
  refresh-rules  resynchronise les règles des modules actifs

--type filtre la ou les familles ; omis ou `all`, toutes. Un nom
présent dans plusieurs familles demande un --type explicite.
"""

from __future__ import annotations

import argparse
import json

from common.sources import SourceError, parse_sources, sibling_sources
from deps.apply import apply_disable, apply_enable, load_snapshot, report_lines
from deps.graph import DepError, fmt

from .catalog import Asset
from .kind import Ambiguous, Kind, Unknown, resolve_name
from .kinds import KINDS, ORDER, select
from common.render import render_listing, render_table, use_color

TABLE_HEADER = ["ASSET", "TYPE", "SOURCE", "ÉTAT", "NATURE", "DÉPEND DE",
                "NOTES", "DESCRIPTION"]

STATE_COLOR = {"actif": "vert", "en attente": "jaune", "inactif": "rouge",
               "disponible": "jaune"}


# ----------------------------------------------------------------- aide


def _catalogs(snap) -> dict[str, dict]:
    """Catalogues de la snapshot, indexés par clé de famille."""
    return {key: kind.items(snap) for key, kind in KINDS.items()}


def _depends_line(item: Asset) -> str:
    from deps.graph import fmt_depends

    return ", ".join(fmt_depends(item.depends)) or "—"


def _resolve_requests(args, snap, kinds: list[Kind],
                      allow_capabilities: bool = False) -> set[tuple[str, str]]:
    catalogs = _catalogs(snap)
    nodes: set[tuple[str, str]] = set()
    unknown: list[str] = []
    for name in args.names:
        try:
            kind, _item = resolve_name(kinds, catalogs, name)
        except Unknown:
            # Un nom inconnu des familles peut être une compétence : elle
            # se résout en son module fournisseur (auto si candidat unique).
            if allow_capabilities and name in snap.dictionary:
                nodes.add(("module", _resolve_provider(snap, name,
                                                       can_ask=_can_ask(args))))
                continue
            unknown.append(name)
            continue
        except Ambiguous as exc:
            raise SystemExit(str(exc))
        nodes.add((kind.key, name))
    if unknown:
        if len(kinds) == 1:
            raise SystemExit(kinds[0].unknown_msg(unknown))
        one = "asset inconnu" if len(unknown) == 1 else "assets inconnus"
        raise SystemExit(f"{one} : {', '.join(unknown)}")
    return nodes


def _can_ask(args) -> bool:
    """True si la commande peut poser des questions (TTY, hors --json)."""
    from common.prompt import interactive as stdin_interactive

    return not args.json and stdin_interactive()


def _resolve_provider(snap, cap: str, can_ask: bool) -> str:
    """Fournisseur d'une compétence demandée : auto si candidat unique.

    Plusieurs candidats : la question est posée (jamais de choix deviné) ;
    hors interaction, le refus liste les candidats.
    """
    from common.prompt import ask

    from deps.capabilities import provider_choices

    choices = provider_choices(cap, snap)
    if not choices:
        raise SystemExit(f"compétence {cap} : aucun fournisseur au catalogue")
    if len(choices) == 1:
        return choices[0]
    if not can_ask:
        raise SystemExit(
            f"compétence {cap} : plusieurs fournisseurs ({', '.join(choices)})"
            " — préciser le module à activer")
    while True:
        answer = ask(f"compétence {cap} : plusieurs fournisseurs "
                     f"({', '.join(choices)}) — lequel activer ? ")
        if answer is None:
            raise SystemExit(
                f"compétence {cap} : fournisseur non choisi — préciser le "
                f"module ({', '.join(choices)})")
        answer = answer.strip()
        if answer in choices:
            return answer
        print("répondre par un des noms proposés")


def _active_names(kind: Kind, snap) -> list[str]:
    """Noms actifs et installables ; sans projet, tout le catalogue."""
    items = kind.items(snap)
    if snap.config_dir is None:
        return sorted(items)
    pending = kind.pending_map(snap)
    return sorted(n for n in snap.wanted[kind.key] if n in items and n not in pending)


def _summary_lines(report: dict, snap, kinds: list[Kind]) -> list[str]:
    """Lignes « actifs » des familles touchées par l'opération."""
    play = {key for key in report["changed"]}
    play |= {key for key, _name in report.get("requests", set())}
    lines = []
    for key in ORDER:
        if key not in play:
            continue
        kind = KINDS[key]
        items = kind.items(snap)
        actives = sorted(n for n in report["new_wanted"][key] if n in items)
        lines.append(kind.active_line(actives))
    return lines


# ----------------------------------------------------------------- list


def cmd_list(args, snap) -> dict:
    kinds = select(args.type)
    rows, table_rows = [], []
    for kind in kinds:
        items = kind.items(snap)
        state = snap.wanted[kind.key] if snap.config_dir else None
        pending = kind.pending_map(snap) if snap.config_dir else {}
        for name, item in items.items():
            if state is None:
                status = "disponible"
            elif name not in state:
                status = "inactif"
            elif name in pending:
                status = "en attente"
            else:
                status = "actif"
            note = kind.note(item, snap)
            rows.append({"name": name, "kind": kind.key, "source": item.source,
                         "state": status, "nature": item.type,
                         "depends": item.depends, "notes": note,
                         "description": item.description})
            table_rows.append([
                name, kind.key, item.source or "—", (status, STATE_COLOR[status]),
                item.type, _depends_line(item), note, item.description,
            ])
    lines = (
        render_listing(TABLE_HEADER, table_rows, color=use_color() and not args.json)
        if table_rows else ["(aucun asset)"]
    )
    lines.append("")
    if snap.config_dir is None:
        lines.append("(pas de projet : ajouter <projet> pour voir l'état d'activation)")
    else:
        for kind in kinds:
            actives = _active_names(kind, snap)
            line = kind.active_line(actives)
            if not kind.has_manifest(snap.config_dir):
                line += f"  {kind.no_manifest_note}"
            lines.append(line)
        for key in ORDER:
            kind = KINDS[key]
            if kind.key not in {k.key for k in kinds}:
                continue
            for name, causes in sorted(kind.pending_map(snap).items()):
                lines.append(f"En attente : {fmt((key, name))} "
                             f"(nécessite : {', '.join(causes)})")
        hors = []
        for kind in kinds:
            installed = kind.installed(snap.config_dir)
            if installed is None:
                continue
            hors += [fmt((kind.key, n)) for n in sorted(installed - set(kind.items(snap)))]
        if hors:
            lines.append(f"Hors catalogue : {', '.join(hors)} (non gérés par la synchro)")
    return {"lines": lines, "rows": rows,
            "active": {k.key: _active_names(k, snap) for k in kinds},
            "explicit": {k.key: k.has_manifest(snap.config_dir) for k in kinds}}


# --------------------------------------------------------- capabilities


def cmd_capabilities(args, snap) -> dict:
    """Dictionnaire des compétences : fournisseurs et couverture.

    Une ligne par compétence connue (dictionnaire) ou déclarée par un
    module. Avec un projet, la colonne ACTIF montre le fournisseur
    retenu — deux modules couvrant la même compétence sont des
    alternatives (décision 2026-11-24).
    """
    providers = snap.providers
    actifs = set(snap.present.get("module", set())) if snap.config_dir else set()
    names = sorted(set(snap.dictionary) | set(providers))
    rows, table_rows = [], []
    for cap in names:
        provs = sorted(providers.get(cap, set()))
        active = sorted(n for n in provs if n in actifs)
        rows.append({"name": cap, "description": snap.dictionary.get(cap, ""),
                     "providers": provs, "active": active})
        table_rows.append([
            cap,
            snap.dictionary.get(cap, "—"),  # pas de troncature : le rendu replie
            ", ".join(provs) or "—",
            ", ".join(active) or "—",
        ])
    lines = (
        render_table(["COMPÉTENCE", "DESCRIPTION", "FOURNISSEURS", "ACTIF"],
                     table_rows, color=use_color() and not args.json)
        if table_rows else ["(aucune compétence)"]
    )
    lines.append("")
    if snap.config_dir is None:
        lines.append("(pas de projet : ajouter <projet> pour voir le "
                     "fournisseur actif)")
    return {"lines": lines, "rows": rows}


# ----------------------------------------------------------------- info


def cmd_info(args, snap) -> dict:
    kinds = select(args.type)
    kind, item = _resolve_one(args, snap, kinds)
    lines = [f"{kind.title} : {item.name}", f"  {item.description}",
             f"  nature : {item.type}", f"  source : {item.source or '—'}"]
    dep_line = _depends_line(item)
    if dep_line != "—":
        lines.append(f"  nécessite : {dep_line}")
    if getattr(item, "capabilities", None):
        lines.append("  fournit : " + ", ".join(item.capabilities))
    if getattr(item, "depends_capabilities", None):
        lines.append("  nécessite compétence : "
                     + ", ".join(item.depends_capabilities))
    lines += kind.info_lines(item, snap)
    return {"lines": lines}


def _resolve_one(args, snap, kinds: list[Kind]):
    """Résout le nom unique de `info`."""
    name = args.names[0]
    try:
        return resolve_name(kinds, _catalogs(snap), name)
    except Unknown:
        if len(kinds) == 1:
            raise SystemExit(kinds[0].unknown_msg([name]))
        raise SystemExit(f"asset inconnu : {name}")
    except Ambiguous as exc:
        raise SystemExit(str(exc))


# ------------------------------------------------------- enable/disable


def cmd_enable(args, snap) -> dict:
    return _toggle(args, snap, enable=True)


def cmd_disable(args, snap) -> dict:
    if snap.config_dir is not None and not getattr(args, "force", False):
        _guard_socle_modules(args, snap)
    return _toggle(args, snap, enable=False)


def _guard_socle_modules(args, snap) -> None:
    """Refuse de désactiver un module de socle, sauf `--force`.

    Porte sur la fermeture entière : un `--cascade` ne peut pas emporter
    un module de socle « par ricochet » (dépendant d'un asset désactivé).
    Les autres familles gardent leur sémantique actuelle — leur socle
    reste désactivable explicitement.

    Pourquoi : boilersuit/project-runner et boilersuit/host-runner sont
    indispensables au fonctionnement de boilersuit (commandes dans le
    conteneur applicatif, alias hôtes, worktrees) : leur absence silencieuse
    casse les procédures de session en cours de route.
    """
    from deps.graph import DepError
    from deps.plan import plan_disable

    kinds = select(args.type)
    nodes = _resolve_requests(args, snap, kinds)
    try:
        _, removed = plan_disable(
            snap.graph, snap.wanted, snap.present, nodes, args.cascade
        )
    except DepError:
        return  # le plan échouera juste après, avec son propre message

    socle = {("module", name) for name, mod in snap.modules.items() if mod.is_default}
    hit = socle & (nodes | removed)
    if hit:
        names = ", ".join(sorted(n for _, n in hit))
        raise SystemExit(
            f"refus : {names} — module(s) de socle (indispensables au "
            "fonctionnement de boilersuit, activés en permanence) ; "
            "--force pour désactiver quand même"
        )


def _confirm_substitution(snap, new: str, old: str, shared) -> bool:
    """Demande la substitution, avec détails sur demande (jamais de perte cachée)."""
    from common.prompt import ask

    from deps.capabilities import impact_lines

    caps = ", ".join(sorted(shared))
    while True:
        answer = ask(f"le module {old} (actif) couvre déjà {caps} — le "
                     f"remplacer par {new} ? [r]emplacer/[a]nnuler/[d]étails ")
        if answer is None:
            return False
        answer = answer.strip().lower()
        if answer in ("r", "remplacer"):
            return True
        if answer in ("a", "annuler", ""):
            return False
        if answer in ("d", "details", "détails"):
            for line in impact_lines(snap, old, new):
                print(f"  {line}")
            continue
        print("répondre r, a ou d")


def _substitutions(snap, nodes, can_ask: bool) -> tuple[list, list[str]]:
    """Exclusivité de compétence : substitutions validées et migrations.

    Deux modules couvrant la même compétence sont des **alternatives** :
    jamais d'activation silencieuse. La substitution est proposée et
    motivée (impact, consommateurs à migrer) ; un module de socle n'est
    jamais substituable ; hors interaction, le refus est motivé —
    l'utilisateur garde la main (décision 2026-11-24).
    """
    from common.prompt import ask

    from deps.capabilities import (
        CapabilityError,
        conflicts,
        consumers_of,
        migrate_depends,
    )

    subs: list = []
    lines: list[str] = []
    for kind, name in sorted(nodes):
        if kind != "module":
            continue
        for other, shared in conflicts(snap, name):
            caps = ", ".join(sorted(shared))
            if snap.modules[other].is_default:
                raise SystemExit(
                    f"refus : le module de socle {other} couvre déjà {caps} — "
                    "le socle n'est pas substituable ; pour le remplacer quand "
                    f"même : `./boilersuit asset disable <projet> --force "
                    f"{other}`, puis activer {name}")
            if not can_ask:
                raise SystemExit(
                    f"refus : {other} (actif) couvre déjà {caps} — deux "
                    "modules couvrant la même compétence sont des "
                    "alternatives ; relancer dans un terminal interactif pour "
                    f"proposer la substitution, ou désactiver {other} d'abord")
            if not _confirm_substitution(snap, name, other, shared):
                raise SystemExit(
                    f"activation annulée : {name} non activé — {other} reste "
                    f"fournisseur de {caps}")
            # Consommateurs encore liés à l'implémentation remplacée : leur
            # migration en dépendance de compétence est proposée (jamais
            # imposée) ; refus = substitution annulée, motivée.
            for consumer in consumers_of(snap, other):
                label = f"{consumer.kind} {consumer.name}"
                answer = ask(
                    f"le {label} dépend encore de {other} (depends.modules) — "
                    f"le passer en dépendance de compétence ({caps}) ? "
                    "[o]ui/[n]on ")
                if answer is None or answer.strip().lower() not in ("o", "oui"):
                    raise SystemExit(
                        f"substitution annulée : {label} dépend toujours de "
                        f"{other} — le migrer d'abord (depends.capabilities), "
                        "puis réessayer")
                try:
                    migrate_depends(consumer, other, shared)
                except CapabilityError as exc:
                    raise SystemExit(f"substitution annulée : {exc}")
                lines.append(
                    f"migration : {label} → depends.capabilities ({caps})")
            subs.append((other, name, shared))
    return subs, lines


def _toggle(args, snap, enable: bool) -> dict:
    kinds = select(args.type)
    nodes = _resolve_requests(args, snap, kinds, allow_capabilities=enable)
    fill = {"lines": [], "already": [], "restored": [], "kept": [],
            "filled": [], "skipped": [], "manual": [], "missing": [],
            "aborted": False}
    sub_lines: list[str] = []
    substitutions: list = []
    if enable and snap.config_dir is not None:
        # Validation AVANT toute modification : dépendances, puis données
        # project-settings — la saisie est obligatoire (fill.py) ; hors
        # interaction, un requis manquant refuse l'activation ; l'assistant
        # s'interrompt sur abandon, sans rien modifier.
        from common.prompt import interactive as stdin_interactive
        from deps.plan import plan_enable
        from project_settings.fill import fill_for_enable, pending_settings

        try:
            plan_enable(snap.graph, snap.wanted, snap.present, nodes,
                        args.cascade)
            from deps.capabilities import check_enable

            check_enable(nodes, snap.graph, snap)
        except DepError as exc:
            raise SystemExit(str(exc))
        can_ask = not args.json and stdin_interactive()
        pending = pending_settings(snap, nodes)
        if pending["required"] and not can_ask:
            raise SystemExit(
                "données project-settings requises manquantes : "
                + ", ".join(pending["required"])
                + " — les renseigner dans project-settings.yaml avant "
                  "l'activation, ou lancer dans un terminal interactif")
        fill = fill_for_enable(snap, nodes, interactive=can_ask,
                               review=getattr(args, "review", False))
        if fill["aborted"]:
            raise SystemExit("activation interrompue — "
                             + " ; ".join(fill["lines"]))
        # Exclusivité de compétence : substitutions validées puis migrées,
        # juste avant la mutation (un abandon précédent n'a rien écrit).
        substitutions, sub_lines = _substitutions(snap, nodes, can_ask=can_ask)
    if enable:
        try:
            report = apply_enable(snap, nodes, args.cascade,
                                  substitutions=substitutions)
        except DepError as exc:
            raise SystemExit(str(exc))
    else:
        try:
            report = apply_disable(snap, nodes, args.cascade)
        except DepError as exc:
            raise SystemExit(str(exc))
    lines = _summary_lines(report, snap, kinds)
    lines += report_lines(report)
    if not enable and snap.config_dir is not None:
        # Valeurs des fragments désactivés : remise en sommeil **proposée**
        # (jamais silencieuse), commentaires en place avec marqueur daté.
        from common.prompt import interactive as stdin_interactive
        from project_settings.fill import retire_orphans

        lines += retire_orphans(snap, report,
                                interactive=not args.json and stdin_interactive())
    lines += fill["lines"]
    lines += sub_lines
    actives = {k.key: sorted(n for n in report["new_wanted"][k.key]
                             if n in k.items(snap)) for k in kinds}
    return {"lines": lines, "active": actives, "settings_fill": fill}


# ------------------------------------------------------------- generate


def cmd_generate(args, snap) -> dict:
    kinds = select(args.type)
    lines: list[str] = []
    active: dict[str, list[str]] = {}
    pending: dict[str, dict] = {}
    for kind in kinds:
        result = kind.generate(snap.config_dir, kind.items(snap),
                               snap.wanted[kind.key], snap.present)
        items = kind.items(snap)
        actives = sorted(n for n in result["active"] if n in items)
        active[kind.key] = actives
        pending[kind.key] = result.get("pending", {})
        lines.append(kind.active_line(actives))
        lines += result.get("notes", [])
        lines += [f"AVERTISSEMENT {w}" for w in result.get("warnings", [])]
        for name, causes in sorted(result.get("pending", {}).items()):
            lines.append(f"EN ATTENTE {fmt((kind.key, name))} : "
                         f"nécessite : {', '.join(causes)}")
    return {"lines": lines, "active": active, "pending": pending}


# ---------------------------------------------------------------- check


def cmd_check(args, snap) -> dict:
    lines: list[str] = []
    problems = 0
    pending: dict[str, dict] = {}
    for kind in select(args.type):
        result = kind.check(snap)
        lines += result["lines"]
        problems += result["problems"]
        pending[kind.key] = result.get("pending", {})
    return {"lines": lines, "problems": problems, "pending": pending}


# --------------------------------------------------------------- active


def cmd_active(args, snap) -> dict:
    kinds = select(args.type)
    multi = len(kinds) > 1
    lines: list[str] = []
    for kind in kinds:
        for name in _active_names(kind, snap):
            lines.append(f"{kind.key} {name}" if multi else name)
    return {"lines": lines}


# ------------------------------------------------- servers/refresh-rules


def _module_only(args, action: str) -> Kind:
    kinds = select(args.type)
    if KINDS["module"] not in kinds:
        raise SystemExit(
            f"{action} ne s'applique qu'aux modules (--type module)")
    return KINDS["module"]


def cmd_servers(args, snap) -> dict:
    kind = _module_only(args, "servers")
    names: list[str] = []
    for name in _active_names(kind, snap):
        names.extend(kind.items(snap)[name].servers)
    return {"lines": names, "servers": names}


def cmd_refresh_rules(args, snap) -> dict:
    from module_config.agents_md import remove_loaded_rules
    from module_config.model import sync_rules

    kind = _module_only(args, "refresh-rules")
    items = kind.items(snap)
    active = _active_names(kind, snap)
    sync_rules(snap.config_dir, items, active)
    warnings = remove_loaded_rules(snap.config_dir)
    lines = [f"Règles resynchronisées ({', '.join(active) if active else 'aucun module'})"]
    lines += [f"AVERTISSEMENT {w}" for w in warnings]
    return {"lines": lines, "active": {kind.key: active}}


COMMANDS = {
    "list": cmd_list,
    "info": cmd_info,
    "enable": cmd_enable,
    "disable": cmd_disable,
    "generate": cmd_generate,
    "check": cmd_check,
    "active": cmd_active,
    "capabilities": cmd_capabilities,
    "servers": cmd_servers,
    "refresh-rules": cmd_refresh_rules,
}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("action", choices=sorted(COMMANDS))
    ap.add_argument("--type", dest="type",
                    choices=["rule", "skill", "module", "settings", "all"],
                    default="all", help="famille d'assets (défaut : all)")
    ap.add_argument("--modules-dir", required=True, action="append",
                    help="catalogue des modules, « id=chemin » (répétable)")
    ap.add_argument("--rules-dir", action="append",
                    help="catalogues des règles, « id=chemin » (répétable ; "
                         "défaut : voisins de --modules-dir)")
    ap.add_argument("--skills-dir", action="append",
                    help="catalogues des skills, « id=chemin » (répétable ; "
                         "défaut : voisins de --modules-dir)")
    ap.add_argument("--settings-dir", action="append",
                    help="catalogues des fragments, « id=chemin » (répétable ; "
                         "défaut : voisins de --modules-dir)")
    ap.add_argument("--config-dir")
    ap.add_argument("--cascade", action="store_true")
    ap.add_argument("--force", action="store_true",
                    help="disable : y compris un module de socle")
    ap.add_argument("--review", action="store_true",
                    help="enable : repasser toutes les valeurs des fragments "
                         "apportés, y compris les déjà renseignées")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("names", nargs="*")
    args = ap.parse_intermixed_args(argv)

    needs_config = {"enable", "disable", "generate", "refresh-rules"}
    if args.action in needs_config and not args.config_dir:
        raise SystemExit(f"{args.action} exige --config-dir")
    if args.action == "info" and not args.names:
        raise SystemExit("nom d'asset requis")
    if args.action in ("enable", "disable") and not args.names:
        raise SystemExit("nom d'asset requis")

    try:
        modules_sources = parse_sources(args.modules_dir)
        rules_sources = (parse_sources(args.rules_dir) if args.rules_dir
                         else sibling_sources(modules_sources, "rules"))
        skills_sources = (parse_sources(args.skills_dir) if args.skills_dir
                          else sibling_sources(modules_sources, "skills"))
        settings_sources = (parse_sources(args.settings_dir) if args.settings_dir
                            else sibling_sources(modules_sources, "settings"))
        snap = load_snapshot(
            args.config_dir,
            modules_sources,
            skills_sources,
            rules_sources,
            settings_sources,
        )
    except SourceError as exc:
        raise SystemExit(str(exc))

    payload = COMMANDS[args.action](args, snap)

    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        for line in payload.get("lines", []):
            print(line)
    return 1 if payload.get("problems") else 0
