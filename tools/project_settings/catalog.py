"""Catalogue des fragments de schéma des settings du projet.

Un fragment est une contribution de schéma pour `project-settings.yaml` :
de section (il introduit une section à la racine, ex. `git-base` porte
`repository.gitlab`) ou d'extension (il enrichit la structure apportée
par un autre fragment, ex. `people-git-user` ajoute `gitlab_username`
sous `people`). Chaque fragment vit dans un répertoire `settings/<nom>/` :

- `fragment.yaml` : description, `default` (socle), `depends.settings`
  (dépendances vers d'autres fragments) ;
- `schema.json`   : contribution partielle au schéma assemblé (arbre de
  propriétés, `required`, `patternProperties`, …) et extensions de
  présence `x-required` / `x-recommended` (chemins points relatifs à la
  racine du contexte).

Chargement multi-sources (voir common/sources.py) : `settings/` dans
chaque source (`generique`, `entreprise`). Un nom présent dans deux
sources est refusé (SourceError) : l'état du catalogue doit rester
univoque.
"""

from __future__ import annotations

import json
from pathlib import Path

from assets.catalog import Asset, load_entries
from common.errors import CommandError

from .yaml import load_yaml_file

# ------------------------------------------------------------- catalogue

FAMILY = "settings"


class FragmentError(CommandError):
    """Fragment illisible ou incohérent."""


class Fragment(Asset):
    """Un fragment du catalogue : métadonnées + contribution de schéma."""

    kind = "settings"

    def __init__(self, root: Path, name: str, source: str = ""):
        super().__init__(root, name, source)
        self.dir = root / name
        meta_path = self.dir / "fragment.yaml"
        meta = (load_yaml_file(meta_path) or {}) if meta_path.is_file() else {}
        self.id = str(meta.get("id") or name)
        # `default` (socle) et `depends` suivent le vocabulaire commun
        # des assets (`assets.catalog`) ; un fragment ne peut dépendre
        # que de fragments (couche basse, voir deps/graph.py).
        self.load_meta(meta, "fragment", meta_path)
        self.contribution = self._load_contribution()

    @property
    def location(self) -> Path:
        return self.dir

    @property
    def settings(self) -> list[str]:
        """Fragments dont ce fragment dépend."""
        return self.depends.get("settings", [])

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
    from common.sources import family_sources

    return family_sources(FAMILY)


def _names(root: Path) -> list[str]:
    return [d.name for d in root.iterdir()
            if d.is_dir() and (d / "schema.json").is_file()]


def load_fragments(roots=None) -> dict[str, Fragment]:
    """Fragments du catalogue : répertoires portant un schema.json.

    `roots` : répertoire seul, valeurs « id=chemin », ou paires
    (id, répertoire) — voir common/sources.py. Sans argument, les
    sources du dépôt (`settings/`, `entreprise/settings/`). Un nom
    présent dans deux sources lève SourceError.
    """
    return load_entries(roots if roots is not None else default_sources(),
                        _names, Fragment, "fragment")
