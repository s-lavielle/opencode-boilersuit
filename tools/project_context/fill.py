"""Renseignement des données `project-context` apportées par les assets.

Un asset dépend de fragments de contexte (`depends.contexts`, transitif)
dont le schéma déclare des chemins de présence `x-required` /
`x-recommended`. À l'activation (`asset enable`), ce module confronte ces
chemins au contexte projet et **demande** les valeurs manquantes :
requis d'abord, recommandés ensuite (`Entrée` = sauter).

La saisie est **obligatoire** : sans interaction possible (script, CI,
`--json`, EOF), une donnée **requise** manquante fait échouer
l'activation **avant toute modification d'état** — l'automatisation
pré-remplit `project-context.yaml`. Les recommandés manquants restent un
simple avertissement. Une donnée non scalaire (liste, objet) ou sans clé
correspondante n'est jamais demandée : signalée pour un remplissage
manuel.

Pourquoi l'obligation : un repli silencieux (« liste puis on continue »)
laissait activer un asset en contexte incomplet, exactement ce que la
saisie devait empêcher — décision du 2026-11-22.
"""

from __future__ import annotations

import datetime
from pathlib import Path
from typing import NamedTuple

from common.prompt import ask

from .edit import dormant_line, find_nodes, restore, retire, set_scalar
from .schema import check_paths, path_present
from .yaml import YamlError, load_yaml_file, _parse_scalar, parse_yaml

NON_SCALAR_TYPES = {"array", "object"}


def _empty() -> dict:
    return {"lines": [], "filled": [], "skipped": [], "manual": [],
            "missing": [], "restored": [], "sleeping": [], "blocked": False}


class Entry(NamedTuple):
    """Donnée de contexte apportée par un ou plusieurs fragments."""
    path: str
    required: bool
    origins: list[str]          # fragments déclarant le chemin (partagé)
    description: str = ""
    scalar: bool = True         # False : liste/objet, jamais saisi en ligne


def field_description(contribution: dict, path: str) -> str:
    """Description du champ `path` dans une contribution de schéma, "" sinon."""
    node = _field_node(contribution, path)
    if isinstance(node, dict):
        return str(node.get("description") or "")
    return ""


def field_scalar(contribution: dict, path: str) -> bool:
    """True sauf si le schéma déclare une liste ou un objet (`people`)."""
    node = _field_node(contribution, path)
    declared = node.get("type") if isinstance(node, dict) else None
    if isinstance(declared, str):
        declared = [declared]
    if isinstance(declared, list):
        return not (set(declared) & NON_SCALAR_TYPES)
    return True


def _field_node(contribution: dict, path: str):
    node = contribution
    for part in path.split("."):
        if not isinstance(node, dict):
            return None
        node = (node.get("properties") or {}).get(part)
    return node


def brought_paths(snap, nodes) -> tuple[list[Entry], list[Entry]]:
    """(requis, recommandés) apportés par les fragments de `nodes`.

    `nodes` : nœuds du graphe de dépendances (graphe `tools/deps`). Un
    chemin déclaré requis par un fragment n'est jamais retenu comme
    recommandé, même si un autre fragment le recommande.
    """
    fragments = [(name, snap.contexts[name].contribution)
                 for kind, name in sorted(nodes)
                 if kind == "context" and name in snap.contexts]
    required: list[Entry] = []
    recommended: list[Entry] = []
    origins: dict[str, list[str]] = {}
    seen: set[str] = set()
    for key, bucket in (("x-required", required), ("x-recommended", recommended)):
        for name, contribution in fragments:
            for path in contribution.get(key) or []:
                origins.setdefault(path, []).append(name)
                if path in seen:
                    continue
                seen.add(path)
                bucket.append(Entry(path, key == "x-required", origins[path],
                                    field_description(contribution, path),
                                    field_scalar(contribution, path)))
    return required, recommended


def _read_context(context_file: Path):
    """(texte, données, note) — note non nulle si absent ou illisible."""
    if not context_file.is_file():
        return None, None, f"contexte projet absent ({context_file})"
    try:
        return (context_file.read_text(encoding="utf-8"),
                load_yaml_file(context_file), None)
    except (OSError, YamlError) as exc:
        return None, None, f"contexte projet illisible ({exc})"


def _split(text, context, entries):
    """Manquants : [(entry, requis, promptable)].

    Sémantique du validateur (`check_paths`) : ce qui est « manquant »
    est exactement ce que le rapport de validation signale. Promptable =
    scalaire unique avec une clé présente ou en sommeil ; sinon,
    remplissage manuel — la donnée n'est jamais demandée.
    """
    if context is None:
        return [(entry, req, False) for entry, req in entries]
    present = {path for path, ok in check_paths([e.path for e, _ in entries],
                                                context) if ok}
    out = []
    for entry, is_required in entries:
        if entry.path in present:
            continue
        nodes = [n for n in find_nodes(text, entry.path) if n.leaf_key()]
        promptable = entry.scalar and len(nodes) == 1
        out.append((entry, is_required, promptable))
    return out


def _entries(snap, nodes) -> list[tuple[Entry, bool]]:
    required, recommended = brought_paths(
        snap, snap.graph.closure_down(set(nodes)))
    return [(entry, True) for entry in required] \
        + [(entry, False) for entry in recommended]


def pending_context(snap, nodes) -> dict:
    """Données manquantes pour l'activation, avant toute modification.

    `{"required", "recommended", "manual", "note"}` — `required` liste
    **tous** les requis manquants (promptables ou non) : c'est ce qui
    fait erreur sans interaction possible. `manual` recoupe les manquants
    non promptables, tous niveaux. `note` décrit un contexte absent ou
    illisible.
    """
    out = {"required": [], "recommended": [], "manual": [], "note": None}
    entries = _entries(snap, nodes)
    if not entries:
        return out
    text, context, note = _read_context(
        Path(snap.config_dir) / "project-context.yaml")
    out["note"] = note
    for entry, is_required, promptable in _split(text, context, entries):
        if not promptable:
            out["manual"].append(entry.path)
        if is_required:
            out["required"].append(entry.path)
        elif promptable:
            out["recommended"].append(entry.path)
    return out


def fill_for_enable(snap, nodes, interactive: bool = True) -> dict:
    """Étape de `asset enable` : saisie des données des fragments apportés.

    Retourne `{"lines", "filled", "skipped", "manual", "missing",
    "restored", "sleeping", "blocked"}` — `blocked` : des **requis**
    restent manquants ; l'appelant doit refuser l'activation.
    """
    entries = _entries(snap, nodes)
    extras = _declared_paths(snap, nodes) - {e.path for e, _ in entries}
    if not entries and not extras:
        return _empty()
    return fill_context(Path(snap.config_dir) / "project-context.yaml",
                        entries, interactive, extras)


def _declared_paths(snap, nodes) -> set[str]:
    """Chemins déclarés par les fragments apportés (x-* compris)."""
    from .assembly import node_paths

    paths: set[str] = set()
    for kind, name in snap.graph.closure_down(set(nodes)):
        if kind == "context" and name in snap.contexts:
            paths |= set(node_paths(snap.contexts[name].contribution))
    return paths


def fill_context(context_file, entries, interactive: bool = True,
                 extras_paths=()) -> dict:
    """Confronte les chemins au contexte, saisit, écrit, récapitule.

    `entries` : [(Entry, requis)] — les requis passent avant les
    recommandés ; un chemin déjà présent n'est jamais redemandé. Les
    valeurs **en sommeil** (commentées, fragment désactivé) sont
    reproposées : valeur par défaut à la saisie pour un scalaire,
    réveil d'unité entière pour un bloc (jamais une ligne isolée dans un
    bloc endormi — la structure du document en souffrirait).
    `extras_paths` : chemins déclarés hors x-* — leurs valeurs en sommeil
    sont reproposées elles aussi (« Entrée = réveiller »).
    """
    summary = _empty()
    entries = list(entries)
    if not entries and not extras_paths:
        return summary

    context_file = Path(context_file)
    text, context, note = _read_context(context_file)
    if note is not None:
        summary["missing"] = [entry.path for entry, _ in entries]
        summary["lines"].append(
            f"AVERTISSEMENT {note} : à renseigner manuellement — "
            + ", ".join(summary["missing"]))
        summary["blocked"] = any(req for _, req in entries)
        return summary

    todo = _split(text, context, entries)
    can_ask = interactive

    # Blocs endormis couvrant des données demandées : réveil d'unité entière.
    todo, text, can_ask = _wake_blocks(text, todo, summary, can_ask)
    if summary["restored"]:
        context = parse_yaml(text)
        todo = _split(text, context, entries)

    for entry, is_required, promptable in todo:
        dormant = [n for n in find_nodes(text, entry.path)
                   if n.dormant and n.scalar()]
        if dormant and can_ask:
            for node in dormant:
                answer = _ask_default(entry, is_required, node)
                if answer is None:
                    can_ask = False
                    summary["missing"].append(entry.path)
                elif answer == "":
                    text, count = restore(text, entry.path, node.num)
                    if count:
                        summary["restored"].append(entry.path)
                elif answer == "-":
                    summary["skipped"].append(entry.path)
                else:
                    text, ok = set_scalar(text, entry.path, answer)
                    summary["filled" if ok else "manual"].append(entry.path)
            continue
        if not promptable or (dormant and not can_ask):
            if dormant and not can_ask:
                summary["missing"].append(entry.path)
            else:
                summary["manual"].append(entry.path)
            continue
        if not can_ask:
            summary["missing"].append(entry.path)
            continue
        label = "requis" if is_required else "recommandé"
        origin = ", ".join(entry.origins) or "?"
        head = f"« {entry.path} » ({label}, fragment {origin})"
        if entry.description:
            head += f" — {entry.description}"
        answer = ask(f"{head}\n  valeur (Entrée = sauter) : ")
        if answer is None:  # EOF en cours de route : bascule non interactive
            can_ask = False
            summary["missing"].append(entry.path)
            continue
        answer = answer.strip()
        if not answer:
            summary["skipped"].append(entry.path)
            continue
        text, ok = set_scalar(text, entry.path, answer)
        if ok:
            summary["filled"].append(entry.path)
        else:
            summary["manual"].append(entry.path)

    # Valeurs en sommeil hors données x-* (ex. people.gitlab_username).
    todo_paths = {entry.path for entry, _ in entries}
    handled = _sleeping(text, extras_paths - todo_paths)
    for path, num, value, item in handled:
        if not can_ask:
            summary["sleeping"].append(path)
            continue
        shown = f" : « {value} »" if value is not None else " (bloc)"
        label = f" ({item})" if item else ""
        answer = ask(f"« {path} »{label} — valeur en sommeil{shown}\n"
                     "  Entrée = réveiller, « - » = laisser en sommeil : ")
        if answer is None:
            can_ask = False
            summary["sleeping"].append(path)
        elif answer.strip() == "":
            text, count = restore(text, path, num)
            if count:
                summary["restored"].append(path)
        else:
            summary["sleeping"].append(path)

    if summary["filled"] or summary["restored"]:
        context_file.write_text(text, encoding="utf-8")
    summary["lines"] = _summary_lines(summary, entries)
    missing = set(summary["missing"])
    summary["blocked"] = any(req and entry.path in missing
                             for entry, req in entries)
    return summary


def _wake_blocks(text, todo, summary, can_ask):
    """Réveil des blocs endormis couvrant des données demandées.

    Retire de `todo` les entrées couvertes : réveillées (bloc accepté) ou
    laissées en sommeil (choix explicite, ou non interactif).
    """
    covered: dict[int, tuple] = {}
    for entry, is_required, _promptable in todo:
        for node in find_nodes(text, entry.path):
            outer = node
            while outer.parent is not None and outer.parent.dormant:
                outer = outer.parent
            if outer.dormant and outer.children:
                covered.setdefault(outer.num, (outer, []))[1].append(entry)
    if not covered:
        return todo, text, can_ask

    covered_ids = {id(entry) for _node, entries in covered.values()
                   for entry in entries}
    kept = [item for item in todo if id(item[0]) not in covered_ids]
    for num, (node, entries) in sorted(covered.items()):
        path = _unit_path(text, node) or "?"
        if can_ask:
            answer = ask(f"« {path} » — valeur en sommeil (bloc, "
                         f"{len(_span_lines(node))} lignes)\n"
                         "  Entrée = réveiller, « - » = laisser en sommeil : ")
            if answer is None:
                can_ask = False
        else:
            answer = "-"
        if answer is not None and answer.strip() == "":
            text, count = restore(text, path, num)
            if count:
                summary["restored"].append(path)
        else:
            for entry, _ in entries:
                summary["skipped"].append(entry.path)
    return kept, text, can_ask


def _span_lines(node) -> list[int]:
    nums = [node.num]
    for child in node.children:
        nums.extend(_span_lines(child))
    return nums


def _unit_path(text: str, node) -> str | None:
    entry = dormant_line(text.split("\n")[node.num - 1])
    return entry[1] if entry else None


def _sleeping(text: str, paths: set[str]):
    """Unités en sommeil des chemins demandés : (chemin, ligne, valeur, item).

    Les unités déjà couvertes par un bloc (ancêtre endormi) sont
    exclues : elles ont été proposées avec leur bloc.
    """
    out = []
    for path in sorted(paths):
        for node in find_nodes(text, path):
            if not node.dormant:
                continue
            outer = node
            while outer.parent is not None and outer.parent.dormant:
                outer = outer.parent
            if outer is not node or not dormant_line(
                    text.split("\n")[node.num - 1])[1]:
                continue  # ligne de suite d'un bloc, ou déjà couverte
            value = None
            if node.scalar():
                try:
                    value = _parse_scalar(node.value, node.num)
                except YamlError:
                    value = node.value
            out.append((path, node.num, value, _item_of(node)))
    return out


def _item_of(node) -> str:
    parent = node.parent
    if parent is not None and parent.seq_item:
        if parent.value is not None:
            return str(parent.value.strip("\"'"))
        for child in parent.children:
            if child.scalar():
                return str(child.value.strip("\"'"))
    return ""


def _ask_default(entry, is_required, node):
    """Saisie avec valeur par défaut (sommeil) — '' = réutiliser, '-' = sauter.

    Retourne la réponse nettoyée, '' (réveiller), '-' (sauter) ou None
    (fin d'interaction)."""
    default = node.value.strip("\"'") if node.value else ""
    label = "requis" if is_required else "recommandé"
    origin = ", ".join(entry.origins) or "?"
    head = f"« {entry.path} » ({label}, fragment {origin})"
    if entry.description:
        head += f" — {entry.description}"
    answer = ask(f"{head}\n  valeur [« {default} »] "
                 "(Entrée = réutiliser, « - » = sauter) : ")
    if answer is None:
        return None
    answer = answer.strip()
    if answer == "":
        return ""
    if answer == "-":
        return "-"
    return answer


# ============================================================
# Mise en sommeil à la désactivation
# ============================================================


def orphaned_values(snap, context, active_names, deactivated_names):
    """Valeurs orphelines : [(chemin, fragment)] d'après la désactivation.

    Granularité : le chemin le plus externe rempli, détenu **seul** par
    un fragment désactivé (comme les avertissements « toléré, non
    validé ») — un chemin encore porté par un fragment actif ne bouge
    pas.
    """
    from .assembly import node_paths

    owners: dict[str, set[str]] = {}
    for name, fragment in snap.contexts.items():
        for path in node_paths(fragment.contribution):
            owners.setdefault(path, set()).add(name)

    out = []
    reported: list[str] = []
    for name in sorted(deactivated_names):
        fragment = snap.contexts.get(name)
        if fragment is None:
            continue
        paths = sorted(node_paths(fragment.contribution),
                       key=lambda p: p.count("."))
        for path in paths:
            if any(path.startswith(kept + ".") for kept in reported):
                continue  # déjà couvert par un chemin parent
            if owners.get(path, set()) & set(active_names):
                continue  # encore porté par un fragment actif
            if not path_present(context, path):
                continue  # rien à remiser
            reported.append(path)
            out.append((path, name))
    return out


def retire_orphans(snap, report, interactive: bool = True) -> list[str]:
    """Propose la mise en sommeil des valeurs orphelines de la désactivation.

    Jamais silencieux : proposé en interactif (`[o/N]`), signalé hors
    interaction — le document rédigé n'est jamais modifié sans accord.
    """
    context_file = Path(snap.config_dir) / "project-context.yaml"
    if not context_file.is_file():
        return []
    try:
        text = context_file.read_text(encoding="utf-8")
        context = load_yaml_file(context_file)
    except (OSError, YamlError):
        return []

    touched = set(report.get("requests") or ()) | set(report.get("removed") or ())
    deactivated = {name for kind, name in touched
                   if kind == "context" and name in snap.contexts}
    if not deactivated:
        return []
    active = set((report.get("new_wanted") or {}).get("context") or ())
    orphans = orphaned_values(snap, context, active, deactivated)
    if not orphans:
        return []

    paths = [path for path, _ in orphans]
    listing = ", ".join(paths)
    answer = None
    if interactive:
        answer = ask(f"Mettre en sommeil {len(paths)} valeur(s) "
                     f"orpheline(s) ({listing}) ? [o/N] ")
    if answer is None or answer.strip().lower() not in ("o", "oui"):
        return [f"contexte projet : valeurs orphelines laissées en place — "
                f"{listing}"]

    date = datetime.date.today().isoformat()
    retired = []
    for path, _name in orphans:
        text, count = retire(text, path, date)
        if count:
            retired.append(path)
    if retired:
        context_file.write_text(text, encoding="utf-8")
    return [f"contexte projet : valeur(s) en sommeil — {', '.join(retired)}"]


def _summary_lines(summary: dict, entries) -> list[str]:
    """Récapitulatif : renseigné / réveillé / laissé / manquant / manuel."""
    required_paths = {entry.path for entry, req in entries if req}
    lines = []
    if summary["filled"]:
        lines.append("contexte projet : renseigné — "
                     + ", ".join(summary["filled"]))
    if summary["restored"]:
        lines.append("contexte projet : valeur(s) réveillée(s) — "
                     + ", ".join(summary["restored"]))
    if summary["sleeping"]:
        lines.append("contexte projet : valeur(s) laissée(s) en sommeil — "
                     + ", ".join(summary["sleeping"]))
    _append(lines, "AVERTISSEMENT contexte projet : requis laissé vide — ",
            [p for p in summary["skipped"] if p in required_paths])
    _append(lines, "contexte projet : recommandé laissé vide — ",
            [p for p in summary["skipped"] if p not in required_paths])
    _append(lines, "AVERTISSEMENT contexte projet : données requises "
                   "manquantes (à renseigner dans project-context.yaml) — ",
            [p for p in summary["missing"] if p in required_paths])
    _append(lines, "contexte projet : données recommandées manquantes "
                   "(à renseigner dans project-context.yaml) — ",
            [p for p in summary["missing"] if p not in required_paths])
    _append(lines, "contexte projet : à renseigner manuellement (liste, objet, "
                   "clé absente ou non scalaire) — ", summary["manual"])
    return lines


def _append(lines: list[str], prefix: str, paths: list[str]) -> None:
    if paths:
        lines.append(prefix + ", ".join(paths))
