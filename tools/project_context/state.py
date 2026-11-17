"""Manifeste et état d'activation des fragments de schéma.

Le manifeste `contexts.yaml` de la config d'instance décide quels
fragments sont actifs, avec la même sémantique que skills et règles :
état `(socle ∪ enabled) − disabled`. La mécanique de manifeste est
commune (`assets.state`).

Sans manifeste, **tous les fragments sont actifs** : la validation
reste strictement celle du schéma monolithique historique (migration).
L'état ne devient sélectif qu'à partir du premier
`asset enable|disable --type context` (manifeste écrit) ou de la
première dépendance tirée.
"""

from __future__ import annotations

from pathlib import Path

import assets.state as state

MANIFEST = "contexts.yaml"

TITLE = "# Fragments de schéma actifs pour cette instance."
HINT = ("# Géré par `opencode-project-py asset enable|disable` "
        "— ne pas éditer à la main.")


# ------------------------------------------------------------ manifeste


def read_manifest(config_dir: Path | str | None) -> tuple[list[str], list[str]] | None:
    """(enabled, disabled), ou None si pas de manifeste (migration)."""
    if config_dir is None:
        return None
    return state.read_manifest(Path(config_dir), MANIFEST)


def has_manifest(config_dir: Path | str | None) -> bool:
    return read_manifest(config_dir) is not None


def write_manifest(config_dir: Path | str, enabled: list[str],
                   disabled: list[str]) -> None:
    state.write_manifest(Path(config_dir), MANIFEST, TITLE, HINT,
                         enabled, disabled)


def split_state(fragments, state_set: set[str]) -> tuple[list[str], list[str]]:
    """Éclate un état en (enabled, disabled) : optionnels actifs, socle retiré."""
    return state.split_state(fragments, state_set)


# ---------------------------------------------------------------- état


def socle_names(fragments) -> set[str]:
    return state.socle_names(fragments)


def effective_state(config_dir: Path | str | None, fragments) -> set[str]:
    """(socle ∪ enabled) − disabled, ou tous actifs sans manifeste."""
    if not fragments:
        return set()
    if config_dir is None:
        return set(fragments)
    return state.effective_state(
        Path(config_dir), fragments, MANIFEST,
        lambda _cfg, items: set(items))
