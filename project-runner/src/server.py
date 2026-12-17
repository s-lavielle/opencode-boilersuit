import subprocess
from pathlib import Path

from mcp.server.fastmcp import FastMCP

import appstate
import projects as projects_lib

mcp = FastMCP("opencode-project-runner")


@mcp.tool()
def run(command: str, project_dir: str) -> str:
    """Exécute une commande dans le conteneur applicatif du projet.

    project_dir accepte la racine du projet ou un sous-chemin. La commande
    est toujours exécutée depuis la racine du projet.

    Le mode nominal est le service `app` (ou celui des variables
    d'instance APP_SERVICE/APP_USER) en marche ; son absence ne bloque
    jamais la session — elle bascule en mode dégradé avec un message qui
    dit quoi faire (voir appstate).
    """
    root = projects_lib.resolve_project_root(project_dir)

    if root is None:
        return f"Projet non enregistré : {project_dir}"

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


if __name__ == "__main__":
    mcp.run()
