"""Métadonnées communes des assets et chargement multi-sources.

Un **asset enfichable** est une fonctionnalité que l'on branche sur une
instance OpenCode : règle, skill, module ou fragment de contexte. Les
quatre familles partagent le même modèle de métadonnées :

    description  — une ligne de présentation ;
    default      — socle (installé d'office) ou optionnel ;
    depends      — dépendances, vocabulaire unifié (voir tools/deps/).

Chargement multi-sources (voir common/sources.py) : un catalogue peut
venir de plusieurs racines (`generique`, `entreprise`, …). Un nom
présent dans deux sources est refusé (SourceError) : les manifestes
étant indexés par nom, l'état doit rester univoque.
"""

from __future__ import annotations

from pathlib import Path

from common.sources import SourceError, as_sources
from deps.graph import KEYS, parse_depends

# Normalisation des booléens : le parseur YAML minimal renvoie des
# chaînes — `default: false` reste donc bien falsy.
TRUE = ("true", "yes", "1")


class Asset:
    """Métadonnées communes d'un asset enfichable.

    Les classes concrètes (Rule, Skill, Module, Fragment) ajoutent leurs
    champs propres et peuplent description/is_default/depends depuis
    leur fichier de métadonnées.
    """

    kind = ""  # clé --type, surchargé par les classes concrètes

    def __init__(self, root: Path, name: str, source: str = ""):
        self.name = name
        self.source = source
        self.root = root
        self.description = ""
        self.is_default = False
        self.bundle = False
        self.depends = {key: [] for key in KEYS}
        self.capabilities = []          # compétences fournies (capabilities)
        self.depends_capabilities = []  # compétences demandées
        self.meta_file: Path | None = None  # fichier de métadonnées

    @property
    def type(self) -> str:
        return "socle" if self.is_default else "optionnel"

    @property
    def location(self) -> Path:
        """Chemin du fichier ou du répertoire qui porte l'asset."""
        raise NotImplementedError

    def load_meta(self, meta: dict, label: str,
                  meta_file: Path | None = None) -> None:
        """Peuple description/is_default/bundle/depends depuis un mapping YAML.

        `meta_file` : fichier portant ces métadonnées (édité par la
        migration `depends.modules` -> `depends.capabilities`).
        """
        from deps.capabilities import parse_capabilities, parse_depends_capabilities

        self.description = str(meta.get("description") or "")
        self.is_default = is_true(meta.get("default"))
        self.bundle = is_true(meta.get("bundle"))
        self.depends = parse_depends(meta, self.kind, f"{label} {self.name}")
        self.capabilities = parse_capabilities(meta, f"{label} {self.name}")
        self.depends_capabilities = parse_depends_capabilities(
            meta, f"{label} {self.name}")
        self.meta_file = meta_file


def is_true(value) -> bool:
    return str(value or "").strip().lower() in TRUE


def _parse_yaml(text: str) -> dict:
    # Import différé : project_settings/__init__ charge son catalogue,
    # qui hérite d'Asset — un import au module créerait un cycle dès
    # qu'un import démarre par assets.catalog.
    from project_settings.yaml import YamlError, parse_yaml

    try:
        return parse_yaml(text) or {}
    except YamlError:
        return {}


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
    return _parse_yaml(text[3:end])


def strip_frontmatter(text: str) -> str:
    """Retire le frontmatter YAML d'un texte."""
    if not text.startswith("---"):
        return text
    end = text.find("\n---", 3)
    if end == -1:
        return text
    return text[end + 4:].lstrip("\n")


def frontmatter_description(path: Path) -> str:
    """Description portée par le frontmatter ("" si absente)."""
    return str(frontmatter(path).get("description") or "")


def socle_names(assets) -> set[str]:
    """Noms des assets de socle (marqués `default: true`)."""
    return {n for n, a in assets.items() if a.is_default}


def load_entries(roots, entries, factory, label: str) -> dict:
    """Catalogue multi-sources : noms disponibles par racine, puis construction.

    `entries(root)` liste les noms présents dans une racine ;
    `factory(root, name, source)` construit l'asset. Un nom présent dans
    deux sources lève SourceError.
    """
    out: dict = {}
    for sid, root in as_sources(roots):
        if not root.is_dir():
            continue
        for name in sorted(entries(root)):
            item = factory(root, name, sid)
            if item.name in out:
                raise SourceError(
                    f"{label} {item.name} présent dans deux sources : "
                    f"{out[item.name].location} et {item.location}")
            out[item.name] = item
    return out
