# ===========================================================================
# Conteneur OpenCode : binaire officiel + outillage du socle et modules
# ===========================================================================
# Le socle consomme OpenCode tel quel : le binaire officiel **glibc** est
# téléchargé depuis les releases GitHub (version et empreinte sha256
# épinglées ci-dessous) — aucune compilation, aucun patch.
#
# La base reste **Debian** : les scripts `image/install.sh` des modules
# (npm, binaires, apt) y trouvent leur habitat — l'image officielle est
# Alpine (binaire musl) et ne convient pas à ces scripts.
#
# Version : `OPENCODE_VERSION` (tag de release, sans le `v` initial) et
# `OPENCODE_SHA256` (empreinte de l'archive `opencode-linux-<arch>`) vont
# ensemble — voir INSTALL-dev « Version d'OpenCode Server ».
# `OPENCODE_ARCH` (x64 par défaut, ou arm64 / x64-baseline) change avec
# l'empreinte.
#
# L'ENTRYPOINT est `opencode` : le conteneur ne reçoit que ses arguments
# (`serve --hostname 0.0.0.0 --port …`, voir compose.yaml et le CMD).
# ===========================================================================

ARG OPENCODE_VERSION=2.3.2
ARG OPENCODE_SHA256=563b5d663637226b6e3bb4bb6803281bc39b0d2cd88db06d674b6420aab009b0

FROM debian:bookworm-slim

ARG OPENCODE_VERSION=2.3.2
ARG OPENCODE_SHA256=563b5d663637226b6e3bb4bb6803281bc39b0d2cd88db06d674b6420aab009b0
ARG OPENCODE_ARCH=x64

# ---------------------------------------------------------------------------
# Paquets système (cœur)
# ---------------------------------------------------------------------------
# - ca-certificates / curl : téléchargements HTTPS
# - git, bash, openssh-client : opérations Git d'OpenCode et scripts
# - Node.js 20 : exécution des MCP Node (le proxy des runners du socle) ;
#   Debian Bookworm fournit une version trop ancienne : NodeSource.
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
# OpenCode (cœur) — binaire officiel, empreinte vérifiée
# ---------------------------------------------------------------------------

RUN curl -fsSL -o /tmp/opencode.tar.gz \
      "https://github.com/anomalyco/opencode/releases/download/v${OPENCODE_VERSION}/opencode-linux-${OPENCODE_ARCH}.tar.gz" \
    && echo "${OPENCODE_SHA256}  /tmp/opencode.tar.gz" | sha256sum -c - \
    && tar -xzf /tmp/opencode.tar.gz -C /usr/local/bin opencode \
    && chmod +x /usr/local/bin/opencode \
    && rm /tmp/opencode.tar.gz \
    && opencode --version

# ---------------------------------------------------------------------------
# Modules (fonctionnalités activables)
# ---------------------------------------------------------------------------
# Chaque module (modules/<auteur>/<bibliotheque>/) peut porter un script
# image/install.sh, exécuté ici en root. L'ensemble des modules à
# installer est passé par le build arg MODULES (voir `boilersuit module
# enable` / `build`) : ne construire que les modules actifs garde
# l'image minimale et le cache Docker efficace (les couches cœur
# ci-dessus ne sont jamais rebâties).
#
# Par défaut (build à la main), l'ensemble des modules socle et des MCP
# usuels est installé ; `boilersuit build` ne passe que les actifs.
# ---------------------------------------------------------------------------

ARG MODULES="boilersuit/project-runner boilersuit/host-runner zereight/mcp-gitlab github/github-mcp-server microsoft/playwright-mcp florianbuetow/imap-mini-mcp zedong-peng/imap-draft-mcp"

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
# L'ENTRYPOINT est `opencode` : CMD ne porte que ses arguments. Le port
# réel est fourni par compose.yaml via OPENCODE_PORT.
# ---------------------------------------------------------------------------

ENTRYPOINT ["opencode"]
CMD ["serve", "--hostname", "0.0.0.0", "--port", "4096"]
