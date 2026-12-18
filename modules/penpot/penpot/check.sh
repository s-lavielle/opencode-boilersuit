#!/bin/sh
# Vérifications spécifiques du module penpot/penpot.
#
# Contrat : exécuté dans le conteneur OpenCode par `opencode-project
# diagnose` (sh -s, entrée standard) ; l'environnement du service est
# disponible, dont PENPOT_MCP_KEY injecté par le fragment compose.
set -u

if [ -z "${PENPOT_MCP_KEY:-}" ]; then
    echo "PROBLEME variable PENPOT_MCP_KEY absente du conteneur" >&2
    echo "Activez MCP dans Penpot (Votre compte → Intégrations → MCP Server)," >&2
    echo "puis copiez la clé dans ~/.config/opencode/penpot.penpot-mcp.env :" >&2
    echo "  PENPOT_MCP_KEY=<clé-mcp>" >&2
    exit 1
fi

# Test de la clé contre le serveur MCP Penpot (Streamable HTTP) :
# poignée de main `initialize` du protocole MCP.
url="https://design.penpot.app/mcp/stream?userToken=${PENPOT_MCP_KEY}"
code="$(curl -s -o /tmp/penpot-mcp-check.out -w '%{http_code}' --max-time 15 \
    -H 'Content-Type: application/json' \
    -H 'Accept: application/json, text/event-stream' \
    -d '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-03-26","capabilities":{},"clientInfo":{"name":"opencode-project-diagnose","version":"1"}}}' \
    "$url")"

if [ "$code" = "200" ] && grep -qi 'penpot' /tmp/penpot-mcp-check.out; then
    echo "Serveur MCP Penpot joignable, clé acceptée"
    exit 0
fi

if [ "$code" = "200" ]; then
    echo "PROBLEME serveur MCP Penpot : réponse inattendue (HTTP 200) :" >&2
    sed 's/^/    /' /tmp/penpot-mcp-check.out >&2
    exit 1
fi

echo "PROBLEME serveur MCP Penpot : HTTP ${code}" >&2
echo "401/403/404 : clé refusée ou expirée — régénérez-la dans Penpot" >&2
echo "  (Votre compte → Intégrations → MCP Server → Regenerate MCP key)," >&2
echo "puis mettez à jour ~/.config/opencode/penpot.penpot-mcp.env et redémarrez l'instance." >&2
echo "000 : design.penpot.app injoignable — vérifiez l'accès réseau." >&2
exit 1
