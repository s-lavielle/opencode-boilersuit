"""Choix de l'interpréteur Python pour les sous-processus (runners, outils).

Même politique que le `context_python` historique : le venv du runner
(project-runner/.venv, Python 3.13) est préféré, `python3` sert de repli.
"""

from __future__ import annotations

import shutil
import subprocess
import sys

from common.paths import RUNNER_VENV_PYTHON


def _usable(python: str) -> bool:
    try:
        return subprocess.run(
            [python, "-c", "import sys"], capture_output=True, check=False
        ).returncode == 0
    except OSError:
        return False


def python_bin() -> str:
    """Chemin de l'interpréteur à utiliser pour les scripts outils."""
    if RUNNER_VENV_PYTHON.is_file() and _usable(str(RUNNER_VENV_PYTHON)):
        return str(RUNNER_VENV_PYTHON)
    if _usable(sys.executable):
        return sys.executable
    fallback = shutil.which("python3")
    return fallback or "python3"
