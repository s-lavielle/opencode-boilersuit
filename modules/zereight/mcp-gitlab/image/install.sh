#!/bin/sh
# Installation du module zereight/mcp-gitlab dans l'image Docker.
#
# Exécuté en root pendant le build (voir Dockerfile), uniquement si le
# module figure dans l'ensemble des modules actifs (ARG MODULES).
set -e

npm install -g @zereight/mcp-gitlab
