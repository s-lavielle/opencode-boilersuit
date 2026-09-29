FROM debian:bookworm-slim

ARG OPENCODE_VERSION=1.18.18

# ---------------------------------------------------------------------------
# Paquets système
# ---------------------------------------------------------------------------
# - ca-certificates / curl : téléchargements HTTPS
# - git : nécessaire pour les opérations Git d'OpenCode
# - bash : utilisé par certains scripts/outils
# - openssh-client : accès aux dépôts Git via SSH
# - Node.js 20 : nécessaire pour exécuter Playwright MCP
#
# Debian Bookworm fournit une version de Node.js trop ancienne pour les
# prérequis actuels de Playwright MCP. On utilise donc le dépôt officiel
# NodeSource pour installer Node.js 20.
# ---------------------------------------------------------------------------

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
       ca-certificates \
       curl \
       git \
       bash \
       openssh-client \
    && curl -fsSL https://deb.nodesource.com/setup_20.x | bash - \
    && apt-get install -y --no-install-recommends \
       nodejs \
    && rm -rf /var/lib/apt/lists/*

# ---------------------------------------------------------------------------
# OpenCode
# ---------------------------------------------------------------------------
# Installation de la version d'OpenCode utilisée par le projet.
# ---------------------------------------------------------------------------

RUN curl -fsSL \
    "https://github.com/anomalyco/opencode/releases/download/v${OPENCODE_VERSION}/opencode-linux-x64.tar.gz" \
    | tar -xz -C /usr/local/bin \
    && chmod +x /usr/local/bin/opencode

# ---------------------------------------------------------------------------
# Playwright MCP
# ---------------------------------------------------------------------------
# Le serveur MCP permet à OpenCode de piloter un navigateur via MCP.
#
# Installation globale afin que la commande `playwright-mcp` soit disponible
# directement dans le conteneur, quel que soit le projet OpenCode utilisé.
# ---------------------------------------------------------------------------

RUN npm install -g @playwright/mcp

# ---------------------------------------------------------------------------
# Navigateurs Playwright MCP
# ---------------------------------------------------------------------------
# Playwright MCP utilise Chrome for Testing.
#
# L'installation est faite via le package MCP lui-même afin que la version
# du navigateur corresponde exactement à la version de @playwright/mcp.
#
# PLAYWRIGHT_BROWSERS_PATH permet de conserver les navigateurs dans un
# emplacement commun et accessible par l'utilisateur UID 1000.
# ---------------------------------------------------------------------------

ENV PLAYWRIGHT_BROWSERS_PATH=/ms-playwright

# Installation du navigateur attendu par Playwright MCP.
RUN npx @playwright/mcp install-browser chrome-for-testing

# Installation des bibliothèques système nécessaires à Chrome for Testing.
#
# Cette commande doit être exécutée en root pendant la construction de
# l'image : elle installe les dépendances via apt.
RUN npx playwright install-deps chrome-for-testing

# Les navigateurs restent installés sous /ms-playwright, mais doivent être
# lisibles et exécutables par l'utilisateur UID 1000 utilisé par OpenCode.
RUN chmod -R a+rX /ms-playwright

# ---------------------------------------------------------------------------
# Utilisateur d'exécution
# ---------------------------------------------------------------------------
# OpenCode et les MCP ne doivent pas fonctionner en root.
# Compose remplace ensuite cet utilisateur par ${UID}:${GID}.
# ---------------------------------------------------------------------------

USER 1000:1000

WORKDIR /workspace

# ---------------------------------------------------------------------------
# OpenCode Server
# ---------------------------------------------------------------------------
# Le serveur écoute sur toutes les interfaces du conteneur.
# Le port réel est fourni par compose.yaml via OPENCODE_PORT.
# ---------------------------------------------------------------------------

CMD ["opencode", "serve", "--hostname", "0.0.0.0", "--port", "4096"]
