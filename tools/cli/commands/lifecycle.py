"""Commandes de cycle de vie : start, stop, restart, build, forget, pair."""

from __future__ import annotations

import re
import shutil
import subprocess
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
from runner.hostcall import HostCallError, call_host_run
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


# Le lien de connexion est reconnaissable à son chemin : la sortie de
# `opencode pair` contient aussi d'autres URLs (aide tunnel SSH, service).
_PAIR_LINK_RE = re.compile(r"https?://[^\s\x1b<>\"']+")


def _pair_link(output: str) -> str | None:
    """Lien d'appairage (`/auth/connect/`) présent dans la sortie, s'il y en a."""
    for match in _PAIR_LINK_RE.finditer(output):
        url = match.group(0).rstrip(".,;:)]}'\"")
        if "/auth/connect/" in url:
            return url
    return None


def _open_in_browser(url: str) -> tuple[bool, str]:
    """Tente d'ouvrir l'URL dans le navigateur par défaut (`xdg-open`).

    Retourne (ok, cause) : cause vide si ok, sinon ce qui a échoué — le
    navigateur ne s'ouvre pas depuis n'importe quel environnement (runtime
    container sans `xdg-open`, session SSH sans affichage…). Un
    `xdg-open` toujours vivant après le délai est supposé avoir lancé le
    navigateur (certains restent bloqués dessus).
    """
    try:
        result = subprocess.run(
            ["xdg-open", url],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=5,
        )
    except subprocess.TimeoutExpired:
        return True, ""
    except FileNotFoundError:
        return False, "xdg-open absent de cet environnement"
    except OSError as exc:
        return False, f"xdg-open inexploitable : {exc}"
    if result.returncode == 0:
        return True, ""
    return False, f"xdg-open en échec (code {result.returncode})"


# Alias du catalogue projet (host-commands.yaml) qui ouvre une URL sur
# l'hôte — même voie que les sessions (MCP host_run). Voir
# config/host-commands.example.yaml.
OPEN_URL_ALIAS = "ouvrir-url"


def _open_via_host_runner(link: str, inst, project_dir: Path) -> tuple[bool, str]:
    """Fait ouvrir l'URL par l'hôte via le host-runner (alias `ouvrir-url`).

    En mode container, la CLI n'a pas de navigateur sous la main et l'hôte
    n'est joignable que par ce relais d'alias pré-déclarés. Retourne
    (ok, détail) ; détail décrit l'échec quand ok est faux.
    """
    try:
        ok, text = call_host_run(
            inst.host_runner_socket, OPEN_URL_ALIAS, str(project_dir), {"url": link}
        )
    except HostCallError as exc:
        return False, str(exc)
    return ok, text


def _propose_open(link: str, inst, project_dir: Path) -> None:
    """Propose d'ouvrir le lien d'appairage dans le navigateur par défaut.

    Chaîne de repli : `xdg-open` de l'environnement courant (mode host),
    puis le relais host-runner (mode container : seul l'hôte peut lancer le
    navigateur), sinon message avec les causes et le lien à ouvrir
    manuellement.
    """
    # Sans terminal interactif, ne jamais bloquer sur une question.
    if not sys.stdin.isatty():
        return
    try:
        answer = input("Ouvrir le lien dans le navigateur ? [y/N] ")
    except EOFError:
        return
    if answer.strip() not in ("y", "Y"):
        return

    ok, cause = _open_in_browser(link)
    if ok:
        success("Lien ouvert dans le navigateur.")
        return

    ok, detail = _open_via_host_runner(link, inst, project_dir)
    if ok:
        success("Lien ouvert dans le navigateur (relais host-runner).")
        return

    warn("Impossible d'ouvrir le lien automatiquement.")
    info(f"  cause locale : {cause}")
    info(f"  relais host-runner : {detail}")
    info(f"Ouvrez-le manuellement : {link}")


def cmd_pair(project_dir: Path, extra_args: list[str]) -> int:
    inst = write_env(project_dir)
    compose = compose_for(inst)

    if not compose.service_running():
        error(f"Le conteneur est arrêté. Lancez d'abord : {PROG} start {project_dir}")
        return 1

    info("Génération du lien d'appairage...")
    print()
    code, output = compose.exec_opencode_stream("pair", *extra_args, tty=True)
    print()
    if code != 0:
        return code

    link = _pair_link(output)
    if link:
        print()
        _propose_open(link, inst, project_dir)
    return 0
