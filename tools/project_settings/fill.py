"""Renseignement des données `project-settings` apportées par les assets.

À l'activation (`asset enable`), un **assistant complet** repasse toutes
les valeurs des fragments apportés (et de leurs dépendances,
`depends.settings`), une par une :

- une valeur qui existe déjà — y compris **désactivée** (commentée,
  fragment inactif) — est proposée comme **valeur par défaut** ;
- sinon, saisie libre (`Entrée` = laisser vide) ;
- `a` = **abandonner** : le processus s'interrompt **sans rien modifier**
  — ni le contexte, ni l'activation ;
- les valeurs **requises** sont obligatoires : gardées / saisies, ou
  abandon — jamais sautées.

Hors interaction (script, CI, `--json`), aucun assistant : les valeurs
requises manquantes refusent l'activation **avant toute modification
d'état** (l'automatisation pré-remplit `project-settings.yaml`), les
recommandées manquantes sont signalées.

Vocabulaire : une valeur commentée avec le marqueur daté est une
**valeur désactivée** (fragment inactif) — conservée en place,
reproposée à la réactivation. Voir `project_settings/edit.py`.

Pourquoi l'obligation et l'abandon : un repli silencieux laissait
activer un asset en contexte incomplet, exactement ce que la saisie
devait empêcher (décisions des 2026-11-22 et 2026-11-23).
"""

from __future__ import annotations

import datetime
from pathlib import Path
from typing import NamedTuple

from common.prompt import ask

from .edit import dormant_line, find_nodes, restore, retire, set_scalar
from .schema import check_paths, path_present
from .yaml import YamlError, _parse_scalar, load_yaml_file

NON_SCALAR_TYPES = {"array", "object"}
INTERRUPTED = "processus interrompu — aucune modification"
CLEAR = object()      # vidage explicite (`v`) : effacer la valeur écrite


class Entry(NamedTuple):
    """Donnée de contexte apportée par un ou plusieurs fragments."""
    path: str
    required: bool
    origins: list[str]          # fragments déclarant le chemin (partagé)
    description: str = ""
    scalar: bool = True         # False : liste/objet, jamais saisi en ligne
    recommended: bool = False


def _empty() -> dict:
    return {"lines": [], "kept": [], "filled": [], "skipped": [], "manual": [],
            "missing": [], "aborted": False}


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


def _fragments(snap, nodes):
    """(nom, contribution) des fragments de settings apportés, triés."""
    return [(name, snap.settings[name].contribution)
            for kind, name in sorted(snap.graph.closure_down(set(nodes)))
            if kind == "settings" and name in snap.settings]


def brought_paths(snap, nodes) -> tuple[list[Entry], list[Entry]]:
    """(requis, recommandés) apportés par les fragments de `nodes`.

    Un chemin déclaré requis par un fragment n'est jamais retenu comme
    recommandé, même si un autre fragment le recommande.
    """
    fragments = _fragments(snap, nodes)
    required: list[Entry] = []
    recommended: list[Entry] = []
    origins: dict[str, list[str]] = {}
    seen: set[str] = set()
    for key, bucket in (("x-required", required),
                        ("x-recommended", recommended)):
        for name, contribution in fragments:
            for path in contribution.get(key) or []:
                origins.setdefault(path, []).append(name)
                if path in seen:
                    continue
                seen.add(path)
                bucket.append(Entry(path, key == "x-required", origins[path],
                                    field_description(contribution, path),
                                    field_scalar(contribution, path),
                                    recommended=key == "x-recommended"))
    return required, recommended


def review_entries(snap, nodes) -> list[tuple[Entry, bool]]:
    """Toutes les valeurs à repasser : [(Entry, requis)].

    Feuilles déclarées par les fragments apportés **plus** les chemins
    x-* (l'exigence vient de là, et des non saisissables comme `people`).
    Ordre : requis, recommandés, optionnels.
    """
    from .assembly import leaf_paths

    fragments = _fragments(snap, nodes)
    origins: dict[str, list[str]] = {}
    levels: dict[str, tuple[bool, bool]] = {}
    declared: list[str] = []
    for name, contribution in fragments:
        sources = (("x-required", contribution.get("x-required") or []),
                   ("x-recommended", contribution.get("x-recommended") or []),
                   ("", leaf_paths(contribution)))
        for key, paths in sources:
            for path in paths:
                if path not in origins:
                    origins[path] = []
                    declared.append(path)
                if name not in origins[path]:
                    origins[path].append(name)
                req, rec = levels.get(path, (False, False))
                levels[path] = (req or key == "x-required",
                                rec or key == "x-recommended")

    entries = []
    for path in declared:
        required, recommended = levels[path]
        contribution = next(
            (c for _n, c in fragments if _field_node(c, path) is not None),
            fragments[0][1] if fragments else {})
        entries.append((Entry(path, required, origins[path],
                              field_description(contribution, path),
                              field_scalar(contribution, path),
                                recommended), required))
    entries.sort(key=lambda item: (0 if item[1]
                                   else 1 if item[0].recommended else 2))
    return entries


# ============================================================
# Contrôle avant modification (strict, non interactif)
# ============================================================


def _read_context(settings_file: Path):
    """(texte, données, note) — note non nulle si absent ou illisible."""
    if not settings_file.is_file():
        return None, None, f"settings du projet absent ({settings_file})"
    try:
        return (settings_file.read_text(encoding="utf-8"),
                load_yaml_file(settings_file), None)
    except (OSError, YamlError) as exc:
        return None, None, f"settings du projet illisible ({exc})"


def pending_settings(snap, nodes) -> dict:
    """Données manquantes pour l'activation, avant toute modification.

    `{"required", "recommended", "manual", "note"}` — `required` liste
    **tous** les requis manquants (saisissables ou non) : c'est ce qui
    fait erreur sans interaction possible. `manual` recoupe les
    manquants non saisissables, tous niveaux.
    """
    out = {"required": [], "recommended": [], "manual": [], "note": None}
    required, recommended = brought_paths(snap, nodes)
    entries = [(entry, True) for entry in required] \
        + [(entry, False) for entry in recommended]
    if not entries:
        return out
    text, context, note = _read_context(
        Path(snap.config_dir) / "project-settings.yaml")
    out["note"] = note
    for entry, is_required, promptable in _split(text, context, entries):
        if not promptable:
            out["manual"].append(entry.path)
        if is_required:
            out["required"].append(entry.path)
        elif promptable:
            out["recommended"].append(entry.path)
    return out


def _split(text, context, entries):
    """Manquants : [(entry, requis, saisissable)].

    Sémantique du validateur (`check_paths`) : ce qui est « manquant »
    est exactement ce que le rapport de validation signale. Saisissable =
    feuille unique présente ou désactivée ; sinon, remplissage manuel.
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
        out.append((entry, is_required, entry.scalar and len(nodes) == 1))
    return out


# ============================================================
# Assistant de saisie
# ============================================================


def fill_for_enable(snap, nodes, interactive: bool = True) -> dict:
    """Étape de `asset enable` : assistant de saisie des valeurs.

    Retourne `{"lines", "kept", "filled", "skipped", "manual", "missing",
    "aborted"}` — `aborted` : l'utilisateur a abandonné, ou un requis
    n'est pas saisissable ; l'appelant doit interrompre **sans rien
    modifier**.
    """
    entries = review_entries(snap, nodes)
    if not entries:
        return _empty()
    return fill_settings(Path(snap.config_dir) / "project-settings.yaml",
                        entries, interactive)


def fill_settings(settings_file, entries, interactive: bool = True) -> dict:
    """Passe toutes les valeurs, une par une ; écrit en fin de parcours.

    Le document n'est écrit **que** si le parcours se termine : un
    abandon (ou un requis non saisissable) ne laisse aucune trace.
    """
    summary = _empty()
    entries = list(entries)
    if not entries:
        return summary

    settings_file = Path(settings_file)
    text, context, note = _read_context(settings_file)
    if note is not None:
        summary["missing"] = [entry.path for entry, _ in entries
                              if entry.required or entry.recommended]
        summary["manual"] = [entry.path for entry, _ in entries
                             if not (entry.required or entry.recommended)]
        summary["aborted"] = any(req for _, req in entries)
        summary["lines"] = [f"AVERTISSEMENT {note} — "
                            + ", ".join(summary["missing"])]
        return summary

    if not interactive:
        return _no_tty(summary, text, context, entries)

    # Les valeurs désactivées redeviennent leurs valeurs : le parcours
    # les propose comme défaut ; un abandon les laisse commentées.
    original = text
    text, _ = _wake_values(text, entries)

    for entry, is_required in entries:
        result = _review_entry(text, entry, is_required, summary)
        if result is None:            # abandon ou requis non saisissable
            summary["aborted"] = True
            summary["lines"] = summary["lines"] + [INTERRUPTED]
            return summary
        text = result

    if text != original:
        settings_file.write_text(text, encoding="utf-8")
    summary["lines"] = _summary_lines(summary, entries)
    return summary


def _no_tty(summary, text, context, entries):
    """Repli non interactif : liste des manquants, jamais de saisie."""
    x_entries = [(entry, entry.required) for entry, _ in entries
                 if entry.required or entry.recommended]
    for entry, is_required, promptable in _split(text, context, x_entries):
        summary["manual" if not promptable else "missing"].append(entry.path)
    summary["aborted"] = any(entry.required and entry.path in
                             summary["missing"] + summary["manual"]
                             for entry in (e for e, _ in x_entries))
    summary["lines"] = _summary_lines(summary, entries)
    return summary


def _wake_values(text, entries):
    """Réveille les unités désactivées couvrant les valeurs du parcours.

    Mécanique et non destructif : le parcours montre ces valeurs comme
    défaut ; un abandon ne les touche pas (le texte n'est pas écrit).
    """
    woken: list[str] = []
    for entry, _ in entries:
        for node in find_nodes(text, entry.path):
            if not node.dormant:
                continue
            outer = node
            while outer.parent is not None and outer.parent.dormant:
                outer = outer.parent
            info = dormant_line(text.split("\n")[outer.num - 1])
            if info is None or info[1] is None:
                continue
            text, count = restore(text, info[1], outer.num)
            if count:
                woken.append(info[1])
    return text, sorted(set(woken))


def _review_entry(text, entry, is_required, summary):
    """Passe une valeur (une occurrence par élément de liste).

    Retourne le texte mis à jour, ou None pour un abandon / un requis
    non saisissable.
    """
    if not entry.scalar:
        if any(n.children or n.value for n in find_nodes(text, entry.path)):
            return text  # déjà là : rien à saisir, rien à signaler
        summary["manual"].append(entry.path)
        return _unfillable(text, entry, is_required, summary, "liste ou objet")

    nodes = [n for n in find_nodes(text, entry.path) if n.leaf_key()]
    if not nodes:
        summary["manual"].append(entry.path)
        return _unfillable(text, entry, is_required, summary,
                           "clé absente ou aucun élément")

    for node in nodes:
        default = ""
        if node.value is not None:
            try:
                default = _parse_scalar(node.value, node.num)
            except YamlError:
                default = node.value
        default = "" if default is None else str(default)
        answer = _ask_value(entry, is_required, _item_of(node), default)
        if answer is None:            # abandon
            return None
        if answer is CLEAR:
            text, _ok = set_scalar(text, entry.path, "")
            summary["skipped"].append(entry.path)
            continue
        if answer == "":
            if default:
                summary["kept"].append(entry.path)
            else:
                summary["skipped"].append(entry.path)
            continue
        text, ok = set_scalar(text, entry.path, answer)
        summary["filled" if ok else "manual"].append(entry.path)
    return text


def _unfillable(text, entry, is_required, summary, cause):
    """Requis non saisissable : interruption ; sinon simple signal."""
    if is_required:
        summary["lines"] = [
            f"valeur requise non saisissable — {entry.path} ({cause}) : "
            "compléter project-settings.yaml"]
        return None
    return text


def _ask_value(entry, is_required, item, default):
    """Saisie d'une valeur — None = abandon de l'activation.

    Grammaire de touches (2026-11-23) : `Entrée` garde la valeur
    antérieure, `m` demande une nouvelle valeur (sous-saisie, vide =
    annuler), `v` met à vide (non requis seulement), `a` abandonne
    l'activation (aucune modification).
    """
    label = "requis" if is_required else (
        "recommandé" if entry.recommended else "optionnel")
    origin = ", ".join(entry.origins) or "?"
    head = f"« {entry.path} » ({label}, fragment {origin})"
    if item:
        head += f" — élément « {item} »"
    if entry.description:
        head += f" — {entry.description}"
    while True:
        if default:
            subject = f"valeur antérieure [« {default} »]"
            actions = ["Entrée = garder", "m = modifier"]
        else:
            subject = "valeur"
            actions = ["m = saisir"]
        if not is_required:
            actions.append("v = vide")
        actions.append("a = abandonner l'activation")
        answer = ask(f"{head}\n  {subject} ({', '.join(actions)}) : ")
        if answer is None:            # EOF : interruption, jamais silencieuse
            return None
        answer = answer.strip()
        if answer.lower() == "a":
            return None
        if answer.lower() == "m":
            new = ask("  nouvelle valeur : ")
            if new is None:
                return None
            if new.strip() == "":
                continue              # annulation : retour au prompt
            return new.strip()
        if answer.lower() == "v":
            if not is_required:
                return CLEAR          # effacer la valeur (y compris antérieure)
            head += " — valeur obligatoire"
            continue
        if answer == "":
            if default or not is_required:
                return ""             # garder, ou laisser vide
            head += " — valeur obligatoire"
            continue
        head += " — touches : Entrée, m, " + ("" if is_required else "v, ") + "a"
        continue


def _item_of(node) -> str:
    parent = node.parent
    if parent is not None and parent.seq_item:
        if parent.value is not None:
            return str(parent.value.strip("\"'"))
        for child in parent.children:
            if child.scalar():
                return str(child.value.strip("\"'"))
    return ""


def _summary_lines(summary: dict, entries) -> list[str]:
    """Récapitulatif : confirmées / renseignées / laissées / manuelles."""
    required_paths = {entry.path for entry, req in entries if req}
    lines = []
    _append(lines, "settings du projet : valeurs confirmées — ", summary["kept"])
    _append(lines, "settings du projet : renseigné — ", summary["filled"])
    _append(lines, "settings du projet : laissé vide — ", summary["skipped"])
    _append(lines, "AVERTISSEMENT settings du projet : valeurs requises non "
                   "renseignées (à compléter dans project-settings.yaml) — ",
            [p for p in summary["missing"] if p in required_paths])
    _append(lines, "settings du projet : valeurs recommandées non renseignées "
                   "(à compléter dans project-settings.yaml) — ",
            [p for p in summary["missing"] if p not in required_paths])
    _append(lines, "settings du projet : à renseigner manuellement (liste, objet, "
                   "clé absente, aucun élément) — ", summary["manual"])
    return lines


def _append(lines: list[str], prefix: str, paths: list[str]) -> None:
    if paths:
        lines.append(prefix + ", ".join(dict.fromkeys(paths)))


# ============================================================
# Mise à l'écart à la désactivation (valeurs désactivées)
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
    for name, fragment in snap.settings.items():
        for path in node_paths(fragment.contribution):
            owners.setdefault(path, set()).add(name)

    out = []
    reported: list[str] = []
    for name in sorted(deactivated_names):
        fragment = snap.settings.get(name)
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
                continue  # rien à retirer
            reported.append(path)
            out.append((path, name))
    return out


def retire_orphans(snap, report, interactive: bool = True) -> list[str]:
    """Propose de retirer les valeurs désactivées de la désactivation.

    Jamais silencieux : proposé en interactif (`[o/N]`), signalé hors
    interaction — le document rédigé n'est jamais modifié sans accord.
    Conservées en commentaire avec le marqueur daté, elles seront
    reproposées à la réactivation.
    """
    settings_file = Path(snap.config_dir) / "project-settings.yaml"
    if not settings_file.is_file():
        return []
    try:
        text = settings_file.read_text(encoding="utf-8")
        context = load_yaml_file(settings_file)
    except (OSError, YamlError):
        return []

    touched = (set(report.get("requests") or ())
               | set(report.get("removed") or ()))
    deactivated = {name for kind, name in touched
                   if kind == "settings" and name in snap.settings}
    if not deactivated:
        return []
    active = set((report.get("new_wanted") or {}).get("settings") or ())
    orphans = orphaned_values(snap, context, active, deactivated)
    if not orphans:
        return []

    paths = [path for path, _ in orphans]
    listing = ", ".join(paths)
    answer = None
    if interactive:
        answer = ask(f"Retirer {len(paths)} valeur(s) désactivée(s) du "
                     f"contexte ({listing}) ?\n  (conservées en commentaire, "
                     "reproposées à la réactivation) [o/N] : ")
    if answer is None or answer.strip().lower() not in ("o", "oui"):
        return [f"settings du projet : valeurs désactivées laissées en place — "
                f"{listing}"]

    date = datetime.date.today().isoformat()
    retired = []
    for path, _name in orphans:
        text, count = retire(text, path, date)
        if count:
            retired.append(path)
    if retired:
        settings_file.write_text(text, encoding="utf-8")
    return [f"settings du projet : valeurs désactivées retirées — "
            f"{', '.join(retired)}"]
