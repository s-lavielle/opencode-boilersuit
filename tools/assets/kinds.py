"""Registre des familles d'assets.

Le socle ne porte qu'une famille — **module** — implémentant le
protocole `assets.kind.Kind`. Les familles skill, rule et settings
vivent dans l'outillage complémentaire (hors socle) : leurs dépendances
déclarées par les modules sont tolérées mais non évaluées (voir
`deps.graph.SOFT_KEYS`).
"""

from __future__ import annotations

from .kind import Ambiguous, Kind, Unknown, resolve_name

from module_config import KIND as MODULE

# Ordre des couches (aligné sur deps.plan.KINDS).
ORDER = ("module",)

KINDS: dict[str, Kind] = {
    "module": MODULE,
}

ALL = "all"


def select(type_arg: str | None) -> list[Kind]:
    """Familles sélectionnées par --type (défaut ou `all` : toutes)."""
    if not type_arg or type_arg == ALL:
        return [KINDS[key] for key in ORDER]
    return [KINDS[type_arg]]


def kind_label(type_arg: str | None) -> str:
    return "modules" if not type_arg or type_arg == ALL else KINDS[type_arg].label


__all__ = [
    "ALL",
    "Ambiguous",
    "KINDS",
    "Kind",
    "ORDER",
    "Unknown",
    "kind_label",
    "resolve_name",
    "select",
]
