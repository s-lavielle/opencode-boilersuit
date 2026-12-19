"""Serveur MCP boilersuit/host-runner — alias de commandes hôtes pré-déclarés.

Contrairement à `boilersuit/project-runner.run` (ligne de commande libre dans le
conteneur applicatif), l'agent n'exécute JAMAIS de commande libre sur
l'hôte : il invoque des alias nommés — le socle `boilersuit.*` (builtin.py
et `host-runner/commands/*.yaml`) et les commandes déclarées par le projet
(`host-commands.yaml`, `host-commands.d/*.yaml`) — en fournissant
uniquement des valeurs de paramètres validées (sources.py, relecture des
fichiers à chaque appel : ajout ou retrait effectif sans redémarrage).

Exécution sans shell (argv), journalisée dans le journal de l'instance ;
les commandes `relay:` passent par leur canal de relais
(`host-runner/relays/`). Les alias `requires_lock` exigent le jeton du
verrou de test (webtest).
"""

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOLS_DIR = REPO_ROOT / "tools"
RUNNER_SRC_DIR = REPO_ROOT / "project-runner" / "src"

# Sources uniques partagées avec project-runner et tools/ :
# résolution de projet (projects.py), verrou de test (webtest.py),
# parseur YAML (project_settings.yaml).
for _path in (str(RUNNER_SRC_DIR), str(TOOLS_DIR)):
    if _path not in sys.path:
        sys.path.insert(0, _path)

from mcp.server.fastmcp import FastMCP  # noqa: E402

import projects as projects_lib  # noqa: E402
import webtest as webtest_lib  # noqa: E402

import sources  # noqa: E402
from catalog import Alias, CatalogError  # noqa: E402
from hostrun import HostRunError, run_alias  # noqa: E402

mcp = FastMCP("opencode-host-runner")


def _param_summary(alias: Alias) -> str:
    parts = []

    for param in alias.params.values():
        detail = []
        if param.flag:
            detail.append(f"option {param.flag}")
        if param.enum is not None:
            detail.append("valeurs : " + ", ".join(param.enum))
        elif param.pattern is not None:
            detail.append(f"format : {param.pattern.pattern}")
        if param.default is not None:
            detail.append(f"défaut : {param.default}")
        if param.internal:
            detail.append("fourni par le serveur")
        elif not param.required:
            detail.append("optionnel")
        else:
            detail.append("obligatoire")
        parts.append(f"{param.name} ({'; '.join(detail)})")

    return ", ".join(parts) if parts else "aucun"


def _alias_block(aliases: dict[str, Alias]) -> str:
    lines = []

    for name in sorted(aliases):
        alias = aliases[name]
        marks = []
        if alias.relay:
            marks.append(f"canal {alias.relay}")
        if alias.requires_lock:
            marks.append("verrou de test exigé")
        suffix = f" — {', '.join(marks)}" if marks else ""
        lines.append(f"  {name} — {alias.description}{suffix}")
        lines.append(f"    paramètres : {_param_summary(alias)}")

    return "\n".join(lines) if lines else "  (aucun)"


@mcp.tool()
def host_list(project_dir: str) -> str:
    """Liste les alias de commandes hôtes disponibles pour le projet.

    project_dir accepte la racine du projet ou un sous-chemin (worktree).
    Deux sources : le socle `boilersuit.*` (builtin.py +
    host-runner/commands/) et les commandes déclarées par le projet
    (host-commands.yaml, host-commands.d/). Chaque alias indique ses
    paramètres autorisés — seules ces valeurs sont acceptées par host_run.
    """
    root = projects_lib.resolve_project_root(project_dir)

    if root is None:
        return f"Projet non enregistré : {project_dir}"

    try:
        loaded = sources.load(Path(root))
    except CatalogError as exc:
        return f"Commandes hôtes invalides (aucune commande disponible) :\n{exc}"

    parts = [
        f"Alias hôtes disponibles pour {root} :",
        "",
        "socle (builtin.py + host-runner/commands/) :",
        _alias_block(loaded.socle),
        "",
        "host-commands.yaml + host-commands.d/ (projet) :",
        _alias_block(loaded.project),
        "",
    ]

    if loaded.retired:
        parts.append("retirées : " + ", ".join(sorted(loaded.retired)))
        parts.append("")

    parts.append(
        "Aucune autre commande n'est exécutable sur l'hôte : passez par "
        "boilersuit/project-runner.run pour le conteneur applicatif."
    )
    return "\n".join(parts)


@mcp.tool()
def host_run(
    name: str,
    project_dir: str,
    params: dict[str, str] | None = None,
    token: str = "",
) -> str:
    """Exécute un alias de commande hôte pré-déclaré (jamais de commande libre).

    name est l'alias (voir host_list). params ne contient que les valeurs
    des paramètres déclarés par l'alias — toute valeur non conforme
    (énumération, format) est refusée avant exécution. L'exécution se fait
    sans shell, depuis la racine du projet.

    Passer token=... (jeton webtest) pour un alias qui exige le verrou de
    test (requires_lock) : réservez via boilersuit/project-runner.webtest(reserve).
    """
    root = projects_lib.resolve_project_root(project_dir)

    if root is None:
        return f"Projet non enregistré : {project_dir}"

    try:
        loaded = sources.load(Path(root))
    except CatalogError as exc:
        return f"Commandes hôtes invalides :\n{exc}"

    alias = loaded.aliases().get(name)

    if alias is None:
        retired = " (commande retirée)" if name in loaded.retired else ""
        return (
            f"Alias inconnu : {name}{retired} — les alias disponibles sont listés "
            "par host_list(project_dir). Aucune autre commande n'est exécutable "
            "sur l'hôte."
        )

    if alias.requires_lock and not webtest_lib.validate_token(Path(root), token):
        return (
            "Verrou de test requis : réservez via boilersuit/project-runner.webtest(reserve) "
            "et passez le jeton (token=...). Si un autre agent détient le verrou, "
            "attendez ou arrêtez-vous en signalant que c'est occupé."
        )

    internal = {
        param.name: root for param in alias.params.values() if param.internal
    }

    try:
        return run_alias(alias, dict(params or {}), root, internal)
    except HostRunError as exc:
        return f"Refusé — {exc}"


if __name__ == "__main__":
    mcp.run()
