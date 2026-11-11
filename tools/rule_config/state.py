"""Manifeste et état d'activation des règles du noyau."""

from __future__ import annotations

from pathlib import Path

from project_context import load_yaml_file  # noqa: E402  (parseur YAML minimal)

from .catalog import Rule, SUFFIX, socle_names

MANIFEST = "rules.yaml"
RULES_SUBDIR = "rules"

# ------------------------------------------------------------ manifeste


def read_manifest(config_dir: Path) -> tuple[list[str], list[str]] | None:
    """(enabled, disabled), ou None si pas de manifeste (migration)."""
    path = config_dir / MANIFEST
    if not path.is_file():
        return None
    data = load_yaml_file(path) or {}
    return ([str(n) for n in (data.get("enabled") or [])],
            [str(n) for n in (data.get("disabled") or [])])


def write_manifest(config_dir: Path, enabled: list[str], disabled: list[str]) -> None:
    lines = [
        "# Règles actives pour cette instance.",
        "# Géré par `opencode-project rule enable|disable` — ne pas éditer à la main.",
        "enabled:",
    ]
    lines += [f"  - {n}" for n in enabled] if enabled else []
    lines.append("disabled:")
    lines += [f"  - {n}" for n in disabled] if disabled else []
    (config_dir / MANIFEST).write_text("\n".join(lines) + "\n")


def split_state(rules: dict[str, Rule], state: set[str]) -> tuple[list[str], list[str]]:
    """Éclate un état en (enabled, disabled) : optionnelles actives, socle retiré."""
    socle = socle_names(rules)
    return sorted(state - socle), sorted(socle - state)


# ---------------------------------------------------------------- état


def installed_names(config_dir: Path) -> set[str]:
    base = config_dir / RULES_SUBDIR
    if not base.is_dir():
        return set()
    return {p.stem for p in base.glob(f"*{SUFFIX}")}


def infer_state(config_dir: Path, rules: dict[str, Rule]) -> set[str]:
    """État sans manifeste : les règles déjà installées (migration),
    le socle si le répertoire est vide (instance neuve)."""
    installed = installed_names(config_dir) & set(rules)
    return installed or socle_names(rules)


def effective_state(config_dir: Path, rules: dict[str, Rule]) -> set[str]:
    """(socle ∪ enabled) − disabled, ou état inféré sans manifeste."""
    manifest = read_manifest(config_dir)
    if manifest is None:
        return infer_state(config_dir, rules)
    enabled, disabled = manifest
    return (socle_names(rules) | set(enabled)) - set(disabled)
