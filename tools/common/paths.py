"""Chemins et constantes du dépôt template.

Tous les chemins sont absolus, résolus depuis l'emplacement de ce module :
la commande fonctionne quel que soit le répertoire courant (comme le bash,
qui faisait `cd "$SCRIPT_DIR"`).
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

# Nom d'invocation de la commande (équivalent `$0` dans les messages bash).
PROG = os.environ.get("OPENCODE_PROJECT_PROG") or sys.argv[0]

# tools/common/paths.py -> tools/common -> tools -> racine du dépôt
TOOLS_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = TOOLS_DIR.parent

# Fournisseurs de données du dépôt (jamais importés comme modules Python).
CONFIG_TEMPLATE_DIR = REPO_ROOT / "config"

# Catalogue de modules (topologie auteur/bibliotheque) et plugins cœur.
MODULES_DIR = REPO_ROOT / "modules"
PLUGINS_DIR = REPO_ROOT / "plugins"

# Sources de catalogue (voir common/sources.py) : `generique` = le dépôt
# lui-même. La source `entreprise` (couche transverse) vit dans
# l'outillage complémentaire.
SOURCES = (
    ("generique", REPO_ROOT),
)

# Coutures d'extension du socle (absentes par défaut) :
# - `compose.d/*.yaml` : fragments Compose fusionnés au compose de base ;
# - `config.d/hooks/post-sync` : script exécuté par `sync` après la copie
#   des templates — un outil externe y branche sa génération de config.
COMPOSE_DROPIN_DIR = REPO_ROOT / "compose.d"
CONFIG_DROPIN_DIR = REPO_ROOT / "config.d"
POST_SYNC_HOOK = CONFIG_DROPIN_DIR / "hooks" / "post-sync"

# État des instances.
ENV_DIR = REPO_ROOT / ".env.d"
HOME_BASE = REPO_ROOT / "opencode-home"
PORTS_FILE = HOME_BASE / ".ports"

# Alias de projets : mapping nom → chemin (registre local, hors versionné).
ALIASES_FILE = HOME_BASE / "aliases.yaml"

# Composant runner MCP (venv séparé, voir project-runner/pyproject.toml).
RUNNER_DIR = REPO_ROOT / "project-runner"
RUNNER_VENV_PYTHON = RUNNER_DIR / ".venv" / "bin" / "python"
RUNNER_SRC_DIR = RUNNER_DIR / "src"

# Composant host-runner (alias de commandes hôtes pré-déclarés, IDEA-014/015).
# Venv séparé, même contrat d'installation que project-runner (INSTALL § 2.2).
HOST_RUNNER_DIR = REPO_ROOT / "host-runner"
HOST_RUNNER_VENV_PYTHON = HOST_RUNNER_DIR / ".venv" / "bin" / "python"
HOST_RUNNER_SRC_DIR = HOST_RUNNER_DIR / "src"

# Image d'outillage (mode container, voir Dockerfile.outillage) : environnement
# d'exécution Python de la CLI et du runner, hors stack Compose des projets.
OUTILLAGE_DOCKERFILE = REPO_ROOT / "Dockerfile.outillage"
OUTILLAGE_IMAGE = "opencode-outillage:latest"

# Constantes d'instance.
SERVICE = "opencode"
BASE_PORT = 4096
SERVICE_PORT_OFFSET = 10000
# Port du sidecar MCP du module s-lavielle/skill-distiller : unique par
# instance comme service_port, publié en boucle locale uniquement. Écrit
# dans `.env.d/<id>.env` (SKILL_DISTILLER_MCP_PORT) — voir
# instance/envfile.py.
SKILL_DISTILLER_PORT_OFFSET = 20000
TEMPLATE_BRANCH = "main"
