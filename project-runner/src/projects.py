"""Projets enregistrés par boilersuit (résolution de racine).

Code déplacé de `server.py` pour être partagé avec `host-runner/src/server.py`
(zéro duplication de la résolution de projet entre les deux runners).
"""

from pathlib import Path


def known_projects() -> set[str]:
    """Retourne les projets enregistrés par boilersuit."""
    env_dir = Path(__file__).resolve().parent.parent.parent / ".env.d"

    projects = set()

    for env_file in env_dir.glob("*.env"):
        for line in env_file.read_text().splitlines():
            if line.startswith("OPENCODE_PROJECT="):
                projects.add(line.split("=", 1)[1].strip())

    return projects


def resolve_project_root(project_dir: str) -> str | None:
    """Retourne la racine enregistrée correspondant à project_dir.

    Accepte la racine elle-même ou n'importe quel sous-chemin (typiquement
    un worktree `<repo>/.worktrees/<feature>`). La comparaison se fait après
    résolution des liens symboliques.
    """
    path = Path(project_dir).resolve()
    known = known_projects()

    if str(path) in known:
        return str(path)

    best = None

    for project in known:
        root = Path(project)

        try:
            path.relative_to(root)
        except ValueError:
            continue

        if best is None or len(root.parts) > len(Path(best).parts):
            best = project

    return best
