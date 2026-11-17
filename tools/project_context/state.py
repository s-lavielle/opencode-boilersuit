"""Manifeste et état d'activation des fragments de schéma.

Le manifeste `contexts.yaml` de la config d'instance décide quels
fragments sont actifs, avec la même sémantique que skills et règles :
état `(socle ∪ enabled) − disabled`.

Sans manifeste, **tous les fragments sont actifs** : la validation
reste strictement celle du schéma monolithique historique (migration).
L'état ne devient sélectif qu'à partir du premier `context enable|disable`
(manifeste écrit) ou de la première dépendance tirée.
"""

from __future__ import annotations

from pathlib import Path

from .yaml import load_yaml_file

MANIFEST = "contexts.yaml"


# ------------------------------------------------------------ manifeste


def read_manifest(config_dir: Path | str | None) -> tuple[list[str], list[str]] | None:
    """(enabled, disabled), ou None si pas de manifeste (migration)."""
    if config_dir is None:
        return None
    path = Path(config_dir) / MANIFEST
    if not path.is_file():
        return None
    data = load_yaml_file(path) or {}
    return ([str(n) for n in (data.get("enabled") or [])],
            [str(n) for n in (data.get("disabled") or [])])


def write_manifest(config_dir: Path | str, enabled: list[str],
                   disabled: list[str]) -> None:
    lines = [
        "# Fragments de schéma actifs pour cette instance.",
        "# Géré par `opencode-project-py context enable|disable` "
        "— ne pas éditer à la main.",
        "enabled:",
    ]
    lines += [f"  - {n}" for n in enabled] if enabled else []
    lines.append("disabled:")
    lines += [f"  - {n}" for n in disabled] if disabled else []
    (Path(config_dir) / MANIFEST).write_text("\n".join(lines) + "\n")


def split_state(fragments, state: set[str]) -> tuple[list[str], list[str]]:
    """Éclate un état en (enabled, disabled) : optionnels actifs, socle retiré."""
    socle = socle_names(fragments)
    return sorted(state - socle), sorted(socle - state)


# ---------------------------------------------------------------- état


def socle_names(fragments) -> set[str]:
    return {n for n, f in fragments.items() if f.is_default}


def effective_state(config_dir: Path | str | None, fragments) -> set[str]:
    """(socle ∪ enabled) − disabled, ou tous actifs sans manifeste."""
    if not fragments:
        return set()
    manifest = read_manifest(config_dir)
    if manifest is None:
        # Migration : équivalent au schéma monolithique historique.
        return set(fragments)
    enabled, disabled = manifest
    return (socle_names(fragments) | set(enabled)) - set(disabled)
