#!/bin/sh
# Vérifications spécifiques du module s-lavielle/skill-distiller.
#
# Contrat : exécuté dans le conteneur OpenCode par `opencode-project
# diagnose` (sh -s, entrée standard) ; l'environnement du service est
# disponible, dont SKILL_DISTILLER_MCP_PORT (port du sidecar, interpolé
# dans mcp.jsonc) et SKILL_DISTILLER_MCP_TOKEN (jeton Bearer).
#
# Le sidecar est atteignable en 127.0.0.1 : le conteneur OpenCode tourne
# en network_mode: host et le port est publié en boucle locale.
set -u

if [ -z "${SKILL_DISTILLER_MCP_PORT:-}" ]; then
    echo "PROBLEME variable SKILL_DISTILLER_MCP_PORT absente du conteneur" >&2
    echo "Le fragment compose du module n'est pas appliqué : redémarrez l'instance." >&2
    exit 1
fi

BASE="http://127.0.0.1:${SKILL_DISTILLER_MCP_PORT}"

# 1. Sonde de disponibilité (GET /health, volontairement hors jeton).
code="$(curl -s -o /dev/null -w '%{http_code}' --max-time 5 "${BASE}/health")"
if [ "$code" != "200" ]; then
    echo "PROBLEME sidecar skill-distiller injoignable sur ${BASE} (HTTP ${code})" >&2
    echo "Le service Compose skill-distiller-mcp est-il démarré ?" >&2
    exit 1
fi

# 2. Le jeton doit être accepté par /mcp (initialize sans en-tête = 401
# quand le jeton est configuré ; avec = 200).
code_avec="$(curl -s -o /dev/null -w '%{http_code}' --max-time 5 \
    -X POST "${BASE}/mcp" \
    -H "Content-Type: application/json" \
    ${SKILL_DISTILLER_MCP_TOKEN:+-H "Authorization: Bearer ${SKILL_DISTILLER_MCP_TOKEN}"} \
    -d '{"jsonrpc":"2.0","id":1,"method":"ping"}')"

if [ "$code_avec" != "200" ]; then
    echo "PROBLEME requête /mcp refusée (HTTP ${code_avec})" >&2
    if [ -z "${SKILL_DISTILLER_MCP_TOKEN:-}" ]; then
        echo "Aucun jeton côté client : le service exige-t-il SKILL_DISTILLER_MCP_TOKEN ?" >&2
    else
        echo "Le jeton du conteneur ne correspond pas à celui du sidecar :" >&2
        echo "  ~/.config/opencode/s-lavielle.skill-distiller-mcp.env (SKILL_DISTILLER_MCP_TOKEN)" >&2
    fi
    exit 1
fi

if [ -z "${SKILL_DISTILLER_MCP_TOKEN:-}" ]; then
    echo "skill-distiller opérationnel (${BASE}) — sans jeton (service ouvert)"
else
    echo "skill-distiller opérationnel (${BASE}) — jeton Bearer accepté"
fi
exit 0
