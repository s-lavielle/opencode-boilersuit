"""Renseignement des données `project-context` apportées par les assets.

Un asset dépend de fragments de contexte (`depends.contexts`, transitif)
dont le schéma déclare des chemins de présence `x-required` /
`x-recommended`. À l'activation (`asset enable`), ce module confronte ces
chemins au contexte projet et propose de les renseigner : en interactif,
saisie guidée valeur par valeur (Entrée = sauter) ; hors interaction
(script, CI, sous-agent, `--json`), liste des manquants.

Jamais bloquant : l'activation a déjà eu lieu. Ce qui reste manquant est
signalé, pour être renseigné dans `project-context.yaml`.
"""

from __future__ import annotations

from pathlib import Path
from typing import NamedTuple

from common.prompt import ask

from .edit import scalar_line, set_scalar
from .schema import check_paths
from .yaml import YamlError, load_yaml_file

NON_SCALAR_TYPES = {"array", "object"}


def _empty() -> dict:
    return {"lines": [], "filled": [], "skipped": [], "manual": [],
            "missing": []}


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


def fill_after_enable(snap, report, interactive: bool = True) -> dict:
    """Étape de `asset enable` : données contexte des fragments apportés.

    Retourne le résumé `{"lines", "filled", "skipped", "manual", "missing"}`.
    """
    requests = set(report.get("requests") or ())
    if not requests:
        return _empty()
    required, recommended = brought_paths(snap, snap.graph.closure_down(requests))
    if not required and not recommended:
        return _empty()
    return fill_context(Path(snap.config_dir) / "project-context.yaml",
                        required, recommended, interactive)


def fill_context(context_file, required, recommended,
                 interactive: bool = True) -> dict:
    """Confronte les chemins au contexte, saisit, écrit, récapitule.

    Les chemins requis passent avant les recommandés ; un chemin dont la
    clé est absente ou non scalaire n'est pas demandé (`manual`), un
    chemin déjà présent n'est jamais redemandé.
    """
    summary = _empty()
    entries = [(entry, True) for entry in required] \
        + [(entry, False) for entry in recommended]
    if not entries:
        return summary

    context_file = Path(context_file)
    if not context_file.is_file():
        summary["missing"] = [entry.path for entry, _ in entries]
        summary["lines"].append(
            "AVERTISSEMENT contexte projet absent (%s) : à renseigner "
            "manuellement — %s" % (context_file, ", ".join(summary["missing"])))
        return summary

    try:
        text = context_file.read_text(encoding="utf-8")
        context = load_yaml_file(context_file)
    except (OSError, YamlError) as exc:
        summary["missing"] = [entry.path for entry, _ in entries]
        summary["lines"].append(
            f"AVERTISSEMENT contexte projet illisible ({exc}) : "
            f"données non renseignées — {', '.join(summary['missing'])}")
        return summary

    # Sémantique du validateur (check_paths) : ce qui est « manquant » ici
    # est exactement ce que le rapport de validation signale.
    present = {path for path, ok in check_paths([e.path for e, _ in entries],
                                                context) if ok}
    todo = [(entry, is_required) for entry, is_required in entries
            if entry.path not in present]
    if not todo:
        return summary

    can_ask = interactive
    for entry, is_required in todo:
        if not entry.scalar or scalar_line(text, entry.path) is None:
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

    if summary["filled"]:
        context_file.write_text(text, encoding="utf-8")
    summary["lines"] = _summary_lines(summary, required, recommended)
    return summary


def _summary_lines(summary: dict, required, recommended) -> list[str]:
    """Récapitulatif : renseigné / laissé vide / manquant / manuel."""
    required_paths = {entry.path for entry in required}
    lines = []
    if summary["filled"]:
        lines.append("contexte projet : renseigné — "
                     + ", ".join(summary["filled"]))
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
