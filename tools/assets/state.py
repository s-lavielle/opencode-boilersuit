"""Manifestes d'activation et état effectif des assets.

Deux formes de manifeste coexistent dans `<config-dir>` :

- `enabled` / `disabled` (règles, skills, fragments, modules) — état
  effectif `(socle ∪ enabled) − disabled` ;
- `active` (modules, format historique) — liste explicite des actifs,
  lue à la migration comme `enabled` (le socle s'y ajoute).

Politique d'absence de manifeste (migration) : propre à chaque famille,
portée par sa fonction `effective_state` (socle pur, tous actifs, ou
état inféré du opencode.jsonc).
"""

from __future__ import annotations

from pathlib import Path

from .catalog import socle_names

# ------------------------------------------------------------ manifeste


def _load_yaml_file(path: Path):
    # Import différé : project_settings/__init__ charge son catalogue,
    # qui s'appuie sur assets.catalog — l'import au module lèverait un
    # cycle dès qu'un import démarre par assets.state.
    from project_settings.yaml import load_yaml_file

    return load_yaml_file(path)


def read_manifest(config_dir: Path, manifest: str) -> tuple[list[str], list[str]] | None:
    """(enabled, disabled), ou None si pas de manifeste (migration)."""
    path = config_dir / manifest
    if not path.is_file():
        return None
    data = _load_yaml_file(path) or {}
    return ([str(n) for n in (data.get("enabled") or [])],
            [str(n) for n in (data.get("disabled") or [])])


def write_manifest(config_dir: Path, manifest: str, title: str, hint: str,
                   enabled: list[str], disabled: list[str]) -> None:
    lines = [title, hint, "enabled:"]
    lines += [f"  - {n}" for n in enabled] if enabled else []
    lines.append("disabled:")
    lines += [f"  - {n}" for n in disabled] if disabled else []
    (config_dir / manifest).write_text("\n".join(lines) + "\n")


def read_active_manifest(config_dir: Path, manifest: str) -> list[str] | None:
    """Liste des actifs, ou None si pas de manifeste (migration)."""
    path = config_dir / manifest
    if not path.is_file():
        return None
    data = _load_yaml_file(path) or {}
    return [str(n) for n in (data.get("active") or [])]


def write_active_manifest(config_dir: Path, manifest: str, title: str,
                          hint: str, active: list[str]) -> None:
    lines = [title, hint, "active:"]
    lines += [f"  - {n}" for n in active] if active else []
    (config_dir / manifest).write_text("\n".join(lines) + "\n")


# ---------------------------------------------------------------- état


def split_state(items, state: set[str]) -> tuple[list[str], list[str]]:
    """Éclate un état en (enabled, disabled) : optionnels actifs, socle retiré."""
    socle = socle_names(items)
    return sorted(state - socle), sorted(socle - state)


def installed_names(config_dir: Path, subdir: str, suffix: str | None = None) -> set[str]:
    """Noms installés dans `<config-dir>/<subdir>`.

    Avec `suffix`, ce sont les fichiers `*<suffix>` (nom sans suffixe) ;
    sans, les sous-répertoires.
    """
    base = config_dir / subdir
    if not base.is_dir():
        return set()
    if suffix:
        return {p.stem for p in base.glob(f"*{suffix}")}
    return {p.name for p in base.iterdir() if p.is_dir()}


def infer_installed(config_dir: Path, items, subdir: str,
                    suffix: str | None = None) -> set[str]:
    """État sans manifeste : ce qui est déjà installé, plus le socle.

    Pourquoi `installed ∪ socle` (et non `installed or socle`) : un
    socle ajouté au catalogue après la première synchro doit atterrir
    sans intervention. L'ancienne formule inférait l'état des seules
    copies installées : un socle nouveau restait invisible, à jamais —
    piège constaté deux fois sur refonte-stgs (règle `profils-session`,
    2026-11-17 ; cas initial documenté dans systeme-dependances.md).
    """
    installed = installed_names(config_dir, subdir, suffix) & set(items)
    return installed | socle_names(items)


def effective_state(config_dir: Path | None, items, manifest: str,
                    when_missing) -> set[str]:
    """(socle ∪ enabled) − disabled, ou `when_missing()` sans manifeste.

    `when_missing(config_dir, items)` porte la politique d'absence de
    manifeste, propre à chaque famille.
    """
    got = read_manifest(config_dir, manifest) if config_dir else None
    if got is None:
        return when_missing(config_dir, items)
    enabled, disabled = got
    return (socle_names(items) | set(enabled)) - set(disabled)
