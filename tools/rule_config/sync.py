"""Installation et génération des règles dans l'instance.

Copie sans frontmatter dans `<config-dir>/rules/`, puis région
`instructions` du opencode.jsonc ; le AGENTS.md est dépouillé de
l'ancienne région `loaded-rules` (voir `module_config.agents_md` —
pourquoi). Le squelette de synchro est commun (`assets.sync`).
"""

from __future__ import annotations

from pathlib import Path

from assets.sync import sync_copies
from module_config.agents_md import remove_loaded_rules
from module_config.model import CFG
from module_config.regions import (
    BEGIN_CORE_RULES,
    END_CORE_RULES,
    ensure_rules_region,
    strip_legacy_rule_entries,
)

from .catalog import Rule, SUFFIX, strip_frontmatter
from .state import RULES_SUBDIR


def _install(name: str, rule: Rule, base: Path) -> None:
    (base / f"{name}{SUFFIX}").write_text(strip_frontmatter(rule.file.read_text()))


def _remove(name: str, base: Path) -> None:
    (base / f"{name}{SUFFIX}").unlink()


def sync_rules(config_dir: Path, rules: dict[str, Rule], state: set[str],
               actives: dict[str, set[str]]) -> dict:
    """Copie les règles installables, retire les sorties de l'état.

    `actives` : ensembles actifs des familles (« module », « skill »…).
    Les éléments hors catalogue ne sont jamais touchés.
    """
    return sync_copies("rule", config_dir, rules, state, actives,
                       _install, _remove, RULES_SUBDIR, SUFFIX)


def generate(config_dir: Path, rules: dict[str, Rule], state: set[str],
             actives: dict[str, set[str]]) -> dict:
    """Synchronise les copies puis la région `instructions` du opencode.jsonc.

    Seules les règles `bundle: true` (ouverture, conduite de session)
    figurent dans `instructions` : les règles de travail sont livrées par
    les entrées de profil (charge du plugin `profiles`, voir
    `knowledge/project/profils-session.md`) — la session ne porte que le
    contexte du profil choisi. Les entrées manuscrites
    « ~/.config/opencode/rules/<fichier> » sont retirées (hors régions)
    pour éviter tout double chargement. Le AGENTS.md est dépouillé de
    toute région `loaded-rules` (ancien transport du même contenu,
    double injection constatée en session).
    """
    result = sync_rules(config_dir, rules, state, actives)
    path = config_dir / CFG
    if not path.is_file():
        # Instance non initialisée : rien à régénérer (copie seule).
        return result
    text = path.read_text()
    targets = [f"~/.config/opencode/rules/{name}{SUFFIX}"
               for name in result["installed"]
               if name in rules and rules[name].bundle]
    text = ensure_rules_region(text, targets, BEGIN_CORE_RULES, END_CORE_RULES)
    text = strip_legacy_rule_entries(text, {f"{n}{SUFFIX}" for n in rules})
    path.write_text(text)
    result["warnings"] = remove_loaded_rules(config_dir)
    return result
