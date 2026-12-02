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


def _default_out_dir(instance) -> Path:
    """Répertoire de sortie par défaut : le HOME d'instance de l'outil.

    Les métriques concernent l'outillage boilersuit (consommation des
    sessions d'un projet), pas le projet lui-même : elles vivent dans
    `opencode-home/<instance>/metrics/`, jamais dans le répertoire du
    projet. `--out` reste prioritaire quand il est fourni.
    """
    return Path(instance.home) / "metrics"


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

    out = out_dir if out_dir is not None else _default_out_dir(inst)
    sessions_path, messages_path = report.write_snapshot(out, snap)
    print()
    success("Instantané écrit :")
    info(f"Sessions : {sessions_path}")
    info(f"Messages : {messages_path}")
    return 0
