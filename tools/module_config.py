"""Gestion des modules activables d'une instance OpenCode.

Un module (modules/<nom>/ du dépôt) porte ses MCP, ses règles, son
fragment Compose et son script d'installation image. Ce tool maintient,
pour une instance donnée :

- le manifeste d'activation  : <config-dir>/modules.yaml
- les régions générées du opencode.jsonc (bloc `mcp` + règles de modules),
  bornées par des marqueurs ;
- la copie des règles de modules : <config-dir>/modules/<nom>/rules/.

Règles :
- le contenu hors régions du opencode.jsonc n'est JAMAIS modifié ;
- l'absence de manifeste = tous les modules actifs (comportement
  historique) pour les consommateurs (generate, build, compose) ;
- enable/disable infèrent l'état initial depuis le bloc `mcp` existant
  puis écrivent le manifeste (migration implicite).

Usage :
  module_config.py list     --modules-dir D --config-dir C
  module_config.py info     --modules-dir D <nom>
  module_config.py enable   --modules-dir D --config-dir C [--json] <nom>...
  module_config.py disable  --modules-dir D --config-dir C [--cascade] [--json] <nom>...
  module_config.py generate --modules-dir D --config-dir C [--json]
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from project_context import load_yaml_file  # noqa: E402  (parseur YAML minimal)

# --------------------------------------------------------------- JSONC

BEGIN_MCP = "// BEGIN modules — généré par `opencode-project module` (ne pas éditer)"
END_MCP = "// END modules"
BEGIN_RULES = "// BEGIN module-rules — généré par `opencode-project module` (ne pas éditer)"
END_RULES = "// END module-rules"

MANIFEST = "modules.yaml"
CFG = "opencode.jsonc"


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


# ----------------------------------------------------------- génération

def render_mcp_block(servers: dict, indent: str = "  ") -> str:
    body = json.dumps({"servers": servers}, indent=2, ensure_ascii=False)
    body = "\n".join(indent + line for line in body.splitlines()).lstrip()
    return f'{indent}{BEGIN_MCP}\n{indent}"mcp": {body},\n{indent}{END_MCP}'


def render_rules_lines(paths: list[str], indent: str = "    ") -> str:
    lines = [f"{indent}{BEGIN_RULES}"]
    for p in paths:
        lines.append(f'{indent}"{p}",')
    lines.append(f"{indent}{END_RULES}")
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
    return begin in text and end in text and text.index(begin) < text.index(end)


def ensure_mcp_region(text: str, servers: dict) -> str:
    if has_markers(text, BEGIN_MCP, END_MCP):
        return splice(text, render_mcp_block(servers), BEGIN_MCP, END_MCP)
    start, end = find_top_level_key(text, "mcp")
    line_start = text.rfind("\n", 0, start) + 1
    if not text[line_start:start].strip():
        start = line_start
    j = end
    while j < len(text) and text[j] in " \t\r\n":
        j += 1
    if j < len(text) and text[j] == ",":
        end = j + 1
    return text[:start] + render_mcp_block(servers) + text[end:]


def ensure_rules_region(text: str, paths: list[str]) -> str:
    if has_markers(text, BEGIN_RULES, END_RULES):
        return splice(text, render_rules_lines(paths), BEGIN_RULES, END_RULES)
    start, end = find_top_level_key(text, "instructions")
    insert_at = end - 1
    before = text[:insert_at]
    stripped = before.rstrip()
    tail_ws = before[len(stripped):]
    if stripped.endswith(","):
        stripped = stripped[:-1]
    region = ",\n" + render_rules_lines(paths) + tail_ws
    return stripped + region + text[insert_at:]


# ------------------------------------------------------------- modules

class Module:
    def __init__(self, root: Path, name: str):
        self.name = name
        self.dir = root / name
        meta = load_yaml_file(self.dir / "module.yaml") or {}
        self.description = str(meta.get("description", ""))
        self.depends = [str(d) for d in (meta.get("depends") or [])]
        self.rules = [str(r) for r in (meta.get("rules") or [])]
        self.image = str(meta.get("image") or "") or None
        self.compose = str(meta.get("compose") or "") or None
        req = meta.get("requires") or {}
        self.requires_env = [str(e) for e in (req.get("env") or [])]
        self.requires_files = [str(f) for f in (req.get("host_files") or [])]
        self.requires_bins = [str(b) for b in (req.get("binaries") or [])]

    @property
    def servers(self) -> dict:
        return load_jsonc(self.dir / "mcp.jsonc")

    @property
    def compose_file(self) -> Path | None:
        p = self.dir / self.compose if self.compose else None
        return p if p and p.is_file() else None

    @property
    def install_file(self) -> Path | None:
        p = self.dir / self.image if self.image else None
        return p if p and p.is_file() else None


def load_modules(root: Path) -> dict[str, Module]:
    out: dict[str, Module] = {}
    for d in sorted(p for p in root.iterdir() if p.is_dir() and (p / "module.yaml").is_file()):
        out[d.name] = Module(root, d.name)
    return out


def resolve_depends(modules: dict[str, Module], names: list[str]) -> list[str]:
    """Ferme transitivement les dépendances, ordre stable (dépendants après)."""
    order: list[str] = []

    def visit(name: str) -> None:
        if name in order:
            return
        if name not in modules:
            raise KeyError(f"module inconnu : {name}")
        for dep in modules[name].depends:
            visit(dep)
        order.append(name)

    for n in names:
        visit(n)
    return order


# ------------------------------------------------------------ manifeste

def read_manifest(config_dir: Path) -> list[str] | None:
    """Liste des modules actifs, ou None si pas de manifeste (= tous)."""
    path = config_dir / MANIFEST
    if not path.is_file():
        return None
    data = load_yaml_file(path) or {}
    return [str(n) for n in (data.get("active") or [])]


def write_manifest(config_dir: Path, active: list[str]) -> None:
    lines = [
        "# Modules actifs pour cette instance.",
        "# Géré par `opencode-project module enable|disable` — ne pas éditer à la main.",
        "active:",
    ]
    lines += [f"  - {n}" for n in active] if active else []
    (config_dir / MANIFEST).write_text("\n".join(lines) + "\n")


def infer_active(config_dir: Path, modules: dict[str, Module]) -> list[str]:
    """Déduit les modules actifs depuis les serveurs du opencode.jsonc."""
    path = config_dir / CFG
    if not path.is_file():
        return []
    try:
        data = json.loads(jsonc_to_json(path.read_text()))
    except json.JSONDecodeError:
        return []
    servers = set((data.get("mcp") or {}).get("servers") or {})
    active = []
    for name, mod in modules.items():
        mod_servers = set(mod.servers)
        if mod_servers and mod_servers <= servers:
            active.append(name)
    return active


# ---------------------------------------------------------------- règles

def rules_targets(mod: Module) -> list[str]:
    """Chemins ~/… visés dans instructions pour les règles du module."""
    return [f"~/.config/opencode/modules/{mod.name}/{r}" for r in mod.rules]


def sync_rules(config_dir: Path, modules: dict[str, Module], active: list[str]) -> None:
    """Copie les règles des modules actifs, retire celles des inactifs."""
    base = config_dir / "modules"
    wanted = set(active)
    for name, mod in modules.items():
        dest = base / name / "rules"
        if name in wanted:
            dest.mkdir(parents=True, exist_ok=True)
            for r in mod.rules:
                src = mod.dir / r
                if src.is_file():
                    shutil.copy2(src, dest / src.name)
        elif (base / name).is_dir():
            shutil.rmtree(base / name)


# --------------------------------------------------------------- état

def effective_active(config_dir: Path, modules: dict[str, Module]) -> list[str]:
    """Modules actifs : manifeste s'il existe, sinon inféré du opencode.jsonc."""
    active = read_manifest(config_dir)
    if active is not None:
        return active
    return infer_active(config_dir, modules)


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


def generate(config_dir: Path, modules: dict[str, Module], active: list[str]) -> Path:
    path = config_dir / CFG
    text = path.read_text()
    servers: dict = {}
    rules: list[str] = []
    for name in active:
        mod = modules[name]
        servers.update(mod.servers)
        rules.extend(rules_targets(mod))
    text = ensure_mcp_region(text, servers)
    text = ensure_rules_region(text, rules)
    # Les règles de modules ne doivent jamais être chargées deux fois :
    # les entrées legacy pointant vers rules/<fichier> sont retirées.
    owned = {Path(r).name for mod in modules.values() for r in mod.rules}
    text = strip_legacy_rule_entries(text, owned)
    path.write_text(text)
    sync_rules(config_dir, modules, active)
    return path


# ----------------------------------------------------------------- CLI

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


def cmd_list(args, modules: dict[str, Module]) -> dict:
    config_dir = Path(args.config_dir) if args.config_dir else None
    active = effective_active(config_dir, modules) if config_dir else None
    explicit = read_manifest(config_dir) is not None if config_dir else False
    state_color = {"actif": "vert", "inactif": "rouge", "disponible": "jaune"}
    rows = []
    table_rows = []
    for name, mod in modules.items():
        state = "disponible" if active is None else ("actif" if name in active else "inactif")
        action = post_action(mod)
        rows.append({"name": name, "state": state,
                     "post_action": action, "description": mod.description})
        table_rows.append([name, (state, state_color[state]),
                           action, truncate(mod.description, DESC_MAX)])
    lines = (
        render_table(["MODULE", "ÉTAT", "APRÈS ACTIVATION", "DESCRIPTION"],
                     table_rows, color=use_color() and not args.json)
        if rows else ["(aucun module)"]
    )
    lines.append("")
    if active is None:
        lines.append("(pas de projet : ajouter <projet> pour voir l'état d'activation)")
    else:
        lines.append(
            f"Actifs : {', '.join(active) if active else '(aucun)'}"
            + ("" if explicit else "  [état inféré du opencode.jsonc]")
        )
    return {"lines": lines, "rows": rows, "active": active or [], "explicit": explicit}


def cmd_info(args, modules: dict[str, Module]) -> dict:
    name = args.names[0]
    if name not in modules:
        raise SystemExit(f"module inconnu : {name}")
    mod = modules[name]
    lines = [f"Module : {mod.name}", f"  {mod.description}"]
    if mod.depends:
        lines.append(f"  dépend de : {', '.join(mod.depends)}")
    if mod.requires_env:
        lines.append(f"  variables attendues : {', '.join(mod.requires_env)}")
    if mod.requires_files:
        lines.append(f"  fichiers hôte : {', '.join(mod.requires_files)}")
    if mod.requires_bins:
        lines.append(f"  binaires (image) : {', '.join(mod.requires_bins)}")
    lines.append(f"  image : {mod.image or '(aucune — rien à builder)'}")
    lines.append(f"  MCP : {', '.join(mod.servers)}")
    lines.append(f"  règles : {', '.join(mod.rules)}")
    return {"lines": lines}


def check_requires(mod: Module, home: Path) -> list[str]:
    warnings = []
    for f in mod.requires_files:
        target = Path(f.replace("~", str(home), 1)) if f.startswith("~") else Path(f)
        if not target.exists():
            warnings.append(f"{mod.name} : fichier hôte manquant — {f}")
    return warnings


def cmd_enable(args, modules: dict[str, Module]) -> dict:
    config_dir = Path(args.config_dir)
    active = effective_active(config_dir, modules)
    missing = [n for n in args.names if n not in modules]
    if missing:
        raise SystemExit(f"module(s) inconnu(s) : {', '.join(missing)}")
    wanted = resolve_depends(modules, active + args.names)
    warnings = []
    for name in wanted:
        warnings += check_requires(modules[name], Path.home())
    write_manifest(config_dir, wanted)
    generate(config_dir, modules, wanted)
    to_build = [n for n in wanted if modules[n].install_file]
    lines = [f"Modules actifs : {', '.join(wanted)}"]
    lines += [f"AVERTISSEMENT {w}" for w in warnings]
    if to_build:
        lines.append(
            "NOTE modules avec installation image : "
            + ", ".join(to_build)
            + " — un rebuild est nécessaire (`opencode-project build <projet>`)."
        )
    return {"lines": lines, "active": wanted, "warnings": warnings, "build": to_build}


def cmd_disable(args, modules: dict[str, Module]) -> dict:
    config_dir = Path(args.config_dir)
    active = effective_active(config_dir, modules)
    missing = [n for n in args.names if n not in modules]
    if missing:
        raise SystemExit(f"module(s) inconnu(s) : {', '.join(missing)}")
    removed = set(args.names)
    dependents = [
        n for n in active
        if n not in removed and not set(resolve_depends(modules, [n])).isdisjoint(removed)
    ]
    if dependents and not args.cascade:
        raise SystemExit(
            "refus : encore requis par " + ", ".join(dependents)
            + " (utiliser --cascade pour désactiver aussi ces modules)"
        )
    kept = [n for n in active if n not in removed and n not in dependents]
    write_manifest(config_dir, kept)
    generate(config_dir, modules, kept)
    return {"lines": [f"Modules actifs : {', '.join(kept) if kept else '(aucun)'}"],
            "active": kept, "removed": sorted(removed | set(dependents))}


def cmd_generate(args, modules: dict[str, Module]) -> dict:
    config_dir = Path(args.config_dir)
    active = effective_active(config_dir, modules)
    generate(config_dir, modules, active)
    return {"lines": [f"Régénéré ({', '.join(active) if active else 'aucun module'})"]} \
        if not args.json else {"active": active}


def cmd_active(args, modules: dict[str, Module]) -> dict:
    """Liste brute des modules actifs (consommée par le script shell)."""
    config_dir = Path(args.config_dir) if args.config_dir else None
    active = effective_active(config_dir, modules) if config_dir else list(modules)
    return {"lines": active, "active": active}


def cmd_refresh_rules(args, modules: dict[str, Module]) -> dict:
    """Re-copie les règles des modules actifs (sans toucher à la config)."""
    config_dir = Path(args.config_dir)
    active = effective_active(config_dir, modules)
    sync_rules(config_dir, modules, active)
    return {"lines": [f"Règles resynchronisées ({', '.join(active) if active else 'aucun module'})"],
            "active": active}


def cmd_servers(args, modules: dict[str, Module]) -> dict:
    """Noms des serveurs MCP des modules actifs, un par ligne."""
    config_dir = Path(args.config_dir) if args.config_dir else None
    active = effective_active(config_dir, modules) if config_dir else list(modules)
    names: list[str] = []
    for name in active:
        names.extend(modules[name].servers)
    return {"lines": names, "servers": names}


def cmd_check(args, modules: dict[str, Module]) -> dict:
    """Vérifie les prérequis des modules actifs (diagnostic)."""
    config_dir = Path(args.config_dir)
    active = effective_active(config_dir, modules)
    problems = 0
    lines = []
    for name in active:
        mod = modules[name]
        warnings = check_requires(mod, Path.home())
        if warnings:
            problems += len(warnings)
            lines += [f"PROBLEME {w}" for w in warnings]
        else:
            reqs = mod.requires_files + mod.requires_env + mod.requires_bins
            lines.append(f"OK {name}" + (f" ({', '.join(reqs)})" if reqs else ""))
    return {"lines": lines, "problems": problems}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("action",
                    choices=["list", "info", "enable", "disable", "generate",
                             "active", "servers", "check", "refresh-rules"])
    ap.add_argument("--modules-dir", required=True)
    ap.add_argument("--config-dir")
    ap.add_argument("--cascade", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("names", nargs="*")
    args = ap.parse_intermixed_args(argv)

    modules = load_modules(Path(args.modules_dir))

    if args.action == "info":
        payload = cmd_info(args, modules)
    elif args.action == "list":
        payload = cmd_list(args, modules)
    elif args.action == "enable":
        payload = cmd_enable(args, modules)
    elif args.action == "disable":
        payload = cmd_disable(args, modules)
    elif args.action == "active":
        payload = cmd_active(args, modules)
    elif args.action == "servers":
        payload = cmd_servers(args, modules)
    elif args.action == "check":
        payload = cmd_check(args, modules)
    elif args.action == "refresh-rules":
        payload = cmd_refresh_rules(args, modules)
    else:
        payload = cmd_generate(args, modules)

    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        for line in payload.get("lines", []):
            print(line)
    return 1 if payload.get("problems") else 0


if __name__ == "__main__":
    raise SystemExit(main())
