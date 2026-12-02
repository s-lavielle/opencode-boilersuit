#!/usr/bin/env python3
"""Tests de tools/metrics/ (collecte, instantanés, commande `metrics`).

Pourquoi ces tests : l'export lit une base SQLite **interne à OpenCode**,
vivante et dont le schéma bouge d'une version à l'autre. Ce qui protège
l'outil, c'est moins le cas nominal que sa tenue face au dégradé :
colonne disparue, JSON de message illisible, base absente. Un export doit
toujours produire quelque chose d'exploitable (ou un message clair),
jamais un traceback.

Lancement :
    python3 -m unittest discover -s tools -p 'test_*.py'
"""

import json
import os
import sqlite3
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from common.errors import CommandError  # noqa: E402
from metrics import report  # noqa: E402
from metrics.collect import collect, db_path  # noqa: E402

PROJECT_DIR = "/projet/alpha"
OTHER_PROJECT_DIR = "/projet/beta"

SESSION_SQL_FULL = """
CREATE TABLE session_v2 (
  id text PRIMARY KEY, project_id text, title text, directory text,
  model text, agent text, cost real,
  tokens_input integer, tokens_output integer, tokens_reasoning integer,
  tokens_cache_read integer, tokens_cache_write integer,
  time_created integer, time_updated integer
)"""

# Schéma dégradé : colonnes tokens absentes (dérive de version d'OpenCode).
SESSION_SQL_DEGRADED = """
CREATE TABLE session_v2 (
  id text PRIMARY KEY, project_id text, title text, directory text,
  model text, agent text, cost real,
  time_created integer, time_updated integer
)"""

PROJECT_SQL = "CREATE TABLE project (id text PRIMARY KEY, worktree text)"

MESSAGE_SQL = """
CREATE TABLE session_message (
  id text PRIMARY KEY, session_id text, type text,
  time_created integer, data text
)"""


def assistant_message(input_tokens=1000, output_tokens=200, tool_calls=2,
                      created=1000, first_token=1250):
    content = [{"type": "text"}] + [{"type": "tool"}] * tool_calls
    return {
        "agent": "build",
        "model": {"id": "mimo-v2.6-pro", "providerID": "mimo"},
        "cost": 0.5,
        "tokens": {
            "input": input_tokens, "output": output_tokens, "reasoning": 50,
            "cache": {"read": 3000, "write": 0},
        },
        "time": {"created": created, "firstToken": first_token, "streamed": 2000},
        "content": content,
    }


def build_db(path: Path, session_sql: str = SESSION_SQL_FULL) -> Path:
    """Base de fixture : un projet, deux sessions, une session hors projet."""
    conn = sqlite3.connect(path)
    try:
        conn.execute(PROJECT_SQL)
        conn.execute(session_sql)
        conn.execute(MESSAGE_SQL)
        conn.execute("INSERT INTO project VALUES ('p1', ?)", (PROJECT_DIR,))
        conn.execute("INSERT INTO project VALUES ('p2', ?)", (OTHER_PROJECT_DIR,))

        cols = ("id", "project_id", "title", "directory", "model", "agent", "cost")
        conn.execute(
            f"INSERT INTO session_v2 ({', '.join(cols)}, time_created, time_updated) "
            "VALUES ('ses_1', 'p1', 'Session utile', '/projet/alpha', ?, 'build', 1.0, "
            "100000, 160000)",
            ('{"id": "mimo-v2.6-pro", "providerID": "mimo"}',),
        )
        conn.execute(
            f"INSERT INTO session_v2 ({', '.join(cols)}, time_created, time_updated) "
            "VALUES ('ses_2', 'p1', 'Session deux', '/projet/alpha', ?, 'plan', 0.0, "
            "200000, 201000)",
            ('{"id": "mimo-v2.6-pro", "providerID": "mimo"}',),
        )
        conn.execute(
            f"INSERT INTO session_v2 ({', '.join(cols)}, time_created, time_updated) "
            "VALUES ('ses_9', 'p2', 'Hors projet', '/projet/beta', ?, 'build', 0.0, "
            "1, 2)",
            ('{"id": "mimo-v2.6-pro"}',),
        )
        # Agrégats tokens sur ses_1 (schéma complet uniquement).
        if "tokens_input" in session_sql:
            conn.execute(
                "UPDATE session_v2 SET tokens_input=1000, tokens_output=200, "
                "tokens_reasoning=50, tokens_cache_read=3000, tokens_cache_write=0 "
                "WHERE id='ses_1'"
            )

        def message(mid, sid, mtype, created, data):
            raw = data if isinstance(data, str) else json.dumps(data)
            conn.execute(
                "INSERT INTO session_message VALUES (?, ?, ?, ?, ?)",
                (mid, sid, mtype, created, raw),
            )

        message("m1", "ses_1", "user", 900, {"role": "user"})
        message("m2", "ses_1", "assistant", 1000, assistant_message())
        message("m3", "ses_1", "assistant", 3000, assistant_message(
            input_tokens=250, output_tokens=80, tool_calls=1,
            created=3000, first_token=3500))
        message("m4", "ses_1", "assistant", 5000, "pas du json")
        message("m5", "ses_2", "user", 199000, {"role": "user"})
        conn.commit()
    finally:
        conn.close()
    return path


class CollectTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.db = build_db(Path(self.tmp.name) / "opencode.db")

    def test_filtre_projet(self):
        """Les sessions d'un autre projet ne polluent pas l'export."""
        snap = collect(self.db, Path(PROJECT_DIR))
        self.assertEqual([s.session_id for s in snap.sessions], ["ses_1", "ses_2"])

    def test_agregats_et_derives(self):
        snap = collect(self.db, Path(PROJECT_DIR))
        metrics = snap.sessions[0]
        self.assertEqual(metrics.title, "Session utile")
        self.assertEqual(metrics.model, "mimo-v2.6-pro")
        self.assertEqual(metrics.tokens_input, 1000)
        self.assertEqual(metrics.tokens_cache_read, 3000)
        self.assertEqual(metrics.cache_hit_ratio, 0.75)
        self.assertEqual(metrics.output_ratio, 0.2)
        # m2, m3, m4 : trois messages assistant — le message au JSON
        # illisible reste une tournée, ses métriques sont simplement nulles.
        self.assertEqual(metrics.turns, 3)
        self.assertEqual(metrics.tool_calls, 3)
        self.assertEqual(metrics.messages, 4)
        self.assertEqual(metrics.duration_s, 60.0)
        # Latence premier token : moyenne de 250 ms et 500 ms sur les
        # messages assistant dont le JSON est lisible.
        self.assertEqual(metrics.first_token_latency_ms, 375.0)

    def test_message_illisible_signale_sans_echec(self):
        """Un JSON de message cassé est un avertissement, pas un traceback."""
        snap = collect(self.db, Path(PROJECT_DIR))
        self.assertTrue(any("illisible" in w for w in snap.warnings))

    def test_tokens_repli_sur_les_messages(self):
        """Colonnes tokens absentes de session_v2 : totaux calculés sur les
        messages, avec avertissement — l'export reste exploitable."""
        degraded = build_db(Path(self.tmp.name) / "degraded.db", SESSION_SQL_DEGRADED)
        snap = collect(degraded, Path(PROJECT_DIR))
        metrics = snap.sessions[0]
        self.assertEqual(metrics.tokens_input, 1250)   # 1000 + 250
        self.assertEqual(metrics.tokens_output, 280)   # 200 + 80
        self.assertEqual(metrics.tokens_cache_read, 6000)
        self.assertTrue(any("tokens calculés" in w for w in metrics.warnings))

    def test_base_absente(self):
        with self.assertRaises(CommandError):
            collect(Path(self.tmp.name) / "inexistante.db", Path(PROJECT_DIR))

    def test_chemin_base_instance(self):
        self.assertEqual(
            db_path(Path("/home/opencode-home/inst-abc123")),
            Path("/home/opencode-home/inst-abc123/.local/share/opencode/opencode.db"),
        )


class SnapshotTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.db = build_db(Path(self.tmp.name) / "opencode.db")

    def test_write_snapshot(self):
        snap = collect(self.db, Path(PROJECT_DIR))
        when = datetime(2026, 12, 2, 12, 0, 0)
        sessions_path, messages_path = report.write_snapshot(
            Path(self.tmp.name) / "out", snap, when=when)

        self.assertEqual(sessions_path.name, "sessions-20261202-120000.jsonl")
        self.assertEqual(messages_path.name, "messages-20261202-120000.jsonl")

        sessions = [json.loads(line) for line in
                    sessions_path.read_text(encoding="utf-8").splitlines()]
        self.assertEqual(len(sessions), 2)
        self.assertEqual(sessions[0]["session_id"], "ses_1")
        self.assertEqual(sessions[0]["cache_hit_ratio"], 0.75)
        self.assertEqual(sessions[0]["tokens_total"], 4250)

        messages = [json.loads(line) for line in
                    messages_path.read_text(encoding="utf-8").splitlines()]
        self.assertEqual(len(messages), 5)

    def test_totaux(self):
        snap = collect(self.db, Path(PROJECT_DIR))
        totals = report.totals(snap)
        self.assertEqual(totals["sessions"], 2)
        self.assertEqual(totals["turns"], 3)
        self.assertEqual(totals["tool_calls"], 3)
        self.assertAlmostEqual(totals["cache_hit_ratio"], 3000 / 4000)

    def test_rendus_sans_derive(self):
        """Les rendus console n'échouent jamais sur une valeur absente."""
        snap = collect(self.db, Path(PROJECT_DIR))
        self.assertTrue(report.render_sessions(snap))
        self.assertTrue(report.render_totals(report.totals(snap)))


class CommandMetricsTest(unittest.TestCase):
    """Surface de la commande `boilersuit metrics`."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.db = build_db(Path(self.tmp.name) / "opencode.db")
        self.out = Path(self.tmp.name) / "out"

    def _run(self, args):
        from cli.commands import metrics as metrics_cmd

        with mock.patch.object(metrics_cmd, "db_path", return_value=self.db):
            return metrics_cmd.cmd_metrics(Path(PROJECT_DIR), args)

    def test_export_ecrit(self):
        code = self._run(["--out", str(self.out)])
        self.assertEqual(code, 0)
        files = sorted(p.name.split("-")[0] for p in self.out.glob("*.jsonl"))
        self.assertEqual(files, ["messages", "sessions"])

    def test_option_inconnue(self):
        from cli.commands import metrics as metrics_cmd

        with self.assertRaises(CommandError):
            metrics_cmd.cmd_metrics(Path(PROJECT_DIR), ["--force"])

    def test_out_sans_valeur(self):
        from cli.commands import metrics as metrics_cmd

        with self.assertRaises(CommandError):
            metrics_cmd.cmd_metrics(Path(PROJECT_DIR), ["--out"])

    def test_exchange_dir_settings(self):
        """Le répertoire d'échange vient des settings, repli tmp sinon."""
        from cli.commands import metrics as metrics_cmd

        project = Path(self.tmp.name) / "projet"
        (project / "agent" / "settings").mkdir(parents=True)
        (project / "agent" / "settings" / "project-settings.yaml").write_text(
            'conventions:\n  exchange_dir: "echanges"\n', encoding="utf-8")
        self.assertEqual(metrics_cmd._exchange_dir(project), project / "echanges")

    def test_exchange_dir_repli_tmp(self):
        from cli.commands import metrics as metrics_cmd

        project = Path(self.tmp.name) / "projet-vide"
        project.mkdir()
        self.assertEqual(metrics_cmd._exchange_dir(project), project / "tmp")

    def test_exchange_dir_non_relatif_refuse(self):
        """Un chemin absolu dans les settings ne sort jamais du projet."""
        from cli.commands import metrics as metrics_cmd

        project = Path(self.tmp.name) / "projet-echap"
        (project / "agent" / "settings").mkdir(parents=True)
        (project / "agent" / "settings" / "project-settings.yaml").write_text(
            'conventions:\n  exchange_dir: "/tmp/ailleurs"\n', encoding="utf-8")
        self.assertEqual(metrics_cmd._exchange_dir(project), project / "tmp")


if __name__ == "__main__":
    unittest.main()
