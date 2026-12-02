"""Commande `metrics` : instantané des métriques de session du projet.

Pourquoi : OpenCode capture déjà la consommation (tokens, cache, coûts,
horodatages) dans sa base ; cette commande la **fige** en exports JSONL
analysables pour le cycle d'amélioration continue. Strictement en lecture
seule : ni la base, ni les sessions ne sont modifiées — la base reste
vivante, l'export en garde une trace pérenne.
"""

from __future__ import annotations

from pathlib import Path

from common.console import info, success, warn
from common.errors import CommandError
from common.paths import PROG
from instance.identity import make_instance
from metrics import report
from metrics.collect import collect, db_path

USAGE = f"Usage : {PROG} metrics <projet> [--out <répertoire>]"

# Répertoire d'échange par défaut (règle fichiers-echange), surchargé par
# `conventions.exchange_dir` des settings du projet quand il est renseigné.
DEFAULT_EXCHANGE_DIR = "tmp"


def _exchange_dir(project_dir: Path) -> Path:
    """Répertoire d'échange du projet, depuis ses settings (tolérant).

    Settings absents, illisibles ou chemin non relatif : repli sur `tmp`,
    jamais bloquant — l'export doit toujours aboutir."""
    settings = Path(project_dir) / "agent" / "settings" / "project-settings.yaml"
    name = DEFAULT_EXCHANGE_DIR
    try:
        from project_settings.yaml import load_yaml_file

        data = load_yaml_file(settings) or {}
        conventions = data.get("conventions")
        if isinstance(conventions, dict):
            value = str(conventions.get("exchange_dir") or "").strip()
            if value:
                name = value
    except Exception:  # noqa: BLE001 — settings illisible : repli tmp
        pass

    candidate = Path(name)
    if candidate.is_absolute() or ".." in candidate.parts:
        warn(f"exchange_dir non relatif ({name}) : repli sur {DEFAULT_EXCHANGE_DIR}")
        candidate = Path(DEFAULT_EXCHANGE_DIR)
    return Path(project_dir) / candidate


def cmd_metrics(project_dir: Path, args: list[str]) -> int:
    out_dir: Path | None = None
    while args:
        arg = args.pop(0)
        if arg == "--out" and args:
            out_dir = Path(args.pop(0))
        elif arg == "--out":
            raise CommandError(f"Il manque la valeur de --out\n{USAGE}")
        else:
            raise CommandError(f"Option inconnue : {arg}\n{USAGE}")

    # HOME d'instance dérivé du chemin du projet (sans effet de bord :
    # aucun .env écrit, la commande reste purement en lecture).
    inst = make_instance(project_dir, port=0)
    db = db_path(inst.home)
    info(f"Base OpenCode : {db}")

    snap = collect(db, project_dir)

    for line in report.render_sessions(snap):
        print(line)
    print()
    info(report.render_totals(report.totals(snap)))

    for warning in dict.fromkeys(snap.warnings):
        warn(warning)
    for metrics in snap.sessions:
        for warning in metrics.warnings:
            warn(f"{metrics.session_id} : {warning}")

    out = out_dir if out_dir is not None else _exchange_dir(project_dir) / "metrics"
    sessions_path, messages_path = report.write_snapshot(out, snap)
    print()
    success("Instantané écrit :")
    info(f"Sessions : {sessions_path}")
    info(f"Messages : {messages_path}")
    return 0
