"""Sources de catalogue : plusieurs racines de règles et de skills.

Une source est une racine dont la mise en page reprend celle du dépôt :
le catalogue de la famille s'y trouve dans son sous-répertoire
(`rules/`, `skills/`). Le dépôt porte la source `generique`
(`rules/`, `skills/` à sa racine) ; `entreprise/` porte la couche
entreprise (assets transverses à l'entreprise). Une source externe
(checkout séparé) s'ajoutera plus tard par simple déclaration : le
chargement ne connaît que des paires (id, répertoire).

Règles :
- une valeur de catalogue est « id=chemin » ; un chemin nu est rattaché
  à la source `generique` (compatibilité avec l'interface historique
  mono-répertoire) ;
- un même id ne peut désigner qu'un répertoire par famille ;
- un nom de asset présent dans deux sources est refusé : les
  manifestes étant indexés par nom, l'état doit rester univoque.
"""

from __future__ import annotations

from pathlib import Path

from common.errors import CommandError

# (id de source, répertoire catalogue de la famille).
Source = tuple[str, Path]


class SourceError(CommandError):
    """Erreur de source : valeur illisible, id dupliqué, ou nom en conflit.

    Hérite de CommandError : les commandes l'affichent et sortent en 1.
    """


def parse_sources(values: list[str] | None) -> list[Source]:
    """Valeurs « id=chemin » (ou chemins nus = source `generique`) -> sources."""
    if not values:
        return []
    out: list[Source] = []
    seen: dict[str, Path] = {}
    for value in values:
        text = str(value)
        sid, sep, path = text.partition("=")
        if sep and not sid:
            raise SourceError(
                f"valeur de source illisible : {text!r} (attendu : id=chemin)")
        # Un chemin peut contenir « = » : seul un id sans séparateur de
        # chemin ouvre la forme « id=chemin ».
        if not sep or "/" in sid:
            sid, path = "generique", text
        if not path.strip():
            raise SourceError(
                f"chemin de source vide : {text!r} (attendu : id=chemin)")
        root = Path(path)
        if sid in seen:
            raise SourceError(
                f"source {sid} déclarée deux fois : {seen[sid]} et {root}")
        seen[sid] = root
        out.append((sid, root))
    return out


def as_sources(values) -> list[Source]:
    """Normalise en liste de sources.

    Accepte un chemin seul (source `generique`), des valeurs « id=chemin »,
    ou des paires (id, chemin) déjà parsées ; None donne [].
    """
    if values is None:
        return []
    if isinstance(values, (str, Path)):
        return parse_sources([str(values)])
    items = list(values)
    if not items:
        return []
    if all(isinstance(it, tuple) and len(it) == 2 for it in items):
        out = [(str(sid), Path(root)) for sid, root in items]
        ids = [sid for sid, _ in out]
        dup = sorted({i for i in ids if ids.count(i) > 1})
        if dup:
            raise SourceError(f"source {dup[0]} déclarée deux fois")
        return out
    return parse_sources([str(it) for it in items])


def sibling_sources(values, family: str) -> list[Source]:
    """Sources dérivées : même id, répertoire voisin `<parent>/<family>`.

    Sert de défaut quand une famille n'est pas passée explicitement
    (interface historique : `<rules-dir>/../skills`).
    """
    return [(sid, root.parent / family) for sid, root in as_sources(values)]


def family_sources(family: str) -> list[Source]:
    """Sources du dépôt pour une famille (generique, entreprise).

    `family` est le sous-répertoire de catalogue (`rules`, `skills`,
    `modules`, `contexts`).
    """
    from common.paths import SOURCES

    return [(sid, root / family) for sid, root in SOURCES]


def source_flags(flag: str, family: str) -> list[str]:
    """Arguments CLI « --rules-dir id=chemin » pour les sources du dépôt.

    `family` est le sous-répertoire de catalogue (`rules`, `skills`).
    """
    from common.paths import SOURCES

    out: list[str] = []
    for sid, root in SOURCES:
        out += [flag, f"{sid}={root / family}"]
    return out


def asset_flags() -> list[str]:
    """Arguments CLI des quatre catalogues du dépôt, toutes sources."""
    return [*source_flags("--modules-dir", "modules"),
            *source_flags("--rules-dir", "rules"),
            *source_flags("--skills-dir", "skills"),
            *source_flags("--settings-dir", "settings")]
