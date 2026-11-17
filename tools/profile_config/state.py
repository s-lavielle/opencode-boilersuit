"""Manifeste et état de disponibilité des profils de session.

Le manifeste `profiles.yaml` de la config d'instance décide quels
profils sont proposés aux sessions du projet, avec la même sémantique
que les fragments de contexte : **sans manifeste, tous les profils sont
disponibles** — le projet existant ne change pas de comportement avant
le premier `profile enable|disable`. État `(socle ∪ enabled) − disabled` :
un profil `default: true` (socle) l'est toujours, une désactivation
explicite reste stable.

À ne pas confondre : le catalogue des profils est `profiles.yaml` à la
racine du dépôt (et dans entreprise/) ; le manifeste ci-dessous vit
dans la config d'instance et ne porte que l'état.
"""

from __future__ import annotations

from pathlib import Path

from project_context import load_yaml_file  # noqa: E402

from .catalog import Profile, socle_names

MANIFEST = "profiles.yaml"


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
        "# Profils de session proposés pour cette instance.",
        "# Géré par `opencode-project-py profile enable|disable` "
        "— ne pas éditer à la main.",
        "enabled:",
    ]
    lines += [f"  - {n}" for n in enabled] if enabled else []
    lines.append("disabled:")
    lines += [f"  - {n}" for n in disabled] if disabled else []
    (Path(config_dir) / MANIFEST).write_text("\n".join(lines) + "\n")


def split_state(profiles: dict[str, Profile], state: set[str]) -> tuple[list[str], list[str]]:
    """Éclate un état en (enabled, disabled) : optionnels actifs, socle retiré."""
    socle = socle_names(profiles)
    return sorted(state - socle), sorted(socle - state)


# ---------------------------------------------------------------- état


def effective_state(config_dir: Path | str | None, profiles: dict[str, Profile]) -> set[str]:
    """(socle ∪ enabled) − disabled, ou tous disponibles sans manifeste."""
    if not profiles:
        return set()
    manifest = read_manifest(config_dir)
    if manifest is None:
        # Sans choix enregistré : tous disponibles (comme les fragments).
        return set(profiles)
    enabled, disabled = manifest
    return (socle_names(profiles) | set(enabled)) - set(disabled)
