"""Édition ciblée de la base du gabarit (`config/opencode.jsonc`).

L'artefact d'instance n'a plus de régions générées : il est résolu en
entier (voir `config_resolve`). Reste l'édition **ciblée** de la base —
la commande `boilersuit provider` y écrit la clé `providers` sans
reformater le reste du fichier : les marqueurs délimitent son bloc, et
le repli sans marqueurs prend la clé elle-même pour région (config
artisanale).
"""

from __future__ import annotations

import json

from .jsonc import find_top_level_key, insert_entry

BEGIN_PROVIDERS = ("// BEGIN providers — généré par `boilersuit provider` "
                   "(ne pas éditer)")
END_PROVIDERS = "// END providers"


def region_begin(text: str, begin: str) -> str | None:
    """Marqueur de début présent, sinon None."""
    return begin if begin in text else None


def splice(text: str, region: str, begin: str, end: str) -> str:
    b = text.find(begin)
    e = text.find(end)
    if b == -1 or e == -1 or e < b:
        raise ValueError(f"marqueurs introuvables : {begin!r}..{end!r}")
    line_start = text.rfind("\n", 0, b) + 1
    if not text[line_start:b].strip():
        b = line_start
    return text[:b] + region + text[e + len(end):]


def render_providers_block(providers: dict, indent: str = "  ") -> str:
    body = json.dumps(providers, indent=2, ensure_ascii=False)
    body = "\n".join(indent + line for line in body.splitlines()).lstrip()
    lines = [f'{indent}{BEGIN_PROVIDERS}', f'{indent}"providers": {body},',
             f'{indent}{END_PROVIDERS}']
    return "\n".join(lines)


def ensure_providers_region(text: str, providers: dict) -> str:
    """La région `providers` du texte, remplie avec `providers`.

    Trois cas : marqueurs présents (remplacement au marqueur près), clé
    `providers` existante sans marqueurs (le bloc devient la région), ni
    l'un ni l'autre (l'entrée vide est créée puis habillée). Le dernier ne
    se présente pas sur un gabarit géré : repli pour config artisanale.
    """
    found = region_begin(text, BEGIN_PROVIDERS)
    if found and END_PROVIDERS in text:
        return splice(text, render_providers_block(providers), found, END_PROVIDERS)
    try:
        start, end = find_top_level_key(text, "providers")
    except KeyError:
        text = insert_entry(text, '"providers": {}')
        start, end = find_top_level_key(text, "providers")
    line_start = text.rfind("\n", 0, start) + 1
    if not text[line_start:start].strip():
        start = line_start
    j = end
    while j < len(text) and text[j] in " \t\r\n":
        j += 1
    if j < len(text) and text[j] == ",":
        end = j + 1
    return text[:start] + render_providers_block(providers) + text[end:]
