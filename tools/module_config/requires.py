"""Vérification des prérequis des modules."""

from __future__ import annotations

from pathlib import Path

from .model import Module


def check_requires(mod: Module, home: Path) -> list[str]:
    """Détails des prérequis manquants (« fichier hôte manquant — ~/x »).

    Le nom du module n'est pas inclus : l'appelant fournit le libellé
    complet (« module zereight/mcp-gitlab : … »).
    """
    details = []
    for f in mod.requires_files:
        target = Path(f.replace("~", str(home), 1)) if f.startswith("~") else Path(f)
        if not target.exists():
            details.append(f"fichier hôte manquant — {f}")
    return details
