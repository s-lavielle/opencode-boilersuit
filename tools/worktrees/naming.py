"""Noms de répertoires de worktrees (dérivés de la branche)."""

from __future__ import annotations

import re

NAME_RE = re.compile(r"^[A-Za-z0-9._-]+$")

_TRANSLATION = str.maketrans('/\\:*?"<>| ', "-" * 10)


def worktree_dir_name(branch: str) -> str:
    """Répertoire du worktree : les '/' de la branche deviennent '-'.

    Branche `v2/1234-fix-login` → répertoire `v2-1234-fix-login`.
    (Équivalent du `tr '/\\:*?"<>| ' ... | sed 's/[^A-Za-z0-9._-]/-/g'`.)
    """
    sanitized = branch.translate(_TRANSLATION)
    return re.sub(r"[^A-Za-z0-9._-]", "-", sanitized)
