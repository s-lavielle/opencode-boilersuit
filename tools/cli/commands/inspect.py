"""Commandes d'inspection : status, list, diagnose."""

from __future__ import annotations

import io
import subprocess
from contextlib import redirect_stdout
from pathlib import Path

from common.console import GREEN, NC, RED, YELLOW, error, info, success, warn
from common.gitinfo import template_source
from common.paths import ENV_DIR, MODULES_DIR
from common.sources import source_flags
from compose.client import BASE_COMPOSE_FILE, Compose, compose_for
from instance.context import show_context_state, sync_agent_context
from instance.envfile import read_env_file, write_env
from runner.health import _http_ok, check_modules, mcp_list_output


def _banner_status() -> None:
    print()
    print("========================================")
    print("          OpenCode Docker")
    print("========================================")
    print()


def cmd_status(project_dir: Path) -> int:
    inst = write_env(project_dir)

    _banner_status()
    print(f"Projet : {project_dir}")
    print(f"Template : {template_source()}")
    print()

    show_context_state(inst)
    sync_agent_context(inst)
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
    from module_config.cli import main as module_main

    buffer = io.StringIO()
    try:
        with redirect_stdout(buffer):
            module_main([
                "list",
                "--modules-dir", str(MODULES_DIR),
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


def _pad(text: str, width: int) -> str:
    """Complète à `width` OCTETS — comme `printf '%-Ns'` du bash (UTF-8).

    Les deux commandes produisent ainsi des colonnes identiques, y compris
    sur les textes accentués (« ARRÊTÉ » tient sur 8 octets, pas 6).
    """
    missing = width - len(text.encode("utf-8"))
    return text + " " * max(0, missing)


def _colored(text: str, color: str, width: int = 10) -> str:
    return f"{color}{_pad(text, width)}{NC}"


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

    print(f"{_pad('PROJET', 50)} {_pad('PORT', 6)} {_pad('CONTENEUR', 10)} {_pad('RUNNER', 10)} {_pad('SERVEUR', 10)}")
    print(f"{_pad('------', 50)} {_pad('----', 6)} {_pad('---------', 10)} {_pad('------', 10)} {_pad('-------', 10)}")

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
            container_status = _colored("EN MARCHE", GREEN)
        elif compose.service_exists():
            container_running = False
            container_status = _colored("ARRÊTÉ", YELLOW)
        else:
            container_running = False
            container_status = _pad("ABSENT", 10)

        pid_file = home / "project-runner.pid"
        pid = None
        if pid_file.is_file():
            try:
                pid = int(pid_file.read_text(encoding="utf-8").strip())
            except ValueError:
                pid = None
        if pid is not None and _pid_alive(pid):
            runner_status = _colored("EN MARCHE", GREEN)
        else:
            runner_status = _colored("ARRÊTÉ", RED)

        if container_running and _http_ok(f"http://127.0.0.1:{port}", timeout=1):
            server_status = _colored("ACTIF", GREEN)
        else:
            server_status = _colored("INACTIF", RED)

        print(f"{_pad(project_dir, 50)} {_pad(port, 6)} {container_status} {runner_status} {server_status}")
        count += 1

    print()
    info(f"{count} projet(s) enregistré(s).")
    print()
    return 0


def _pid_alive(pid: int) -> bool:
    import os

    try:
        os.kill(pid, 0)
    except (ProcessLookupError, PermissionError):
        return False
    return True


def check_agents_rules(inst) -> int:
    """Vérifie que les règles actives sont assemblées dans le AGENTS.md.

    Anti-régression issue upstream #51341 : OpenCode v2 n'en charge pas le
    champ `instructions` — les règles doivent figurer dans la région
    `loaded-rules` du AGENTS.md pour atteindre le modèle. Retourne le
    nombre de problèmes.
    """
    from module_config.agents_md import BEGIN, read_instructions, resolve_local

    agents = inst.config_dir / "AGENTS.md"
    text = agents.read_text() if agents.is_file() else ""
    if BEGIN not in text:
        error("AGENTS.md : région `loaded-rules` absente — les règles ne "
              "seront pas chargées (`opencode-project sync` corrige).")
        return 1
    problems = 0
    for entry in read_instructions(inst.config_dir):
        path = resolve_local(inst.config_dir, entry)
        if path is None or not path.is_file():
            continue
        head = path.read_text().strip().splitlines()
        head = next((l.strip() for l in head if l.strip()), "")
        if head and head not in text:
            error(f"Règle non assemblée dans AGENTS.md : {entry}")
            problems += 1
    if problems == 0:
        success("Règles actives présentes dans AGENTS.md.")
    return problems


def cmd_diagnose(project_dir: Path) -> int:
    inst = write_env(project_dir)
    problems = 0

    print()
    print("========================================")
    print("       Diagnostic OpenCode Docker")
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
    # (modules/<nom>/check.sh, exécuté dans le conteneur).
    problems += check_modules(inst, compose)

    print()
    print("=== Skills actifs ===")
    print()

    # Informationnel : un skill dont une dépendance n'est pas satisfaite
    # est signalé, mais ne fait pas échouer le diagnostic.
    from skill_config.cli import main as skill_main

    try:
        skill_main([
            *source_flags("--skills-dir", "skills"),
            "--modules-dir", str(MODULES_DIR),
            *source_flags("--rules-dir", "rules"),
            "check",
            "--config-dir", str(inst.config_dir),
        ])
    except (SystemExit, Exception):  # noqa: BLE001
        pass

    print()
    print("=== Règles actives ===")
    print()

    # Informationnel, comme pour les skills.
    from rule_config.cli import main as rule_main

    try:
        rule_main([
            *source_flags("--rules-dir", "rules"),
            "--modules-dir", str(MODULES_DIR),
            *source_flags("--skills-dir", "skills"),
            "check",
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
