"""Serveur MCP boilersuit/host-runner — alias de commandes hôtes pré-déclarés.

Contrairement à `boilersuit/project-runner.run` (ligne de commande libre dans le
conteneur applicatif), l'agent n'exécute JAMAIS de commande libre sur
l'hôte : il invoque des alias nommés — la famille de confiance
`boilersuit.*` (builtin.py) et le catalogue `host-commands.yaml` du
projet — en fournissant uniquement des valeurs de paramètres validées.

Exécution sans shell (argv), journalisée dans le journal de l'instance.
Les alias `requires_lock` exigent le jeton du verrou de test (webtest).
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

from builtin import BUILTIN  # noqa: E402
from catalog import CATALOG_FILENAME, Alias, CatalogError, load_catalog  # noqa: E402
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
        lock = " — verrou de test exigé" if alias.requires_lock else ""
        lines.append(f"  {name} — {alias.description}{lock}")
        lines.append(f"    paramètres : {_param_summary(alias)}")

    return "\n".join(lines) if lines else "  (aucun)"


@mcp.tool()
def host_list(project_dir: str) -> str:
    """Liste les alias de commandes hôtes disponibles pour le projet.

    project_dir accepte la racine du projet ou un sous-chemin (worktree).
    Deux sources : la famille de confiance `boilersuit.*` (embarquée) et
    le catalogue `host-commands.yaml` à la racine du projet. Chaque alias
    indique ses paramètres autorisés — seules ces valeurs sont acceptées
    par host_run.
    """
    root = projects_lib.resolve_project_root(project_dir)

    if root is None:
        return f"Projet non enregistré : {project_dir}"

    try:
        project_aliases = load_catalog(
            Path(root), reserved=tuple(BUILTIN), check_binary=True
        )
    except CatalogError as exc:
        return f"Catalogue {CATALOG_FILENAME} invalide (aucun alias projet disponible) :\n{exc}"

    parts = [
        f"Alias hôtes disponibles pour {root} :",
        "",
        "boilersuit.* (embarqués) :",
        _alias_block(BUILTIN),
        "",
        f"{CATALOG_FILENAME} (projet) :",
        _alias_block(project_aliases),
        "",
        "Aucune autre commande n'est exécutable sur l'hôte : passez par "
        "boilersuit/project-runner.run pour le conteneur applicatif.",
    ]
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

    alias = BUILTIN.get(name)

    if alias is None:
        try:
            project_aliases = load_catalog(
                Path(root), reserved=tuple(BUILTIN), check_binary=True
            )
        except CatalogError as exc:
            return f"Catalogue {CATALOG_FILENAME} invalide :\n{exc}"
        alias = project_aliases.get(name)

    if alias is None:
        return (
            f"Alias inconnu : {name} — les alias disponibles sont listés par "
            "host_list(project_dir). Aucune autre commande n'est exécutable sur l'hôte."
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
