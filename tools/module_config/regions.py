"""Régions générées du opencode.jsonc.

Les marqueurs identifient la région dans les fichiers des instances ;
les anciens marqueurs (générations précédentes de la commande) sont
toujours reconnus à la lecture : la région est remplacée au marqueur
près, les instances existantes se remettent à jour d'elles-mêmes.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from .jsonc import find_top_level_key, insert_entry

# ----------------------------------------------------------- génération

BEGIN_MCP = ("// BEGIN modules — généré par `boilersuit module` "
             "(ne pas éditer)")
END_MCP = "// END modules"
BEGIN_MODULE_RULES = ("// BEGIN module-rules — généré par `boilersuit module` "
                      "(ne pas éditer)")
END_MODULE_RULES = "// END module-rules"
BEGIN_CORE_RULES = ("// BEGIN rules — généré par `boilersuit module` "
                    "(ne pas éditer)")
END_CORE_RULES = "// END rules"
BEGIN_PROVIDERS = ("// BEGIN providers — généré par `boilersuit provider` "
                   "(ne pas éditer)")
END_PROVIDERS = "// END providers"

# Marqueurs de début historiques : reconnus à la lecture, jamais réécrits.
# Trois générations : `boilersuit module` (avant le renommage de la commande
# `asset` en `module`, 2026-12-18), `opencode-project-py asset` (avant le
# renommage de la commande en `boilersuit`, 2026-11-19) et les formes de
# l'ancien découpage par commandes (`opencode-project module|rule`).
LEGACY_BEGINS = {
    BEGIN_MCP: (
        "// BEGIN modules — généré par `boilersuit asset` (ne pas éditer)",
        "// BEGIN modules — généré par `opencode-project-py asset` (ne pas éditer)",
        "// BEGIN modules — généré par `opencode-project module` (ne pas éditer)",
    ),
    BEGIN_MODULE_RULES: (
        "// BEGIN module-rules — généré par `boilersuit asset` (ne pas éditer)",
        "// BEGIN module-rules — généré par `opencode-project-py asset` (ne pas éditer)",
        ("// BEGIN module-rules — généré par "
         "`opencode-project module` (ne pas éditer)"),
    ),
    BEGIN_CORE_RULES: (
        "// BEGIN rules — généré par `boilersuit asset` (ne pas éditer)",
        "// BEGIN rules — généré par `opencode-project-py asset` (ne pas éditer)",
        "// BEGIN rules — généré par `opencode-project rule` (ne pas éditer)",
    ),
}


def region_begin(text: str, begin: str) -> str | None:
    """Marqueur de début réellement présent : actuel, sinon historique."""
    if begin in text:
        return begin
    for legacy in LEGACY_BEGINS.get(begin, ()):
        if legacy in text:
            return legacy
    return None


def render_mcp_block(servers: dict, plugins: list | None = None, indent: str = "  ") -> str:
    body = json.dumps({"servers": servers}, indent=2, ensure_ascii=False)
    body = "\n".join(indent + line for line in body.splitlines()).lstrip()
    lines = [f'{indent}{BEGIN_MCP}', f'{indent}"mcp": {body},']
    if plugins:
        plist = json.dumps(plugins, indent=2, ensure_ascii=False)
        plist = "\n".join(indent + line for line in plist.splitlines()).lstrip()
        lines.append(f'{indent}"plugins": {plist},')
    lines.append(f'{indent}{END_MCP}')
    return "\n".join(lines)


def render_rules_lines(paths: list[str], begin: str = BEGIN_MODULE_RULES,
                       end: str = END_MODULE_RULES, indent: str = "    ") -> str:
    lines = [f"{indent}{begin}"]
    for p in paths:
        lines.append(f'{indent}"{p}",')
    lines.append(f"{indent}{end}")
    return "\n".join(lines)


def splice(text: str, region: str, begin: str, end: str) -> str:
    b = text.find(begin)
    e = text.find(end)
    if b == -1 or e == -1 or e < b:
        raise ValueError(f"marqueurs introuvables : {begin!r}..{end!r}")
    line_start = text.rfind("\n", 0, b) + 1
    if not text[line_start:b].strip():
        b = line_start
    return text[:b] + region + text[e + len(end):]


def has_markers(text: str, begin: str, end: str) -> bool:
    found = region_begin(text, begin)
    return bool(found) and end in text and text.index(found) < text.index(end)


def ensure_mcp_region(text: str, servers: dict, plugins: list | None = None) -> str:
    found = region_begin(text, BEGIN_MCP)
    if found and END_MCP in text:
        return splice(text, render_mcp_block(servers, plugins), found, END_MCP)
    start, end = find_top_level_key(text, "mcp")
    line_start = text.rfind("\n", 0, start) + 1
    if not text[line_start:start].strip():
        start = line_start
    j = end
    while j < len(text) and text[j] in " \t\r\n":
        j += 1
    if j < len(text) and text[j] == ",":
        end = j + 1
    return text[:start] + render_mcp_block(servers, plugins) + text[end:]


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


def ensure_rules_region(text: str, paths: list[str], begin: str = BEGIN_MODULE_RULES,
                        end: str = END_MODULE_RULES) -> str:
    found = region_begin(text, begin)
    if found and end in text:
        return splice(text, render_rules_lines(paths, begin, end), found, end)
    start, close = find_top_level_key(text, "instructions")
    insert_at = close - 1
    before = text[:insert_at]
    stripped = before.rstrip()
    tail_ws = before[len(stripped):]
    if stripped.endswith(","):
        stripped = stripped[:-1]
        sep = ",\n"
    elif stripped.endswith("["):
        sep = "\n"  # tableau vide : pas de virgule initiale
    else:
        sep = ",\n"
    # La ] de fermeture ne doit jamais atterrir sur la ligne du marqueur
    # de fin (le strip de commentaires l'avaleraient avec lui).
    region = sep + render_rules_lines(paths, begin, end) + (tail_ws or "\n")
    return stripped + region + text[insert_at:]


def strip_legacy_rule_entries(text: str, basenames: set[str]) -> str:
    """Retire des instructions les entrées legacy « ~/rules/<fichier> » pour
    les règles désormais portées par un module (hors régions générées)."""
    out: list[str] = []
    in_region = False
    for line in text.splitlines(keepends=True):
        stripped = line.strip()
        if stripped.startswith("// BEGIN"):
            in_region = True
        if not in_region:
            m = re.match(r'^\s*"([^"]+)"\s*,?\s*$', line)
            if m and "/modules/" not in m.group(1) and Path(m.group(1)).name in basenames:
                continue  # entrée legacy : la règle est portée par son module
        out.append(line)
        if stripped.startswith("// END"):
            in_region = False
    return "".join(out)
