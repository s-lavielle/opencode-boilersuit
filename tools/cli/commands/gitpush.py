"""Commande `git-push` : publication d'une branche vers le dépôt distant.

Pousse depuis la racine enregistrée du projet, avec une **branche
explicite** : jamais de `git push` nu, qui pousserait la branche de
travail de la racine et non celle du lot (voir
`agent/knowledge/project/host-runner.md`).

En mode classique, `git push` s'exécute sur l'hôte directement. En mode
container, il est relayé au démon hôte (`tools/hostrelay.py`) : dans
l'image d'outillage, `ssh` refuse de démarrer (aucune entrée passwd pour
l'uid) et l'identité de l'utilisateur est hors de portée — seul l'hôte
pousse avec ses clés SSH, comme depuis un terminal.

Le argv est fixe (`git -C <projet> push <remote> <branche>`) et ses
composants sont revalidés ici : la commande ne transporte jamais de
paramètre libre vers le relais.
"""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

from common.errors import CommandError
from common.paths import PROG
from common.runtime import MODE_CONTAINER, runtime_mode

# Mêmes bornes que les alias embarqués (host-runner/src/builtin.py) :
# la validation est rejouée ici, le relais ne reçoit que du déjà validé.
REF_PATTERN = re.compile(r"^[A-Za-z0-9._][A-Za-z0-9._/-]*$")
# Remote : pas de tiret initial — sinon la valeur serait reprise par git
# comme option (`--all`, `--receive-pack=…`) au lieu d'un nom de remote.
REMOTE_PATTERN = re.compile(r"^[A-Za-z0-9._][A-Za-z0-9._-]*$")

MAX_OUTPUT = 100_000
PUSH_TIMEOUT = 180


def build_argv(project_dir: Path, branche: str, remote: str) -> list[str]:
    """Argv fixe du push, composants revalidés (défense en profondeur)."""
    if not REF_PATTERN.fullmatch(branche):
        raise CommandError(f"branche inexploitable : {branche}")
    if not REMOTE_PATTERN.fullmatch(remote):
        raise CommandError(f"remote inexploitable : {remote}")
    return ["git", "-C", str(project_dir), "push", remote, branche]


def _run_local(argv: list[str]) -> tuple[bool, str]:
    """Exécute argv sur la machine courante (mode classique : l'hôte)."""
    try:
        result = subprocess.run(
            argv,
            capture_output=True,
            text=True,
            check=False,
            timeout=PUSH_TIMEOUT,
        )
    except FileNotFoundError:
        return False, f"binaire introuvable : {argv[0]}"
    except subprocess.TimeoutExpired:
        return False, f"commande expirée après {PUSH_TIMEOUT} s"

    output = ((result.stdout or "") + (result.stderr or ""))
    if len(output) > MAX_OUTPUT:
        output = output[:MAX_OUTPUT] + "\n[sortie tronquée]"

    if result.returncode != 0:
        return False, f"Commande échouée (code {result.returncode}) :\n{output}"
    return True, output


def cmd_gitpush(project_dir: Path, args: list[str]) -> int:
    if not 1 <= len(args) <= 2:
        raise CommandError(f"usage : {PROG} git-push <projet> <branche> [<remote>]")

    branche = args[0]
    remote = args[1] if len(args) > 1 else "origin"
    argv = build_argv(project_dir, branche, remote)

    if runtime_mode() == MODE_CONTAINER:
        import hostrelay

        ok, detail = hostrelay.request(argv, timeout=PUSH_TIMEOUT)
    else:
        ok, detail = _run_local(argv)

    if not ok:
        raise CommandError(detail)

    print(detail or "(commande terminée sans sortie)")
    return 0
