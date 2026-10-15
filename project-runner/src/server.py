import subprocess
from pathlib import Path

from mcp.server.fastmcp import FastMCP

import webtest as webtest_lib

mcp = FastMCP("opencode-project-runner")


def known_projects() -> set[str]:
    """Retourne les projets enregistrés par opencode-project."""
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


@mcp.tool()
def run(
    command: str,
    project_dir: str,
    requires_lock: bool = False,
    token: str = "",
) -> str:
    """Exécute une commande dans le conteneur app du projet.

    project_dir accepte la racine du projet ou un sous-chemin (worktree).
    La commande est toujours exécutée depuis la racine du projet.

    Passer requires_lock=True pour une commande qui exécute ou compile le
    code modifié (tests, drush, lint, build, migrations) : le jeton du
    verrou de test (webtest) est alors exigé. Les lectures et opérations
    git restent sans verrou.
    """
    root = resolve_project_root(project_dir)

    if root is None:
        return f"Projet non enregistré : {project_dir}"

    if requires_lock and not webtest_lib.validate_token(Path(root), token):
        return (
            "Verrou de test requis : réservez via webtest(reserve) et passez le jeton "
            "(requires_lock=True, token=...). Si un autre agent détient le verrou, "
            "attendez ou arrêtez-vous en signalant que c'est occupé."
        )

    result = subprocess.run(
        [
            "docker",
            "compose",
            "ps",
            "-q",
            "app",
        ],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
    )

    if result.returncode != 0:
        return f"Erreur Compose : {result.stderr.strip()}"

    container_id = result.stdout.strip()

    if not container_id:
        return "Le conteneur app n'est pas démarré."

    result = subprocess.run(
        [
            "docker",
            "exec",
            "-u",
            "app",
            container_id,
            "sh",
            "-lc",
            command,
        ],
        capture_output=True,
        text=True,
        check=False,
    )

    output = result.stdout + result.stderr

    if result.returncode != 0:
        return f"Commande échouée (code {result.returncode}) :\n{output}"

    return output or "(commande terminée sans sortie)"


@mcp.tool()
def webtest(
    action: str,
    project_dir: str,
    owner: str = "",
    feature: str = "",
    token: str = "",
) -> str:
    """Gère le verrou d'essai et la bascule du code servi (worktrees).

    Actions :
    - reserve(owner)  : prend le verrou, retourne un jeton. Si OCCUPÉ,
      attendez ou arrêtez-vous en le signalant.
    - activate(feature, token) : le webroot servi par la stack pointe sur
      <repo>/.worktrees/<feature> (tests web/Playwright).
    - restore(token)  : remet le webroot à l'état initial.
    - release(token)  : libère le verrou (après restore).
    - status          : état du verrou et du point d'entrée.
    - force(owner)    : reprend la main sur un verrou PÉRIMÉ uniquement.

    Règles : réservez avant toute exécution de code modifié (tests, drush,
    build, migrations) ; restore puis release systématiques en fin de test ;
    jamais de force sur un verrou actif ; ne modifiez jamais les fichiers de
    la stack Docker du projet.
    """
    root = resolve_project_root(project_dir)

    if root is None:
        return f"Projet non enregistré : {project_dir}"

    repo = Path(root)

    try:
        if action == "reserve":
            return webtest_lib.do_reserve(repo, owner)
        if action == "activate":
            return webtest_lib.do_activate(repo, feature, token)
        if action == "restore":
            return webtest_lib.do_restore(repo, token)
        if action == "release":
            return webtest_lib.do_release(repo, token)
        if action == "status":
            return webtest_lib.do_status(repo)
        if action == "force":
            return webtest_lib.do_force(repo, owner)
    except webtest_lib.WebtestError as exc:
        return str(exc)

    return f"Action inconnue : {action} (reserve/activate/restore/release/status/force)"


if __name__ == "__main__":
    mcp.run()
