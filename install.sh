#!/usr/bin/env bash
# Installation du socle opencode-boilersuit — de zéro au premier démarrage.
#
# Usage : ./install.sh
#
# Ce script vérifie les prérequis, prépare les jetons de modèles (hôte),
# construit les images Docker et enregistre le mode d'exécution nominal
# (container). Il ne touche ni aux projets, ni à la stack Docker des
# projets. Voir INSTALL.md pour le détail et le mode manuel.
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

step() { printf '\n=== %s\n' "$1"; }
ok()   { printf '  [OK] %s\n' "$1"; }
warn() { printf '  [!] %s\n' "$1"; }
ko()   { printf '  [MANQUE] %s\n' "$1"; }

# ---------------------------------------------------------------------------
step "1/4 — Prérequis"
# ---------------------------------------------------------------------------
missing=0
for cmd in git curl ss python3 docker; do
  if command -v "$cmd" >/dev/null 2>&1; then
    ok "$cmd"
  else
    ko "$cmd — voir INSTALL.md § 1.1 pour l'installation"
    missing=1
  fi
done
if command -v docker >/dev/null 2>&1; then
  if docker compose version >/dev/null 2>&1; then
    ok "docker compose (plugin Compose v2)"
  else
    ko "plugin Compose v2 — voir INSTALL.md § 1.1"
    missing=1
  fi
  if docker info >/dev/null 2>&1; then
    ok "démon Docker accessible"
  else
    ko "démon Docker inaccessible (service démarré ? utilisateur dans le groupe docker ?)"
    missing=1
  fi
fi
if [ "$missing" -ne 0 ]; then
  printf '\nPrérequis manquants : rien n'"'"'a été modifié.\n'
  exit 1
fi

# ---------------------------------------------------------------------------
step "2/4 — Jetons de modèles sur l'hôte (jamais versionnés)"
# ---------------------------------------------------------------------------
CONFIG_DIR="$HOME/.config/opencode"
mkdir -p "$CONFIG_DIR"
declare -A TOKEN_FILES=(
  [mimo-token-plan.env]='MIMO_API_KEY=votre-cle'
  [ovh-ai-endpoints.env]='OVH_AI_ENDPOINTS_ACCESS_TOKEN=votre-cle'
)
for name in mimo-token-plan.env ovh-ai-endpoints.env; do
  path="$CONFIG_DIR/$name"
  if [ -f "$path" ]; then
    ok "$path (existant, non touché)"
  else
    printf '%s\n' "${TOKEN_FILES[$name]}" > "$path"
    chmod 600 "$path"
    warn "$path créé avec une valeur vide — complétez votre clé API avant le premier démarrage."
  fi
done
chmod 600 "$CONFIG_DIR"/*.env 2>/dev/null || true

# ---------------------------------------------------------------------------
step "3/4 — Images Docker"
# ---------------------------------------------------------------------------
# L'artefact OpenCode (binaire compilé + patch de l'UI web) se construit
# à part, une fois par version — il peut être long (clone des sources,
# build Bun).
version="$(sed -n 's/^ARG OPENCODE_VERSION=//p' Dockerfile | head -1)"
version="${version:-2.3.2}"
artifact="opencode-patched:$version"
if docker image inspect "$artifact" >/dev/null 2>&1; then
  ok "$artifact (artefact OpenCode)"
else
  warn "Image artefact absente : $artifact"
  printf '  Construire maintenant ? [O/n] '
  read -r answer || answer=n
  if [ "${answer:-n}" != "n" ] && [ "${answer:-n}" != "N" ]; then
    docker build -f Dockerfile.opencode \
      --build-arg OPENCODE_VERSION="$version" -t "$artifact" .
  else
    warn "Reporté — commande à lancer avant tout démarrage :"
    warn "  docker build -f Dockerfile.opencode --build-arg OPENCODE_VERSION=$version -t $artifact ."
  fi
fi

# Image d'outillage : exécute la CLI `boilersuit` et les runners MCP.
# Elle se construit en mode `host` — la préférence container n'est
# enregistrée qu'après (voir l'étape suivante).
./boilersuit outillage build
ok "opencode-outillage:latest (image d'outillage)"

# ---------------------------------------------------------------------------
step "4/4 — Mode d'exécution nominal (container)"
# ---------------------------------------------------------------------------
./boilersuit runtime container
ok "mode container enregistré pour ce checkout"

printf '\nInstallation terminée.\n\n'
printf 'Pour démarrer une instance sur un projet :\n'
printf '  ./boilersuit start /chemin/vers/le/projet\n'
printf '  ./boilersuit pair /chemin/vers/le/projet     # connecter OpenCode Desktop\n'
printf '  ./boilersuit status /chemin/vers/le/projet   # vérifier\n'
printf '\nDétail et dépannages : INSTALL.md\n'
