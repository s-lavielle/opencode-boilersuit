"""Installation du plugin `profiles` et génération de ses données.

Le plugin installé (`<config-dir>/plugins/profiles/`) ne dépend ni du
checkout ni de la CLI : ce module précalcule dans son `data.json` tout
ce qui dépend des catalogues —

- les profils (description, `default`, `includes`, disponibilité pour
  le projet) ;
- leur fermeture de dépendances (`tools/deps/`), inconnus et « en
  attente » ;
- la table des serveurs MCP par module (espace de noms -> module),
  base du masquage des modules absents d'un profil.

Ordre : `plugin_config.install` (copie propre) **puis** `sync_data` —
la copie efface le répertoire cible, y compris un `data.json` antérieur.
Le contenu des dispositifs n'est pas copié ici : le plugin lit les
copies d'instance déjà maintenues (`rules/`, `skills/`,
`modules/<nom>/rules/`).
"""

from __future__ import annotations

import json
from pathlib import Path

import plugin_config
from deps.graph import fmt

from .catalog import Profile
from .state import effective_state

DATA_NAME = "data.json"
PLUGIN_NAME = "profiles"


def servers_map(snap) -> dict[str, str]:
    """Espaces de noms MCP -> module qui les déclare (base du masquage)."""
    out: dict[str, str] = {}
    for name, mod in snap.modules.items():
        for ns in getattr(mod, "servers", {}) or {}:
            out[str(ns)] = name
    return out


def profile_payload(profiles: dict[str, Profile], snap) -> dict:
    """Données du catalogue pour le plugin, fermetures incluses."""
    from .cli import profile_status

    available = effective_state(snap.config_dir, profiles) if snap.config_dir else set(profiles)
    out: dict = {"profiles": {}, "servers": servers_map(snap)}
    for name, prof in profiles.items():
        status = profile_status(snap, prof)
        out["profiles"][name] = {
            "description": prof.description,
            "default": prof.is_default,
            "available": name in available,
            "includes": prof.includes,
            "closure": [{"kind": k, "name": n} for (k, n) in sorted(status["closure"])],
            "unknown": [fmt(n) for n in status["unknown"]],
            "pending": {fmt(n): causes for n, causes in status["pending"].items()},
        }
    return out


def sync_data(config_dir: Path, profiles: dict[str, Profile], snap) -> Path:
    """Écrit `<config-dir>/plugins/profiles/data.json` (si le plugin est installé)."""
    dest = Path(config_dir) / plugin_config.SUBDIR / PLUGIN_NAME / DATA_NAME
    if not dest.parent.is_dir():
        return dest
    dest.write_text(
        json.dumps(profile_payload(profiles, snap), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return dest


def install(config_dir: Path, profiles: dict[str, Profile], snap) -> Path:
    """Installe les plugins cœur puis génère les données du plugin profiles."""
    plugin_config.install(Path(config_dir))
    return sync_data(Path(config_dir), profiles, snap)
