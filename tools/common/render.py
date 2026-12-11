"""Rendu des tableaux de l'interface ligne de commande.

Générique : en-tête, alignement, retours à la ligne maîtrisés, couleurs.
Les libellés et les colonnes appartiennent aux commandes
(`assets/cli.py`, `profile_config/cli.py`, `cli/commands/inspect.py`…).
"""

from __future__ import annotations

import math
import os
import shutil
import sys
import textwrap

COLORS = {"vert": "\033[32m", "rouge": "\033[31m", "jaune": "\033[33m"}
RESET = "\033[0m"

# Largeur de repli quand aucun terminal n'est mesurable (sortie pipée,
# COLUMNS absent) : confortable pour `less`, sans repli « sauvage ».
FALLBACK_WIDTH = 120

# Largeur minimale d'une colonne quand le tableau doit être resserré.
MIN_COL = 12

# Un mot plus long que cela n'est pas gardé entier (un chemin, un nom
# d'asset long) : la colonne se resserre et le mot est cassé à son tour.
WORD_MAX = 24

# Dernier recours, quand même les libellés ne tiennent pas : la colonne
# se réduit à cela — le tableau tient toujours dans la largeur du
# terminal, au prix de cellules hautes. Jamais le terminal qui reprend la
# main : ses replis cassent l'alignement.
FLOOR_MIN = 6


def use_color() -> bool:
    """Codes ANSI uniquement sur un terminal, jamais si NO_COLOR est défini."""
    return sys.stdout.isatty() and not os.environ.get("NO_COLOR")


def terminal_width() -> int:
    """Largeur d'affichage : terminal ou COLUMNS, sinon repli fixe."""
    return shutil.get_terminal_size(fallback=(FALLBACK_WIDTH, 24)).columns


def _cell(value):
    return value if isinstance(value, tuple) else (value, None)


def _wrap(text: str, width: int) -> list[str]:
    """Découpe `text` sur les espaces et les tirets, au plus `width` par ligne.

    Un mot plus long que la colonne est cassé en dernier recours : la
    colonne reste droite quoi qu'il arrive.
    """
    return textwrap.wrap(text, width=width, break_long_words=True,
                         break_on_hyphens=True) or [""]


def _squeeze(widths: list[int], floors: list[int], budget: int) -> bool:
    """Resserre `widths` à la proportionnelle du jeu de chaque colonne.

    Une colonne très large — la liste des assets chargés — encaisse
    l'essentiel du resserrage ; les colonnes déjà à leur plancher ne
    bougent pas. Retourne False si les planchers dépassent encore le
    budget (alors le tableau dépassera, ou un palier inférieur tentera).
    """
    while sum(widths) > budget:
        rooms = [w - f for w, f in zip(widths, floors)]
        total = sum(rooms)
        if total <= 0:
            return False
        over = sum(widths) - budget
        for i, room in enumerate(rooms):
            if room:
                widths[i] = max(floors[i],
                                widths[i] - max(1, math.ceil(over * room / total)))
    return True


def _word_floors(naturals: list[int], heads: list[str],
                 cells: list[list[str]]) -> list[int]:
    """Plancher « mots entiers » : chaque mot de la colonne tient dedans.

    Les mots plus longs que WORD_MAX (chemins, URLs) sont cassables :
    les garder entiers forcerait des colonnes démesurées.
    """
    longs = []
    for i, h in enumerate(heads):
        words = h.split()
        for row in cells:
            words += row[i].split()
        longs.append(max((len(w) for w in words), default=0))
    return [min(n, max(len(h), MIN_COL, min(long, WORD_MAX)))
            for n, h, long in zip(naturals, heads, longs)]


def _fit_columns(naturals: list[int], heads: list[str],
                 cells: list[list[str]], budget: int) -> list[int]:
    """Largeurs des colonnes pour tenir dans `budget` (hors séparateurs).

    Trois paliers, du plus lisible au plus serré :
    1. chaque mot entier tient dans sa colonne ;
    2. les libellés tiennent, les mots sont cassés aux tirets ;
    3. dernier recours : le tableau tient dans le terminal, cellules
       étroites — c'est toujours mieux qu'un repli sauvage du terminal,
       qui décale tout et rend la table illisible.
    """
    tiers = [
        _word_floors(naturals, heads, cells),
        [min(n, max(len(h), MIN_COL)) for n, h in zip(naturals, heads)],
        [min(n, FLOOR_MIN) for n in naturals],
    ]
    for floors in tiers:
        widths = list(naturals)
        if _squeeze(widths, floors, budget):
            return widths
    return widths


def render_table(headers: list[str], rows: list[list], color: bool | None = None,
                 width: int | None = None) -> list[str]:
    """Tableau aligné : en-tête, séparateur tirets, une ligne par enregistrement.

    Les retours de ligne sont maîtrisés : le texte qui dépasse de sa
    colonne repart sur les lignes suivantes, aligné sous sa colonne —
    les coupures sont choisies (espaces, tirets) et non infligées par le
    terminal, qui repliait les lignes larges en détruisant l'alignement.

    Une cellule est un texte, ou un couple (texte, couleur) avec une clé de
    COLORS. Les largeurs sont calculées sur le texte nu : les codes ANSI
    n'ajoutent rien à la largeur affichée. `width` fixe la largeur totale
    (tests) ; par défaut, celle du terminal.
    """
    if color is None:
        color = use_color()

    heads = [_cell(h) for h in headers]
    body = [[_cell(c) for c in row] for row in rows]
    naturals = [
        max([len(heads[i][0])] + [len(r[i][0]) for r in body])
        for i in range(len(headers))
    ]
    budget = (width or terminal_width()) - 2 * (len(headers) - 1)
    widths = _fit_columns(naturals, [h[0] for h in heads],
                          [[c[0] for c in r] for r in body], max(budget, 1))

    def fmt(row):
        cells = [_wrap(text, w) for (text, _), w in zip(row, widths)]
        lines = []
        for ln in range(max(len(c) for c in cells)):
            parts = []
            for (text, key), w, wrapped in zip(row, widths, cells):
                padded = (wrapped[ln] if ln < len(wrapped) else "").ljust(w)
                if key and color:
                    padded = COLORS[key] + padded + RESET
                parts.append(padded)
            lines.append("  ".join(parts).rstrip())
        return lines

    lines = fmt(heads)
    lines.append("  ".join("-" * w for w in widths))
    for r in body:
        lines += fmt(r)
    return lines


def render_blocks(headers: list[str], rows: list[list], color: bool | None = None,
                  width: int | None = None) -> list[str]:
    """Rendu vertical : un bloc par enregistrement, lisible à toute largeur.

    La première colonne donne le titre du bloc, les suivantes deviennent
    des lignes « LIBELLÉ : valeur » (valeurs alignées, repli avec
    retrait). Toute l'information de la grille y passe — c'est le repli
    du tableau quand les mots entiers n'y tiennent plus, jamais une
    version résumée.
    """
    if color is None:
        color = use_color()
    total = width or terminal_width()

    heads = [_cell(h) for h in headers]
    body = [[_cell(c) for c in row] for row in rows]
    labels = [h[0] for h in heads[1:]]

    lines: list[str] = []
    for i, row in enumerate(body):
        if i:
            lines.append("")
        title, rest = row[0], row[1:]
        for part in _wrap(title[0], total):
            lines.append(COLORS[title[1]] + part + RESET
                         if title[1] and color else part)
        for (text, key), label in zip(rest, labels):
            prefix = f"  {label} : "
            hang = " " * len(prefix)
            for ln, part in enumerate(_wrap(text, max(total - len(prefix), 1))):
                if key and color:
                    part = COLORS[key] + part + RESET
                lines.append((prefix if ln == 0 else hang) + part)
    return lines


def render_listing(headers: list[str], rows: list[list], color: bool | None = None,
                   width: int | None = None) -> list[str]:
    """Tableau si les mots entiers tiennent dedans, blocs verticaux sinon.

    Sous une largeur trop faible, la grille devient illisible (mots
    coupés, colonnes de deux lettres) : on affiche alors un bloc par
    enregistrement, avec toute l'information. C'est le repli vertical —
    jamais le terminal qui reprend la main, ses replis cassent
    l'alignement et la lecture.
    """
    heads = [_cell(h) for h in headers]
    body = [[_cell(c) for c in row] for row in rows]
    naturals = [
        max([len(heads[i][0])] + [len(r[i][0]) for r in body])
        for i in range(len(headers))
    ]
    budget = (width or terminal_width()) - 2 * (len(headers) - 1)
    if _squeeze(list(naturals),
                _word_floors(naturals, [h[0] for h in heads],
                             [[c[0] for c in r] for r in body]),
                max(budget, 1)):
        return render_table(headers, rows, color=color, width=width)
    return render_blocks(headers, rows, color=color, width=width)
