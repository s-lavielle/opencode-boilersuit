"""Délégation à `project-runner/src/webtest.py` (verrou d'essai).

webtest.py ne dépend que de la bibliothèque standard : le venv du runner
est utilisé s'il est utilisable, sinon python3 suffit.
"""

from __future__ import annotations

import subprocess

from common.paths import RUNNER_SRC_DIR
from common.python import python_bin


def webtest(*args: str) -> subprocess.CompletedProcess:
    """Exécute `webtest.py <args>` et rend le résultat (code de sortie propagé)."""
    return subprocess.run(
        [python_bin(), str(RUNNER_SRC_DIR / "webtest.py"), *args],
        check=False,
    )


def webtest_status(repo) -> str:
    """Sortie de `webtest status <repo>` (capturée, jamais bloquante)."""
    result = subprocess.run(
        [python_bin(), str(RUNNER_SRC_DIR / "webtest.py"), "status", str(repo)],
        capture_output=True,
        text=True,
        check=False,
    )
    return (result.stdout or "") + (result.stderr or "")
