FROM debian:bookworm-slim

ARG OPENCODE_VERSION=2.0.29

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
#
# Depuis OpenCode 2, les releases GitHub ne publient plus les binaires v2.
# Le binaire natif est fourni par le paquet npm versionné
# @opencode/cli-linux-x64 (contient bin/opencode).
#
# On télécharge directement l'archive du paquet plutôt que d'utiliser
# `npm install -g @opencode/cli` : le script postinstall de ce dernier
# échoue dans le build Docker (détection plateforme / ré-installation
# du binaire natif).
# ---------------------------------------------------------------------------

RUN curl -fsSL \
      "https://registry.npmjs.org/@opencode/cli-linux-x64/-/cli-linux-x64-${OPENCODE_VERSION}.tgz" \
      -o /tmp/opencode-cli.tgz \
    && mkdir -p /tmp/opencode-cli \
    && tar -xzf /tmp/opencode-cli.tgz -C /tmp/opencode-cli \
    && install -m 0755 /tmp/opencode-cli/package/bin/opencode /usr/local/bin/opencode \
    && rm -rf /tmp/opencode-cli /tmp/opencode-cli.tgz \
    && opencode --version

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
# GitLab MCP (tiers : @zereight/mcp-gitlab)
# ---------------------------------------------------------------------------
# MCP GitLab utilisant directement l'API REST v4 avec un PAT (scope 'api').
#
# 288 outils (MR, diffs, jobs de pipeline, wiki, releases, GraphQL...).
# Node >= 20 : compatible avec l'image.
#
# Installation globale afin que la commande `zereight-mcp-gitlab` soit
# disponible dans tous les conteneurs.
# ---------------------------------------------------------------------------

RUN npm install -g @zereight/mcp-gitlab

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
# Stub xdg-open
# ---------------------------------------------------------------------------
# Certains flux OpenCode tentent d'ouvrir une URL dans le navigateur du
# conteneur via xdg-open. Absent, la commande échoue alors que l'URL est
# imprimée à l'écran : l'utilisateur l'ouvre lui-même dans son navigateur
# sur l'hôte. Un stub qui sort proprement évite ces erreurs.
# ---------------------------------------------------------------------------

RUN printf '#!/bin/sh\nexit 0\n' > /usr/local/bin/xdg-open \
    && chmod +x /usr/local/bin/xdg-open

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
