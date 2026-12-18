#!/bin/sh
# Installation du module microsoft/playwright-mcp dans l'image Docker :
# Playwright MCP + navigateur Chrome for Testing + ses dépendances système.
#
# Exécuté en root pendant le build (voir Dockerfile), uniquement si le
# module figure dans l'ensemble des modules actifs (ARG MODULES).
set -e

npm install -g @playwright/mcp

# L'installation est faite via le package MCP lui-même afin que la version
# du navigateur corresponde exactement à la version de @playwright/mcp.
export PLAYWRIGHT_BROWSERS_PATH=/ms-playwright
npx @playwright/mcp install-browser chrome-for-testing

# Bibliothèques système nécessaires à Chrome for Testing (via apt).
npx playwright install-deps chrome-for-testing

# Les navigateurs restent installés sous /ms-playwright, mais doivent être
# lisibles et exécutables par l'utilisateur UID 1000 utilisé par OpenCode.
chmod -R a+rX /ms-playwright
