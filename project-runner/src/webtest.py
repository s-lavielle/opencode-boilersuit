"""Verrou d'essai et bascule du code servi pour les worktrees.

Protocole (une seule fenêtre de test par projet) :

    reserve   -> attribue le verrou et retourne un jeton
    activate  -> le code de la feature est reporté dans le répertoire principal
    restore   -> retour à l'état initial du répertoire principal
    release   -> libération du verrou

La stack Docker du projet n'est jamais modifiée : seule la bascule de code
dans le dépôt change pendant la fenêtre de test, strictement encadrée par
le verrou.

Deux mécanismes d'activation, sélectionnés par `mode=` dans
`opencode-home/<id>/worktree.conf` :

- `checkout` (défaut) : `git checkout --detach <sha du worktree>` dans
  l'arbre principal (restore = retour à la branche/SHA d'origine). Le
  contenu non tracké (core, vendor, settings…) reste en place : adapté aux
  docroots mixtes. Seul le code COMMITÉ du worktree est testé.
- `symlink` : le point d'entrée (`public/` par défaut) est renommé en
  `.worktrees/.webroot-backup/` et remplacé par un lien vers le worktree.
  Nécessite un docroot complet dans le worktree (fichiers trackés).

Usage CLI (utilisé par boilersuit et le MCP project-runner) :

    webtest.py reserve  <repo> --owner LABEL
    webtest.py activate <repo> <worktree> --token T
    webtest.py restore  <repo> --token T
    webtest.py release  <repo> --token T
    webtest.py status   <repo>
    webtest.py force    <repo> --owner LABEL
"""

from __future__ import annotations

import argparse
import os
import re
import secrets
import shutil
import subprocess
import sys
import time
from pathlib import Path

import appstate

STALE_AFTER = 30 * 60
WORKTREES_DIR = ".worktrees"
LOCK_DIR_NAME = ".webtest.lock"
BACKUP_DIR_NAME = ".webroot-backup"
DEFAULT_ENTRY_POINTS = ("public",)
DEFAULT_MODE = "checkout"
FEATURE_RE = re.compile(r"[A-Za-z0-9._-]+")

DATE_FORMAT = "%Y-%m-%d %H:%M:%S"


class WebtestError(Exception):
    pass


def worktrees_root(repo: Path) -> Path:
    return repo / WORKTREES_DIR


def lock_dir(repo: Path) -> Path:
    return worktrees_root(repo) / LOCK_DIR_NAME


def backup_root(repo: Path) -> Path:
    return worktrees_root(repo) / BACKUP_DIR_NAME


def feature_dir(repo: Path, feature: str) -> Path:
    return worktrees_root(repo) / feature


def check_feature(feature: str) -> str:
    if not FEATURE_RE.fullmatch(feature or ""):
        raise WebtestError(f"Nom de worktree invalide : {feature!r}")
    return feature


def find_env_file(repo: Path) -> Path | None:
    env_dir = Path(__file__).resolve().parent.parent.parent / ".env.d"

    for env_file in sorted(env_dir.glob("*.env")):
        values = {}
        for line in env_file.read_text().splitlines():
            if "=" in line:
                key, _, value = line.partition("=")
                values[key.strip()] = value.strip()

        if values.get("OPENCODE_PROJECT") == str(repo):
            return env_file

    return None


def read_conf(repo: Path) -> dict[str, str]:
    """Lit opencode-home/<id>/worktree.conf du projet, si présent."""
    env_file = find_env_file(repo)

    if env_file is None:
        return {}

    match = re.search(r"^OPENCODE_HOME=(.+)$", env_file.read_text(), re.MULTILINE)

    if not match:
        return {}

    conf = Path(match.group(1).strip()) / "worktree.conf"

    if not conf.is_file():
        return {}

    values = {}

    for line in conf.read_text().splitlines():
        line = line.strip()

        if line and not line.startswith("#") and "=" in line:
            key, _, value = line.partition("=")
            values[key.strip()] = value.strip()

    return values


def mode_for(repo: Path) -> str:
    mode = read_conf(repo).get("mode", DEFAULT_MODE)

    if mode not in ("checkout", "symlink"):
        raise WebtestError(f"Mode inconnu dans worktree.conf : {mode}")

    return mode


def entry_points(repo: Path, override: str = "") -> tuple[str, ...]:
    if override:
        return tuple(p.strip() for p in override.split(",") if p.strip())

    conf = read_conf(repo).get("entry_points", "")

    if conf:
        return tuple(p.strip() for p in conf.split(",") if p.strip())

    return DEFAULT_ENTRY_POINTS


def read_lock_field(repo: Path, name: str) -> str:
    path = lock_dir(repo) / name

    if not path.is_file():
        return ""

    return path.read_text().strip()


def write_lock_field(repo: Path, name: str, value: str) -> None:
    (lock_dir(repo) / name).write_text(value)


def lock_age(repo: Path) -> float:
    since = read_lock_field(repo, "since")

    if not since:
        return 0.0

    try:
        return max(0.0, time.time() - float(since))
    except ValueError:
        return 0.0


def lock_is_stale(repo: Path) -> bool:
    return lock_age(repo) > STALE_AFTER


def lock_summary(repo: Path) -> str:
    if not lock_dir(repo).is_dir():
        return "Libre."

    owner = read_lock_field(repo, "owner") or "?"
    feature = read_lock_field(repo, "feature") or "-"
    since_ts = read_lock_field(repo, "since")

    try:
        since = time.strftime(DATE_FORMAT, time.localtime(float(since_ts)))
    except ValueError:
        since = "?"

    state = "PÉRIMÉ" if lock_is_stale(repo) else "ACTIF"

    return (
        f"Verrou {state} — propriétaire : {owner} — depuis : {since} "
        f"({int(lock_age(repo) // 60)} min) — worktree servi : {feature}"
    )


def validate_token(repo: Path, token: str) -> bool:
    if not token or not lock_dir(repo).is_dir():
        return False

    if lock_is_stale(repo):
        return False

    stored = read_lock_field(repo, "token")

    if not stored or not token:
        return False

    return secrets.compare_digest(stored.encode("utf-8"), token.encode("utf-8"))


def has_active_swap(repo: Path, entries: tuple[str, ...]) -> bool:
    root = backup_root(repo)

    return any((root / entry).exists() or (root / entry).is_symlink() for entry in entries)


def is_active(repo: Path) -> bool:
    return bool(read_lock_field(repo, "feature"))


def git(repo: Path, *args: str, check: bool = True) -> str:
    result = subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    )

    if check and result.returncode != 0:
        raise WebtestError(f"git {' '.join(args)} : {result.stderr.strip()}")

    return result.stdout.strip()


def cache_clear(repo: Path) -> str:
    try:
        result = subprocess.run(
            ["docker", "compose", "ps", "-q", "app"],
            cwd=repo,
            capture_output=True,
            text=True,
            check=False,
            timeout=30,
        )

        container_id = result.stdout.strip()

        if result.returncode != 0 or not container_id:
            return "cache : ignoré (conteneur app indisponible)"

        result = subprocess.run(
            [
                "docker",
                "exec",
                "-u",
                "app",
                container_id,
                "sh",
                "-lc",
                "drush cr || vendor/bin/drush cr",
            ],
            capture_output=True,
            text=True,
            check=False,
            timeout=120,
        )
    except (OSError, subprocess.SubprocessError):
        return "cache : ignoré (docker indisponible)"

    if result.returncode != 0:
        return "cache : échec du reset (ignoré)"

    return "cache : purgé"


def do_reserve(repo: Path, owner: str, override: str = "") -> str:
    if not owner.strip():
        raise WebtestError("owner est obligatoire (label de la session).")

    lock = lock_dir(repo)

    if lock.is_dir():
        current_owner = read_lock_field(repo, "owner")

        if lock_is_stale(repo):
            raise WebtestError(
                f"Verrou périmé ({lock_summary(repo)}). "
                "Utilisez force pour reprendre la main."
            )

        if current_owner == owner.strip():
            token = read_lock_field(repo, "token")
            return f"VERROU DÉJÀ DÉTENU ({owner}) — jeton : {token}"

        raise WebtestError(f"OCCUPÉ par {current_owner} — {lock_summary(repo)}")

    worktrees_root(repo).mkdir(parents=True, exist_ok=True)

    # Garantit l'exclusion de .worktrees/ (info/exclude local, aucun commit).
    exclude = git(repo, "rev-parse", "--path-format=absolute", "--git-path", "info/exclude", check=False)

    if exclude:
        exclude_path = Path(exclude)

        try:
            content = exclude_path.read_text() if exclude_path.is_file() else ""

            if ".worktrees/" not in content.splitlines():
                exclude_path.parent.mkdir(parents=True, exist_ok=True)
                exclude_path.write_text(content + ".worktrees/\n")
        except OSError:
            pass

    token = secrets.token_hex(16)

    try:
        lock.mkdir()
    except FileExistsError:
        raise WebtestError(f"OCCUPÉ — {lock_summary(repo)}") from None

    write_lock_field(repo, "owner", owner.strip())
    write_lock_field(repo, "since", str(time.time()))
    write_lock_field(repo, "token", token)
    write_lock_field(repo, "feature", "")
    write_lock_field(repo, "head", "")
    write_lock_field(repo, "branch", "")

    return (
        f"RÉSERVÉ ({owner}) — mode : {mode_for(repo)} "
        f"— jeton : {token}"
    )


def worktree_head(repo: Path, feature: str) -> str:
    """Retourne le SHA commité du worktree, résolu depuis le dépôt principal.

    Priorité :
    1. `git worktree list --porcelain` (valable quel que soit le côté —
       hôte ou conteneur — qui a créé le worktree) ;
    2. la ref `refs/heads/<feature>` ;
    3. le HEAD du répertoire du worktree.
    """
    listing = git(repo, "worktree", "list", "--porcelain", check=False)
    suffix = f"{os.sep}.worktrees{os.sep}{feature}"
    path = ""
    head = ""

    for line in listing.splitlines() + [""]:
        if line.startswith("worktree "):
            path = line[len("worktree ") :]
            head = ""
        elif line.startswith("HEAD "):
            head = line[len("HEAD ") :]
        elif not line:
            if path.endswith(suffix) and head:
                return head
            path = ""
            head = ""

    head = git(repo, "rev-parse", "--verify", "--quiet", f"refs/heads/{feature}", check=False)

    if head:
        return head

    return git(feature_dir(repo, feature), "rev-parse", "HEAD", check=False)


def _activate_checkout(repo: Path, feature: str) -> str:
    target_root = feature_dir(repo, feature)

    if not target_root.is_dir():
        raise WebtestError(f"Le worktree n'existe pas : {target_root}")

    dirty = subprocess.run(
        ["git", "-C", str(repo), "diff-index", "--quiet", "HEAD", "--"],
        capture_output=True,
        check=False,
    )

    if dirty.returncode != 0:
        raise WebtestError(
            "Le répertoire principal contient des changements trackés non commités. "
            "Committez ou stash-les avant activate."
        )

    head = git(repo, "rev-parse", "HEAD")
    branch = git(repo, "symbolic-ref", "--quiet", "--short", "HEAD", check=False)
    target_sha = worktree_head(repo, feature)

    if not target_sha:
        raise WebtestError(
            f"Impossible de déterminer le commit du worktree {feature} depuis l'hôte. "
            "Créez les worktrees avec 'boilersuit worktree add' (côté hôte)."
        )

    git(repo, "checkout", "--detach", target_sha)

    write_lock_field(repo, "head", head)
    write_lock_field(repo, "branch", branch)

    return (
        f"ACTIVÉ (checkout) : répertoire principal → {target_sha[:8]} "
        f"(.worktrees/{feature}) — {cache_clear(repo)}"
    )


def _restore_checkout(repo: Path) -> str:
    head = read_lock_field(repo, "head")
    branch = read_lock_field(repo, "branch")

    if not head:
        return "RESTAURÉ : rien à faire (déjà à l'état initial)."

    destination = branch or head
    git(repo, "checkout", "-f", destination)
    git(repo, "reset", "--hard", head, check=False)

    write_lock_field(repo, "head", "")
    write_lock_field(repo, "branch", "")
    write_lock_field(repo, "feature", "")

    return f"RESTAURÉ (checkout) : retour à {destination} — {cache_clear(repo)}"


def _activate_symlink(repo: Path, feature: str, override: str = "") -> str:
    entries = entry_points(repo, override)
    target_root = feature_dir(repo, feature)

    if not target_root.is_dir():
        raise WebtestError(f"Le worktree n'existe pas : {target_root}")

    backup = backup_root(repo)

    for entry in entries:
        src = repo / entry
        dst = target_root / entry
        bak = backup / entry

        if bak.exists() or bak.is_symlink():
            raise WebtestError(
                f"État incohérent : {bak} existe déjà. Lancez restore avant de réactiver."
            )

        if not dst.exists():
            raise WebtestError(
                f"Le worktree ne contient pas le point d'entrée : {dst} "
                "(mode symlink : le docroot doit être complet dans le worktree)."
            )

        if not src.exists() and not src.is_symlink():
            raise WebtestError(f"Point d'entrée absent dans le dépôt : {src}")

    backup.mkdir(parents=True, exist_ok=True)

    for entry in entries:
        src = repo / entry
        dst = target_root / entry
        bak = backup / entry

        os.rename(src, bak)
        os.symlink(os.path.relpath(dst, repo), src)

    return (
        f"ACTIVÉ (symlink) : {', '.join(entries)} → .worktrees/{feature} "
        f"— {cache_clear(repo)}"
    )


def _restore_symlink(repo: Path, override: str = "") -> str:
    entries = entry_points(repo, override)
    backup = backup_root(repo)
    restored = []

    for entry in entries:
        src = repo / entry
        bak = backup / entry

        if not bak.exists() and not bak.is_symlink():
            continue

        if src.is_symlink():
            src.unlink()
        elif src.exists():
            raise WebtestError(
                f"Refus de restaurer : {src} existe et n'est pas le lien de test. "
                "Intervention manuelle requise."
            )

        os.rename(bak, src)
        restored.append(entry)

    if restored and not has_active_swap(repo, entries):
        shutil.rmtree(backup, ignore_errors=True)

    if not restored:
        return "RESTAURÉ : rien à faire (déjà à l'état initial)."

    return f"RESTAURÉ (symlink) : {', '.join(restored)} — {cache_clear(repo)}"


def do_activate(repo: Path, feature: str, token: str, override: str = "") -> str:
    check_feature(feature)

    if not validate_token(repo, token):
        raise WebtestError("Jeton absent, invalide ou verrou périmé. Réservez d'abord.")

    if is_active(repo):
        raise WebtestError(
            f"Un worktree est déjà servi ({read_lock_field(repo, 'feature')}). "
            "Lancez restore avant de réactiver."
        )

    mode = mode_for(repo)

    if mode == "symlink":
        message = _activate_symlink(repo, feature, override)
    else:
        message = _activate_checkout(repo, feature)

    write_lock_field(repo, "feature", feature)
    return message


def do_restore(repo: Path, token: str, override: str = "", require_token: bool = True) -> str:
    if require_token and not validate_token(repo, token):
        raise WebtestError("Jeton absent, invalide ou verrou périmé.")

    mode = mode_for(repo)

    if mode == "symlink":
        message = _restore_symlink(repo, override)
    else:
        message = _restore_checkout(repo)

    if lock_dir(repo).is_dir():
        write_lock_field(repo, "feature", "")

    return message


def do_release(repo: Path, token: str, override: str = "") -> str:
    if not validate_token(repo, token):
        raise WebtestError("Jeton absent, invalide ou verrou périmé.")

    if is_active(repo):
        raise WebtestError("Un worktree est encore servi. Lancez restore avant release.")

    entries = entry_points(repo, override)

    if has_active_swap(repo, entries):
        raise WebtestError("Un worktree est encore servi. Lancez restore avant release.")

    shutil.rmtree(lock_dir(repo), ignore_errors=True)

    return "LIBÉRÉ."


def do_force(repo: Path, owner: str, override: str = "") -> str:
    if not owner.strip():
        raise WebtestError("owner est obligatoire (label de la session).")

    if not lock_dir(repo).is_dir():
        return do_reserve(repo, owner, override)

    if not lock_is_stale(repo):
        raise WebtestError(
            f"Verrou encore actif : {lock_summary(repo)} Force impossible avant péremption."
        )

    previous = read_lock_field(repo, "owner") or "?"
    message = do_restore(repo, token="", override=override, require_token=False)

    shutil.rmtree(lock_dir(repo), ignore_errors=True)
    result = do_reserve(repo, owner, override)

    return f"FORCE ({previous} → {owner}) — {message} — {result}"


def do_status(repo: Path, override: str = "") -> str:
    entries = entry_points(repo, override)
    lines = [lock_summary(repo), f"Mode d'activation : {mode_for(repo)}"]

    try:
        head = git(repo, "rev-parse", "--short", "HEAD")
        branch = git(repo, "symbolic-ref", "--quiet", "--short", "HEAD", check=False)
        lines.append(f"Répertoire principal : {branch or '(détaché)'} @ {head}")
    except WebtestError:
        pass

    swap = backup_root(repo)

    for entry in entries:
        src = repo / entry
        state = "absent"

        if src.is_symlink():
            state = f"lien → {os.readlink(src)}"
        elif src.exists():
            state = "répertoire"

        lines.append(f"Point d'entrée {entry} : {state}")

    if has_active_swap(repo, entries):
        lines.append(f"Sauvegarde présente : {swap}")

    lines.append(f"Worktrees : {worktrees_root(repo)}")

    # Informationnel : l'état du conteneur applicatif ne modifie rien,
    # mais évite de le découvrir au premier `run` (mode dégradé).
    state, detail = appstate.app_container_state(repo)
    lines.append(f"Conteneur app : {appstate.describe(state, detail)}")

    return "\n".join(lines)


ACTIONS = ("reserve", "activate", "restore", "release", "status", "force")


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("action", choices=ACTIONS)
    parser.add_argument("repo", type=Path)
    parser.add_argument("feature_name", nargs="?", default="", help="Worktree visé (activate).")
    parser.add_argument("--owner", default="")
    parser.add_argument("--feature", default="")
    parser.add_argument("--token", default="")
    parser.add_argument("--entry", default="", help="Points d'entrée séparés par des virgules (mode symlink).")

    args = parser.parse_args(argv)
    repo = args.repo.resolve()
    feature = args.feature_name or args.feature

    if not repo.is_dir():
        print(f"Répertoire introuvable : {repo}", file=sys.stderr)
        return 1

    try:
        if args.action == "reserve":
            print(do_reserve(repo, args.owner, args.entry))
        elif args.action == "activate":
            print(do_activate(repo, feature, args.token, args.entry))
        elif args.action == "restore":
            print(do_restore(repo, args.token, args.entry))
        elif args.action == "release":
            print(do_release(repo, args.token, args.entry))
        elif args.action == "status":
            print(do_status(repo, args.entry))
        elif args.action == "force":
            print(do_force(repo, args.owner, args.entry))
    except WebtestError as exc:
        print(str(exc), file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
