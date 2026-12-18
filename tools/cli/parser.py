"""Parsing et dispatch de la commande.

Logique calquée sur le script bash : `mcp` est intercepté avant toute
validation (remplacement du processus via exec), puis validation du
commande/projet dans le même ordre que le bash (liste blanche, projet
obligatoire sauf les commandes SELF_ARGV_COMMANDS (list, worktree,
module, skill, rule, context, outillage, runtime), `realpath` sauf pour
les familles qui résolvent elles-mêmes leurs arguments).
"""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import NoReturn

from common.console import error, info, warn
from common.errors import CommandError, SilentExit
from common.paths import PROG, RUNNER_SRC_DIR

KNOWN_COMMANDS = {
    "start", "stop", "restart", "status", "diagnose", "sync", "forget",
    "list", "validate-settings", "validate-context", "hostcheck", "worktree",
    "pair", "build", "asset", "profile", "capability", "outillage", "runtime",
    "open-url", "alias", "git-push", "metrics", "opencode", "plugin",
}

# Ces commandes gèrent elles-mêmes leurs arguments (pas de <projet> obligatoire).
SELF_ARGV_COMMANDS = {"list", "worktree", "asset", "profile", "capability",
                      "outillage", "runtime", "open-url", "alias", "plugin"}

# Familles d'assets : anciennes commandes, remplacées par `asset`.
OLD_ASSET_COMMANDS = {"rule", "skill", "module", "settings"}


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
  diagnose          Diagnostique Docker, jeton GitLab et MCP
  pair              Génère un lien d'appairage pour connecter un client (Desktop, app)
  opencode          Relaie une commande de la CLI OpenCode dans le conteneur
                    du projet (opencode <projet> <args…>) — ex. :
                    opencode <projet> api get /api/plugin. La CLI vit dans le
                    conteneur : depuis l'hôte, c'est la voie d'accès.
  open-url          Ouvre une URL dans le navigateur par défaut (relais hôte
                    si la commande tourne dans un conteneur)
  sync              Synchronise la configuration commune et les assets actifs
  validate-settings Valide les settings du projet (code de retour non nul si
                    incomplet) — `validate-context` reste accepté une version
                    (alias déprécié)
  hostcheck         Valide le catalogue host-commands.yaml du projet (alias
                    de commandes hôtes pré-déclarées, module boilersuit/host-runner)
  git-push          Publie une branche vers le dépôt distant du projet
                    (git-push <projet> <branche> [<remote>]) — pousse sur
                    l'hôte, avec l'identité SSH de l'utilisateur (relais
                    hôte en mode container)
  metrics           Instantané des métriques de session (tokens, cache,
                    tournées, durées), exporté en JSONL pour l'analyse —
                    lecture seule, metrics <projet> [--out <répertoire>]

Assets (règles, skills, modules, fragments de settings) :
  asset list [<projet>] [--type T]       État des assets (famille T : rule,
                                         skill, module, settings, all)
  asset info <nom> [--type T]            Détail d'un asset
  asset enable <projet> <nom>...         Active (--cascade : + dépendances)
  asset disable <projet> <nom>...        Désactive (--cascade : + dépendants)
  asset generate <projet> [--type T]     Régénère la config de l'instance
  asset check [<projet>] [--type T]      Diagnostic (état, en attente, prérequis)
  asset active [<projet>] [--type T]     Noms actifs, un par ligne (scripts)
  asset servers [<projet>]               Serveurs MCP des modules actifs
  asset refresh-rules <projet>           Resynchronise les règles des modules

Profils de session (ensembles de assets chargés selon le travail) :
  profile list [<projet>]           État des profils (disponibles pour le projet)
  profile info <nom>                Ce que le profil charge (fermeture, en attente)
  profile enable <projet> <nom>...  Rend des profils disponibles au projet
  profile disable <projet> <nom>... Retire des profils de la question d'ouverture

Plugins cœur (copie vendorisée ou version de travail, un seul chemin) :
  plugin pull <nom> [--ref <réf>] [--dev] [--install <projet>]
                                 Met plugins/<nom>/ à jour depuis son dépôt
                                 source (déclaré dans son PROVENANCE.md).
                                 --dev : version de travail (clone git réel,
                                 on y commit et pousse avec git) ; sans --dev :
                                 copie vendorisée (non gittée). Refuse si du
                                 travail est non commité ou non poussé.
                                 --install : copie propre dans l'instance.

Compétences (catégories fonctionnelles des modules) :
  capability list [<projet>]    Dictionnaire, modules fournisseurs et
                                fournisseur actif. Deux modules couvrant la
                                même compétence sont des alternatives :
                                l'activation d'un second propose une
                                substitution motivée

Image d'outillage (mode container) :
  outillage build                   Construit l'image d'exécution du mode
                                    container (Python 3.13 + dépendances)
  runtime [host|container|status]   Affiche (status, défaut) ou enregistre le
                                    mode d'exécution du checkout. La variable
                                    OPENCODE_PROJECT_RUNTIME prime, puis la
                                    préférence enregistrée, puis host.

Worktrees (essais verrouillés, stack Docker du projet jamais modifiée):
  worktree add <repo> <branche> [répertoire] [--base <réf>]
                                 Crée <repo>/.worktrees/<répertoire> sur <branche>
                                 (défaut : <répertoire> = branche, '/' → '-')
                                 --base <réf> : point de départ de la nouvelle
                                 branche (main-v2, origin/main, un SHA…)
                                 sinon HEAD courant du dépôt principal
  worktree list <repo>           Liste les worktrees et l'état du verrou de test
                                 (et signale les lots livrés, sans rien supprimer)
  worktree remove <repo> <nom>   Supprime un worktree (refusé si test en cours)
  worktree close <repo> <nom>    Supprime un worktree de lot livré
                                 (branche poussée, arbre strictement propre)
  worktree prune <repo>          Balaye les worktrees de lots livrés
  worktree reserve <repo> --owner <session>
                                 Prend le verrou de test, retourne un jeton
  worktree activate <repo> <nom> --token <jeton>
                                 Le webroot servi pointe sur le worktree <nom>
  worktree restore <repo> --token <jeton>
                                 Remet le webroot à l'état initial
  worktree release <repo> --token <jeton>
                                 Libère le verrou (après restore)
  worktree status <repo>         État du verrou et du point d'entrée
  worktree force <repo> --owner <session>
                                 Reprend la main sur un verrou PÉRIMÉ uniquement

Alias de projets (noms courts pour les chemins) :
  alias list                 Liste les alias (nom → chemin)
  alias add <nom> <chemin>   Ajoute ou remplace un alias
  alias remove <nom>         Supprime un alias

Exemple:
  {PROG} start /home/slavielle/workspace/refonte-stgs
  {PROG} validate-settings /home/slavielle/workspace/selectour
  {PROG} worktree add /home/slavielle/workspace/refonte-stgs v2/1234-fix-login

  {PROG} alias add stgs /home/slavielle/workspace/selectour
  {PROG} validate-settings stgs
  {PROG} worktree add stgs v2/1234-fix-login
""")
    sys.exit(1)


def exec_mcp() -> int:
    """`mcp` : remplace le processus par le serveur MCP stdio du runner.

    L'interpréteur suit la politique de `common.python` : venv du runner
    (mode classique), interpréteur courant en repli (mode container).
    """
    from common.python import python_bin

    python = python_bin()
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
        if command in OLD_ASSET_COMMANDS:
            error(f"Commande `asset` : les familles {', '.join(sorted(OLD_ASSET_COMMANDS))} "
                  f"se règlent avec --type (ex : {PROG} asset list --type {command}).")
            print()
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
        # dépendances d'assets non satisfaites avant d'agir — continuer /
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
        if command == "open-url":
            from cli.commands.web import cmd_open_url

            return cmd_open_url(rest)
        if command == "status":
            from cli.commands.inspect import cmd_status

            return cmd_status(project_dir)
        if command == "list":
            from cli.commands.inspect import cmd_list

            return cmd_list()
        if command == "diagnose":
            from cli.commands.inspect import cmd_diagnose

            return cmd_diagnose(project_dir)
        if command == "sync":
            from cli.commands.sync import cmd_sync

            return cmd_sync(project_dir)
        if command in ("validate-settings", "validate-context"):
            if command == "validate-context":
                warn("`validate-context` est déprécié : "
                     "utiliser `validate-settings` (même comportement).")
            from cli.commands.validate import cmd_validate

            return cmd_validate(project_dir)
        if command == "hostcheck":
            from cli.commands.hostcheck import cmd_hostcheck

            return cmd_hostcheck(project_dir)
        if command == "git-push":
            from cli.commands.gitpush import cmd_gitpush

            return cmd_gitpush(project_dir, rest[1:])
        if command == "metrics":
            from cli.commands.metrics import cmd_metrics

            return cmd_metrics(project_dir, rest[1:])
        if command == "asset":
            from cli.commands.assets import cmd_asset

            return cmd_asset(rest)
        if command == "profile":
            from cli.commands.profiles import cmd_profile

            return cmd_profile(rest)
        if command == "plugin":
            from cli.commands.plugins import cmd_plugin

            return cmd_plugin(rest)
        if command == "capability":
            from cli.commands.capability import cmd_capability

            return cmd_capability(rest)
        if command == "outillage":
            from cli.commands.outillage import cmd_outillage

            return cmd_outillage(rest)
        if command == "runtime":
            from cli.commands.runtime import cmd_runtime

            return cmd_runtime(rest)
        if command == "worktree":
            from cli.commands.worktree import cmd_worktree

            return cmd_worktree(rest)
        if command == "alias":
            from cli.commands.alias import cmd_alias

            return cmd_alias(rest)
    except CommandError as exc:
        for line in str(exc).splitlines():
            error(line)
        return exc.exit_code
    except SilentExit as exc:
        return exc.exit_code
    except KeyboardInterrupt:
        return 130

    usage()
