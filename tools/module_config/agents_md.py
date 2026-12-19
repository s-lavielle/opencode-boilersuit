"""Retrait de la région `loaded-rules` du AGENTS.md de l'instance.

Pourquoi (historique) : le champ `instructions` du opencode.jsonc était
accepté par OpenCode v2 mais ses entrées n'étaient pas chargées en
session (régression upstream #51341). Leur contenu était donc assemblé
dans une région générée du AGENTS.md (`loaded-rules`) qui servait de
transport ; `instructions` restait la liste de référence.

Retour arrière effectué (2026-11-28) : OpenCode v2.0.29 charge
`instructions` — constaté en session, les deux canaux injectaient les
mêmes textes (double injection payée deux fois). La région n'est donc
plus assemblée : elle est **retirée** des instances existantes par
`boilersuit sync`, `module generate` et `module refresh-rules`.
`instructions` est le seul canal ; ne jamais rétablir la région.

Règles :
- le contenu hors région du AGENTS.md n'est jamais modifié ;
- les marqueurs historiques (`opencode-project-py asset`,
  `opencode-project`) sont retirés eux aussi ;
- un marqueur de fin sans marqueur de début ne retire rien (jamais de
  suppression à l'aveugle) ;
- les avertissements signalent les entrées `instructions` non résolues
  (URL, glob, fichier absent) : jamais inventer de contenu.
"""

from __future__ import annotations

from pathlib import Path

from .jsonc import load_jsonc

CFG = "opencode.jsonc"
AGENTS = "AGENTS.md"

BEGIN = ("<!-- BEGIN loaded-rules — généré par `boilersuit module` "
         "(ne pas éditer) -->")
END = "<!-- END loaded-rules -->"

# Marqueurs historiques : reconnus à la lecture, jamais réécrits.
# `boilersuit asset` = avant le renommage de la commande en `module`
# (2026-12-18) ; `opencode-project-py asset` = avant le renommage en
# `boilersuit` (2026-11-19) ; `opencode-project` = ancien découpage par
# commandes.
LEGACY_BEGINS = (
    "<!-- BEGIN loaded-rules — généré par `boilersuit asset` "
    "(ne pas éditer) -->",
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
    ne sont pas résolus (signalés par l'appelant).
    """
    if entry.startswith(HOME_PREFIX):
        return config_dir / entry[len(HOME_PREFIX):]
    if entry.startswith("~/"):
        return config_dir.parent.parent / entry[2:]
    if entry.startswith("/"):
        return Path(entry)
    return None


def strip_loaded_rules(text: str) -> str:
    """Le texte sans la région `loaded-rules` (marqueurs compris).

    Idempotent ; le contenu hors région n'est jamais modifié.
    """
    for begin in (BEGIN, *LEGACY_BEGINS):
        start = text.find(begin)
        if start == -1:
            continue
        end = text.find(END, start + len(begin))
        if end == -1:
            continue
        end += len(END)
        head = text[:start].rstrip("\n")
        tail = text[end:].lstrip("\n")
        if not head:
            text = tail if tail else ""
        else:
            text = f"{head}\n\n{tail}" if tail else f"{head}\n"
    return text


def remove_loaded_rules(config_dir: Path) -> list[str]:
    """Retire la région `loaded-rules` du AGENTS.md. Retourne les avertissements.

    Idempotent. Les avertissements portent sur les entrées `instructions`
    non résolues ou absentes : leur texte est chargé par OpenCode tel
    quel, rien n'est assemblé ni inventé.
    """
    warnings: list[str] = []
    for entry in read_instructions(config_dir):
        path = resolve_local(config_dir, entry)
        if path is None:
            warnings.append(
                f"entrée `instructions` non résolue (forme non supportée) : {entry}"
            )
        elif not path.is_file():
            warnings.append(f"règle `instructions` absente : {entry}")

    agents = config_dir / AGENTS
    if agents.is_file():
        text = agents.read_text()
        stripped = strip_loaded_rules(text)
        if stripped != text:
            agents.write_text(stripped)
    return warnings
