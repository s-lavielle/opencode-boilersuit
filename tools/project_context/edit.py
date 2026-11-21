"""Édition ciblée d'une valeur scalaire dans `project-context.yaml`.

Remplace la valeur d'une clé repérée par son chemin pointé
(`urls.local`) sans réécrire le fichier : commentaires, ordre et mise
en forme du reste du texte sont préservés — le contexte projet est un
document rédigé, pas un artefact généré.

Un chemin absent, traversant une liste ou pointant sur un bloc
(mapping / séquence) n'est pas écrit : il reste à renseigner
manuellement (`scalar_line` renvoie None). Les valeurs sont écrites en
double guillemets, avec les échappements que le parseur de
`project_context.yaml` sait relire.
"""

from __future__ import annotations

from .yaml import (
    YamlError,
    _is_sequence_item,
    _scan_key_end,
    _significant_lines,
    _split_key,
)


def quote_scalar(value: str) -> str:
    """Scalaire doublement quoté, échappements minimaux (reliable par yaml.py)."""
    escaped = value.replace("\\", "\\\\").replace('"', '\\"')
    return f'"{escaped}"'


def _find_leaf(text: str, path: str):
    """(numéro de ligne, contenu de la ligne) de la feuille `path`.

    None si le chemin est absent, traverse une liste, ou pointe sur un
    bloc (un parent ne peut être un scalaire, une feuille ne peut être
    un mapping ou une séquence).
    """
    try:
        lines = _significant_lines(text)
    except YamlError:
        return None

    segments = path.split(".")
    pos = 0
    parent_indent = -1

    for depth, segment in enumerate(segments):
        found = None
        j = pos
        while j < len(lines):
            indent, content, num = lines[j]
            if indent <= parent_indent:
                break  # fin du bloc parent
            if _is_sequence_item(content):
                return None  # chemin traversant une liste
            try:
                key, value = _split_key(content, num)
            except YamlError:
                return None
            if key == segment:
                found = (j, indent, value)
                break
            j += 1  # clé sœur : on saute son bloc éventuel
            while j < len(lines) and lines[j][0] > indent:
                j += 1
        if found is None:
            return None

        j, indent, value = found
        if depth < len(segments) - 1:
            if value is not None:
                return None  # un scalaire ne peut pas porter d'enfant
            pos = j + 1
            parent_indent = indent
            continue

        # Feuille : scalaire, ou clé vide sans bloc enfant.
        if value is None and j + 1 < len(lines) and lines[j + 1][0] > indent:
            return None
        return lines[j][2], lines[j][1]

    return None


def scalar_line(text: str, path: str) -> int | None:
    """Ligne (1-based) de la feuille scalaire `path`, None si non éditable."""
    found = _find_leaf(text, path)
    return found[0] if found else None


def set_scalar(text: str, path: str, value: str) -> tuple[str, bool]:
    """(nouveau texte, écrit) — remplace la valeur scalaire de `path`."""
    found = _find_leaf(text, path)
    if found is None:
        return text, False

    num, content = found
    raw_lines = text.split("\n")
    raw = raw_lines[num - 1]
    indent = len(raw) - len(raw.lstrip())
    colon = _scan_key_end(content)
    head = raw[: indent + colon + 1]        # « clé: » sans valeur
    tail = raw[indent + len(content):]      # espaces + commentaire éventuel
    raw_lines[num - 1] = f"{head} {quote_scalar(value)}{tail}"
    return "\n".join(raw_lines), True
