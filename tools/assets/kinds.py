"""Registre des familles d'assets.

Quatre familles — module, skill, rule, settings — implémentent le
protocole `assets.kind.Kind`. L'ordre suit les couches de dépendances
(de la plus basse à la plus haute) :

    settings <- module <- skill <- règle
"""

from __future__ import annotations

from .kind import Ambiguous, Kind, Unknown, resolve_name

from settings_config import KIND as CONTEXT
from module_config import KIND as MODULE
from rule_config import KIND as RULE
from skill_config import KIND as SKILL

# Ordre des couches (aligné sur deps.plan.KINDS).
ORDER = ("module", "skill", "rule", "settings")

KINDS: dict[str, Kind] = {
    "module": MODULE,
    "skill": SKILL,
    "rule": RULE,
    "settings": CONTEXT,
}

ALL = "all"


def select(type_arg: str | None) -> list[Kind]:
    """Familles sélectionnées par --type (défaut ou `all` : toutes)."""
    if not type_arg or type_arg == ALL:
        return [KINDS[key] for key in ORDER]
    return [KINDS[type_arg]]


def kind_label(type_arg: str | None) -> str:
    return "assets" if not type_arg or type_arg == ALL else KINDS[type_arg].label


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
