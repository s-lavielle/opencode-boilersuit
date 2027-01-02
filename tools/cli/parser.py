"""Parsing et dispatch de la commande.

Logique calquée sur le script bash : `mcp` est intercepté avant toute
validation (remplacement du processus via exec), puis validation du
commande/projet dans le même ordre que le bash (liste blanche, projet
obligatoire sauf les commandes SELF_ARGV_COMMANDS (list, outillage,
alias), `realpath` sauf pour les familles qui
résolvent elles-mêmes leurs arguments).
"""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import NoReturn

from common.console import error, info
from common.errors import CommandError, SilentExit
from common.paths import PROG, RUNNER_SRC_DIR

KNOWN_COMMANDS = {
    "start", "stop", "restart", "status", "diagnose", "forget",
    "list", "hostcheck", "pair", "build", "outillage",
    "alias", "opencode", "module", "capability", "provider", "config",
    "client",
}

# Ces commandes gèrent elles-mêmes leurs arguments (pas de <projet> obligatoire).
SELF_ARGV_COMMANDS = {"list", "outillage", "alias",
                      "module", "capability", "provider", "config",
                      "client"}


def usage() -> NoReturn:
    print(f"""
Utilisation :
  {PROG} <commande> <projet>

<projet> est un chemin de répertoire, ou un alias enregistré (voir `alias`).

Commandes:
  start             Démarre OpenCode avec le projet
  build             Reconstruit l'image Docker du conteneur OpenCode
  stop              Arrête le conteneur
  restart           Redémarre le conteneur
  status            Affiche l'état du conteneur, du serveur et du MCP
  list              Liste tous les projets gérés et leur statut
  diagnose          Diagnostique Docker et MCP
  pair              Génère un lien d'appairage pour connecter un client (Desktop, app)
  opencode          Relaie une commande de la CLI OpenCode dans le conteneur
                    du projet (opencode <projet> <args…>) — ex. :
                    opencode <projet> api get /api/plugin. La CLI vit dans le
                    conteneur : depuis l'hôte, c'est la voie d'accès.
  hostcheck         Valide les commandes hôtes du projet (host-commands.yaml,
                    host-commands.d/) et leur cohérence avec le socle
                    (host-runner/commands/) — les commandes relais (livraison
                    d'une branche, ouverture d'URL, …) s'y déclarent par
                    fichier YAML et s'exécutent via le host-runner

Modules (MCP, sidecars, installations image — topologie auteur/bibliotheque) :
  module list [<projet>]                 État des modules
  module info <nom>                      Détail d'un module
  module enable <projet> <nom>...        Active (--cascade : + dépendances)
  module disable <projet> <nom>...       Désactive (--cascade : + dépendants,
                                         --force : module de socle)
  module generate <projet>               Régénère la config de l'instance
  module check [<projet>]                Diagnostic (état, en attente, prérequis)
  module active [<projet>]               Noms actifs, un par ligne (scripts)
  module servers [<projet>]              Serveurs MCP des modules actifs
  module refresh-rules <projet>          Resynchronise les règles des modules

Compétences (catégories fonctionnelles des modules) :
  capability list [<projet>]    Dictionnaire, modules fournisseurs et
                                fournisseur actif. Deux modules couvrant la
                                même compétence sont des alternatives :
                                l'activation d'un second propose une
                                substitution motivée

Providers d'inférence (gabarit config/opencode.jsonc — aucun par défaut) :
  provider list                 Providers du gabarit et modèle par défaut
  provider add <id> [--preset mimo|ovhcloud|openai-compatible]
                                Ajoute un provider d'inférence au gabarit :
                                --base-url, --api-key-env, --model,
                                --default-model… Les clés passent par
                                {{env:VAR}}, jamais en clair. Les instances
                                créées ensuite en héritent.
  provider remove <id>          Retire le provider (et les défauts qui le
                                référencent)

Configuration d'instance (artefact résolu : base ⊕ modules actifs ⊕ surcharge) :
  config resolve <projet>    Résout et écrit la config de l'instance
                             (ce que font start/restart à l'amorçage)
  config explain <projet>    Provenance de chaque clé du fichier résolu
                             (base / modules / surcharge)

Image d'outillage (exécution de la CLI et des runners) :
  outillage build                   Construit l'image d'outillage
                                    (Python 3.13 + dépendances) — la CLI
                                    et les runners s'y exécutent toujours

Client graphique (OpenCode Desktop — procédure :
docs/utilisateur/installation-client.md) :
  client status [<projet>]     Plateforme, version de référence, build
                               attendu ; avec un projet, si le serveur de
                               l'instance est en phase. Les commandes de
                               contrôle du client installé s'affichent
                               pour l'hôte (la CLI vit dans l'image).
  client install [--manuel]    Télécharge le build Desktop adapté (dans
                               tmp/) et l'installe sur l'hôte via le
                               relais — fenêtre de mot de passe système
                               (pkexec), retrait de l'ancien client
                               compris. --manuel : la procédure s'affiche
                               sans rien exécuter.

Alias de projets (noms courts pour les chemins) :
  alias list                 Liste les alias (nom → chemin)
  alias add <nom> <chemin>   Ajoute ou remplace un alias
  alias remove <nom>         Supprime un alias

Exemple:
  {PROG} start /home/slavielle/workspace/refonte-stgs
  {PROG} status /home/slavielle/workspace/selectour

  {PROG} alias add stgs /home/slavielle/workspace/selectour
  {PROG} status stgs
""")
    sys.exit(1)


def exec_mcp() -> int:
    """`mcp` : remplace le processus par le serveur MCP stdio du runner.

    L'interpréteur est celui de l'image d'outillage (mode nominal unique) :
    il porte déjà la dépendance `mcp`.
    """
    python = sys.executable
    try:
        os.execv(python, [python, str(RUNNER_SRC_DIR / "server.py")])
    except OSError as exc:
        error(f"Impossible de lancer le serveur MCP : {exc}")
        return 127
    return 0  # unreachable


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)

    if argv and argv[0] == "mcp":
        return exec_mcp()

    if not argv:
        usage()

    command = argv[0]
    rest = argv[1:]

    if command not in KNOWN_COMMANDS:
        error(f"Commande inconnue : {command}")
        usage()

    project_arg = rest[0] if rest else ""

    if command not in SELF_ARGV_COMMANDS and not project_arg:
        error("Le chemin du projet est obligatoire.")
        print()
        usage()

    try:
        # Chemin réel ou alias (`opencode-home/aliases.yaml`) : la résolution
        # centralisée valide le répertoire, sinon liste les alias connus.
        # Les commandes SELF_ARGV_COMMANDS résolvent leurs propres arguments.
        if command not in SELF_ARGV_COMMANDS:
            from instance.aliases import resolve_project

            project_dir = resolve_project(project_arg)
        else:
            project_dir = None

        # Pré-check de démarrage (start/restart uniquement) : signale les
        # dépendances de modules non satisfaites avant d'agir — continuer /
        # interrompre / détails. Voir cli/precheck.py.
        if command in ("start", "restart"):
            from cli.precheck import confirm_dependencies

            if not confirm_dependencies(project_dir):
                info("Commande interrompue.")
                return 1

        if command == "start":
            from cli.commands.lifecycle import cmd_start

            return cmd_start(project_dir)
        if command == "stop":
            from cli.commands.lifecycle import cmd_stop

            return cmd_stop(project_dir)
        if command == "restart":
            from cli.commands.lifecycle import cmd_restart

            return cmd_restart(project_dir)
        if command == "build":
            from cli.commands.lifecycle import cmd_build

            return cmd_build(project_dir)
        if command == "forget":
            from cli.commands.lifecycle import cmd_forget

            return cmd_forget(project_dir)
        if command == "pair":
            from cli.commands.lifecycle import cmd_pair

            return cmd_pair(project_dir, rest[1:])
        if command == "opencode":
            from cli.commands.opencode import cmd_opencode

            return cmd_opencode(project_dir, rest[1:])
        if command == "status":
            from cli.commands.inspect import cmd_status

            return cmd_status(project_dir)
        if command == "list":
            from cli.commands.inspect import cmd_list

            return cmd_list()
        if command == "diagnose":
            from cli.commands.inspect import cmd_diagnose

            return cmd_diagnose(project_dir)
        if command == "hostcheck":
            from cli.commands.hostcheck import cmd_hostcheck

            return cmd_hostcheck(project_dir)
        if command == "module":
            from cli.commands.modules import cmd_module

            return cmd_module(rest)
        if command == "capability":
            from cli.commands.capability import cmd_capability

            return cmd_capability(rest)
        if command == "provider":
            from cli.commands.provider import cmd_provider

            return cmd_provider(rest)
        if command == "config":
            from cli.commands.config import cmd_config

            return cmd_config(rest)
        if command == "outillage":
            from cli.commands.outillage import cmd_outillage

            return cmd_outillage(rest)
        if command == "alias":
            from cli.commands.alias import cmd_alias

            return cmd_alias(rest)
        if command == "client":
            from cli.commands.client import cmd_client

            return cmd_client(rest)
    except CommandError as exc:
        for line in str(exc).splitlines():
            error(line)
        return exc.exit_code
    except SilentExit as exc:
        return exc.exit_code
    except KeyboardInterrupt:
        return 130

    usage()
