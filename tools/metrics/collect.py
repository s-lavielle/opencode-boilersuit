"""Collecte des métriques de session depuis la base OpenCode.

Source : `<HOME instance>/.local/share/opencode/opencode.db` (SQLite),
ouverte **exclusivement en lecture** (`mode=ro`) : le serveur OpenCode
écrit dedans en continu, l'export ne doit jamais l'interrompre ni
l'altérer.

Robustesse : le schéma de cette base est interne à OpenCode et peut bouger
d'une version à l'autre. Une colonne ou un champ absent est signalé dans
`Snapshot.warnings` et remplacé par une valeur neutre (ou une valeur de
repli calculée sur les messages) — un export ne doit jamais échouer sur
une donnée manquante.

Pourquoi : les métriques de consommation (tokens, cache, durée) sont déjà
capturées par OpenCode ; cette collecte les fige en instantanés
exploitables pour le cycle d'amélioration continue, sans rien modifier au
fonctionnement des sessions.
"""

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass, field
from pathlib import Path

from common.errors import CommandError

# Emplacement de la base dans le HOME d'instance (voir instance/home.py).
OPENCODE_DB_REL = Path(".local") / "share" / "opencode" / "opencode.db"

# Colonnes exploitées de `session_v2` (absence tolérée, voir _table_columns).
SESSION_COLUMNS = (
    "id", "title", "directory", "model", "agent", "cost",
    "tokens_input", "tokens_output", "tokens_reasoning",
    "tokens_cache_read", "tokens_cache_write",
    "time_created", "time_updated",
)

MESSAGE_COLUMNS = ("id", "session_id", "type", "data")


def db_path(instance_home: Path) -> Path:
    """Chemin de la base OpenCode du HOME d'instance."""
    return Path(instance_home) / OPENCODE_DB_REL


@dataclass
class SessionMetrics:
    """Instantané métrique d'une session, agrégats et indicateurs dérivés."""

    session_id: str
    title: str | None = None
    directory: str | None = None
    model: str | None = None
    agent: str | None = None
    time_created: int | None = None
    time_updated: int | None = None
    tokens_input: int = 0
    tokens_output: int = 0
    tokens_reasoning: int = 0
    tokens_cache_read: int = 0
    tokens_cache_write: int = 0
    cost: float = 0.0
    messages: int = 0
    turns: int = 0
    tool_calls: int = 0
    first_token_latency_ms: float | None = None
    warnings: list[str] = field(default_factory=list)

    @property
    def tokens_total(self) -> int:
        """Toutes catégories confondues, cache compris."""
        return (self.tokens_input + self.tokens_output + self.tokens_reasoning
                + self.tokens_cache_read + self.tokens_cache_write)

    @property
    def cache_hit_ratio(self) -> float | None:
        """Part du contexte relue en cache : cache_read / (cache_read + input).

        Indicateur d'efficacité : un ratio qui baisse signale des
        relectures de contexte évitables (instructions, fichiers, appels
        d'outils qui cassent la fenêtre de cache)."""
        denom = self.tokens_cache_read + self.tokens_input
        if denom <= 0:
            return None
        return self.tokens_cache_read / denom

    @property
    def output_ratio(self) -> float | None:
        """Ratio sortie/entrée : verbeux ou concis."""
        if self.tokens_input <= 0:
            return None
        return self.tokens_output / self.tokens_input

    @property
    def duration_s(self) -> float | None:
        """Durée apparente de la session (création → dernière mise à jour)."""
        if self.time_created is None or self.time_updated is None:
            return None
        return max(0.0, (self.time_updated - self.time_created) / 1000.0)

    def to_dict(self) -> dict:
        """Sérialisation JSONL : champs plats + indicateurs dérivés."""
        data = {
            "session_id": self.session_id,
            "title": self.title,
            "directory": self.directory,
            "model": self.model,
            "agent": self.agent,
            "time_created": self.time_created,
            "time_updated": self.time_updated,
            "tokens_input": self.tokens_input,
            "tokens_output": self.tokens_output,
            "tokens_reasoning": self.tokens_reasoning,
            "tokens_cache_read": self.tokens_cache_read,
            "tokens_cache_write": self.tokens_cache_write,
            "tokens_total": self.tokens_total,
            "cost": self.cost,
            "messages": self.messages,
            "turns": self.turns,
            "tool_calls": self.tool_calls,
            "first_token_latency_ms": self.first_token_latency_ms,
            "duration_s": self.duration_s,
            "cache_hit_ratio": self.cache_hit_ratio,
            "output_ratio": self.output_ratio,
            "warnings": list(self.warnings),
        }
        return data


@dataclass
class Snapshot:
    """Résultat d'une collecte : sessions, détail des messages, avertissements."""

    sessions: list[SessionMetrics] = field(default_factory=list)
    messages: list[dict] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def _connect(db: Path) -> sqlite3.Connection:
    if not Path(db).is_file():
        raise CommandError(
            f"Base OpenCode introuvable : {db}\n"
            "Aucune session enregistrée pour cette instance."
        )
    return sqlite3.connect(f"file:{db}?mode=ro", uri=True)


def _table_columns(conn: sqlite3.Connection, table: str) -> set[str]:
    try:
        rows = conn.execute(f"PRAGMA table_info({table})").fetchall()
    except sqlite3.DatabaseError:
        return set()
    return {row[1] for row in rows}


def _int(value) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return 0


def _float(value) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def _model_name(raw) -> str | None:
    """`session_v2.model` est un JSON `{"id": ..., "providerID": ...}`."""
    if not raw:
        return None
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except ValueError:
            return raw
    if isinstance(raw, dict):
        return str(raw.get("id") or raw.get("providerID") or raw)
    return str(raw)


def _message_metrics(data, warnings: list[str]) -> dict:
    """Champs métriques d'un message (JSON `session_message.data`).

    Format interne d'OpenCode : tout champ absent est normal (message
    utilisateur, ancienne version) — jamais d'exception."""
    fields = {
        "tokens_input": 0, "tokens_output": 0, "tokens_reasoning": 0,
        "tokens_cache_read": 0, "tokens_cache_write": 0, "cost": 0.0,
        "time_created": None, "time_first_token": None, "time_streamed": None,
        "tool_calls": 0, "model": None, "agent": None,
    }
    if not isinstance(data, dict):
        if data is not None:
            warnings.append("message.data de forme inattendue : ignoré")
        return fields

    tokens = data.get("tokens")
    if isinstance(tokens, dict):
        fields["tokens_input"] = _int(tokens.get("input"))
        fields["tokens_output"] = _int(tokens.get("output"))
        fields["tokens_reasoning"] = _int(tokens.get("reasoning"))
        cache = tokens.get("cache")
        if isinstance(cache, dict):
            fields["tokens_cache_read"] = _int(cache.get("read"))
            fields["tokens_cache_write"] = _int(cache.get("write"))
    fields["cost"] = _float(data.get("cost"))
    fields["model"] = _model_name(data.get("model"))
    agent = data.get("agent")
    fields["agent"] = str(agent) if agent else None

    time = data.get("time")
    if isinstance(time, dict):
        fields["time_created"] = time.get("created")
        fields["time_first_token"] = time.get("firstToken")
        fields["time_streamed"] = time.get("streamed")

    content = data.get("content")
    if isinstance(content, list):
        fields["tool_calls"] = sum(
            1 for item in content if isinstance(item, dict) and item.get("type") == "tool"
        )
    return fields


def _session_tokens_from_messages(rows: list[dict]) -> dict:
    """Repli : quand `session_v2` ne porte pas les colonnes tokens,
    les totaux se calculent sur les messages assistant."""
    totals = {
        "tokens_input": 0, "tokens_output": 0, "tokens_reasoning": 0,
        "tokens_cache_read": 0, "tokens_cache_write": 0, "cost": 0.0,
    }
    for row in rows:
        for key in totals:
            totals[key] += row[key]
    return totals


def collect(db: Path, project_dir: Path | None = None) -> Snapshot:
    """Lit la base et renvoie l'instantané des sessions du projet.

    `project_dir` filtre sur le répertoire du projet (`project.worktree`) ;
    sans filtre, toutes les sessions de la base sont exportées.
    """
    snap = Snapshot()
    conn = _connect(db)
    try:
        session_cols = _table_columns(conn, "session_v2")
        if not session_cols:
            raise CommandError(f"Table session_v2 absente de {db} : schéma OpenCode non reconnu.")
        missing = [c for c in SESSION_COLUMNS if c not in session_cols]
        for col in missing:
            snap.warnings.append(f"colonne session_v2.{col} absente : valeur de repli")

        # Filtre projet : jointure sur `project.worktree` (tolérante).
        filter_dir = str(Path(project_dir).resolve()) if project_dir else None
        if filter_dir is not None and "project" not in _list_tables(conn):
            snap.warnings.append("table project absente : filtre projet ignoré")
            filter_dir = None

        select = ", ".join(f"s.{c}" for c in SESSION_COLUMNS if c in session_cols)
        query = f"SELECT {select} FROM session_v2 s"
        params: tuple = ()
        if filter_dir is not None:
            query += " JOIN project p ON p.id = s.project_id WHERE p.worktree = ?"
            params = (filter_dir,)
        query += " ORDER BY s.time_created"

        session_rows = []
        for row in conn.execute(query, params):
            session_rows.append(dict(zip((c for c in SESSION_COLUMNS if c in session_cols), row)))

        # Détail des messages limité aux sessions collectées (filtre actif),
        # ou sur toute la base (pas de filtre).
        session_ids = {r["id"] for r in session_rows} if filter_dir is not None else None
        message_rows = read_messages(conn, session_ids, snap.warnings)
    finally:
        conn.close()

    by_session: dict[str, list[dict]] = {}
    for msg in message_rows:
        by_session.setdefault(msg["session_id"], []).append(msg)
    snap.messages = message_rows

    for row in session_rows:
        session_id = row.get("id") or ""
        msgs = by_session.get(session_id, [])
        metrics = _build_session(row, msgs, missing)
        snap.sessions.append(metrics)

    return snap


def _list_tables(conn: sqlite3.Connection) -> set[str]:
    rows = conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
    return {row[0] for row in rows}


def read_messages(conn: sqlite3.Connection, session_ids: set[str] | None,
                  warnings: list[str]) -> list[dict]:
    """Détail des messages : un enregistrement métrique par message.

    L'export porte sur les sessions de la collecte ; `session_ids=None`
    exporte toute la base. Les données illisibles sont signalées dans
    `warnings`, jamais fatales."""
    if "session_message" not in _list_tables(conn):
        warnings.append("table session_message absente : détail des messages non exporté")
        return []
    cols = _table_columns(conn, "session_message")
    if "data" not in cols:
        warnings.append("colonne session_message.data absente : détail des messages non exporté")
        return []
    if session_ids is not None and not session_ids:
        return []

    select = ", ".join(f"m.{c}" for c in MESSAGE_COLUMNS if c in cols)
    query = f"SELECT {select} FROM session_message m"
    params: tuple = ()
    if session_ids is not None:
        marks = ",".join("?" for _ in session_ids)
        query += f" WHERE m.session_id IN ({marks})"
        params = tuple(session_ids)
    if "time_created" in cols:
        query += " ORDER BY m.time_created"

    rows = []
    for row in conn.execute(query, params):
        record = dict(zip((c for c in MESSAGE_COLUMNS if c in cols), row))
        raw = record.get("data")
        try:
            data = json.loads(raw) if isinstance(raw, str) else raw
        except ValueError:
            warnings.append("message.data illisible : ignoré")
            data = None
        metrics = _message_metrics(data, warnings)
        rows.append({
            "session_id": record.get("session_id"),
            "message_id": record.get("id"),
            "type": record.get("type"),
            **metrics,
        })
    return rows


def _build_session(row: dict, msgs: list[dict], missing: list[str]) -> SessionMetrics:
    metrics = SessionMetrics(session_id=row.get("id") or "")
    metrics.title = row.get("title")
    metrics.directory = row.get("directory")
    metrics.model = _model_name(row.get("model"))
    metrics.agent = str(row["agent"]) if row.get("agent") else None
    metrics.time_created = row.get("time_created")
    metrics.time_updated = row.get("time_updated")

    token_cols = ("tokens_input", "tokens_output", "tokens_reasoning",
                  "tokens_cache_read", "tokens_cache_write")
    absent = [c for c in token_cols if c in missing]
    if absent:
        # Repli sur la somme des messages (tokens de `session_v2` absents).
        totals = _session_tokens_from_messages(msgs)
        for key in token_cols:
            setattr(metrics, key, totals[key])
        metrics.warnings.append(
            "tokens calculés sur les messages (" + ", ".join(absent) + " absents)")
    else:
        for key in token_cols:
            setattr(metrics, key, _int(row.get(key)))
    metrics.cost = _float(row.get("cost")) if "cost" not in missing else _float(
        sum(m["cost"] for m in msgs))

    metrics.messages = len(msgs)
    metrics.turns = sum(1 for m in msgs if m["type"] == "assistant")
    metrics.tool_calls = sum(m["tool_calls"] for m in msgs)

    latencies = [
        m["time_first_token"] - m["time_created"]
        for m in msgs
        if m["type"] == "assistant"
        and isinstance(m["time_first_token"], (int, float))
        and isinstance(m["time_created"], (int, float))
        and m["time_first_token"] >= m["time_created"]
    ]
    if latencies:
        metrics.first_token_latency_ms = sum(latencies) / len(latencies)

    return metrics
