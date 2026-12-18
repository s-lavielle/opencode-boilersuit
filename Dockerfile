# ===========================================================================
# Binaire OpenCode : artefact pré-construit et patché
# ===========================================================================
# Le binaire vient de l'image `opencode-patched` (Dockerfile.opencode),
# construite à part : elle seule bâtit opencode depuis les sources avec le
# patch de l'UI web (volets de plugins dans l'UI web, voir knowledge
# `plugin-gui.md`). Les rebuilds courants de cette image ne touchent donc
# plus aux sources d'opencode — ni à la durée de build qui va avec.
#
# Prérequis (une fois, puis à chaque changement de version ou de patch) :
#   docker build -f Dockerfile.opencode --build-arg OPENCODE_VERSION=<v> \
#     -t opencode-patched:<v> .
#
# La version reste pilotée par OPENCODE_VERSION (tag git `v<version>`,
# porté par le tag de l'artefact) : incrémenter les deux ensemble, puis
# `build` + `restart` pour changer de version — et revalider le patch sur
# le nouveau tag (`git apply --check`).
# ===========================================================================

ARG OPENCODE_VERSION=2.3.2

FROM opencode-patched:${OPENCODE_VERSION} AS opencode-src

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
# Le binaire vient de l'artefact `opencode-patched` (voir ci-dessus).
# ---------------------------------------------------------------------------

COPY --from=opencode-src /out/opencode /usr/local/bin/opencode
RUN opencode --version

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

ARG MODULES="zereight/mcp-gitlab florianbuetow/imap-mini-mcp zedong-peng/imap-draft-mcp microsoft/playwright-mcp boilersuit/project-runner"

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
