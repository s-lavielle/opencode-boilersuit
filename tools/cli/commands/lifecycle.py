"""Commandes de cycle de vie : start, stop, restart, build, forget, pair."""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

from common.console import error, info, success, warn
from common.gitinfo import template_check_branch
from common.paths import PROG
from compose.client import Compose, active_module_names, compose_for, container_identity
from instance.context import (
    init_project_context,
    show_context_state,
    sync_agent_context,
)
from instance.envfile import write_env
from instance.home import init_project_home
from instance.ports import forget_project
from runner.health import check_modules, wait_for_server
from runner.lifecycle import start_host_runner, start_runner, stop_host_runner, stop_runner

from cli.commands.sync import sync_common_config


def _warn_if_foreign_container(compose: Compose, inst) -> None:
    """Avertit si le conteneur en marche vient d'un autre checkout du template."""
    ident = container_identity(compose)
    if ident is None:
        return
    port_differs = ident.port and ident.port != str(inst.port)
    home_differs = ident.home and ident.home != str(inst.home)
    if not (port_differs or home_differs):
        return
    warn("Le conteneur en marche ne correspond pas à cette instance :")
    if port_differs:
        info(f"  port du conteneur : {ident.port} (instance : {inst.port})")
    if home_differs:
        info(f"  HOME du conteneur : {ident.home} (instance : {inst.home})")
    info("Un autre checkout de ce template gère peut-être ce projet :")
    info(f"  stoppez-le depuis son checkout, ou lancez {PROG} forget depuis celui-ci.")


def cmd_start(project_dir: Path) -> int:
    info(f"Projet : {project_dir}")

    inst = write_env(project_dir)
    sync_common_config(inst)
    init_project_context(inst)

    # L'état du contexte est informatif : il n'interrompt jamais
    # le démarrage d'OpenCode.
    print()
    show_context_state(inst)
    sync_agent_context(inst)
    print()

    # Le runner n'existe que si son module est actif.
    if "project-runner" in active_module_names(inst):
        if not start_runner(inst):
            return 1

    # Idem pour le host-runner (alias de commandes hôtes) : son socket doit
    # exister avant le montage Compose.
    if "host-runner" in active_module_names(inst):
        if not start_host_runner(inst):
            return 1

    compose = compose_for(inst)
    if compose.service_running():
        _warn_if_foreign_container(compose, inst)
        success("Le conteneur est déjà démarré.")
    else:
        info("Démarrage du conteneur OpenCode...")
        init_project_home(inst)
        result = compose.up()
        if result.returncode != 0:
            return result.returncode
        success("Conteneur démarré.")

    if not wait_for_server(inst, compose):
        return 1

    # L'état des MCP n'interrompt jamais le démarrage : OpenCode est
    # utilisable même si un MCP est indisponible.
    if check_modules(inst, compose):
        warn("OpenCode est démarré, mais certains modules ne sont pas opérationnels.")

    print()
    success("OpenCode est prêt.")
    print()
    print(f"  Projet  : {project_dir}")
    print(f"  Serveur : http://127.0.0.1:{inst.port}")
    print()
    return 0


def cmd_stop(project_dir: Path) -> int:
    inst = write_env(project_dir)
    compose = compose_for(inst)

    if compose.service_running():
        info("Arrêt du conteneur OpenCode...")
        result = compose.stop_service()
        if result.returncode != 0:
            return result.returncode
        stop_runner(inst)
        stop_host_runner(inst)
        success("Conteneur arrêté.")
    else:
        stop_runner(inst)
        stop_host_runner(inst)
        info("Le conteneur est déjà arrêté.")
    return 0


def cmd_restart(project_dir: Path) -> int:
    inst = write_env(project_dir)
    sync_common_config(inst)
    init_project_context(inst)

    print()
    show_context_state(inst)
    sync_agent_context(inst)
    print()

    compose = compose_for(inst)
    if not compose.service_exists():
        info("Le conteneur n'existe pas encore.")
        info("Utilisation de start à la place...")
        return cmd_start(project_dir)

    # Le runner n'existe que si son module est actif (comme dans start :
    # le socket doit exister avant le montage Compose).
    if "project-runner" in active_module_names(inst):
        if not start_runner(inst):
            return 1

    if "host-runner" in active_module_names(inst):
        if not start_host_runner(inst):
            return 1

    info("Redémarrage du conteneur OpenCode...")

    # Recrée le conteneur si la configuration Compose a changé
    # (volumes, environnement, image, etc.).
    result = compose.up()
    if result.returncode != 0:
        return result.returncode

    if not wait_for_server(inst, compose):
        return 1

    if check_modules(inst, compose):
        warn("OpenCode est démarré, mais certains modules ne sont pas opérationnels.")

    print()
    success("OpenCode est prêt.")
    print()
    return 0


def cmd_build(project_dir: Path) -> int:
    # `write_env` fournit le fichier d'env : sans lui, Compose ne peut pas
    # interpoler les variables de compose.yaml (volumes, environnement).
    inst = write_env(project_dir)
    template_check_branch()

    modules_list = " ".join(active_module_names(inst))

    info("Reconstruction de l'image Docker OpenCode...")
    info(f"Modules installés : {modules_list or '<aucun>'}")

    result = compose_for(inst).build(modules_list)
    if result.returncode != 0:
        return result.returncode

    print()
    success("Image reconstruite.")
    info(f"Redémarrez le conteneur pour l'utiliser : {PROG} restart {project_dir}")
    print()
    return 0


def cmd_forget(project_dir: Path) -> int:
    inst = write_env(project_dir)
    stop_runner(inst)
    stop_host_runner(inst)

    print()
    print("========================================")
    print("       Oubli de l'instance OpenCode")
    print("========================================")
    print()
    print(f"Projet : {project_dir}")
    print(f"HOME   : {inst.home}")
    print(f"Port   : {inst.port}")
    print()

    try:
        # Le bash n'affiche le prompt `read -p` que si stdin est un TTY,
        # et sort en erreur si la lecture échoue (EOF) : à l'identique.
        if sys.stdin.isatty():
            answer = input("Supprimer complètement cette instance ? [y/N] ")
        else:
            answer = sys.stdin.readline()
            if not answer:
                return 1
            answer = answer.strip()
    except EOFError:
        return 1

    if answer not in ("y", "Y"):
        info("Annulation.")
        return 0

    compose = compose_for(inst)
    if compose.service_exists():
        info("Suppression du conteneur OpenCode...")
        result = compose.down()
        if result.returncode != 0:
            return result.returncode

    if inst.home.is_dir():
        info("Suppression du HOME OpenCode...")
        shutil.rmtree(inst.home)

    if inst.env_file.is_file():
        info("Suppression du fichier d'environnement...")
        inst.env_file.unlink()

    forget_project(project_dir)

    success("Instance OpenCode oubliée.")
    print()
    return 0


def cmd_pair(project_dir: Path, extra_args: list[str]) -> int:
    inst = write_env(project_dir)
    compose = compose_for(inst)

    if not compose.service_running():
        error(f"Le conteneur est arrêté. Lancez d'abord : {PROG} start {project_dir}")
        return 1

    info("Génération du lien d'appairage...")
    print()
    result = compose.exec_opencode("pair", *extra_args, tty=True)
    print()
    return result.returncode
