#!/bin/sh
# Installation du module skill-distiller dans l'image Docker.
#
# Exécuté en root pendant le build (voir Dockerfile), uniquement si le
# module figure dans l'ensemble des modules actifs (ARG MODULES).
#
# skill-distiller n'a pas de release : le commit est épinglé ci-dessous et
# git vérifie l'intégrité de l'objet (le SHA est l'empreinte). La CLI est
# Python 3 (>= 3.9) sans dépendance (bibliothèque standard seule) :
# python3 est installé ici, absent de l'image de base. Toute mise à jour
# change COMMIT et passe par un commit.
set -e

COMMIT="2168058deedf213e5a8140f28ace1d114763a692"

# Python 3 : runtime de la CLI et de la façade MCP. Même logique que le
# Dockerfile du projet (apt-get install, nettoyage des listes).
apt-get update \
    && apt-get install -y --no-install-recommends python3 \
    && rm -rf /var/lib/apt/lists/*

git clone -q https://github.com/s-lavielle/skill-distiller /opt/skill-distiller
cd /opt/skill-distiller
git checkout -q "$COMMIT"
rm -rf .git

# Raccourci dans le PATH : les usages CLI directs restent courts
# (`skill-distiller check <sujet>`). Path.resolve() du script remonte le
# lien vers /opt/skill-distiller : ROOT et templates/ sont trouvés au bon
# endroit (même garantie que l'image amont).
ln -sf /opt/skill-distiller/bin/skill-distiller /usr/local/bin/skill-distiller

# Contrôles de build : la CLI s'exécute et la façade MCP s'importe.
test -f /opt/skill-distiller/templates/fiche-sources.yaml
skill-distiller --help >/dev/null
python3 -c "import sys; sys.path.insert(0, '/opt/skill-distiller/src'); import mcp_server"
