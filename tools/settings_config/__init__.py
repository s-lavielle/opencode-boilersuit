"""Famille « fragment de contexte » : adaptateur sur `project_settings`.

Le catalogue (`contexts/<nom>/`), l'état (manifeste `settings.yaml`)
et l'assemblage du schéma vivent dans `project_settings/` (catalog,
state, assembly) : ils servent aussi au validateur. Cette famille
n'apporte que l'adaptateur de la commande `asset` (`kind.py`).
"""

from .kind import CONTEXT_KIND

KIND = CONTEXT_KIND

__all__ = ["KIND"]
