"""Catalogue des fragments de schéma du contexte projet.

Un fragment est une contribution de schéma pour `project-context.yaml` :
de section (il introduit une section à la racine, ex. `git-base` porte
`repository.gitlab`) ou d'extension (il enrichit la structure apportée
par un autre fragment, ex. `people-git-user` ajoute `gitlab_username`
sous `people`). Chaque fragment vit dans un répertoire `contexts/<nom>/` :

- `fragment.yaml` : description, `default` (socle), `depends.contexts`
  (dépendances vers d'autres fragments) ;
- `schema.json`   : contribution partielle au schéma assemblé (arbre de
  propriétés, `required`, `patternProperties`, …) et extensions de
  présence `x-required` / `x-recommended` (chemins points relatifs à la
  racine du contexte).

Chargement multi-sources (voir common/sources.py) : `contexts/` dans
chaque source (`generique`, `entreprise`). Un nom présent dans deux
sources est refusé (SourceError) : l'état du catalogue doit rester
univoque.
"""

from __future__ import annotations

import json
from pathlib import Path

from common.errors import CommandError
from common.sources import SourceError, as_sources
from deps.graph import parse_depends  # noqa: E402  (vocabulaire `depends`)

from .yaml import load_yaml_file

# ------------------------------------------------------------- catalogue

TRUE = ("true", "yes", "1")

FAMILY = "contexts"


class FragmentError(CommandError):
    """Fragment illisible ou incohérent."""


class Fragment:
    """Un fragment du catalogue : métadonnées + contribution de schéma."""

    def __init__(self, root: Path, name: str, source: str = ""):
        self.name = name
        self.source = source
        self.dir = root / name
        meta_path = self.dir / "fragment.yaml"
        meta = (load_yaml_file(meta_path) or {}) if meta_path.is_file() else {}
        self.id = str(meta.get("id") or name)
        self.description = str(meta.get("description") or "")
        # Le parseur YAML minimal renvoie des chaînes : le booléen est
        # normalisé ici, comme pour skills/règles (`default: false`
        # reste donc bien falsy).
        self.is_default = str(meta.get("default") or "").strip().lower() in TRUE
        # Vocabulaire unifié `depends` : un fragment ne peut dépendre
        # que de fragments (couche basse, voir deps/graph.py).
        self.depends = parse_depends(meta, "context", f"fragment {name}")
        self.contribution = self._load_contribution()

    @property
    def type(self) -> str:
        return "socle" if self.is_default else "optionnel"

    @property
    def contexts(self) -> list[str]:
        """Fragments dont ce fragment dépend."""
        return self.depends.get("contexts", [])

    def _load_contribution(self) -> dict:
        path = self.dir / "schema.json"
        try:
            with open(path, encoding="utf-8") as handle:
                data = json.load(handle)
        except OSError as exc:
            raise FragmentError(
                f"fragment {self.name} : schema.json illisible : {exc}")
        except ValueError as exc:
            raise FragmentError(
                f"fragment {self.name} : schema.json invalide : {exc}")
        if not isinstance(data, dict):
            raise FragmentError(
                f"fragment {self.name} : schema.json invalide : objet attendu")
        return data


def default_sources() -> list[tuple[str, Path]]:
    """Sources du dépôt, famille `contexts` (generique, entreprise)."""
    from common.paths import SOURCES

    return [(sid, root / FAMILY) for sid, root in SOURCES]


def load_fragments(roots=None) -> dict[str, Fragment]:
    """Fragments du catalogue : répertoires portant un schema.json.

    `roots` : répertoire seul, valeurs « id=chemin », ou paires
    (id, répertoire) — voir common/sources.py. Sans argument, les
    sources du dépôt (`contexts/`, `entreprise/contexts/`). Un nom
    présent dans deux sources lève SourceError.
    """
    out: dict[str, Fragment] = {}
    for sid, root in as_sources(roots if roots is not None else default_sources()):
        if not root.is_dir():
            continue
        for d in sorted(p for p in root.iterdir()
                        if p.is_dir() and (p / "schema.json").is_file()):
            fragment = Fragment(root, d.name, source=sid)
            if fragment.name in out:
                raise SourceError(
                    f"fragment {fragment.name} présent dans deux sources : "
                    f"{out[fragment.name].dir} et {fragment.dir}")
            out[fragment.name] = fragment
    return out
