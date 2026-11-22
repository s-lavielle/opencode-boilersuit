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

from pathlib import Path
from typing import NamedTuple

from common.prompt import ask

from .edit import scalar_line, set_scalar
from .schema import check_paths
from .yaml import YamlError, load_yaml_file

NON_SCALAR_TYPES = {"array", "object"}


def _empty() -> dict:
    return {"lines": [], "filled": [], "skipped": [], "manual": [],
            "missing": [], "blocked": False}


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
    scalaire avec une clé présente dans le fichier ; sinon, remplissage
    manuel — la donnée n'est jamais demandée.
    """
    if context is None:
        return [(entry, req, False) for entry, req in entries]
    present = {path for path, ok in check_paths([e.path for e, _ in entries],
                                                context) if ok}
    out = []
    for entry, is_required in entries:
        if entry.path in present:
            continue
        promptable = (entry.scalar and text is not None
                      and scalar_line(text, entry.path) is not None)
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
    "blocked"}` — `blocked` : des **requis** restent manquants
    (interaction impossible en cours de route) ; l'appelant doit refuser
    l'activation.
    """
    entries = _entries(snap, nodes)
    if not entries:
        return _empty()
    return fill_context(Path(snap.config_dir) / "project-context.yaml",
                        entries, interactive)


def fill_context(context_file, entries, interactive: bool = True) -> dict:
    """Confronte les chemins au contexte, saisit, écrit, récapitule.

    `entries` : [(Entry, requis)]. Les chemins requis passent avant les
    recommandés ; un chemin déjà présent n'est jamais redemandé.
    """
    summary = _empty()
    entries = list(entries)
    if not entries:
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
    if not todo:
        return summary

    can_ask = interactive
    for entry, is_required, promptable in todo:
        if not promptable:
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
    summary["lines"] = _summary_lines(summary, entries)
    missing = set(summary["missing"])
    summary["blocked"] = any(req and entry.path in missing
                             for entry, req in entries)
    return summary


def _summary_lines(summary: dict, entries) -> list[str]:
    """Récapitulatif : renseigné / laissé vide / manquant / manuel."""
    required_paths = {entry.path for entry, req in entries if req}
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
