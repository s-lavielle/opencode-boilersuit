"""Projets enregistrés par boilersuit (résolution de racine).

Code déplacé de `server.py` pour être partagé avec `host-runner/src/server.py`
(zéro duplication de la résolution de projet entre les deux runners).
"""

from pathlib import Path


def env_dir() -> Path:
    """Répertoire des environnements d'instance (`.env.d/` du checkout)."""
    return Path(__file__).resolve().parent.parent.parent / ".env.d"


def read_env_file(env_file: Path) -> dict[str, str]:
    """Analyse `CLE=valeur` ligne par ligne — le fichier n'est jamais exécuté."""
    values: dict[str, str] = {}

    for line in env_file.read_text().splitlines():
        if "=" not in line:
            continue
        key, _, value = line.partition("=")
        values[key.strip()] = value.strip()

    return values


def find_env_file(repo: Path) -> Path | None:
    """Fichier `.env.d/<id>.env` enregistrant ce projet, si présent.

    La comparaison se fait sur les chemins résolus : un `project_dir`
    passé avec un symlink doit trouver son environnement, sinon le runner
    retomberait silencieusement sur les défauts (service `app`).
    """
    target = Path(repo).resolve()

    for env_file in sorted(env_dir().glob("*.env")):
        value = read_env_file(env_file).get("OPENCODE_PROJECT")

        if value and Path(value).resolve() == target:
            return env_file

    return None


def project_env(repo: Path) -> dict[str, str]:
    """Variables d'environnement enregistrées pour ce projet ({} si inconnu)."""
    env_file = find_env_file(repo)

    if env_file is None:
        return {}

    return read_env_file(env_file)


def known_projects() -> set[str]:
    """Retourne les projets enregistrés par boilersuit."""
    projects = set()

    for env_file in env_dir().glob("*.env"):
        value = read_env_file(env_file).get("OPENCODE_PROJECT")

        if value:
            projects.add(value)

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
