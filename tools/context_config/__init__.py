"""Gestion des fragments de schéma du contexte projet (package).

Le catalogue (`contexts/<nom>/`), l'état (manifeste `contexts.yaml`) et
l'assemblage du schéma vivent dans `project_context/` (catalog, state,
assembly) : ils servent aussi au validateur. Ce package apporte la CLI
d'activation (`context_config.cli`, jumelle de skill/rule) et la
régénération des artefacts d'instance (`context_config.sync`).
"""

from .sync import SCHEMA_FILE, generate_contexts

__all__ = ["SCHEMA_FILE", "generate_contexts"]
