"""Commande `worktree` : délégation à `tools/worktrees/`."""

from __future__ import annotations

from worktrees.gitops import worktree_cmd


def cmd_worktree(args: list[str]) -> int:
    return worktree_cmd(args)
