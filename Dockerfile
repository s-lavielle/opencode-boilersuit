FROM debian:bookworm-slim

ARG OPENCODE_VERSION=2.3.2

# ---------------------------------------------------------------------------
# Paquets système (cœur)
# ---------------------------------------------------------------------------
# - ca-certificates / curl : téléchargements HTTPS
# - git : nécessaire pour les opérations Git d'OpenCode
# - bash : utilisé par certains scripts/outils
# - openssh-client : accès aux dépôts Git via SSH
# - Node.js 20 : exécution des MCP Node (dont le proxy project-runner)
#
# Debian Bookworm fournit une version de Node.js trop ancienne pour les
# prérequis actuels des MCP. On utilise donc le dépôt officiel NodeSource
# pour installer Node.js 20.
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
# OpenCode (cœur)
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
# Modules (fonctionnalités activables)
# ---------------------------------------------------------------------------
# Chaque module de modules/ peut porter un script image/install.sh, exécuté
# ici en root. L'ensemble des modules à installer est passé par le build
# arg MODULES (voir `boilersuit asset enable` / `build`) :
# ne construire que les modules actifs garde l'image minimale et le cache
# Docker efficace (la couche cœur ci-dessus n'est jamais rebâtie).
#
# Par défaut (build à la main), l'ensemble historique ci-dessus est
# installé ; `boilersuit build` ne passe que les modules actifs.
# ---------------------------------------------------------------------------

ARG MODULES="gitlab mail-mini mail-imap playwright project-runner"

COPY modules/ /tmp/modules/

RUN echo "modules: ${MODULES}" > /opt/opencode-modules.list \
    && for m in ${MODULES}; do \
         if [ -f "/tmp/modules/${m}/image/install.sh" ]; then \
           echo "== module ${m}"; \
           sh "/tmp/modules/${m}/image/install.sh" || exit 1; \
         else \
           echo "== module ${m} (sans install.sh, ignoré)"; \
         fi; \
       done \
    && rm -rf /tmp/modules

# ---------------------------------------------------------------------------
# Stub xdg-open (cœur)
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
