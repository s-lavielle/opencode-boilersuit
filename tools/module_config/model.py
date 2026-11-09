"""Modules, manifeste, règles et génération (code déplacé de tools/module_config.py)."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

from project_context import load_yaml_file  # noqa: E402  (parseur YAML minimal)

from .agents_md import write_agents_rules
from .jsonc import jsonc_to_json, load_jsonc
from .regions import ensure_mcp_region, ensure_rules_region, strip_legacy_rule_entries

MANIFEST = "modules.yaml"
CFG = "opencode.jsonc"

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
        self.plugins = [str(p) for p in (meta.get("plugins") or [])]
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


def plugins_targets(mod: Module) -> list[str]:
    """Chemins relatifs au config-dir visés dans `plugins` pour le module."""
    return [f"./modules/{mod.name}/{p}" for p in mod.plugins]


def sync_rules(config_dir: Path, modules: dict[str, Module], active: list[str]) -> None:
    """Copie règles et plugins des modules actifs, retire ceux des inactifs."""
    base = config_dir / "modules"
    wanted = set(active)
    for name, mod in modules.items():
        dest = base / name
        if name in wanted:
            for r in mod.rules:
                src = mod.dir / r
                if src.is_file():
                    (dest / "rules").mkdir(parents=True, exist_ok=True)
                    shutil.copy2(src, dest / "rules" / src.name)
            for p in mod.plugins:
                src = mod.dir / p
                if src.is_dir():
                    # Copie propre : les fichiers retirés du plugin disparaissent
                    # aussi de l'instance.
                    if (dest / p).is_dir():
                        shutil.rmtree(dest / p)
                    shutil.copytree(src, dest / p)
                elif src.is_file():
                    (dest / p).parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(src, dest / p)
        elif dest.is_dir():
            shutil.rmtree(dest)


# --------------------------------------------------------------- état

def effective_active(config_dir: Path, modules: dict[str, Module]) -> list[str]:
    """Modules actifs : manifeste s'il existe, sinon inféré du opencode.jsonc."""
    active = read_manifest(config_dir)
    if active is not None:
        return active
    return infer_active(config_dir, modules)


def generate(config_dir: Path, modules: dict[str, Module], active: list[str]) -> Path:
    path = config_dir / CFG
    text = path.read_text()
    servers: dict = {}
    rules: list[str] = []
    plugins: list[str] = []
    for name in active:
        mod = modules[name]
        servers.update(mod.servers)
        rules.extend(rules_targets(mod))
        plugins.extend(plugins_targets(mod))
    text = ensure_mcp_region(text, servers, plugins)
    text = ensure_rules_region(text, rules)
    # Les règles de modules ne doivent jamais être chargées deux fois :
    # les entrées legacy pointant vers rules/<fichier> sont retirées.
    owned = {Path(r).name for mod in modules.values() for r in mod.rules}
    text = strip_legacy_rule_entries(text, owned)
    path.write_text(text)
    sync_rules(config_dir, modules, active)
    # Règles assemblées dans le AGENTS.md : seul canal de chargement
    # fiable sous OpenCode v2 (champ `instructions` non consommé).
    write_agents_rules(config_dir)
    return path
