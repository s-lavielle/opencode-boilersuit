"""Sémantique de fusion des couches de configuration.

Une couche est un objet JSON(C) fusionné **par-dessus** le résultat
accumulé (base → modules actifs → surcharge) :

- objet + objet → fusion profonde, clé par clé (la couche gagne) ;
- toute autre valeur → la couche **remplace** (les tableaux sont donc
  remplacés en entier, par défaut : prévisible, aucune surprise
  d'assemblage) ;
- **opérateurs** — deux formes, jamais laissées telles quelles dans la
  config résolue :
  - une valeur qui est un objet contenant une clé `$…` est un objet
    opérateur : `{"$append": [...]}` complète une liste au lieu de la
    remplacer (dédoublonnage : un item déjà présent n'est pas repris) ;
  - une clé `$…` de couche est un opérateur de premier niveau (ex.
    futur `$remove`) ;
  - la grammaire `$…` est **réservée** : `$remove` (suppression d'un
    réglage de base) viendra s'y ajouter sans rupture de compatibilité ;
    tout opérateur — inconnu ou pas encore implémenté — lève une erreur
    explicite. Seule exception : `$schema` est une clé de config
    légitime, fusionnée normalement.

Pourquoi : la surcharge d'instance doit pouvoir ajouter et surcharger
sans jamais répéter le contenu de la base ; le remplacement par défaut
rend la résolution prévisible, et l'ajout est explicite.

Le traçage (`trace`) note, pour chaque feuille du résultat, la couche
qui l'a décidée (« base », ou l'étiquette de la couche) : c'est la
donnée de `boilersuit config explain`.
"""

from __future__ import annotations

APPEND = "$append"

# Clés `$…` légitimes de la config : fusionnées normalement, ce ne sont
# pas des opérateurs.
CONFIG_KEYS = {"$schema"}

# Opérateurs prévus dans la grammaire `$…`, pas encore implémentés :
# leur usage lève une erreur qui le dit explicitement.
RESERVED = ("$remove",)


class MergeError(ValueError):
    """Valeur de couche illisible : opérateur inconnu, mal formé ou visé à tort."""


def merge(base: dict, layer: dict, source: str,
          trace: dict[str, str] | None = None, prefix: str = "") -> dict:
    """Fusionne `layer` par-dessus `base` et renvoie un objet nouveau.

    Aucun des deux arguments n'est modifié. `trace` (facultatif) reçoit,
    pour chaque feuille du résultat, l'étiquette de la couche qui l'a
    décidée : `source` pour ce que la couche pose, « base » pour les
    feuilles conservées.
    """
    if not isinstance(base, dict) or not isinstance(layer, dict):
        raise TypeError("merge() fusionne deux objets JSON")
    if trace is None:
        trace = {}
    result = dict(base)
    for key, val in base.items():
        if key not in layer:
            _trace_leaves(val, "base", trace, _path(prefix, key), keep=True)
    for key, val in layer.items():
        path = _path(prefix, key)
        if key.startswith("$") and key not in CONFIG_KEYS:
            # Clé opérateur de premier niveau (ex. futur $remove).
            _reject_operator(key, path)
        if isinstance(val, dict) and _has_operator_key(val):
            _drop_trace(trace, path)
            result[key] = _apply_operator(val, base.get(key), source, trace, path)
            continue
        if key in base and isinstance(base[key], dict) and isinstance(val, dict):
            result[key] = merge(base[key], val, source, trace, path)
            continue
        _drop_trace(trace, path)
        result[key] = val
        _trace_leaves(val, source, trace, path)
    return result


# ------------------------------------------------------------- interne


def _path(prefix: str, key: str) -> str:
    return f"{prefix}.{key}" if prefix else key


def _has_operator_key(val: dict) -> bool:
    return any(k.startswith("$") and k not in CONFIG_KEYS for k in val)


def _reject_operator(op: str, path: str) -> None:
    """Refuse un opérateur — inconnu ou pas encore implémenté."""
    if op in RESERVED:
        raise MergeError(
            f"{path} : opérateur {op} prévu mais pas encore implémenté")
    raise MergeError(f"{path} : opérateur inconnu {op}")


def _apply_operator(val: dict, base_val, source: str,
                    trace: dict[str, str], path: str):
    if len(val) != 1:
        raise MergeError(
            f"{path} : objet opérateur mal formé — un seul opérateur $… "
            f"et rien d'autre")
    op = next(iter(val))
    if op == APPEND:
        return _apply_append(val[op], base_val, source, trace, path)
    _reject_operator(op, path)


def _apply_append(items, base_val, source: str,
                  trace: dict[str, str], path: str):
    if not isinstance(items, list):
        raise MergeError(f"{path} : {APPEND} attend une liste d'items")
    current = [] if base_val is None else base_val
    if not isinstance(current, list):
        raise MergeError(
            f"{path} : {APPEND} complète une liste "
            f"(valeur de base : {type(current).__name__})")
    result = list(current)
    for item in items:
        if item not in result:
            result.append(item)
    prior = trace.get(path)
    if prior is None:
        trace[path] = f"base + {source}" if current else source
    else:
        trace[path] = f"{prior} + {source}"
    return result


def _trace_leaves(val, source: str, trace: dict[str, str], path: str,
                  keep: bool = False) -> None:
    """Marque les feuilles de `val` avec `source` (chemins à points).

    Un tableau est une feuille entière : `config explain` le montre en
    une ligne plutôt qu'item par item. `keep=True` ne remplace jamais une
    étiquette déjà posée (passée « base » sur des feuilles conservées
    alors qu'une couche précédente les avait décidées).
    """
    if isinstance(val, dict):
        for k, v in val.items():
            _trace_leaves(v, source, trace, _path(path, k), keep=keep)
        return
    if keep:
        trace.setdefault(path, source)
    else:
        trace[path] = source


def _drop_trace(trace: dict[str, str], path: str) -> None:
    """Oublie les feuilles d'un sous-arbre remplacé (étiquettes périmées)."""
    for key in [k for k in trace
                if k == path or k.startswith(path + ".") or k.startswith(path + "[")]:
        del trace[key]
