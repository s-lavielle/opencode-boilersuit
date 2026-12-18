"""Commandes d'inspection : status, list, diagnose."""

from __future__ import annotations

import io
import subprocess
import sys
from contextlib import redirect_stdout
from pathlib import Path

from common.console import error, info, success, warn
from common.gitinfo import template_source
from common.paths import ENV_DIR, RUNNER_SRC_DIR
from common.render import render_listing, use_color
from common.sources import asset_flags
from compose.client import BASE_COMPOSE_FILE, Compose, compose_for
from instance.settings import show_settings_state, sync_agent_settings
from instance.envfile import read_env_file, write_env
from runner.health import _http_ok, check_modules, mcp_list_output
from runner.lifecycle import (
    host_runner_container_name,
    runner_container_name,
    runner_running,
)

# État du conteneur applicatif : source unique partagée avec project-runner
# (même patron que hostcheck pour HOST_RUNNER_SRC_DIR).
if str(RUNNER_SRC_DIR) not in sys.path:
    sys.path.insert(0, str(RUNNER_SRC_DIR))

import appstate  # noqa: E402


def _banner_status() -> None:
    print()
    print("========================================")
    print("          opencode-boilersuit")
    print("========================================")
    print()


def cmd_status(project_dir: Path) -> int:
    inst = write_env(project_dir)

    _banner_status()
    print(f"Projet : {project_dir}")
    print(f"Template : {template_source()}")
    print()

    show_settings_state(inst)
    sync_agent_settings(inst)
    print()

    compose = compose_for(inst)
    result = compose.run("ps", capture_output=True, text=True)
    if result.stdout:
        print(result.stdout, end="")
    if result.stderr:
        print(result.stderr, end="")
    if result.returncode != 0:
        return result.returncode
    print()

    # Le conteneur applicatif est le mode nominal, mais son absence reste
    # utilisable (mode dégradé) : c'est informationnel, jamais bloquant.
    _show_app_state(project_dir)

    if compose.service_running():
        success("Conteneur : EN MARCHE")
    else:
        warn("Conteneur : ARRÊTÉ")
        return 0

    if _http_ok(f"http://127.0.0.1:{inst.port}"):
        success("Serveur : ACTIF")
    else:
        warn("Serveur : INACTIF")

    print()
    print("========================================")
    print("                 MCP")
    print("========================================")
    print()

    print("Modules actifs :")
    from assets.cli import main as asset_main

    buffer = io.StringIO()
    try:
        with redirect_stdout(buffer):
            asset_main([
                "list",
                "--type", "module",
                *asset_flags(),
                "--config-dir", str(inst.config_dir),
            ])
    except SystemExit:
        pass
    for line in buffer.getvalue().splitlines():
        print(f"  {line}")
    print()

    output = mcp_list_output(compose)
    print(output, end="")
    return 0


def _show_app_state(project_dir: Path) -> None:
    """État du conteneur applicatif — informationnel, jamais bloquant."""
    state, detail = appstate.app_container_state(project_dir)
    service = appstate.service_name(project_dir)
    line = f"Conteneur applicatif ({service}) : {appstate.describe(state, detail)}"
    if state == appstate.RUNNING:
        success(line)
    else:
        warn(line)


def _runner_label(running: bool, expected: bool | None) -> tuple[str, str | None]:
    """(libellé, clé de couleur) d'un runner : en marche, arrêté, ou non attendu.

    `expected` : le module est actif sur l'instance (None = inconnu, repli
    sur l'affichage historique « ARRÊTÉ »). Un runner dont le module est
    inactif affiche « — » plutôt qu'un faux « ARRÊTÉ ».
    """
    if running:
        return "EN MARCHE", "vert"
    if expected is False:
        return "—", None
    return "ARRÊTÉ", "rouge"


def _active_modules(home: Path) -> set[str] | None:
    """Modules actifs de l'instance (best-effort : None si inconnable).

    Jamais bloquant : `list` reste une lecture rapide, même si le
    catalogue des modules ne se charge pas.
    """
    try:
        from common.sources import family_sources
        from module_config import effective_active, load_modules

        return set(effective_active(
            home / ".config" / "opencode",
            load_modules(family_sources("modules"))))
    except Exception:  # noqa: BLE001
        return None


def cmd_list() -> int:
    print()
    print("========================================")
    print("       Projets OpenCode gérés")
    print("========================================")
    print()

    env_files = sorted(ENV_DIR.glob("*.env")) if ENV_DIR.is_dir() else []
    if not env_files:
        warn("Aucun projet enregistré.")
        print()
        return 0

    rows = []
    count = 0
    for env_file in env_files:
        # Chaque valeur est extraite du fichier d'env sans jamais l'exécuter.
        values = read_env_file(env_file)
        project_dir = values.get("OPENCODE_PROJECT", "")
        port = values.get("OPENCODE_PORT", "")
        home = Path(values.get("OPENCODE_HOME", ""))

        # Le nom du projet Compose est dérivé du nom de fichier d'env.
        compose_name = f"opencode-{env_file.stem}"
        compose = Compose(env_file=env_file, project_name=compose_name, files=[BASE_COMPOSE_FILE])

        if compose.service_running():
            container_running = True
            container_status = ("EN MARCHE", "vert")
        elif compose.service_exists():
            container_running = False
            container_status = ("ARRÊTÉ", "jaune")
        else:
            container_running = False
            container_status = "ABSENT"

        # Les runners tournent sur deux backends : pid (hôte) ou conteneur
        # `opencode-runner-<id>` / `opencode-host-runner-<id>` (mode
        # container, sans pid file). Un runner dont le module est inactif
        # n'est pas attendu : « — » plutôt qu'un faux « ARRÊTÉ ».
        active = _active_modules(home)

        runner_status = _runner_label(
            runner_running(home / "project-runner.pid",
                           runner_container_name(env_file.stem)),
            None if active is None else "boilersuit/project-runner" in active)

        host_status = _runner_label(
            runner_running(home / "host-runner.pid",
                           host_runner_container_name(env_file.stem)),
            None if active is None else "boilersuit/host-runner" in active)

        if container_running and _http_ok(f"http://127.0.0.1:{port}", timeout=1):
            server_status = ("ACTIF", "vert")
        else:
            server_status = ("INACTIF", "rouge")

        rows.append([project_dir, port, container_status,
                     runner_status, host_status, server_status])
        count += 1

    for line in render_listing(
            ["PROJET", "PORT", "CONTENEUR", "RUNNER", "HOST", "SERVEUR"],
            rows, color=use_color()):
        print(line)

    print()
    info(f"{count} projet(s) enregistré(s).")
    print()
    return 0


def check_agents_rules(inst) -> int:
    """Vérifie que les règles actives sont chargées une seule fois.

    Le canal est le champ `instructions` du opencode.jsonc, chargé par
    OpenCode : chaque entrée locale doit résoudre vers un fichier
    présent. L'ancienne région `loaded-rules` du AGENTS.md ne doit plus
    subsister — elle rechargeait les mêmes textes (double injection,
    assemblage supprimé le 2026-11-28). Retourne le nombre de problèmes.
    """
    from module_config.agents_md import (
        BEGIN,
        END,
        LEGACY_BEGINS,
        read_instructions,
        resolve_local,
    )

    agents = inst.config_dir / "AGENTS.md"
    text = agents.read_text() if agents.is_file() else ""
    problems = 0
    if any(marker in text for marker in (BEGIN, END, *LEGACY_BEGINS)):
        error("AGENTS.md : région `loaded-rules` résiduelle — les règles "
              "seraient chargées deux fois (`boilersuit sync` corrige).")
        problems += 1
    for entry in read_instructions(inst.config_dir):
        path = resolve_local(inst.config_dir, entry)
        if path is None:
            error(f"Entrée `instructions` non résolue : {entry}")
            problems += 1
            continue
        if not path.is_file():
            error(f"Règle `instructions` absente : {entry}")
            problems += 1
    if problems == 0:
        success("Règles actives chargées via `instructions`.")
    return problems


def cmd_diagnose(project_dir: Path) -> int:
    inst = write_env(project_dir)
    problems = 0

    print()
    print("========================================")
    print("     Diagnostic opencode-boilersuit")
    print("========================================")
    print()
    print("Projet :")
    print(f"  {project_dir}")
    print()
    print("Template :")
    print(f"  {template_source()}")
    print()

    print("=== Docker ===")
    print()
    try:
        docker_ok = subprocess.run(["docker", "info"], capture_output=True, check=False).returncode == 0
    except OSError:
        docker_ok = False
    if docker_ok:
        success("Docker : OK")
    else:
        error("Docker : inaccessible")
        problems += 1
    print()

    print("=== Conteneur ===")
    print()
    compose = compose_for(inst)
    if compose.service_running():
        success("Conteneur : EN MARCHE")
    elif compose.service_exists():
        warn("Conteneur : ARRÊTÉ")
        problems += 1
    else:
        error("Conteneur : INEXISTANT")
        problems += 1
    print()

    service = appstate.service_name(project_dir)
    print(f"=== Conteneur applicatif ({service}) ===")
    print()
    state, detail = appstate.app_container_state(project_dir)
    if state == appstate.RUNNING:
        success(f"Conteneur {service} : {appstate.describe(state, detail)}")
    else:
        # Le mode dégradé reste utilisable : avertissement, pas un
        # problème — le diagnostic ne doit jamais pénaliser ce mode.
        warn(f"Conteneur {service} : {appstate.describe(state, detail)}")
        warn("Mode dégradé : exécutions dans le conteneur indisponibles, le reste est utilisable.")
    print()

    print("=== Serveur OpenCode ===")
    print()
    if _http_ok(f"http://127.0.0.1:{inst.port}"):
        success("Serveur : ACTIF")
    else:
        error("Serveur : INACTIF")
        problems += 1
    print()

    print("=== HOME ===")
    print()
    if compose.service_running():
        result = compose.exec_service("sh", "-c", 'echo "HOME=$HOME"', capture_output=True, text=True)
        if result.stdout:
            print(result.stdout, end="")
        print()
        if compose.exec_service("test", "-d", "/tmp/opencode-home").returncode == 0:
            success("Répertoire HOME OpenCode : OK")
        else:
            error("Répertoire HOME OpenCode : absent")
            problems += 1
    else:
        warn("Conteneur arrêté : impossible de vérifier HOME.")
    print()

    print("=== Modules actifs ===")
    print()
    if compose.service_running():
        print("--- État MCP (auth + connexion) ---")
        output = mcp_list_output(compose)
        print(output, end="")
        print()

    # Prérequis déclarés, serveurs attendus, checks spécifiques par module
    # (modules/<auteur>/<bibliotheque>/check.sh, exécuté dans le conteneur).
    problems += check_modules(inst, compose)

    print()
    print("=== Skills actifs ===")
    print()

    # Informationnel : un skill dont une dépendance n'est pas satisfaite
    # est signalé, mais ne fait pas échouer le diagnostic.
    from assets.cli import main as asset_main

    try:
        asset_main([
            "check",
            "--type", "skill",
            *asset_flags(),
            "--config-dir", str(inst.config_dir),
        ])
    except (SystemExit, Exception):  # noqa: BLE001
        pass

    print()
    print("=== Règles actives ===")
    print()

    # Informationnel, comme pour les skills.
    try:
        asset_main([
            "check",
            "--type", "rule",
            *asset_flags(),
            "--config-dir", str(inst.config_dir),
        ])
    except (SystemExit, Exception):  # noqa: BLE001
        pass

    print()
    print("=== Règles chargées (AGENTS.md) ===")
    print()
    # Anti-régression #51341 : OpenCode v2 ne charge pas le champ
    # `instructions` ; les règles doivent être assemblées dans le AGENTS.md.
    problems += check_agents_rules(inst)

    print()
    print("========================================")

    if problems == 0:
        success("Aucun problème détecté.")
    else:
        warn(f"{problems} problème(s) détecté(s).")
    print()
    return 0
