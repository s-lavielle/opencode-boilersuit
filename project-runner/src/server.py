import subprocess
from pathlib import Path

from mcp.server.fastmcp import FastMCP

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


@mcp.tool()
def run(command: str, project_dir: str) -> str:
    """Exécute une commande dans le conteneur app du projet."""
    if project_dir not in known_projects():
        return f"Projet non enregistré : {project_dir}"

    result = subprocess.run(
        [
            "docker",
            "compose",
            "ps",
            "-q",
            "app",
        ],
        cwd=project_dir,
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


if __name__ == "__main__":
    mcp.run()
