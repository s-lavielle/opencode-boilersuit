"""Opérations git sur les worktrees (`<repo>/.worktrees/<nom>`).

Règles reprises du bash :
- `.worktrees/` reste hors suivi via `info/exclude` (local, aucun commit) ;
- ordre de résolution de branche : locale existante → `origin/<branche>`
  → `--base <réf>` → HEAD courant ;
- refus de suppression si un test web est en cours (verrou actif) ou si
  le webroot est basculé sur le worktree.

Suppression des lots livrés (cycle de vie du worktree) : un worktree dont
la branche est poussée et à jour et dont l'arbre est strictement propre
(modifications, non trackés et ignorés inclus) est supprimé par
`worktree close` / `worktree prune` et par le balayage automatique après
`worktree add` / `worktree release`. Jamais sous verrou actif, jamais le
worktree du répertoire courant de la session.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

from common.console import error, info, success, warn
from common.errors import CommandError, SilentExit
from common.paths import PROG
from instance.aliases import resolve_project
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
    # Chemin réel ou alias (`opencode-home/aliases.yaml`).
    path = resolve_project(repo)
    if _git(path, "rev-parse", "--git-dir").returncode != 0:
        raise CommandError(f"Ce n'est pas un dépôt git : {path}")
    return path


def _worktrees(repo: Path) -> list[tuple[str, Path]]:
    """Worktrees secondaires (`<repo>/.worktrees/<nom>`) d'après git."""
    root = (repo / ".worktrees").resolve()
    found: list[tuple[str, Path]] = []
    result = _git(repo, "worktree", "list", "--porcelain")
    for line in result.stdout.splitlines():
        if not line.startswith("worktree "):
            continue
        path = Path(line.removeprefix("worktree ")).resolve()
        try:
            rel = path.relative_to(root)
        except ValueError:
            continue
        if len(rel.parts) == 1:
            found.append((rel.parts[0], path))
    return found


def _cwd_worktree_name(repo: Path) -> str | None:
    """Nom du worktree contenant le répertoire courant, s'il y en a un."""
    cwd = Path.cwd().resolve()
    for name, path in _worktrees(repo):
        if cwd == path or path in cwd.parents:
            return name
    return None


def _test_in_progress(repo: Path) -> str:
    """Motif bloquant si un essai ou une bascule est en cours, sinon ''."""
    status = webtest_status(repo)
    if "Sauvegarde présente" in status:
        return (
            "Un worktree est actuellement servi (webroot basculé) — "
            "lancez 'worktree restore' avant de continuer."
        )
    if "Verrou ACTIF" in status:
        return (
            f"Essai en cours ({status.strip()}) — "
            "libérez le verrou (release) ou attendre sa péremption."
        )
    return ""


def _clean_state(path: Path) -> tuple[bool, str]:
    """(propre, motif) — propre = aucune modification, ni non tracké, ni ignoré."""
    porcelain = _git(path, "status", "--porcelain", "--ignored").stdout.strip()
    if not porcelain:
        return True, "propre"
    lines = porcelain.splitlines()
    shown = ", ".join(line[3:].strip() for line in lines[:3])
    extra = len(lines) - 3
    detail = shown + (f" (+{extra} autres)" if extra > 0 else "")
    return False, f"non propre : {detail}"


def _push_state(path: Path) -> tuple[bool, str]:
    """(poussée, motif) — poussée = branche avec amont et aucun commit en avance."""
    branch = _git(path, "symbolic-ref", "--quiet", "--short", "HEAD").stdout.strip()
    if not branch:
        return False, "HEAD détaché (aucune branche poussée)"
    upstream = _git(path, "rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{u}").stdout.strip()
    if not upstream:
        return False, f"branche {branch} sans amont (non poussée)"
    ahead = _git(path, "rev-list", "--count", "@{u}..HEAD").stdout.strip()
    if ahead != "0":
        return False, f"{ahead} commit(s) non poussés sur {branch}"
    return True, f"{branch} poussée vers {upstream}"


def delivery_state(path: Path) -> tuple[bool, str]:
    """(livré, motif) — livré = poussé et strictement propre."""
    pushed, push_reason = _push_state(path)
    if not pushed:
        return False, push_reason
    clean, clean_reason = _clean_state(path)
    if not clean:
        return False, clean_reason
    return True, f"{push_reason}, arbre propre"


def prune_delivered(
    repo: Path, keep: dict[str, str] | None = None, report_skips: bool = False
) -> tuple[list[str], list[tuple[str, str]]]:
    """Supprime les worktrees de lots livrés ; renvoie (supprimés, conservés+motif).

    Livré = branche poussée et à jour + arbre strictement propre (modifi-
    cations, non trackés et ignorés inclus : `vendor`, `settings`…
    empêchent la suppression). Jamais sous verrou actif ni bascule en
    cours ; `keep` protège les worktrees nommés (motif associé).
    """
    keep = keep or {}
    removed: list[str] = []
    kept: list[tuple[str, str]] = []

    blocker = _test_in_progress(repo)
    if blocker:
        warn(f"{blocker} — aucun worktree supprimé.")
        return removed, [(name, blocker) for name, _ in _worktrees(repo)]

    for name, path in _worktrees(repo):
        if name in keep:
            kept.append((name, keep[name]))
            continue
        delivered, reason = delivery_state(path)
        if not delivered:
            kept.append((name, reason))
            continue
        result = _git(repo, "worktree", "remove", str(path), capture=False)
        if result.returncode != 0:
            kept.append((name, "suppression refusée par git (nettoyage manuel requis)"))
            continue
        removed.append(name)
        info(f"Worktree supprimé (lot livré) : {name}")

    if removed:
        _git(repo, "worktree", "prune", capture=False)
        success(f"Lots livrés purgés : {', '.join(removed)}")

    if report_skips:
        for name, reason in kept:
            info(f"Conservé — {name} : {reason}")

    return removed, kept


def _report_delivered(repo: Path) -> None:
    """Signale les lots livrés (lecture seule, aucune suppression)."""
    for name, path in _worktrees(repo):
        pushed, push_reason = _push_state(path)
        if not pushed:
            continue
        clean, clean_reason = _clean_state(path)
        if clean:
            info(f"Livré, supprimable : {name} ({push_reason}) — {PROG} worktree close {repo} {name}")
        else:
            info(f"Livré mais à nettoyer à la main : {name} — {clean_reason}")


def _resolve_worktree(repo: Path, name: str) -> tuple[Path, str]:
    if not (repo / ".worktrees" / name).is_dir():
        # Accepte aussi le nom de branche (v2/1234-fix-login → v2-1234-fix-login).
        name = worktree_dir_name(name)

    if not NAME_RE.match(name):
        raise CommandError(f"Nom de worktree invalide : {name}")

    target = repo / ".worktrees" / name
    if not target.is_dir():
        raise CommandError(f"Le worktree n'existe pas : {target}")
    return target, name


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

    # Balayage des lots livrés (jamais le worktree qui vient d'être créé,
    # ni celui depuis lequel la session travaille).
    keep = {name: "worktree venant d'être créé"}
    cwd_name = _cwd_worktree_name(repo)
    if cwd_name:
        keep[cwd_name] = "répertoire courant de la session — déplacez-vous d'abord"
    prune_delivered(repo, keep)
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
    _report_delivered(repo)
    result = webtest("status", str(repo))
    return result.returncode


def worktree_remove(args: list[str]) -> int:
    repo_arg = args[0] if args else ""
    name = args[1] if len(args) > 1 else ""
    if not repo_arg or not name:
        raise CommandError(f"Utilisation : {PROG} worktree remove <repo> <branche|répertoire>")

    repo = _resolve_repo(repo_arg)
    target, _name = _resolve_worktree(repo, name)

    blocker = _test_in_progress(repo)
    if blocker:
        error(blocker)
        raise SilentExit(1)

    result = _git(repo, "worktree", "remove", str(target), capture=False)
    if result.returncode != 0:
        return result.returncode
    _git(repo, "worktree", "prune", capture=False)

    success(f"Worktree supprimé : {target}")
    return 0


def worktree_close(args: list[str]) -> int:
    """Fermeture d'un lot livré : suppression immédiate, vérifications comprises."""
    repo_arg = args[0] if args else ""
    name = args[1] if len(args) > 1 else ""
    if not repo_arg or not name:
        raise CommandError(f"Utilisation : {PROG} worktree close <repo> <branche|répertoire>")

    repo = _resolve_repo(repo_arg)
    target, name = _resolve_worktree(repo, name)

    blocker = _test_in_progress(repo)
    if blocker:
        error(blocker)
        raise SilentExit(1)

    if _cwd_worktree_name(repo) == name:
        raise CommandError(
            f"Le worktree {name} est le répertoire courant de la session : "
            "déplacez-vous d'abord (branche de travail ou worktree suivant)."
        )

    delivered, reason = delivery_state(target)
    if not delivered:
        raise CommandError(
            f"Lot non livré, worktree conservé : {reason}. "
            f"Suppression manuelle (confirmation) : {PROG} worktree remove {repo} {name}."
        )

    result = _git(repo, "worktree", "remove", str(target), capture=False)
    if result.returncode != 0:
        return result.returncode
    _git(repo, "worktree", "prune", capture=False)

    success(f"Worktree fermé (lot livré) : {target}")
    return 0


def worktree_prune(args: list[str]) -> int:
    """Balayage explicite des lots livrés."""
    repo_arg = args[0] if args else ""
    if not repo_arg:
        raise CommandError(f"Utilisation : {PROG} worktree prune <repo>")

    repo = _resolve_repo(repo_arg)
    keep: dict[str, str] = {}
    cwd_name = _cwd_worktree_name(repo)
    if cwd_name:
        keep[cwd_name] = "répertoire courant de la session — déplacez-vous d'abord"
    prune_delivered(repo, keep, report_skips=True)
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
    if action == "close":
        return worktree_close(rest)
    if action == "prune":
        return worktree_prune(rest)
    if action in WEBTEST_ACTIONS:
        # Le script webtest reçoit des chemins : résoudre <repo> (alias
        # possible) avant délégation, pour garder une résolution unique.
        args_out = list(rest)
        if args_out:
            args_out[0] = str(resolve_project(args_out[0]))
        result = webtest(action, *args_out)
        # Balayage après libération du verrou : le lot testé peut être livré.
        if action == "release" and result.returncode == 0 and args_out:
            repo = _resolve_repo(args_out[0])
            keep: dict[str, str] = {}
            cwd_name = _cwd_worktree_name(repo)
            if cwd_name:
                keep[cwd_name] = "répertoire courant de la session — déplacez-vous d'abord"
            prune_delivered(repo, keep)
        return result.returncode

    error(f"Sous-commande worktree inconnue : {action or '<vide>'}")
    print()
    print("Sous-commandes : add, list, remove, close, prune, reserve, activate, restore, release, status, force")
    raise SilentExit(1)
