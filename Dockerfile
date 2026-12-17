# ===========================================================================
# Conteneur OpenCode : image officielle + outillage du socle
# ===========================================================================
# Le socle part de l'image officielle `ghcr.io/anomalyco/opencode`
# (publiée à chaque release, Alpine, binaire dans /usr/local/bin) :
# OpenCode est consommé tel quel — aucune compilation, aucun patch. On
# n'ajoute que ce dont le serveur et les proxies MCP ont besoin dans le
# conteneur : git/ssh pour les opérations sur le projet monté, node pour
# le proxy des runners, quelques outils.
#
# Version : le défaut `ARG OPENCODE_VERSION` ci-dessous — toujours nommer
# un tag **2.x** (le tag `latest` du registre reste sur OpenCode 1).
# Monter de version : incrémenter cette valeur, puis `build` + `restart`
# (INSTALL-dev « Version d'OpenCode Server »).
#
# L'ENTRYPOINT de l'image officielle est `opencode` : le conteneur ne
# reçoit que ses arguments (`serve --hostname 0.0.0.0 --port …`, voir
# compose.yaml et le CMD ci-dessous).
# ===========================================================================

ARG OPENCODE_VERSION=2.3.2

FROM ghcr.io/anomalyco/opencode:${OPENCODE_VERSION}

# ---------------------------------------------------------------------------
# Paquets système (cœur)
# ---------------------------------------------------------------------------
# L'image officielle est Alpine : les paquets viennent d'apk.
# - ca-certificates / curl : téléchargements HTTPS
# - git + openssh-client : opérations Git d'OpenCode sur le projet monté
# - bash : utilisé par certains scripts/outils
# - nodejs : exécution des MCP Node (le proxy des runners du socle)
# ---------------------------------------------------------------------------

RUN apk add --no-cache \
       ca-certificates \
       curl \
       git \
       bash \
       openssh-client \
       nodejs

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
# L'ENTRYPOINT (`opencode`) vient de l'image officielle : CMD ne porte que
# ses arguments. Le port réel est fourni par compose.yaml.
# ---------------------------------------------------------------------------

CMD ["serve", "--hostname", "0.0.0.0", "--port", "4096"]
