import subprocess
from pathlib import Path

from mcp.server.fastmcp import FastMCP

import appstate
import projects as projects_lib
import webtest as webtest_lib

mcp = FastMCP("opencode-project-runner")


@mcp.tool()
def run(
    command: str,
    project_dir: str,
    requires_lock: bool = False,
    token: str = "",
) -> str:
    """Exécute une commande dans le conteneur applicatif du projet.

    project_dir accepte la racine du projet ou un sous-chemin (worktree).
    La commande est toujours exécutée depuis la racine du projet.

    Passer requires_lock=True pour une commande qui exécute ou compile le
    code modifié (tests, drush, lint, build, migrations) : le jeton du
    verrou de test (webtest) est alors exigé. Les lectures et opérations
    git restent sans verrou.
    """
    root = projects_lib.resolve_project_root(project_dir)

    if root is None:
        return f"Projet non enregistré : {project_dir}"

    if requires_lock and not webtest_lib.validate_token(Path(root), token):
        return (
            "Verrou de test requis : réservez via webtest(reserve) et passez le jeton "
            "(requires_lock=True, token=...). Si un autre agent détient le verrou, "
            "attendez ou arrêtez-vous en signalant que c'est occupé."
        )

    # État du conteneur applicatif : le mode nominal est le service `app`
    # (ou celui des settings) en marche, mais l'absence ne bloque jamais la
    # session — elle bascule en mode dégradé avec un message qui dit quoi
    # faire (voir appstate).
    repo = Path(root)
    state, detail = appstate.app_container_state(repo)

    if state != appstate.RUNNING:
        return appstate.degraded_message(
            state, detail, service=appstate.service_name(repo))

    container_id = detail

    result = subprocess.run(
        [
            "docker",
            "exec",
            "-u",
            appstate.exec_user(repo),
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
    root = projects_lib.resolve_project_root(project_dir)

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
