"""Commandes de cycle de vie : start, stop, restart, build, forget, pair."""

from __future__ import annotations

import re
import shutil
import sys
from pathlib import Path

from common.console import error, info, success, warn
from common.gitinfo import template_check_branch
from common.paths import PROG, RUNNER_SRC_DIR
from common.prompt import ask
from compose.client import (
    Compose,
    active_module_names,
    compose_for,
    container_identity,
)
from instance.envfile import write_env
from instance.home import init_project_home
from instance.ports import forget_project
from runner.health import check_env_variables, check_modules, wait_for_server
from runner.lifecycle import (
    socket_mount_problem,
    start_host_runner,
    start_runner,
    stop_host_runner,
    stop_runner,
)

from cli.commands.sync import sync_common_config

import urlrelay

# État du conteneur applicatif : source unique partagée avec project-runner
# (même patron que hostcheck pour HOST_RUNNER_SRC_DIR).
if str(RUNNER_SRC_DIR) not in sys.path:
    sys.path.insert(0, str(RUNNER_SRC_DIR))

import appstate  # noqa: E402


# Modules socle portant les runners : leur cycle de vie suit l'activation
# du module (disable refusé sauf --force).
RUNNER_MODULE = "boilersuit/project-runner"
HOST_RUNNER_MODULE = "boilersuit/host-runner"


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


def _confirm_app_degraded(project_dir: Path) -> bool:
    """Signale l'absence du conteneur applicatif et demande s'il faut continuer.

    Le mode nominal attend le conteneur `app` en marche ; sans lui, le
    poste reste utilisable en mode dégradé (git, fichiers),
    mais les exécutions dans `app` sont indisponibles. Jamais bloquant
    hors interaction : sans TTY, simple avertissement et continuation
    (common.prompt.ask retourne None).
    """
    state, detail = appstate.app_container_state(project_dir)
    if state == appstate.RUNNING:
        return True

    service = appstate.service_name(project_dir)
    warn(f"Conteneur applicatif ({service}) : {appstate.describe(state, detail)}")
    info(f"Le mode nominal attend le conteneur {service} : sans lui, les exécutions")
    info("dans le conteneur (tests, drush, build) seront indisponibles (mode dégradé).")

    answer = ask("Continuer quand même ? [O/n] ")
    if answer is None:
        return True
    return answer.strip().lower() not in ("n", "non")


def _check_runner_sockets(inst) -> bool:
    """Vrai si les sockets des runners sont montables ; sinon explique et refuse.

    Piège du bind-mount Docker : si le fichier socket est absent quand le
    conteneur est créé, Docker fabrique un répertoire root-owned à sa place
    et le monte — les proxys MCP du conteneur échouent alors en « connect
    EACCES » sur `/tmp/opencode-*-runner.sock`, opaque (le noyau teste le
    droit d'écriture de l'inode avant de constater que ce n'est pas un
    socket). Constaté le 2026-12-26 (instance test-c6bdf2) : les deux
    sockets étaient des répertoires vides, les deux MCP injoignables, et
    le démarrage est allé au bout sans le dire. Vérifier avant le montage
    transforme cet échec obscur en réparation guidée.
    """
    checked = (
        (RUNNER_MODULE, inst.runner_socket),
        (HOST_RUNNER_MODULE, inst.host_runner_socket),
    )
    active = active_module_names(inst)
    problems = 0
    for module, socket_path in checked:
        if module not in active:
            continue  # ni runner, ni montage : hors périmètre
        problem = socket_mount_problem(socket_path)
        if problem is not None:
            error(f"Socket du runner non montable : {socket_path} {problem}.")
            problems += 1
    if problems:
        info("Un vrai socket doit exister avant la création du conteneur.")
        info("Réparation — stop puis start (les sockets sont recréés avant le montage) :")
        info(f"  {PROG} stop {inst.project_dir}")
        info(f"  {PROG} start {inst.project_dir}")
    return problems == 0


def _construire_image_epinglee(compose: Compose, inst):
    """Construit l'image = Dockerfile courant (version épinglée + modules actifs).

    `start` et `restart` passent par ici avant de servir : sans cette
    vérification, ils réutilisaient l'image déjà construite — une
    réinstallation sur une machine déjà équipée servait l'ancienne
    version (constat 2026-12-23 : 2.3.2 servie alors que le dépôt
    épinglait 2.6.7). Le contexte de build est une liste blanche
    (.dockerignore) : la vérification reste rapide tant que l'épinglage
    ne bouge pas, et ne télécharge rien.
    """
    modules_list = " ".join(active_module_names(inst))
    info("Image OpenCode : vérification de la version épinglée...")
    return compose.build(modules_list)


def cmd_start(project_dir: Path) -> int:
    info(f"Projet : {project_dir}")

    if not _confirm_app_degraded(project_dir):
        info("Démarrage interrompu à votre demande.")
        return 1

    inst = write_env(project_dir)
    sync_common_config(inst)

    # Variables de la config du serveur (providers, modèle) : signalées
    # tôt — jamais bloquant, mais l'ancienne obligation Compose des
    # fichiers par famille ne le fait plus depuis le fichier unique.
    if check_env_variables(Path.home(), verbose=False):
        warn("Variables de fournisseurs manquantes : le modèle risque de ne pas "
             f"s'authentifier (détail : {PROG} diagnose {project_dir}).")

    # Les runners ne démarrent que si leur module est actif ; leurs
    # sockets doivent exister avant le montage Compose.
    relays_started = False
    if RUNNER_MODULE in active_module_names(inst):
        start = start_runner(inst)
        if not start.ok:
            return 1
        relays_started = relays_started or start.started

    if HOST_RUNNER_MODULE in active_module_names(inst):
        start = start_host_runner(inst)
        if not start.ok:
            return 1
        relays_started = relays_started or start.started

    # Le montage Compose exige de vrais sockets : contrôle avant le build.
    if not _check_runner_sockets(inst):
        return 1

    compose = compose_for(inst)
    was_running = compose.service_running()
    if was_running:
        _warn_if_foreign_container(compose, inst)

    build = _construire_image_epinglee(compose, inst)
    if build.returncode != 0:
        return build.returncode

    # `up` recrée le conteneur quand l'image a changé (remise à niveau de
    # la version) et ne touche à rien sinon.
    if not was_running:
        info("Démarrage du conteneur OpenCode...")
        init_project_home(inst)
    elif relays_started:
        # Un relais (re)démarré = un socket neuf : le conteneur en marche
        # garde ses bind mounts d'origine (l'ancien inode) et ses proxys MCP
        # perdent leur backend — même angle mort que `restart` (2026-11-26).
        # L'arrêter avant le up remonte les sockets neufs.
        info("Sockets des runners recréés : remontage dans le conteneur OpenCode...")
        result = compose.stop_all()
        if result.returncode != 0:
            return result.returncode
    result = compose.up()
    if result.returncode != 0:
        return result.returncode
    if not was_running:
        success("Conteneur démarré.")
    elif relays_started:
        success("Conteneur redémarré (sockets des runners remontés).")
    else:
        success("Conteneur en marche, image à jour.")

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

    running = compose.service_running()
    if running:
        info("Arrêt du conteneur OpenCode...")
    else:
        info("Le conteneur est déjà arrêté.")
    # stop_all couvre opencode et les sidecars des drop-ins compose.d : un
    # sidecar ne
    # doit jamais survivre au stop — il garderait son port d'instance.
    result = compose.stop_all()
    if result.returncode != 0:
        return result.returncode
    stop_runner(inst)
    stop_host_runner(inst)
    if running:
        success("Conteneur arrêté.")
    return 0


def cmd_restart(project_dir: Path) -> int:
    inst = write_env(project_dir)
    sync_common_config(inst)

    # Même contrôle que start : variables de la config du serveur.
    if check_env_variables(Path.home(), verbose=False):
        warn("Variables de fournisseurs manquantes : le modèle risque de ne pas "
             f"s'authentifier (détail : {PROG} diagnose {project_dir}).")

    compose = compose_for(inst)
    if not compose.service_exists():
        info("Le conteneur n'existe pas encore.")
        info("Utilisation de start à la place...")
        return cmd_start(project_dir)

    # Même contrat que start : l'image servie est celle du Dockerfile
    # courant (version épinglée + modules), vérifiée avant l'arrêt pour
    # limiter l'indisponibilité — et pour ne rien arrêter si le build
    # échoue (voir _construire_image_epinglee).
    build = _construire_image_epinglee(compose, inst)
    if build.returncode != 0:
        return build.returncode

    # Les runners sont recyclés : restart doit leur faire prendre le code
    # courant du checkout. Sans arrêt préalable, start_runner les trouve
    # « déjà démarrés » et conserve l'ancien processus en mémoire — friction
    # du 2026-11-26 : après le merge du conteneur applicatif paramétrable,
    # le runner de skill-distiller visait encore le service `app` codé en
    # dur, deux boucles de diagnostic perdues. Voir test de non-régression.
    stop_runner(inst)
    stop_host_runner(inst)

    # Le service est VRAIMENT redémarré — `up` seul est idempotent (« Running
    # 0.0s ») et ne touchait pas un conteneur déjà en marche. Or le socket du
    # runner est monté comme FICHIER dans le conteneur : un conteneur en
    # marche garde l'ancien inode quand le socket est recréé, et les proxies
    # MCP perdent leur backend (« MCP server process exited with code 0 »,
    # constaté le 2026-11-26 après recyclage des runners). Un arrêt puis un
    # démarrage remontent les bind mounts sur les sockets neufs. Le socket
    # doit exister avant le montage : d'où l'ordre arrêt du service →
    # (re)démarrage des runners → up.
    info("Redémarrage du conteneur OpenCode...")
    result = compose.stop_all()
    if result.returncode != 0:
        return result.returncode

    # Les runners, comme dans start : ils ne vivent que si leur module est
    # actif, et leurs sockets doivent exister avant le montage Compose.
    if RUNNER_MODULE in active_module_names(inst):
        if not start_runner(inst).ok:
            return 1

    if HOST_RUNNER_MODULE in active_module_names(inst):
        if not start_host_runner(inst).ok:
            return 1

    # Le montage Compose exige de vrais sockets (piège du bind-mount).
    if not _check_runner_sockets(inst):
        return 1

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


def _propose_open(link: str) -> None:
    """Propose d'ouvrir le lien d'appairage dans le navigateur par défaut.

    Chaîne (urlrelay.open_url) : `xdg-open` local, puis le relais démon
    côté hôte — l'exécution étant dans l'image, seul l'hôte peut lancer le navigateur.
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

    ok, detail = urlrelay.open_url(link)
    if ok:
        success(f"Lien ouvert ({detail}).")
        return

    warn("Impossible d'ouvrir le lien automatiquement.")
    info(f"  cause : {detail}")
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
        _propose_open(link)
    return 0
