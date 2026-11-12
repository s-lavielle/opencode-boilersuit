"""Catalogue des règles du noyau (rules/<nom>.md du dépôt).

Une règle est un fichier Markdown unique dont les métadonnées vivent
dans le frontmatter YAML (source unique, comme le SKILL.md d'un skill) :

    ---
    description: Thème de la règle
    default: true            # socle (installée d'office) ou optionnelle
    depends:
      modules: []            # vocabulaire unifié, voir tools/deps/
    ---

Le frontmatter est retiré à la copie : la règle livrée dans l'instance
reste du texte pur (instructions / AGENTS.md).
"""

from __future__ import annotations

from pathlib import Path

from deps.graph import parse_depends  # noqa: E402  (vocabulaire `depends`)
from project_context import YamlError, parse_yaml  # noqa: E402
from skill_config.catalog import TRUE  # noqa: E402  (normalisation des booléens)

SUFFIX = ".md"


def frontmatter(path: Path) -> dict:
    """Métadonnées YAML du frontmatter ({} si absent ou illisible)."""
    if not path.is_file():
        return {}
    text = path.read_text()
    if not text.startswith("---"):
        return {}
    end = text.find("\n---", 3)
    if end == -1:
        return {}
    try:
        return parse_yaml(text[3:end]) or {}
    except YamlError:
        return {}


def strip_frontmatter(text: str) -> str:
    """Retire le frontmatter YAML d'une règle."""
    if not text.startswith("---"):
        return text
    end = text.find("\n---", 3)
    if end == -1:
        return text
    return text[end + 4:].lstrip("\n")


class Rule:
    def __init__(self, root: Path, name: str):
        self.name = name
        self.file = root / f"{name}{SUFFIX}"
        meta = frontmatter(self.file)
        self.description = str(meta.get("description") or "")
        # Le parseur YAML minimal renvoie des chaînes : le booléen est
        # normalisé ici, `default: false` reste donc bien falsy.
        self.is_default = str(meta.get("default") or "").strip().lower() in TRUE
        self.depends = parse_depends(meta, "rule", f"règle {name}")

    @property
    def type(self) -> str:
        return "socle" if self.is_default else "optionnel"


def load_rules(root: Path) -> dict[str, Rule]:
    """Règles du catalogue : fichiers <nom>.md de rules/."""
    out: dict[str, Rule] = {}
    if not root.is_dir():
        return out
    for p in sorted(root.glob(f"*{SUFFIX}")):
        out[p.stem] = Rule(root, p.stem)
    return out


def socle_names(rules: dict[str, Rule]) -> set[str]:
    return {n for n, r in rules.items() if r.is_default}
