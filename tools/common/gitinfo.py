"""Informations git sur le dépôt template lui-même.

Le garde-fou historique : hors branche `main`, les commandes
`sync/start/restart/build` poussent le code en cours de développement
vers les instances — on avertit simplement.
"""

from __future__ import annotations

import subprocess

from common.console import warn
from common.paths import REPO_ROOT, TEMPLATE_BRANCH


def template_branch() -> str:
    result = subprocess.run(
        ["git", "-C", str(REPO_ROOT), "branch", "--show-current"],
        capture_output=True,
        text=True,
        check=False,
    )
    return result.stdout.strip() if result.returncode == 0 else ""


def template_source() -> str:
    branch = template_branch()
    return f"{REPO_ROOT}{f' (branche {branch})' if branch else ''}"


def template_check_branch() -> None:
    branch = template_branch()
    if branch and branch != TEMPLATE_BRANCH:
        warn(f"Template hors branche '{TEMPLATE_BRANCH}' : « {branch } ».")
        warn("sync/start/restart/build pousseront cette version vers l'instance.")
