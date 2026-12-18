#!/bin/sh
# Installation du module florianbuetow/imap-mini-mcp dans l'image Docker.
#
# Exécuté en root pendant le build (voir Dockerfile), uniquement si le
# module figure dans l'ensemble des modules actifs (ARG MODULES).
#
# imap-mini-mcp n'a pas de release : le commit est épinglé ci-dessous et
# git vérifie l'intégrité de l'objet (le SHA est l'empreinte). Le build
# (tsc) produit dist/index.js, exécuté via node — déjà présent dans
# l'image. Toute mise à jour change COMMIT et passe par un commit.
set -e

COMMIT="950d732706c60550e9a9fa9ccf56340d449c9f33"

git clone -q https://github.com/florianbuetow/imap-mini-mcp /opt/mailmini
cd /opt/mailmini
git checkout -q "$COMMIT"
npm ci --no-audit --no-fund
npm run build
npm prune --omit=dev
rm -rf .git

test -f /opt/mailmini/dist/index.js
