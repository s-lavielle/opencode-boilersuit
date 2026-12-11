"""Renseignement des données `project-settings` apportées par les assets.

À l'activation (`asset enable`), l'assistant ne demande que ce qui
manque — ou ce qui mérite une décision :

- une valeur **déjà active** (renseignée) n'est jamais demandée : elle
  est **signalée avec sa valeur**, conservée telle quelle ;
- une valeur **désactivée** (commentée, marqueur daté) est demandée,
  puisqu'il y a décision : `Entrée` la **réactive**, `m` la modifie,
  `v` la laisse de côté (elle reste désactivée) ;
- une valeur **absente** est demandée comme auparavant : saisie libre
  (`Entrée` = laisser vide) ;
- `a` = **abandonner** : le processus s'interrompt **sans rien modifier**
  — ni le contexte, ni l'activation ;
- les valeurs **requises** sont obligatoires : gardées / saisies, ou
  abandon — jamais sautées.

`--review` reprend l'ancien **assistant complet** : toutes les valeurs
sont repassées, une par une, chaque valeur existante étant proposée
comme **valeur antérieure** (`Entrée` = garder, `m` = modifier).

Hors interaction (script, CI, `--json`), aucun assistant : les valeurs
requises manquantes refusent l'activation **avant toute modification
d'état** (l'automatisation pré-remplit `project-settings.yaml`), les
recommandées manquantes sont signalées.

Vocabulaire : une valeur commentée avec le marqueur daté est une
**valeur désactivée** (fragment inactif) — conservée en place,
reproposée à la réactivation. Voir `project_settings/edit.py`.

Pourquoi l'obligation et l'abandon : un repli silencieux laissait
activer un asset en contexte incomplet, exactement ce que la saisie
devait empêcher (décisions des 2026-11-22 et 2026-11-23). Pourquoi ne
plus demander les valeurs déjà actives : confirmer muettement une
donnée connue n'apporte rien — une série d'`Entrée` sans information,
qui masquait au passage la vraie décision (réactiver une valeur
désactivée). La relecture complète reste derrière `--review`.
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
    return {"lines": [], "already": [], "restored": [], "kept": [],
            "filled": [], "skipped": [], "manual": [], "missing": [],
            "aborted": False}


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


def fill_for_enable(snap, nodes, interactive: bool = True,
                    review: bool = False) -> dict:
    """Étape de `asset enable` : assistant de saisie des valeurs.

    Retourne `{"lines", "already", "restored", "kept", "filled", "skipped",
    "manual", "missing", "aborted"}` — `aborted` : l'utilisateur a
    abandonné, ou un requis n'est pas saisissable ; l'appelant doit
    interrompre **sans rien modifier**.

    `review=True` repasse aussi les valeurs déjà actives (assistant
    complet) ; par défaut, elles sont seulement signalées.
    """
    entries = review_entries(snap, nodes)
    if not entries:
        return _empty()
    return fill_settings(Path(snap.config_dir) / "project-settings.yaml",
                        entries, interactive, review)


def fill_settings(settings_file, entries, interactive: bool = True,
                  review: bool = False) -> dict:
    """Passe les valeurs à traiter, une par une ; écrit en fin de parcours.

    Le document n'est écrit **que** si le parcours se termine : un
    abandon (ou un requis non saisissable) ne laisse aucune trace —
    les réactivations comprises.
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

    original = text
    for entry, is_required in entries:
        result = _review_entry(text, entry, is_required, summary, review)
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


def _review_entry(text, entry, is_required, summary, review=False):
    """Traite une valeur selon son état : signalée, réactivée ou demandée.

    Retourne le texte mis à jour, ou None pour un abandon / un requis
    non saisissable.
    """
    if not entry.scalar:
        found = find_nodes(text, entry.path)
        if any(n.children or n.value for n in found):
            label = ("liste ou objet — désactivée"
                     if any(n.dormant for n in found) else "liste ou objet")
            summary["already"].append((entry.path, "", label))
            return text
        summary["manual"].append(entry.path)
        return _unfillable(text, entry, is_required, summary, "liste ou objet")

    nodes = [n for n in find_nodes(text, entry.path) if n.leaf_key()]
    if not nodes:
        summary["manual"].append(entry.path)
        return _unfillable(text, entry, is_required, summary,
                           "clé absente ou aucun élément")

    for node in nodes:
        default = _node_value(node)
        item = _item_of(node)
        if node.dormant:
            answer = _ask_value(entry, is_required, item, default,
                                dormant_date=_dormant_date(text, node))
        elif default and not review:
            # Déjà active : signalée avec sa valeur, jamais demandée.
            summary["already"].append((entry.path, item, default))
            continue
        else:
            answer = _ask_value(entry, is_required, item, default)
        if answer is None:            # abandon
            return None
        if answer is CLEAR:
            if not node.dormant:      # laisser de côté : elle reste en sommeil
                text, _ok = set_scalar(text, entry.path, "")
            summary["skipped"].append(entry.path)
            continue
        if answer == "":
            if node.dormant:
                # Décision : la valeur revient, marqueur effacé.
                text, _count = restore(text, entry.path, node.num)
                summary["restored"].append((entry.path, item, default))
            elif default:
                summary["kept"].append(entry.path)
            else:
                summary["skipped"].append(entry.path)
            continue
        text, ok = set_scalar(text, entry.path, answer)
        summary["filled" if ok else "manual"].append(entry.path)
    return text


def _node_value(node) -> str:
    """Valeur du nœud en clair (sommeil compris : le contenu capturé
    est celui de la ligne d'origine), "" si absente."""
    if node.value is None:
        return ""
    try:
        value = _parse_scalar(node.value, node.num)
    except YamlError:
        value = node.value
    return "" if value is None else str(value)


def _dormant_date(text, node) -> str:
    """Date du marqueur de sommeil de la ligne du nœud, "" si absente."""
    info = dormant_line(text.split("\n")[node.num - 1])
    return info[0] if info else ""


def _unfillable(text, entry, is_required, summary, cause):
    """Requis non saisissable : interruption ; sinon simple signal."""
    if is_required:
        summary["lines"] = [
            f"valeur requise non saisissable — {entry.path} ({cause}) : "
            "compléter project-settings.yaml"]
        return None
    return text


def _ask_value(entry, is_required, item, default, dormant_date=None):
    """Saisie d'une valeur — None = abandon de l'activation.

    Grammaire de touches (2026-11-23, révisée 2026-12-11) : `Entrée`
    garde la valeur antérieure — ou **réactive** une valeur désactivée
    —, `m` demande une nouvelle valeur (sous-saisie, vide = annuler),
    `v` met à vide ou laisse de côté (non requis seulement),
    `a` abandonne l'activation (aucune modification).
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
        if dormant_date is not None:
            mark = f"valeur désactivée {dormant_date}"
            subject = f"{mark} [« {default} »]" if default else mark
            actions = ["Entrée = réactiver",
                       "m = modifier" if default else "m = saisir"]
        elif default:
            subject = f"valeur antérieure [« {default} »]"
            actions = ["Entrée = garder", "m = modifier"]
        else:
            subject = "valeur"
            actions = ["m = saisir"]
        if not is_required:
            actions.append("v = laisser de côté" if dormant_date is not None
                           else "v = vide")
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
                return CLEAR          # vide, ou laisser de côté (sommeil)
            head += " — valeur obligatoire"
            continue
        if answer == "":
            if dormant_date is not None or default or not is_required:
                return ""             # réactiver, garder, ou laisser vide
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
    """Récapitulatif : signalées / réactivées / confirmées / saisies."""
    required_paths = {entry.path for entry, req in entries if req}
    lines = []
    _append_values(lines, "settings du projet : déjà renseignées, conservées — ",
                   summary["already"])
    _append_values(lines, "settings du projet : valeurs réactivées — ",
                   summary["restored"])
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


def _append_values(lines: list[str], prefix: str,
                   triples: list[tuple[str, str, str]]) -> None:
    """Rend `(chemin, élément, valeur)` : « chemin = « valeur » ».

    Une valeur non scalaire est rendue entre parenthèses :
    `people (liste ou objet)`.
    """
    rendered = []
    for path, item, value in triples:
        label = f"{path} (élément « {item} »)" if item else path
        if value.startswith("liste ou objet"):
            rendered.append(f"{label} ({value})")
        else:
            rendered.append(f"{label} = « {value} »")
    if rendered:
        lines.append(prefix + ", ".join(dict.fromkeys(rendered)))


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
