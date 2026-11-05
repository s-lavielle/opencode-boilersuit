"""Opérations git sur les worktrees (`<repo>/.worktrees/<nom>`).

Règles reprises du bash :
- `.worktrees/` reste hors suivi via `info/exclude` (local, aucun commit) ;
- ordre de résolution de branche : locale existante → `origin/<branche>`
  → `--base <réf>` → HEAD courant ;
- refus de suppression si un test web est en cours (verrou actif) ou si
  le webroot est basculé sur le worktree.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

from common.console import error, info, success, warn
from common.errors import CommandError, SilentExit
from common.paths import PROG
from worktrees.naming import NAME_RE, worktree_dir_name
from worktrees.webtest_cli import webtest, webtest_status


def _git(repo: Path, *args: str, check: bool = False, capture: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        check=check,
        capture_output=capture,
        text=capture,
    )


def _resolve_repo(repo: str) -> Path:
    path = Path(repo).resolve()
    if not path.is_dir() or _git(path, "rev-parse", "--git-dir").returncode != 0:
        raise CommandError(f"Ce n'est pas un dépôt git : {path}")
    return path


def worktree_add(args: list[str]) -> int:
    base = ""
    pos: list[str] = []
    i = 0
    while i < len(args):
        arg = args[i]
        if arg == "--base":
            base = args[i + 1] if i + 1 < len(args) else ""
            i += 2
        elif arg.startswith("--base="):
            base = arg.split("=", 1)[1]
            i += 1
        else:
            pos.append(arg)
            i += 1

    repo_arg = pos[0] if len(pos) > 0 else ""
    branch = pos[1] if len(pos) > 1 else ""
    name = pos[2] if len(pos) > 2 else ""

    if not repo_arg or not branch:
        raise CommandError(
            f"Utilisation : {PROG} worktree add <repo> <branche> [répertoire] [--base <réf>]"
        )

    repo = _resolve_repo(repo_arg)

    if _git(repo, "check-ref-format", "--branch", branch).returncode != 0:
        raise CommandError(f"Nom de branche invalide : {branch}")

    if base and _git(repo, "rev-parse", "--verify", "--quiet", f"{base}^{{commit}}").returncode != 0:
        raise CommandError(f"Branche de départ introuvable : {base}")

    if not name:
        name = worktree_dir_name(branch)

    if not NAME_RE.match(name):
        raise CommandError(f"Nom de répertoire de worktree invalide : {name}")

    target = repo / ".worktrees" / name
    if target.exists():
        raise CommandError(f"Le worktree existe déjà : {target}")

    # .worktrees/ reste hors suivi git via info/exclude (local, aucun commit).
    exclude = Path(
        _git(repo, "rev-parse", "--path-format=absolute", "--git-path", "info/exclude").stdout.strip()
    )
    exclude.parent.mkdir(parents=True, exist_ok=True)
    if not exclude.is_file() or ".worktrees/\n" not in exclude.read_text(encoding="utf-8"):
        with exclude.open("a", encoding="utf-8") as fh:
            fh.write(".worktrees/\n")

    (repo / ".worktrees").mkdir(exist_ok=True)

    if _git(repo, "rev-parse", "--verify", "--quiet", f"refs/heads/{branch}").returncode == 0:
        if base:
            warn(f"La branche {branch} existe déjà : --base {base} ignoré.")
        result = _git(repo, "worktree", "add", str(target), branch, capture=False)
    elif _git(repo, "rev-parse", "--verify", "--quiet", f"refs/remotes/origin/{branch}").returncode == 0:
        if base:
            warn(f"La branche origin/{branch} existe déjà : --base {base} ignoré.")
        result = _git(repo, "worktree", "add", str(target), "-b", branch, f"origin/{branch}", capture=False)
    elif base:
        result = _git(repo, "worktree", "add", str(target), "-b", branch, base, capture=False)
    else:
        result = _git(repo, "worktree", "add", str(target), "-b", branch, capture=False)

    if result.returncode != 0:
        return result.returncode

    success(f"Worktree créé : {target} (branche {branch}, base : {base or 'HEAD courant'})")
    info(f"Pour tester le code modifié : {PROG} worktree reserve {repo} --owner <session>")
    return 0


def worktree_list(args: list[str]) -> int:
    repo_arg = args[0] if args else ""
    if not repo_arg:
        raise CommandError(f"Utilisation : {PROG} worktree list <repo>")

    repo = _resolve_repo(repo_arg)

    result = subprocess.run(["git", "-C", str(repo), "worktree", "list"], check=False)
    if result.returncode != 0:
        return result.returncode
    print()
    result = webtest("status", str(repo))
    return result.returncode


def worktree_remove(args: list[str]) -> int:
    repo_arg = args[0] if args else ""
    name = args[1] if len(args) > 1 else ""
    if not repo_arg or not name:
        raise CommandError(f"Utilisation : {PROG} worktree remove <repo> <branche|répertoire>")

    repo = _resolve_repo(repo_arg)

    if not (repo / ".worktrees" / name).is_dir():
        # Accepte aussi le nom de branche (v2/1234-fix-login → v2-1234-fix-login).
        name = worktree_dir_name(name)

    if not NAME_RE.match(name):
        raise CommandError(f"Nom de worktree invalide : {name}")

    target = repo / ".worktrees" / name
    if not target.is_dir():
        raise CommandError(f"Le worktree n'existe pas : {target}")

    status = webtest_status(repo)

    if "Sauvegarde présente" in status:
        error("Un worktree est actuellement servi (webroot basculé).")
        error("Lancez 'worktree restore' avant de supprimer un worktree.")
        raise SilentExit(1)

    if "Verrou ACTIF" in status:
        error("Essai en cours :")
        error(status.rstrip("\n"))
        error("Libérez le verrou (release) ou attendez sa péremption.")
        raise SilentExit(1)

    result = _git(repo, "worktree", "remove", str(target), capture=False)
    if result.returncode != 0:
        return result.returncode
    _git(repo, "worktree", "prune", capture=False)

    success(f"Worktree supprimé : {target}")
    return 0


WEBTEST_ACTIONS = ("reserve", "activate", "restore", "release", "status", "force")


def worktree_cmd(args: list[str]) -> int:
    action = args[0] if args else ""
    rest = args[1:]

    if action == "add":
        return worktree_add(rest)
    if action == "list":
        return worktree_list(rest)
    if action == "remove":
        return worktree_remove(rest)
    if action in WEBTEST_ACTIONS:
        result = webtest(action, *rest)
        return result.returncode

    error(f"Sous-commande worktree inconnue : {action or '<vide>'}")
    print()
    print("Sous-commandes : add, list, remove, reserve, activate, restore, release, status, force")
    raise SilentExit(1)
