"""Régénération des artefacts des fragments de schéma.

Le schéma d'édition (IDE, yaml-language-server) de l'instance est
**généré** depuis le catalogue `contexts/` : il reflète exactement la
validation du validateur — fragments actifs (contraintes) et inactifs
(sections tolérées, non validées). Le cœur du geste vit dans
`project_context.assembly.generate_schema`, réexporté ici pour la CLI
(`context generate`, `sync`).
"""

from __future__ import annotations

from project_context.assembly import SCHEMA_FILE, generate_schema

__all__ = ["SCHEMA_FILE", "generate_schema"]


def generate_contexts(config_dir, fragments, active: set[str]) -> dict:
    """Écrit le schéma assemblé de l'instance et rend son état."""
    return generate_schema(config_dir, fragments, active)
