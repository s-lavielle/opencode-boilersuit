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
# Fichier unique de variables (usage recommandé) : toutes les paires
# NOM=valeur des jetons et clés — docs/utilisateur/variables-environnement.md.
UNIQUE_ENV="$CONFIG_DIR/boilersuit.env"
if [ -f "$UNIQUE_ENV" ]; then
  ok "$UNIQUE_ENV (existant, non touché)"
else
  printf 'MIMO_API_KEY=votre-cle\nOVH_AI_ENDPOINTS_ACCESS_TOKEN=votre-cle\n' > "$UNIQUE_ENV"
  chmod 600 "$UNIQUE_ENV"
  warn "$UNIQUE_ENV créé avec des valeurs vides — complétez vos clés API avant le premier démarrage."
fi
# Compat : les anciens fichiers par famille déjà en place sont conservés
# (toujours lus, à côté du fichier unique).
for name in mimo-token-plan.env ovh-ai-endpoints.env; do
  path="$CONFIG_DIR/$name"
  if [ -f "$path" ]; then
    ok "$path (schéma par famille, conservé)"
  fi
done
chmod 600 "$CONFIG_DIR"/*.env 2>/dev/null || true

# ---------------------------------------------------------------------------
step "3/4 — Images Docker"
# ---------------------------------------------------------------------------
# L'image d'outillage exécute la CLI `boilersuit` et les runners MCP.
# Elle se construit en mode `host` — la préférence container n'est
# enregistrée qu'après (voir l'étape suivante). L'image du conteneur
# OpenCode, elle, est vérifiée et construite à chaque `boilersuit start`
# (ou `build`) : la version épinglée par le dépôt est toujours celle qui
# tourne, même sur une machine déjà installée — le binaire officiel vient
# des releases publiques, empreinte sha256 vérifiée.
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
