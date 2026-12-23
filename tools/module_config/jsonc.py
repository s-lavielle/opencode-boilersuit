"""Lecture et analyse JSONC (code déplacé de tools/module_config.py)."""

from __future__ import annotations

import json
import re
from pathlib import Path

# --------------------------------------------------------------- JSONC


def strip_jsonc(text: str) -> str:
    """Retire les commentaires // et /* */ hors chaînes."""
    out: list[str] = []
    i, n = 0, len(text)
    in_str = False
    while i < n:
        c = text[i]
        if in_str:
            out.append(c)
            if c == "\\" and i + 1 < n:
                out.append(text[i + 1])
                i += 2
                continue
            if c == '"':
                in_str = False
            i += 1
            continue
        if c == '"':
            in_str = True
            out.append(c)
            i += 1
            continue
        if c == "/" and i + 1 < n and text[i + 1] == "/":
            while i < n and text[i] != "\n":
                i += 1
            continue
        if c == "/" and i + 1 < n and text[i + 1] == "*":
            i += 2
            while i + 1 < n and not (text[i] == "*" and text[i + 1] == "/"):
                i += 1
            i += 2
            continue
        out.append(c)
        i += 1
    return "".join(out)


def jsonc_to_json(text: str) -> str:
    """JSONC -> JSON strict : commentaires et virgules finales retirés."""
    text = strip_jsonc(text)
    out = list(text)
    i, n = 0, len(text)
    in_str = False
    while i < n:
        c = text[i]
        if in_str:
            if c == "\\":
                i += 2
                continue
            if c == '"':
                in_str = False
            i += 1
            continue
        if c == '"':
            in_str = True
            i += 1
            continue
        if c == ",":
            j = i + 1
            while j < n and text[j] in " \t\r\n":
                j += 1
            if j < n and text[j] in "}]":
                out[i] = " "
        i += 1
    return "".join(out)


def load_jsonc(path: Path) -> dict:
    return json.loads(jsonc_to_json(path.read_text()))


def _mask_comments(text: str) -> str:
    out = list(text)
    i, n = 0, len(text)
    in_str = False
    while i < n:
        c = text[i]
        if in_str:
            if c == "\\":
                i += 2
                continue
            if c == '"':
                in_str = False
            i += 1
            continue
        if c == '"':
            in_str = True
            i += 1
            continue
        if c == "/" and i + 1 < n and text[i + 1] == "/":
            while i < n and text[i] != "\n":
                out[i] = " "
                i += 1
            continue
        if c == "/" and i + 1 < n and text[i + 1] == "*":
            i += 2
            while i + 1 < n and not (text[i] == "*" and text[i + 1] == "/"):
                out[i] = " " if text[i] != "\n" else "\n"
                i += 1
            if i < n:
                out[i] = " "
            if i + 1 < n:
                out[i + 1] = " "
            i += 2
            continue
        i += 1
    return "".join(out)


def _scan(text: str, open_pos: int) -> int:
    depth = 0
    i, n = open_pos, len(text)
    in_str = False
    while i < n:
        c = text[i]
        if in_str:
            if c == "\\":
                i += 2
                continue
            if c == '"':
                in_str = False
            i += 1
            continue
        if c == '"':
            in_str = True
        elif c == "/" and i + 1 < n and text[i + 1] == "/":
            while i < n and text[i] != "\n":
                i += 1
            continue
        elif c == "/" and i + 1 < n and text[i + 1] == "*":
            i += 2
            while i + 1 < n and not (text[i] == "*" and text[i + 1] == "/"):
                i += 1
            i += 2
            continue
        elif c in "{[":
            depth += 1
        elif c in "}]":
            depth -= 1
            if depth == 0:
                return i
        i += 1
    raise ValueError("bloc non refermé")


def find_top_level_key(text: str, key: str) -> tuple[int, int]:
    """(début de la clé, fin de la valeur) pour une clé de premier niveau."""
    m = re.search(r'"%s"\s*:' % re.escape(key), _mask_comments(text))
    if not m:
        raise KeyError(f"clé absente : {key}")
    val_start = text.index(":", m.start()) + 1
    while text[val_start] in " \t\r\n":
        val_start += 1
    if text[val_start] not in "{[":
        raise ValueError(f"valeur non structurée pour {key}")
    return m.start(), _scan(text, val_start) + 1


# ------------------------------------------------- édition ciblée
#
# Localiser et remplacer des entrées sans reformater le reste du fichier :
# commentaires et mise en forme survivent à l'édition. Les positions sont
# calculées sur le texte masqué (commentaires effacés, positions gardées)
# et restent valables sur le texte d'origine.


def mask_comments(text: str) -> str:
    """Le texte où les commentaires sont des espaces (positions inchangées).

    Les recherches y voient le JSON seul : un `//` dans une chaîne ou un
    `"` dans un commentaire ne trompe plus personne.
    """
    return _mask_comments(text)


def _string_end(text: str, start: int) -> int:
    """Position du guillemet fermant de la chaîne ouverte à `start`."""
    i = start + 1
    while i < len(text):
        if text[i] == "\\":
            i += 2
            continue
        if text[i] == '"':
            return i
        i += 1
    raise ValueError("chaîne non refermée")


def _value_end(text: str, pos: int) -> int:
    """Fin de la valeur qui commence après `pos` (blancs sautés)."""
    while pos < len(text) and text[pos] in " \t\r\n":
        pos += 1
    if pos >= len(text):
        raise ValueError("valeur absente")
    if text[pos] in "{[":
        return _scan(text, pos) + 1
    if text[pos] == '"':
        return _string_end(text, pos) + 1
    i = pos
    while i < len(text) and text[i] not in ",}]":
        i += 1
    while i > pos and text[i - 1] in " \t\r\n":
        i -= 1
    return i


def _value_start(text: str, entry: tuple[int, int]) -> int:
    """Position du premier caractère de la valeur d'une entrée."""
    masked = _mask_comments(text)
    k = _string_end(masked, entry[0]) + 1
    while masked[k] in " \t\r\n":
        k += 1
    k += 1  # les deux-points
    while masked[k] in " \t\r\n":
        k += 1
    return k


def top_level_entry(text: str, key: str) -> tuple[int, int] | None:
    """(début de la clé, fin de la valeur) d'une entrée de premier niveau.

    Comme `find_top_level_key`, mais pour toute valeur — scalaire comprise
    — et sans confondre les clés homonymes imbriquées : le scan suit la
    profondeur des blocs. None si la clé est absente.
    """
    masked = _mask_comments(text)
    n, depth, i = len(masked), 0, 0
    while i < n:
        c = masked[i]
        if c == '"':
            end = _string_end(masked, i)
            k = end + 1
            while k < n and masked[k] in " \t\r\n":
                k += 1
            if depth == 1 and k < n and masked[k] == ":" and masked[i + 1:end] == key:
                return i, _value_end(masked, k + 1)
            i = end + 1
            continue
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
        i += 1
    return None


def insert_entry(text: str, rendered: str, indent: str = "  ") -> str:
    """Insère une entrée de premier niveau juste après l'accolade ouvrante.

    Emplacement volontaire : le début du fichier, jamais dans une région
    générée (qui se réécrit entièrement et effacerait l'entrée). La virgule
    finale est toujours écrite : JSONC l'accepte, et l'entrée suivante
    reste séparée.
    """
    pos = _mask_comments(text).index("{") + 1
    return text[:pos] + f"\n{indent}{rendered}," + text[pos:]


def set_path_string(text: str, path: tuple[str, ...], value: str) -> str:
    """Pose `"a": {"b": … "z": "value"}` sans toucher au reste du texte.

    Entrée existante : valeur remplacée sur place. Entrée absente : créée
    avec ses objets intermédiaires, juste après l'accolade ouvrante de
    l'objet parent (hors régions générées, voir `insert_entry`).
    """
    key = path[0]
    rendered_val = json.dumps(value, ensure_ascii=False)
    entry = top_level_entry(text, key)
    if len(path) == 1:
        rendered = f"{json.dumps(key)}: {rendered_val}"
        if entry:
            return text[:entry[0]] + rendered + text[entry[1]:]
        return insert_entry(text, rendered)
    if entry:
        vstart = _value_start(text, entry)
        if text[vstart] != "{":
            raise ValueError(f"valeur non structurée pour {key}")
        sub = text[vstart:entry[1]]
        return text[:vstart] + set_path_string(sub, path[1:], value) + text[entry[1]:]
    inner = rendered_val
    for k in reversed(path[1:]):
        inner = "{" + json.dumps(k) + ": " + inner + "}"
    return insert_entry(text, f"{json.dumps(key)}: {inner}")


def remove_path(text: str, path: tuple[str, ...]) -> str:
    """Retire l'entrée de chemin donné, en élaguant les objets devenus vides."""
    key = path[0]
    entry = top_level_entry(text, key)
    if not entry:
        return text
    if len(path) == 1:
        return _remove_entry(text, entry)
    vstart = _value_start(text, entry)
    if text[vstart] != "{":
        return text
    sub = text[vstart:entry[1]]
    new_sub = remove_path(sub, path[1:])
    text = text[:vstart] + new_sub + text[entry[1]:]
    if not _object_empty(new_sub):
        return text
    entry = top_level_entry(text, key)  # les positions ont bougé
    return _remove_entry(text, entry) if entry else text


def _remove_entry(text: str, entry: tuple[int, int]) -> str:
    """Retire l'entrée (clé + valeur) avec sa virgule, ligne comprise si vide."""
    masked = _mask_comments(text)
    start, end = entry
    j = end
    while j < len(masked) and masked[j] in " \t\r\n":
        j += 1
    if j < len(masked) and masked[j] == ",":
        end = j + 1
    else:
        i = start - 1
        while i >= 0 and masked[i] in " \t\r\n":
            i -= 1
        if i >= 0 and masked[i] == ",":
            start = i
    line_start = text.rfind("\n", 0, start) + 1
    line_end = text.find("\n", end)
    if line_end == -1:
        line_end = len(text)
    if not text[line_start:start].strip() and not text[end:line_end].strip():
        start = line_start
        end = min(line_end + 1, len(text))
    return text[:start] + text[end:]


def _object_empty(text: str) -> bool:
    """True si l'objet passé ne contient que des blancs et des commentaires."""
    masked = _mask_comments(text).strip()
    return (masked.startswith("{") and masked.endswith("}")
            and not masked[1:-1].strip())
