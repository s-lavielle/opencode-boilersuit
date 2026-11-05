"""Rendu des tableaux et post-actions (code déplacé de tools/module_config.py)."""

from __future__ import annotations

import os
import sys

from .model import Module

# --------------------------------------------------------------- rendu

COLORS = {"vert": "\033[32m", "rouge": "\033[31m", "jaune": "\033[33m"}
RESET = "\033[0m"

DESC_MAX = 60  # largeur max de la colonne DESCRIPTION (tronquée avec …)


def use_color() -> bool:
    """Codes ANSI uniquement sur un terminal, jamais si NO_COLOR est défini."""
    return sys.stdout.isatty() and not os.environ.get("NO_COLOR")


def truncate(text: str, width: int) -> str:
    return text if len(text) <= width else text[: width - 1].rstrip() + "…"


def render_table(headers: list[str], rows: list[list], color: bool | None = None) -> list[str]:
    """Tableau aligné : en-tête, séparateur tirets, une ligne par enregistrement.

    Une cellule est un texte, ou un couple (texte, couleur) avec une clé de
    COLORS. Les largeurs sont calculées sur le texte nu : les codes ANSI
    n'ajoutent rien à la largeur affichée."""
    if color is None:
        color = use_color()

    def cell(value):
        return value if isinstance(value, tuple) else (value, None)

    heads = [cell(h) for h in headers]
    body = [[cell(c) for c in row] for row in rows]
    widths = [
        max([len(heads[i][0])] + [len(r[i][0]) for r in body])
        for i in range(len(heads))
    ]

    def fmt(row):
        parts = []
        for i, (text, key) in enumerate(row):
            padded = text.ljust(widths[i])
            if key and color:
                padded = COLORS[key] + padded + RESET
            parts.append(padded)
        return "  ".join(parts).rstrip()

    lines = [fmt(heads), "  ".join("-" * w for w in widths)]
    lines += [fmt(r) for r in body]
    return lines


# ---------------------------------------------------------- post-action

def post_action(mod: Module) -> str:
    """Ce que l'activation du module implique après la régénération de la config.

    Dérivé de module.yaml : `image` impose un rebuild de l'image puis un
    restart, `compose` un restart (fragment fusionné à l'exécution) ;
    les variables et fichiers hôte attendus demandent des prérequis à
    fournir (les binaires déclarés sont installés dans l'image, couverts
    par le rebuild)."""
    tokens: list[str] = []
    if mod.install_file:
        tokens += ["rebuild image", "restart"]
    if mod.compose_file:
        tokens.append("restart")
    if mod.requires_env or mod.requires_files:
        tokens.append("prérequis")
    deduped = [t for i, t in enumerate(tokens) if t not in tokens[:i]]
    return ", ".join(deduped) if deduped else "—"
