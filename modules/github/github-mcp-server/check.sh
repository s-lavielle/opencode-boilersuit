#!/bin/sh
# Vérifications spécifiques du module github/github-mcp-server.
#
# Contrat : exécuté dans le conteneur OpenCode par `opencode-project
# diagnose` (sh -s, entrée standard) ; l'environnement du service est
# disponible, dont MCP_GITHUB_TOKEN injecté par le fragment compose.
set -u

if [ -z "${MCP_GITHUB_TOKEN:-}" ]; then
    echo "PROBLEME variable MCP_GITHUB_TOKEN absente du conteneur" >&2
    echo "Redémarrez le conteneur après avoir créé ~/.config/opencode/github.github-mcp.env." >&2
    exit 1
fi

# Test du jeton contre l'API REST GitHub (PAT).
code="$(curl -s -o /dev/null -w '%{http_code}' --max-time 10 \
    "https://api.github.com/user" \
    -H "Authorization: Bearer ${MCP_GITHUB_TOKEN}")"

if [ "$code" = "200" ]; then
    echo "Jeton GitHub accepté par l'API REST"
    exit 0
fi

echo "PROBLEME jeton GitHub refusé par l'API (HTTP ${code})" >&2
echo "Renouvelez le jeton (PAT, scopes selon les outils activés) dans :" >&2
echo "  ~/.config/opencode/github.github-mcp.env" >&2
echo "Puis redémarrez l'instance." >&2
exit 1
