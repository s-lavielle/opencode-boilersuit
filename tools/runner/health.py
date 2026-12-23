"""Diagnostics d'exécution : serveur OpenCode, MCP, checks de modules.

État des MCP donné par `opencode mcp list` DANS le conteneur ; les
vérifications sont pilotées par les modules actifs de l'instance :
prérequis déclarés (module.yaml), serveurs attendus, puis checks
spécifiques (modules/<auteur>/<bibliotheque>/check.sh exécuté dans le conteneur).
"""

from __future__ import annotations

import re
import subprocess
import time
import urllib.error
import urllib.request

from common.console import error, info, success, warn
from common.paths import CONFIG_TEMPLATE_DIR, MODULES_DIR, PROG, SERVICE
from common.sources import asset_flags
from compose.client import Compose, active_module_names
from instance.identity import Instance
from module_config.jsonc import mask_comments

SERVER_WAIT_ATTEMPTS = 30
MCP_WAIT_ATTEMPTS = 20

# Délai de grâce par MCP avant de conclure « n'est pas connecté » : les
# serveurs se connectent en asynchrone après le démarrage du serveur
# (~1 à 5 s), une photo unique au premier coup d'œil criait trop tôt.
MCP_GRACE_ATTEMPTS = 5
MCP_GRACE_DELAY = 1.0


def _http_ok(url: str, timeout: float = 2.0) -> bool:
    try:
        with urllib.request.urlopen(url, timeout=timeout) as response:
            return response.status < 400
    except (urllib.error.URLError, OSError, ValueError):
        return False


def wait_for_server(instance: Instance, compose: Compose) -> bool:
    info("Attente du serveur OpenCode...")
    url = f"http://127.0.0.1:{instance.port}"
    for _ in range(SERVER_WAIT_ATTEMPTS):
        if _http_ok(url):
            success(f"Serveur OpenCode disponible sur le port {instance.port}.")
            return True
        time.sleep(1)

    error(f"Le serveur OpenCode ne répond pas après {SERVER_WAIT_ATTEMPTS} secondes.")
    print()
    info("Derniers logs du conteneur :")
    result = compose.logs_tail(50)
    if result.stdout:
        print(result.stdout, end="")
    if result.stderr:
        print(result.stderr, end="")
    return False


# ============================================================
# MCP
# ============================================================

def mcp_list_output(compose: Compose, instance: Instance) -> str:
    """Sortie de `opencode mcp list` (stdout+stderr, jamais bloquant).

    Interrogé **via `--server` sur le serveur réel** de l'instance
    (authentifié par `OPENCODE_PASSWORD`, présent dans l'env du
    conteneur). Le chemin par défaut de la CLI — le **service managé**
    (`opencode serve --service`, démon séparé) — est sujet à une fenêtre
    de démarrage (« No MCP servers configured » tant que les serveurs ne
    sont pas enregistrés) et aux conflits de port entre instances : des
    sorties muettes ou erronées, sans aucun nom de serveur. Le serveur
    `serve`, lui, porte l'état réel des MCP de l'instance.
    """
    result = compose.exec_opencode(
        "--server", f"http://127.0.0.1:{instance.port}", "mcp", "list",
        capture_output=True, text=True)
    return (result.stdout or "") + (result.stderr or "")


def mcp_status_line(output: str, name: str) -> str:
    """Lignes de l'état MCP mentionnant `name` (regex, insensible à la casse)."""
    return "\n".join(
        line for line in output.splitlines() if re.search(name, line, re.IGNORECASE)
    )


def mcp_needs_auth(status_line: str) -> bool:
    return bool(re.search(r"needs authentication", status_line, re.IGNORECASE))


def mcp_connected(status_line: str) -> bool:
    # Le mot "connected" doit être un mot entier : le motif '<nom>.*connected'
    # matcherait aussi "disconnected".
    return bool(re.search(r"(^|\s)connected(\s|$)", status_line))


def expected_servers(instance: Instance) -> list[str]:
    """Noms des serveurs MCP attendus (modules actifs de l'instance)."""
    try:
        from common.sources import family_sources
        from module_config import load_modules

        modules = load_modules(family_sources("modules"))
        names: list[str] = []
        for name in active_module_names(instance):
            names.extend(modules[name].servers)
        return names
    except Exception:  # noqa: BLE001 — diagnostic, jamais bloquant
        return []


def _run_check_sh(compose: Compose, check_sh) -> bool:
    """`compose exec -T <service> sh -s < check.sh` (script fourni par stdin)."""
    try:
        result = subprocess.run(
            compose.cmd("exec", "-T", SERVICE, "sh", "-s"),
            input=check_sh.read_bytes(),
            check=False,
        )
    except OSError:
        return False
    return result.returncode == 0


ENV_REF_RE = re.compile(r"\{env:([A-Za-z0-9_]+)\}")


def config_env_vars(template: Path) -> list[str]:
    """Variables `{env:…}` référencées par la config du serveur (providers, modèle).

    Ce sont elles que l'environnement du conteneur doit porter — où
    qu'elles soient écrites sur l'hôte (fichier unique `boilersuit.env`
    ou fichiers par famille). Les commentaires ne comptent pas : citer
    `{env:…}` dans une explication n'exige aucune variable (constaté le
    2026-12-23, la doc du gabarit cite `{env:VAR}` et le diagnostic
    réclamait une variable nommée VAR).
    """
    if not template.is_file():
        return []
    text = mask_comments(template.read_text(encoding="utf-8"))
    return sorted(set(ENV_REF_RE.findall(text)))


def check_env_variables(home: Path, verbose: bool = True) -> int:
    """Variables de la config du serveur : déclarées sur l'hôte ? Retourne le nombre de manquantes.

    Contrôle de remplacement des anciens `env_file` obligatoires de
    Compose : depuis le fichier unique, la présence des fichiers n'est
    plus garantie par Compose — c'est la déclaration des variables qui
    compte. `verbose=False` ne signale que les manquantes.
    """
    from instance.envfile import (FAMILY_ENV_FILES, UNIQUE_ENV_FILE,
                                  declared_variables)

    names = config_env_vars(CONFIG_TEMPLATE_DIR / "opencode.jsonc")
    declared = declared_variables([UNIQUE_ENV_FILE, *FAMILY_ENV_FILES], home)
    missing = 0
    for name in names:
        if name in declared:
            if verbose:
                success(f"{name} : déclarée")
        else:
            error(f"{name} : absente des fichiers de variables")
            missing += 1
    if missing:
        info(f"À déclarer dans {UNIQUE_ENV_FILE} "
             "(voir docs/utilisateur/variables-environnement.md).")
    return missing


def check_modules(instance: Instance, compose: Compose) -> int:
    """Diagnostic des modules actifs. Retourne 0 (OK) ou 1 (problèmes)."""
    info("Vérification des modules actifs...")

    active = active_module_names(instance)
    info(f"Modules actifs : {' '.join(active) if active else '<aucun>'}")

    problems = 0

    # Prérequis déclarés (fichiers hôte, variables, binaires).
    from assets.cli import main as asset_main

    try:
        if asset_main([
            "check",
            "--type", "module",
            *asset_flags(),
            "--config-dir", str(instance.config_dir),
        ]) != 0:
            problems = 1
    except SystemExit as exc:
        if exc.code:
            problems = 1

    if not active:
        if problems == 0:
            success("Aucun module actif : rien à vérifier.")
        return problems

    # Au démarrage du serveur, les MCP s'enregistrent en asynchrone
    # (~1 à 5 s) : un `mcp list` précoce renvoie "No MCP servers
    # configured". On patiente que les serveurs apparaissent.
    out = ""
    for _ in range(MCP_WAIT_ATTEMPTS):
        out = mcp_list_output(compose, instance)
        if out and "no mcp servers configured" not in out.lower():
            break
        time.sleep(1)

    if re.search(r"NotFound|spawn", out, re.IGNORECASE):
        error("Un binaire de module est absent du conteneur.")
        info("L'image Docker a changé sans être reconstruite :")
        info(f"  {PROG} build {instance.project_dir}")
        info(f"  {PROG} restart {instance.project_dir}")
        problems = 1

    for name in expected_servers(instance):
        line = ""
        fresh = out
        for attempt in range(MCP_GRACE_ATTEMPTS):
            fresh = mcp_list_output(compose, instance)
            line = mcp_status_line(fresh, name)
            if mcp_connected(line) or mcp_needs_auth(line):
                break
            if not re.search(name, fresh, re.IGNORECASE):
                break  # absent de la configuration : inutile d'attendre
            if attempt < MCP_GRACE_ATTEMPTS - 1:
                time.sleep(MCP_GRACE_DELAY)

        if mcp_connected(line):
            success(f"MCP {name} connecté.")
        elif not re.search(name, fresh, re.IGNORECASE):
            error(f"Le serveur MCP '{name}' est absent de la configuration chargée.")
            info(f"Régénérez la config : {PROG} module generate {instance.project_dir}")
            # La sortie brute dit POURQUOI (config non lue, erreur de la
            # CLI, réponse muette) — ne jamais la masquer.
            info("État MCP :")
            print("\n".join(f"    {ln}" for ln in fresh.splitlines()))
            problems = 1
        elif mcp_needs_auth(line):
            error(f"MCP {name} en attente d'authentification.")
            info(f"Authentifiez-le depuis l'interface : /mcps, puis {name}.")
            problems = 1
        else:
            warn(f"MCP {name} n'est pas connecté.")
            info("État MCP :")
            print("\n".join(f"    {ln}" for ln in fresh.splitlines()))
            problems = 1

    # Vérifications spécifiques portées par les modules, exécutées dans
    # le conteneur (contrat : le script lit l'environnement du service).
    try:
        from compose.client import module_catalog

        catalog = module_catalog()
    except Exception:  # noqa: BLE001 — diagnostic, jamais bloquant
        catalog = {}
    for mod in active:
        mod_dir = catalog[mod].dir if mod in catalog else MODULES_DIR / mod
        check_sh = mod_dir / "check.sh"
        if not check_sh.is_file():
            continue
        if compose.service_running() and _run_check_sh(compose, check_sh):
            success(f"Vérifications spécifiques ({mod}) : OK")
        else:
            error(f"Vérifications spécifiques ({mod}) : en échec.")
            problems = 1

    return problems
