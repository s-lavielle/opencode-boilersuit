"""Catalogue des profils de session (fichier `profiles.yaml`).

Un profil regroupe des assets (modules, skills, règles, fragments
de contexte) que la session charge ensemble : en début de session,
l'utilisateur choisit un profil et la session ne charge que ce qu'il
prévoit — plus les dépendances transitives de ces assets (moteur
tools/deps/). Voir agent/knowledge/business/assets-enfichables.md.

Le catalogue est un fichier `profiles.yaml` par source (racine du dépôt,
entreprise/). Un nom de profil présent dans deux sources est refusé
(SourceError) : les manifestes étant indexés par nom, l'état doit rester
univoque. Un profil n'est pas un nœud du graphe de dépendances : c'est
un ensemble nommé de graines.

Clés d'un profil :
- `description` : texte court ;
- `default` : socle (profil toujours disponible) ;
- `hide_tools` : motifs d'actions d'outils masqués dans la session
  (permissions de session — pas des nœuds de graphe) ;
- `includes` : {modules: [], skills: [], rules: [], settings: [],
  capabilities: []} — listes en forme bloc (le parseur YAML minimal
  refuse les listes en ligne). Les modules se désignent par
  **compétence** (`capabilities`) quand c'est possible ; un nom de
  module direct reste lu, mais est signalé « à migrer ».
"""

from __future__ import annotations

from pathlib import Path

from common.sources import SourceError, as_sources
from deps.graph import KEYS, Node, fmt
from project_settings import load_yaml_file

# Nom du fichier catalogue, par source (racine du dépôt, entreprise/).
FILENAME = "profiles.yaml"

TRUE = ("true", "yes", "1")


class ProfileError(SourceError):
    """Profil illisible : structure ou clé `includes` invalide."""


class Profile:
    def __init__(self, name: str, meta: dict, source: str = ""):
        self.name = name
        self.source = source
        self.description = str(meta.get("description") or "")
        # Le parseur YAML minimal renvoie des chaînes : le booléen est
        # normalisé ici, `default: false` reste donc bien falsy.
        self.is_default = str(meta.get("default") or "").strip().lower() in TRUE
        self.hide_tools = _parse_hide_tools(meta.get("hide_tools"), name)
        self.includes = _parse_includes(meta.get("includes"), name)
        self.capability_includes = _parse_capability_includes(
            meta.get("includes"), name)

    @property
    def type(self) -> str:
        return "socle" if self.is_default else "optionnel"

    def nodes(self) -> set[Node]:
        """Graines du profil : couples (type, nom) des assets listés.

        Les compétences demandées (`includes.capabilities`) n'y figurent
        pas : elles se résolvent en modules fournisseurs — voir
        `profile_config.cli.resolve_capabilities`.
        """
        return {(KEYS[key], name)
                for key, names in self.includes.items() for name in names}

    def fmt_includes(self) -> list[str]:
        """Étiquettes lisibles : « module boilersuit/project-runner », « compétence forge »…"""
        return [fmt((KEYS[key], name))
                for key, names in self.includes.items() for name in names] \
            + [f"compétence {c}" for c in self.capability_includes]


def _parse_hide_tools(raw, label_name: str) -> list[str]:
    """Motifs d'actions d'outils masqués dans la session (`hide_tools`).

    Permissions de session : ces motifs sont refusés — et donc cachés —
    dans les sessions du profil ; les outils non listés restent
    disponibles. Ce ne sont pas des nœuds de graphe de dépendances.
    """
    if raw is None:
        return []
    if not isinstance(raw, list):
        raise ProfileError(
            f"profil {label_name}: `hide_tools` invalide "
            "(attendu : liste en forme bloc)")
    return [str(n) for n in raw]


def _parse_capability_includes(raw, label_name: str) -> list[str]:
    """Compétences demandées par le profil (`includes.capabilities`)."""
    if not isinstance(raw, dict):
        return []
    names = raw.get("capabilities")
    if names is None:
        return []
    if not isinstance(names, list):
        raise ProfileError(
            f"profil {label_name}: `includes.capabilities` invalide "
            "(attendu : liste en forme bloc)")
    return [str(n) for n in names]


def _parse_includes(raw, label_name: str) -> dict[str, list[str]]:
    """`includes` normalisé {clé: [noms]}, une entrée par clé de KEYS."""
    out = {key: [] for key in KEYS}
    if raw is None:
        return out
    if not isinstance(raw, dict):
        raise ProfileError(
            f"profil {label_name}: `includes` invalide (attendu : mapping)")
    for key, names in raw.items():
        if key == "capabilities":
            # Demandes de compétences : consommées par
            # _parse_capability_includes, pas des nœuds de graphe.
            continue
        if key not in KEYS:
            raise ProfileError(
                f"profil {label_name}: clé `includes.{key}` inconnue "
                f"(clés : {', '.join(sorted(KEYS))})")
        out[key] = [str(n) for n in (names or [])]
    return out


def load_profiles(roots=None) -> dict[str, Profile]:
    """Profils du catalogue, par source.

    `roots` : fichier `profiles.yaml` seul, répertoire le contenant,
    valeurs « id=chemin », ou paires (id, chemin) — voir
    common/sources.py. Un nom présent dans deux sources lève
    SourceError ; une source sans fichier est ignorée.
    """
    out: dict[str, Profile] = {}
    for sid, root in as_sources(roots):
        path = Path(root)
        if path.is_dir():
            path = path / FILENAME
        if not path.is_file():
            continue
        data = load_yaml_file(path) or {}
        profiles = data.get("profiles") or {}
        if not isinstance(profiles, dict):
            raise ProfileError(f"{path}: `profiles` invalide (attendu : mapping)")
        for name, meta in profiles.items():
            if name in out:
                raise ProfileError(
                    f"profil {name} présent dans deux sources : "
                    f"source {out[name].source} et source {sid}")
            if meta is not None and not isinstance(meta, dict):
                raise ProfileError(f"{path}: profil {name} invalide (attendu : mapping)")
            out[name] = Profile(str(name), meta or {}, source=sid)
    return out


def socle_names(profiles: dict[str, Profile]) -> set[str]:
    return {n for n, p in profiles.items() if p.is_default}
