#!/bin/sh
# Installation du module github/github-mcp-server dans l'image Docker.
#
# Exécuté en root pendant le build (voir Dockerfile), uniquement si le
# module figure dans l'ensemble des modules actifs (ARG MODULES).
#
# github-mcp-server est le binaire statique Go du GitHub MCP Server
# officiel. La version et l'empreinte SHA256 de l'archive sont épinglées
# ci-dessous : toute mise à jour modifie ces deux valeurs et passe par un
# commit (traçabilité, vérification d'intégrité de la chaîne
# d'approvisionnement). L'empreinte est celle du fichier de checksums
# publié avec la release.
set -e

VERSION="2.2.0"
SHA256="157c5664b273e5070126d414f88cbab765630acde588f75dafdf9998c2235c51"
# Attention : l'asset de la release ne porte PAS le numéro de version dans
# son nom (contrairement au fichier de checksums).
URL="https://github.com/github/github-mcp-server/releases/download/v${VERSION}/github-mcp-server_Linux_x86_64.tar.gz"

curl -fsSL -o /tmp/github-mcp-server.tar.gz "$URL"
echo "${SHA256}  /tmp/github-mcp-server.tar.gz" | sha256sum -c -
tar -xzf /tmp/github-mcp-server.tar.gz -C /tmp github-mcp-server
install -m 0755 /tmp/github-mcp-server /usr/local/bin/github-mcp-server
rm -f /tmp/github-mcp-server /tmp/github-mcp-server.tar.gz
