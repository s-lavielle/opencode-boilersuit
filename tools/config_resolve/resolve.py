"""Couches de la résolution, rendu de l'artefact et diagnostic.

Trois pièces seulement vivent autour de la configuration d'instance :

- `config/opencode.jsonc` du dépôt — la **base**, lue à chaque
  résolution (jamais copiée dans l'instance) ;
- `opencode.surcharge.jsonc` du config-dir — la **surcharge** humaine,
  jamais touchée par l'outil ;
- `opencode.jsonc` du config-dir — l'**artefact** résolu, entièrement
  régénéré, la seule chose qu'OpenCode lit.

`resolve` fusionne (sémantique dans `merge.py`), `render` produit le
fichier avec son en-tête d'avertissement, `explain_lines` restitue la
provenance de chaque clé. Les modules actifs arrivent en paramètre,
déjà calculés (couche « modules ») : ce module ne connaît que des
objets JSON, pas les catalogues.
"""

from __future__ import annotations

import json
from pathlib import Path

from common.errors import CommandError
from common.paths import CONFIG_TEMPLATE_DIR

from .merge import merge

# Nom de l'artefact dans le config-dir de l'instance (model.CFG côté
# module_config : même fichier, deux regards).
ARTIFACT = "opencode.jsonc"

# La surcharge humaine, à côté de l'artefact dans le config-dir.
SURCHARGE = "opencode.surcharge.jsonc"

HEADER = (
    "// Résolu par boilersuit — NE PAS ÉDITER.\n"
    "//\n"
    "// Artefact dérivé, régénéré à chaque amorçage de l'instance et à\n"
    "// chaque changement d'état (module, provider). Sources fusionnées\n"
    "// dans l'ordre, la dernière ayant le dernier mot :\n"
    "//   1. base      — config/opencode.jsonc du dépôt boilersuit\n"
    "//   2. modules   — modules actifs de l'instance (calculés)\n"
    "//   3. surcharge — opencode.surcharge.jsonc de ce répertoire\n"
    "//\n"
    "// Toute personnalisation va dans la surcharge (ajout, surcharge,\n"
    "// $append pour compléter une liste) — voir la documentation\n"
    "// « Surcharges » du dépôt boilersuit.\n"
)

# Étiquettes de provenance (config explain).
SOURCE_BASE = "base"
SOURCE_MODULES = "modules"
SOURCE_SURCHARGE = "surcharge"


def load_base(path: Path | None = None) -> dict:
    """La base : `config/opencode.jsonc` du dépôt (gabarit du socle)."""
    from module_config.jsonc import load_jsonc

    path = Path(path) if path else CONFIG_TEMPLATE_DIR / ARTIFACT
    try:
        return load_jsonc(path)
    except (OSError, ValueError) as exc:
        raise CommandError(f"Base illisible : {path} — {exc}") from exc


def load_surcharge(config_dir: Path) -> dict:
    """La surcharge de l'instance ; {} si le fichier n'existe pas."""
    from module_config.jsonc import load_jsonc

    path = Path(config_dir) / SURCHARGE
    if not path.is_file():
        return {}
    try:
        data = load_jsonc(path)
    except (OSError, ValueError) as exc:
        raise CommandError(f"Surcharge illisible : {path} — {exc}") from exc
    if not isinstance(data, dict):
        raise CommandError(
            f"Surcharge : un objet JSON est attendu dans {path}")
    return data


def resolve(base: dict, generated: dict, surcharge: dict,
            ) -> tuple[dict, dict[str, str]]:
    """Résout les trois couches (base → modules → surcharge).

    Renvoie (config, trace) : la config résolue et, pour chaque feuille,
    la couche qui l'a décidée (« base » / « modules » / « surcharge »).
    """
    trace: dict[str, str] = {}
    config = merge(base, generated, SOURCE_MODULES, trace)
    config = merge(config, surcharge, SOURCE_SURCHARGE, trace)
    return config, trace


def resolve_and_write(config_dir: Path, base: dict, generated: dict) -> dict:
    """Résout puis écrit l'artefact dans le config-dir de l'instance."""
    config, _ = resolve(base, generated, load_surcharge(config_dir))
    out = Path(config_dir) / ARTIFACT
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render(config), encoding="utf-8")
    return config


def render(config: dict) -> str:
    """Le fichier résolu : en-tête d'avertissement + JSON indenté."""
    return HEADER + json.dumps(config, indent=2, ensure_ascii=False) + "\n"


def explain_lines(trace: dict[str, str], config: dict) -> list[str]:
    """Lignes de `config explain` : chemin, valeur courte, couche."""
    rows = [(path, _short(_lookup(config, path)), source)
            for path, source in sorted(trace.items())]
    width = max((len(p) for p, _, _ in rows), default=0)
    vwidth = max((len(v) for _, v, _ in rows), default=0)
    return [f"{p:<{width}}  {v:<{vwidth}}  [{s}]" for p, v, s in rows]


# ------------------------------------------------------------- interne


def _lookup(config: dict, path: str):
    val = config
    for key in path.split("."):
        try:
            val = val[key]
        except (KeyError, TypeError):
            return None
    return val


def _short(val, width: int = 48) -> str:
    text = json.dumps(val, ensure_ascii=False)
    return text if len(text) <= width else text[:width - 1] + "…"
