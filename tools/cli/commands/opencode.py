"""Commande `opencode` : passerelle vers la CLI OpenCode du conteneur.

La CLI `opencode` vit dans le conteneur du projet (découverte du service
et authentification incluses) : depuis l'hôte, `boilersuit opencode
<projet> <args…>` relaie les arguments tels quels dans le conteneur —
`boilersuit opencode . api get /api/plugin` exécute `opencode api get
/api/plugin` là où la CLI existe, sans mot de passe à manipuler.

Choix assumés :
- passthrough large d'arguments — contrairement aux relais hôtes
  (`git.push`), aucun argv n'est figé : la commande parle au conteneur de
  l'utilisateur lui-même, via `compose exec` qui reçoit une liste
  d'arguments (jamais de shell intermédiaire) ;
- sortie streamée au fil de l'eau, stdin hérité (les commandes
  interactives restent utilisables), code de retour propagé ;
- aucune magie hors docker : depuis l'intérieur du conteneur, `opencode`
  est déjà sur le PATH — utilisez-le directement.
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

from common.console import error
from common.paths import PROG
from compose.client import compose_for
from instance.envfile import write_env


def cmd_opencode(project_dir: Path, args: list[str]) -> int:
    """Relaie `opencode <args…>` dans le conteneur du projet.

    `args` vide lance la CLI interactive (`opencode`) avec un tty.
    """
    # Docker absent : on est dans le conteneur lui-même (ou hors poste de
    # travail) — la CLI y est déjà disponible, la passerelle ne sert pas.
    if shutil.which("docker") is None:
        error("Docker est absent : cette commande se lance depuis l'hôte.")
        error("Dans le conteneur, utilisez `opencode` directement.")
        return 127

    inst = write_env(project_dir)
    compose = compose_for(inst)

    if not compose.service_running():
        error(f"Le conteneur est arrêté. Lancez d'abord : {PROG} start {project_dir}")
        return 1

    code, _output = compose.exec_opencode_stream(*args, tty=sys.stdin.isatty())
    return code
