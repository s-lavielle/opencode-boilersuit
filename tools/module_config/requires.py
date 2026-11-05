"""Vérification des prérequis des modules (code déplacé de tools/module_config.py)."""

from __future__ import annotations

from pathlib import Path

from .model import Module


def check_requires(mod: Module, home: Path) -> list[str]:
    warnings = []
    for f in mod.requires_files:
        target = Path(f.replace("~", str(home), 1)) if f.startswith("~") else Path(f)
        if not target.exists():
            warnings.append(f"{mod.name} : fichier hôte manquant — {f}")
    return warnings
