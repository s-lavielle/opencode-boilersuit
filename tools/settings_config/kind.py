"""Famille « fragment de contexte » : protocole `assets.kind.Kind`.

Le catalogue, l'état et l'assemblage du schéma vivent dans
`project_settings` (partagés avec le validateur) ; cet adaptateur les
pilote pour la commande `asset`.
"""

from __future__ import annotations

from pathlib import Path

from assets.kind import Kind, check_state
from assets.sync import installable
from deps.graph import fmt
from project_settings.assembly import check_fragments, generate_schema, leaf_paths
from project_settings.catalog import load_fragments
from project_settings.state import (
    effective_state,
    has_manifest,
    read_manifest,
    socle_names,
    split_state,
    write_manifest,
)


def _consumers(snap, name: str) -> list[str]:
    """Assets qui exploitent le fragment (arêtes inverses du graphe)."""
    return sorted(
        fmt(node) for node in snap.graph.devices
        if ("settings", name) in snap.graph.deps(node)
    )


class ContextKind(Kind):
    key = "settings"
    label = "fragment"
    plural = "fragments"
    title = "Fragment"
    caption_active = "Fragments actifs"
    none_word = "(aucun)"
    unknown_one = "fragment inconnu"
    unknown_many = "fragment(s) inconnu(s)"
    no_manifest_note = "[sans manifeste : dérivé]"
    attr = "settings"

    def load(self, roots) -> dict:
        return load_fragments(roots)

    def effective_state(self, config_dir, items, closure=None):
        return effective_state(config_dir, items, closure)

    def has_manifest(self, config_dir):
        return has_manifest(config_dir)

    def installed(self, config_dir):
        # Pas de copie installée : le fragment se matérialise dans le
        # schéma assemblé (IDE).
        return None

    def write_state(self, config_dir, items, state, closure=None):
        enabled, disabled = split_state(items, state, closure)
        write_manifest(config_dir, enabled, disabled)

    def generate(self, config_dir, items, state, actives):
        result = generate_schema(config_dir, items, state)
        _, pending = installable(self.key, items, state, actives)
        return {
            "active": result["active"],
            "pending": pending,
            "warnings": [],
            "notes": [f"Schéma assemblé : {result['schema']}"],
        }

    def note(self, item, snap):
        """Consommateurs + dérogation éventuelle (modèle dérivé)."""
        parts = []
        consumers = _consumers(snap, item.name)
        parts.append(
            f"consommé par : {', '.join(consumers)}" if consumers else "—")
        if snap.config_dir:
            enabled, disabled = read_manifest(snap.config_dir) or ([], [])
            if item.name in disabled:
                parts.append("dérogation : retrait")
            elif (item.name in enabled
                  and item.name not in socle_names(self.items(snap))):
                parts.append("dérogation : ajout")
        return " ; ".join(parts)

    def info_lines(self, item, snap):
        lines = []
        consumers = _consumers(snap, item.name)
        if consumers:
            lines.append(f"  consommé par : {', '.join(consumers)}")
        lines.append("  apporte : " + (", ".join(leaf_paths(item.contribution)) or "—"))
        fichiers = sorted(p.name for p in item.dir.iterdir())
        lines.append(f"  fichiers : {', '.join(fichiers)}")
        return lines

    def check(self, snap):
        problems = check_fragments(self.items(snap))
        base = check_state(self, snap)
        lines = [f"ERREUR {p}" for p in problems] + base["lines"]
        # Garde-fou du modèle dérivé : un fragment ni de socle ni consommé
        # ne sera jamais actif sans dérogation explicite — presque toujours
        # un oubli de `depends.settings` côté catalogue. Avertissement, pas
        # erreur : un fragment piloté seul par l'utilisateur est légitime.
        socle = socle_names(self.items(snap))
        for name in sorted(self.items(snap)):
            if name not in socle and not _consumers(snap, name):
                lines.append(
                    f"AVERTISSEMENT settings:{name} : sans consommateur ni "
                    "socle — jamais actif sans dérogation (oubli de "
                    "depends.settings ?)")
        return {
            "lines": lines,
            "problems": len(problems),
            "pending": base["pending"],
        }


CONTEXT_KIND = ContextKind()
