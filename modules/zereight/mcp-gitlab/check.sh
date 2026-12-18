#!/bin/sh
# Vérifications spécifiques du module zereight/mcp-gitlab.
#
# Contrat : exécuté dans le conteneur OpenCode par `opencode-project
# diagnose` (sh -s, entrée standard) ; l'environnement du service est
# disponible, dont MCP_GITLAB_TOKEN injecté par le fragment compose.
set -u

if [ -z "${MCP_GITLAB_TOKEN:-}" ]; then
    echo "PROBLEME variable MCP_GITLAB_TOKEN absente du conteneur" >&2
    echo "Redémarrez le conteneur après avoir créé ~/.config/opencode/zereight.gitlab-mcp.env." >&2
    exit 1
fi

# Test du jeton contre l'API REST GitLab (scope 'api').
code="$(curl -s -o /dev/null -w '%{http_code}' --max-time 10 \
    "https://gitlab.makina-corpus.net/api/v4/user" \
    -H "Authorization: Bearer ${MCP_GITLAB_TOKEN}")"

if [ "$code" = "200" ]; then
    echo "Jeton GitLab accepté par l'API (scope 'api')"
    exit 0
fi

echo "PROBLEME jeton GitLab refusé par l'API (HTTP ${code})" >&2
echo "Renouvelez le jeton (scope 'api', non expiré) dans :" >&2
echo "  ~/.config/opencode/zereight.gitlab-mcp.env" >&2
echo "Puis redémarrez l'instance." >&2
exit 1
