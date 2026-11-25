"""Catalogue des règles : un fichier Markdown à frontmatter YAML.

Une règle (rules/<nom>.md) porte ses métadonnées dans son frontmatter
(description, default, depends). Le frontmatter est retiré à la copie :
la règle livrée dans l'instance reste du texte pur (instructions /
AGENTS.md). Le modèle commun et le chargement multi-sources vivent
dans `assets.catalog`.
"""

from __future__ import annotations

from pathlib import Path

from assets.catalog import (
    Asset,
    frontmatter,
    load_entries,
    strip_frontmatter,
)

SUFFIX = ".md"


class Rule(Asset):
    kind = "rule"

    def __init__(self, root: Path, name: str, source: str = ""):
        super().__init__(root, name, source)
        self.file = root / f"{name}{SUFFIX}"
        self.load_meta(frontmatter(self.file), "règle", self.file)

    @property
    def location(self) -> Path:
        return self.file


def _names(root: Path) -> list[str]:
    return [p.stem for p in root.glob(f"*{SUFFIX}")]


def load_rules(roots) -> dict[str, Rule]:
    """Règles du catalogue : fichiers <nom>.md de chaque source.

    `roots` : répertoire seul, valeurs « id=chemin », ou paires
    (id, répertoire) — voir common/sources.py. Un nom présent dans
    deux sources lève SourceError.
    """
    return load_entries(roots, _names, Rule, "règle")


__all__ = ["Rule", "SUFFIX", "frontmatter", "load_rules", "strip_frontmatter"]
