"""Vérification des prérequis des modules.

La vérification porte sur les **variables**, pas sur les fichiers : un
fichier d'environnement (`*.env`) absent n'est pas un problème dès lors
que ses variables sont déclarées — dans le fichier unique
`~/.config/opencode/boilersuit.env` (usage recommandé) ou dans les
fichiers par famille. Les autres fichiers hôtes (répertoires, fichiers
d'auth) restent exigés tels quels.

Pourquoi : la présence des fichiers par famille n'est plus un critère
depuis le fichier unique (2026-12-21) — c'est la variable qui compte, où
qu'elle soit écrite ; l'ancien critère criait « fichier manquant » sur
une installation pourtant correcte.
"""

from __future__ import annotations

from pathlib import Path

from instance.envfile import UNIQUE_ENV_FILE, declared_variables, expand_user_path

from .model import Module


def check_requires(mod: Module, home: Path) -> list[str]:
    """Détails des prérequis manquants (« fichier hôte manquant — ~/x »,
    « variables manquantes — A, B »).

    Le nom du module n'est pas inclus : l'appelant fournit le libellé
    complet (« module zereight/mcp-gitlab : … »).
    """
    details = []
    env_files = [f for f in mod.requires_files if f.endswith(".env")]

    # Fichiers hors environnement (répertoires, fichiers d'auth) : exigés.
    for f in mod.requires_files:
        if f.endswith(".env"):
            continue
        if not expand_user_path(f, home).exists():
            details.append(f"fichier hôte manquant — {f}")

    if mod.requires_env:
        declared = declared_variables([UNIQUE_ENV_FILE, *env_files], home)
        missing = [v for v in mod.requires_env if v not in declared]
        if missing:
            details.append(
                f"variables manquantes — {', '.join(missing)} "
                f"(à déclarer dans {UNIQUE_ENV_FILE})")
    else:
        # Aucun nom déclaré : la présence du fichier reste le seul critère.
        for f in env_files:
            if not expand_user_path(f, home).exists():
                details.append(f"fichier hôte manquant — {f}")
    return details
