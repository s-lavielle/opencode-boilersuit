# ===========================================================================
# Binaire OpenCode : image officielle
# ===========================================================================
# Le binaire vient de l'image officielle `ghcr.io/anomalyco/opencode`
# (publiée à chaque release, multi-arch) : le socle ne construit rien,
# n'applique aucun patch — il consomme OpenCode tel quel. La version est
# le défaut `ARG OPENCODE_VERSION` ci-dessous (toujours nommer un tag 2.x :
# le tag `latest` du registre reste sur OpenCode 1).
#
# Monter de version : incrémenter OPENCODE_VERSION (et le tag de l'image
# artefact s'il est pré-tiré), puis `build` + `restart` — voir
# INSTALL-dev « Version d'OpenCode Server ».
# ===========================================================================

ARG OPENCODE_VERSION=2.3.2

FROM ghcr.io/anomalyco/opencode:${OPENCODE_VERSION} AS opencode-src

# ---------------------------------------------------------------------------
# Image finale
# ---------------------------------------------------------------------------

FROM debian:bookworm-slim

ARG OPENCODE_VERSION=2.3.2

# ---------------------------------------------------------------------------
# Paquets système (cœur)
# ---------------------------------------------------------------------------
# - ca-certificates / curl : téléchargements HTTPS
# - git : nécessaire pour les opérations Git d'OpenCode
# - bash : utilisé par certains scripts/outils
# - openssh-client : accès aux dépôts Git via SSH
# - Node.js 20 : exécution des MCP Node (le proxy des runners du socle)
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
# Le binaire vient de l'image officielle `ghcr.io/anomalyco/opencode`
# (voir ci-dessus) : `/usr/local/bin/opencode`.
# ---------------------------------------------------------------------------

COPY --from=opencode-src /usr/local/bin/opencode /usr/local/bin/opencode
RUN opencode --version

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
