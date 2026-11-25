"""Assemblage du schéma de validation des settings du projet.

Le schéma de `project-settings.yaml` n'est pas un fichier monolithique :
il est assemblé depuis les contributions des fragments du catalogue
`settings/` (voir project_settings/catalog.py). Un fragment de section
introduit une section à la racine ; un fragment d'extension enrichit la
structure apportée par un autre fragment (sous-arbre partiel).

Règles de fusion (union récursive) :
- les objets (nœuds de schéma comme `items`, cartes de propriétés comme
  `properties` ou `patternProperties`) sont fusionnés clé par clé : un
  fragment d'extension peut n'apporter qu'un sous-arbre partiel ;
- `required` est unifié (union des tableaux, ordre préservé) ;
- tout autre mot-clé doit porter la même valeur dans les fragments qui
  le définissent, sinon AssemblyError (conflit de catalogue) ;
- les listes de présence `x-required` / `x-recommended` sont concaténées
  (chemins points relatifs à la racine du contexte).

L'assemblage de tous les fragments reproduit le schéma de référence
`config/project-settings.schema.json` (test d'équivalence) : découper en
fragments ne change pas la validation tant que tous sont actifs.
"""

from __future__ import annotations

import copy
import json
from pathlib import Path

from common.errors import CommandError

# Mots-clés de fusion par union de tableaux.
MERGE_LISTS = ("required",)

# Enveloppe du document schéma assemblé (racine de project-settings.yaml).
ROOT = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "title": "Settings du projet OpenCode",    "description": (
        "Schéma de référence des settings du projet (project-settings.yaml de "
        "chaque instance OpenCode). Il décrit la structure, les types et les "
        "formats attendus. La présence est portée par les extensions x-required "
        "(obligatoire) et x-recommended (recommandé), listes de chemins points "
        "contrôlées par boilersuit : une valeur vide (null, chaîne vide, "
        "collection vide) est considérée comme absente. Une violation de schéma "
        "rend les settings invalides (code de sortie 3) ; un chemin x-required "
        "absent le rend incomplet (code 1) ; un chemin x-recommended absent est "
        "un simple avertissement (code 0). L'ajout d'une catégorie (services, "
        "documentation, domains, technical, ...) ne demande aucune modification "
        "de code : déclarer son fragment de schéma dans le catalogue settings/. "
        "Ne jamais placer de secret, token ou mot de passe dans les settings du "
        "projet."
    ),
    "type": "object",
    "additionalProperties": False,
}


class AssemblyError(CommandError):
    """Conflit ou incohérence dans le catalogue de fragments."""


def assemble(fragments, inactive=None) -> dict:
    """Schéma assemblé depuis les fragments actifs.

    `inactive` (mapping nom -> Fragment) : fragments non actifs, dont les
    sections sont **tolérées mais non validées** — un squelette de noms
    sans contrainte les accepte dans le fichier, sans quoi elles
    apparaîtraient comme propriétés inconnues. Leurs listes `x-required` /
    `x-recommended` ne sont pas reprises : rien n'est exigé d'eux.
    """
    schema = copy.deepcopy(ROOT)
    required: list[str] = []
    recommended: list[str] = []
    owners: dict[str, str] = {}
    # Les squelettes d'abord, les contraintes ensuite : une valeur tolérée
    # (`true`, tout accepte) ne doit jamais écraser une contrainte active.
    for name in sorted(inactive or {}):
        _merge(schema, _names_only(inactive[name].contribution), "", name, owners)
    for name in sorted(fragments):
        fragment = fragments[name]
        contribution = copy.deepcopy({
            key: value
            for key, value in fragment.contribution.items()
            if key not in ("x-required", "x-recommended")
        })
        _merge(schema, contribution, "", name, owners)
        for key, target in (("x-required", required),
                            ("x-recommended", recommended)):
            for item in fragment.contribution.get(key) or []:
                if not isinstance(item, str) or not item.strip():
                    raise AssemblyError(
                        f"fragment {name} : chemin invalide dans '{key}' "
                        f": {item!r}")
                item = item.strip()
                if item not in target:
                    target.append(item)
    schema["x-required"] = required
    schema["x-recommended"] = recommended
    return schema


def _merge(acc: dict, patch: dict, path: str, owner: str,
           owners: dict[str, str]) -> None:
    """Fusionne `patch` dans `acc` (union récursive), `owner` = fragment."""
    for key, value in patch.items():
        here = f"{path}.{key}" if path else key
        if key not in acc:
            acc[key] = value
            owners[here] = owner
            continue
        current = acc[key]
        if isinstance(current, dict) and isinstance(value, dict):
            _merge(current, value, here, owner, owners)
            continue
        if current is True:
            # Squelette de tolérance : une contrainte réelle prime.
            acc[key] = value
            owners[here] = owner
            continue
        if value is True:
            continue
        if key in MERGE_LISTS and isinstance(current, list) \
                and isinstance(value, list):
            acc[key] = current + [item for item in value if item not in current]
            continue
        if current != value:
            raise AssemblyError(
                f"conflit de schéma à '{here}' : {current!r} "
                f"(fragment {owners.get(here, 'racine')}) "
                f"vs {value!r} (fragment {owner})"
            )


def _names_only(contribution: dict) -> dict:
    """Squelette de noms sans contrainte : section tolérée, non validée.

    Seuls les noms de propriétés sont conservés (chaînon à `true`,
    schéma qui accepte tout) : `type`, `format`, `required`, etc.
    disparaissent.
    """
    out: dict = {}
    props = contribution.get("properties")
    if isinstance(props, dict) and props:
        out["properties"] = {
            name: _names_only(node) if isinstance(node, dict) else True
            for name, node in props.items()
        }
    patterns = contribution.get("patternProperties")
    if isinstance(patterns, dict) and patterns:
        out["patternProperties"] = {
            regex: _names_only(node) if isinstance(node, dict) else True
            for regex, node in patterns.items()
        }
    items = contribution.get("items")
    if isinstance(items, dict):
        out["items"] = _names_only(items)
    return out


def leaf_paths(contribution: dict) -> list[str]:
    """Chemins points des propriétés apportées par une contribution.

    Les listes ne segmentent pas le chemin (`people.gitlab_username`
    traverse les entrées de `people`) : la présence se teste à travers
    les listes, voir schema.path_present.
    """
    out: list[str] = []

    def walk(node, prefix: str) -> None:
        props = node.get("properties") if isinstance(node, dict) else None
        if isinstance(props, dict) and props:
            for name in sorted(props):
                walk(props[name], f"{prefix}.{name}" if prefix else name)
            return
        items = node.get("items") if isinstance(node, dict) else None
        if isinstance(items, dict):
            walk(items, prefix)
            return
        if prefix:
            out.append(prefix)

    props = contribution.get("properties") or {}
    for name in sorted(props):
        walk(props[name], name)
    return out


def node_paths(contribution: dict) -> list[str]:
    """Tous les chemins de propriétés apportés, intermédiaires compris.

    Ordre préfixe (un chemin avant ses enfants) : sert aux sondages de
    présence par le chemin le plus externe (schema.inactive_warnings).
    """
    out: list[str] = []

    def walk(node, prefix: str) -> None:
        props = node.get("properties") if isinstance(node, dict) else None
        if isinstance(props, dict):
            for name in sorted(props):
                path = f"{prefix}.{name}" if prefix else name
                out.append(path)
                walk(props[name], path)
        items = node.get("items") if isinstance(node, dict) else None
        if isinstance(items, dict):
            walk(items, prefix)

    props = contribution.get("properties") or {}
    for name in sorted(props):
        out.append(name)
        walk(props[name], name)
    return out


# ------------------------------------------------------------- contrôle


def check_fragments(fragments) -> list[str]:
    """Anomalies du catalogue de fragments : [] si tout est cohérent.

    Contrôles : conflit de fusion (assemblage impossible), dépendance
    inconnue ou cyclique, fragment d'extension dont la structure de base
    n'est apportée par aucun fragment de sa fermeture de dépendances,
    chemin `x-required` / `x-recommended` absent du schéma assemblé.
    """
    problems: list[str] = []
    for name in sorted(fragments):
        for target in fragments[name].settings:
            if target not in fragments:
                problems.append(
                    f"fragment {name} : dépendance inconnue « {target} »")
    try:
        schema = assemble(fragments)
    except AssemblyError as exc:
        return problems + [str(exc)]

    # Cycles (fragment -> fragment) : toujours en erreur.
    from deps.graph import DepError, DepGraph

    graph = DepGraph({("settings", n): f.depends for n, f in fragments.items()})
    try:
        graph.check_cycles()
    except DepError as exc:
        problems.append(str(exc))

    # Extensions : la structure cible doit venir du fragment lui-même ou
    # de l'une de ses dépendances (sinon il valide une structure inventée).
    for name in sorted(fragments):
        fragment = fragments[name]
        closure = _dep_closure(fragments, name)
        own = fragment.contribution.get("properties") or {}
        for section, node in own.items():
            if not isinstance(node, dict) or "type" in node:
                continue
            if not any(_provides(fragments[target].contribution, section)
                       for target in closure):
                problems.append(
                    f"fragment {name} : section « {section} » ni définie ni "
                    f"apportée par une dépendance "
                    f"({', '.join(fragment.settings) or 'aucune'})")

    # Présence : les chemins x-* existent dans le schéma assemblé.
    for name in sorted(fragments):
        for key in ("x-required", "x-recommended"):
            for path in fragments[name].contribution.get(key) or []:
                if not _path_in_schema(schema, path):
                    problems.append(
                        f"fragment {name} : chemin {key} « {path} » absent "
                        f"du schéma assemblé")
    return problems


def _dep_closure(fragments, name: str) -> set[str]:
    """Fermeture des dépendances de fragments, hors fragment lui-même."""
    seen: set[str] = set()
    stack = list(fragments[name].settings)
    while stack:
        current = stack.pop()
        if current in seen or current not in fragments:
            continue
        seen.add(current)
        stack.extend(fragments[current].settings)
    return seen


def _provides(contribution: dict, section: str) -> bool:
    """La contribution définit-elle (type explicite) la section ?"""
    node = (contribution.get("properties") or {}).get(section)
    return isinstance(node, dict) and "type" in node


def _path_in_schema(schema: dict, path: str) -> bool:
    """Le chemin existe-t-il dans l'arbre de propriétés du schéma ?"""
    node = schema
    for part in path.split("."):
        if not isinstance(node, dict):
            return False
        if part.isdigit():
            node = node.get("items")
            continue
        props = node.get("properties") or {}
        patterns = node.get("patternProperties") or {}
        if part in props:
            node = props[part]
        elif part in patterns:
            node = patterns[part]
        else:
            return False
    return True


# ------------------------------------------------------------- génération

SCHEMA_FILE = "project-settings.schema.json"


def generate_schema(config_dir, fragments, active: set[str]) -> dict:
    """Écrit le schéma assemblé de l'instance (IDE) et rend son état.

    Le fichier reflète exactement la validation : fragments actifs
    (contraintes) et inactifs (sections tolérées, squelette de noms).
    """
    active_map = {n: f for n, f in fragments.items() if n in active}
    inactive_map = {n: f for n, f in fragments.items() if n not in active}
    schema = assemble(active_map, inactive_map)
    path = Path(config_dir) / SCHEMA_FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(schema, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return {"schema": str(path), "active": sorted(active_map)}
