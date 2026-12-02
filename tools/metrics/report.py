"""Instantanés JSONL et synthèse console des métriques de session.

Deux fichiers par export, dans le répertoire d'échange du projet :
- `sessions-<horodatage>.jsonl` — un enregistrement par session (agrégats
  et indicateurs dérivés) ;
- `messages-<horodatage>.jsonl` — un enregistrement par message (détail
  exploitable pour l'analyse fine des tours).

Le JSONL (une ligne = un objet JSON) reste diffusable dans un tableur ou
un notebook sans dépendance : c'est le format du cycle d'amélioration
continue.
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from common.render import render_table
from metrics.collect import Snapshot


def snapshot_names(when: datetime | None = None) -> tuple[str, str]:
    """Noms de fichiers horodatés, identiques pour les deux exports."""
    stamp = (when or datetime.now()).strftime("%Y%m%d-%H%M%S")
    return f"sessions-{stamp}.jsonl", f"messages-{stamp}.jsonl"


def write_snapshot(out_dir: Path, snap: Snapshot,
                   when: datetime | None = None) -> tuple[Path, Path]:
    """Écrit les deux exports JSONL, renvoie leurs chemins."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    sessions_name, messages_name = snapshot_names(when)

    sessions_path = out_dir / sessions_name
    with sessions_path.open("w", encoding="utf-8") as fh:
        for metrics in snap.sessions:
            fh.write(json.dumps(metrics.to_dict(), ensure_ascii=False) + "\n")

    messages_path = out_dir / messages_name
    with messages_path.open("w", encoding="utf-8") as fh:
        for row in snap.messages:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")

    return sessions_path, messages_path


def _duration(seconds: float | None) -> str:
    if seconds is None:
        return "—"
    seconds = int(seconds)
    hours, rem = divmod(seconds, 3600)
    minutes, secs = divmod(rem, 60)
    if hours:
        return f"{hours}h{minutes:02d}"
    return f"{minutes}:{secs:02d}"


def _ratio(value: float | None) -> str:
    return "—" if value is None else f"{value * 100:.1f}%"


def render_sessions(snap: Snapshot) -> list[str]:
    """Tableau console : une ligne par session, les plus récentes d'abord."""
    headers = ["SESSION", "TOURNÉES", "OUTILS", "ENTRÉE", "SORTIE",
               "CACHE", "CACHE %", "DURÉE"]
    rows = []
    for metrics in reversed(snap.sessions):
        label = metrics.title or metrics.session_id
        rows.append([
            label,
            str(metrics.turns),
            str(metrics.tool_calls),
            str(metrics.tokens_input),
            str(metrics.tokens_output),
            str(metrics.tokens_cache_read),
            _ratio(metrics.cache_hit_ratio),
            _duration(metrics.duration_s),
        ])
    return render_table(headers, rows)


def totals(snap: Snapshot) -> dict:
    """Totaux de l'export — la ligne de base du suivi dans le temps."""
    sessions = snap.sessions
    tokens_input = sum(s.tokens_input for s in sessions)
    cache_read = sum(s.tokens_cache_read for s in sessions)
    denom = cache_read + tokens_input
    return {
        "sessions": len(sessions),
        "turns": sum(s.turns for s in sessions),
        "tool_calls": sum(s.tool_calls for s in sessions),
        "tokens_input": tokens_input,
        "tokens_output": sum(s.tokens_output for s in sessions),
        "tokens_cache_read": cache_read,
        "cache_hit_ratio": (cache_read / denom) if denom else None,
    }


def render_totals(totals_data: dict) -> str:
    """Une ligne de synthèse : sessions, tournées, tokens, taux de cache."""

    def num(value: int) -> str:
        return f"{value:,}".replace(",", "\u202f")

    return (
        f"{totals_data['sessions']} session(s), "
        f"{totals_data['turns']} tournée(s), "
        f"{totals_data['tool_calls']} appel(s) d'outil, "
        f"entrée {num(totals_data['tokens_input'])} tokens, "
        f"sortie {num(totals_data['tokens_output'])}, "
        f"cache lu {num(totals_data['tokens_cache_read'])} "
        f"({_ratio(totals_data['cache_hit_ratio'])} de cache)"
    )
