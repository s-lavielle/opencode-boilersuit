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
