"""Assemblage des règles actives dans le AGENTS.md de l'instance.

Pourquoi : le champ `instructions` du opencode.jsonc est accepté par
OpenCode v2 mais ses entrées ne sont jamais chargées en session
(régression upstream #51341, PR corrective #51422 non livrée). Seuls les
fichiers `AGENTS.md` sont injectés dans le contexte du modèle.

Contournement : le contenu des fichiers de règles listés dans
`instructions` est assemblé dans une région générée du AGENTS.md de
l'instance, entre marqueurs. Le champ `instructions` reste la liste de
référence de ce qui s'applique ; le AGENTS.md n'en est que le transport.

Retour arrière : quand OpenCode chargera à nouveau `instructions`
(montée de version au-delà de la correction upstream), supprimer la
région générée du AGENTS.md — les règles se rechargeront via
`instructions`, sans double injection.

Règles :
- la région entre marqueurs est entièrement régénérée à chaque sync /
  asset generate / asset refresh-rules ;
- une entrée non résolue (URL, glob, fichier absent) est signalée en
  avertissement et ignorée : ne jamais inventer de contenu ;
- le contenu hors région du AGENTS.md n'est jamais modifié.
"""

from __future__ import annotations

from pathlib import Path

from .jsonc import load_jsonc
from .regions import splice

CFG = "opencode.jsonc"
AGENTS = "AGENTS.md"

BEGIN = ("<!-- BEGIN loaded-rules — généré par `boilersuit asset` "
         "(ne pas éditer) -->")
END = "<!-- END loaded-rules -->"

# Marqueurs historiques : reconnus à la lecture, jamais réécrits.
# `opencode-project-py asset` = avant le renommage en `boilersuit`
# (2026-11-19) ; `opencode-project` = ancien découpage par commandes.
LEGACY_BEGINS = (
    "<!-- BEGIN loaded-rules — généré par `opencode-project-py asset` "
    "(ne pas éditer) -->",
    "<!-- BEGIN loaded-rules — généré par `opencode-project` "
    "(ne pas éditer) -->",
)

# Préfixe des entrées `instructions` propres à l'instance (HOME du conteneur).
HOME_PREFIX = "~/.config/opencode/"


def read_instructions(config_dir: Path) -> list[str]:
    """Entrées du champ `instructions` du opencode.jsonc de l'instance."""
    data = load_jsonc(config_dir / CFG) or {}
    return [str(e) for e in (data.get("instructions") or [])]


def resolve_local(config_dir: Path, entry: str) -> Path | None:
    """Résout une entrée `instructions` en fichier local, sinon None.

    Seules les formes résolubles de façon déterministe sont acceptées :
    `~/...` et les chemins absolus. Les globs, URLs et chemins relatifs
    ne sont pas assemblés (signalés par l'appelant).
    """
    if entry.startswith(HOME_PREFIX):
        return config_dir / entry[len(HOME_PREFIX):]
    if entry.startswith("~/"):
        return config_dir.parent.parent / entry[2:]
    if entry.startswith("/"):
        return Path(entry)
    return None


def render_loaded_rules(blocks: list[tuple[str, str]]) -> str:
    """Région complète (marqueurs incluses) à insérer dans le AGENTS.md."""
    parts: list[str] = []
    for entry, content in blocks:
        parts.append(f"<!-- source : {entry} -->\n\n{content.strip()}")
    body = "\n\n---\n\n".join(parts) if parts else "(aucune règle active)"
    return f"{BEGIN}\n\n{body}\n\n{END}"


def write_agents_rules(config_dir: Path) -> list[str]:
    """Régénère la région de règles du AGENTS.md. Retourne les avertissements.

    Le contenu hors région n'est jamais touché ; la région est créée en
    fin de fichier si les marqueurs sont absents.
    """
    agents = config_dir / AGENTS
    blocks: list[tuple[str, str]] = []
    warnings: list[str] = []
    for entry in read_instructions(config_dir):
        path = resolve_local(config_dir, entry)
        if path is None:
            warnings.append(
                f"entrée `instructions` non assemblée (forme non supportée) : {entry}"
            )
            continue
        if not path.is_file():
            warnings.append(f"règle absente, ignorée : {entry}")
            continue
        blocks.append((entry, path.read_text()))

    region = render_loaded_rules(blocks)
    base = agents.read_text() if agents.is_file() else ""
    found = next((m for m in (BEGIN, *LEGACY_BEGINS) if m in base), None)
    if found and END in base:
        text = splice(base, region, found, END)
    else:
        sep = "" if base.endswith("\n") else "\n"
        text = f"{base}{sep}\n{region}\n"
    agents.write_text(text)
    return warnings
