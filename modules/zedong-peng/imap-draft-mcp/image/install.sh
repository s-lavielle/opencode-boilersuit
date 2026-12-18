#!/bin/sh
# Installation du module zedong-peng/imap-draft-mcp dans l'image Docker.
#
# Exécuté en root pendant le build (voir Dockerfile), uniquement si le
# module figure dans l'ensemble des modules actifs (ARG MODULES).
#
# imap-draft-mcp est un binaire statique Go. La version et l'empreinte
# SHA256 sont épinglées ci-dessous : toute mise à jour modifie ces deux
# valeurs et passe par un commit (traçabilité, vérification d'intégrité
# de la chaîne d'approvisionnement).
set -e

VERSION="0.2.0"
SHA256="b1189636d7828249a345f39e3af8f1d5d6232aceb54f13a6d149ab5dd5b2f998"
URL="https://github.com/zedong-peng/imap-draft-mcp/releases/download/v${VERSION}/imap-draft-mcp-linux-amd64"

curl -fsSL -o /tmp/imap-draft-mcp "$URL"
echo "${SHA256}  /tmp/imap-draft-mcp" | sha256sum -c -
install -m 0755 /tmp/imap-draft-mcp /usr/local/bin/imap-draft-mcp
rm -f /tmp/imap-draft-mcp
