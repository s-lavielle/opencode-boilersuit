"""Famille « module » : implémente le protocole `assets.kind.Kind`."""

from __future__ import annotations

from assets.kind import Kind
from deps.graph import fmt

from .model import (
    Module,
    effective_active,
    generate as model_generate,
    load_modules,
    post_action,
    read_manifest,
    write_manifest,
)
from .requires import check_requires


class ModuleKind(Kind):
    key = "module"
    label = "module"
    plural = "modules"
    title = "Module"
    caption_active = "Modules actifs"
    none_word = "(aucun)"
    unknown_one = "module inconnu"
    unknown_many = "module(s) inconnu(s)"
    no_manifest_note = "[état inféré du opencode.jsonc]"
    attr = "modules"

    def load(self, roots) -> dict[str, Module]:
        return load_modules(roots)

    def effective_state(self, config_dir, items):
        return set(effective_active(config_dir, items))

    def has_manifest(self, config_dir):
        return config_dir is not None and read_manifest(config_dir) is not None

    def installed(self, config_dir):
        # Pas de copie installée : le module se matérialise dans la
        # config de l'instance (opencode.jsonc), jamais « hors catalogue ».
        return None

    def write_state(self, config_dir, items, state):
        write_manifest(config_dir, items, set(state))

    def generate(self, config_dir, items, state, actives):
        model_generate(config_dir, items, sorted(state))
        return {"active": sorted(state), "pending": {}, "warnings": [], "notes": []}

    def note(self, item, snap):
        return post_action(item)

    def info_lines(self, item, snap):
        lines = []
        if item.requires_env:
            lines.append(f"  variables attendues : {', '.join(item.requires_env)}")
        if item.requires_files:
            lines.append(f"  fichiers hôte : {', '.join(item.requires_files)}")
        if item.requires_bins:
            lines.append(f"  binaires (image) : {', '.join(item.requires_bins)}")
        lines.append(f"  image : {item.image or '(aucune — rien à builder)'}")
        lines.append(f"  MCP : {', '.join(item.servers)}")
        lines.append(f"  règles : {', '.join(item.rules)}")
        return lines

    def check(self, snap):
        from pathlib import Path

        items = self.items(snap)
        scope = snap.wanted[self.key] if snap.config_dir else items
        pending = self.pending_map(snap) if snap.config_dir else {}
        lines = []
        problems = 0
        for name in sorted(n for n in scope if n in items):
            node = fmt((self.key, name))
            if name in pending:
                lines.append(f"EN ATTENTE {node} : nécessite : {', '.join(pending[name])}")
                continue
            details = check_requires(items[name], Path.home())
            if details:
                problems += len(details)
                lines += [f"PROBLEME {node} : {d}" for d in details]
            else:
                mod = items[name]
                reqs = mod.requires_files + mod.requires_env + mod.requires_bins
                lines.append(f"OK {node}" + (f" ({', '.join(reqs)})" if reqs else ""))
        return {"lines": lines, "problems": problems, "pending": pending}


MODULE_KIND = ModuleKind()
