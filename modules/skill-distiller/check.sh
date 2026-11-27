#!/bin/sh
# Vérifications spécifiques du module skill-distiller.
#
# Contrat : exécuté dans le conteneur OpenCode par `opencode-project
# diagnose` (sh -s, entrée standard) ; l'environnement du service est
# disponible. Aucun secret à vérifier : le module n'en consomme pas.
set -u

if ! command -v python3 >/dev/null 2>&1; then
    echo "PROBLEME python3 absent du conteneur (installé par le module au build)" >&2
    echo "Relancez un build avec le module actif : ./boilersuit build <projet>" >&2
    exit 1
fi

if ! skill-distiller --help >/dev/null 2>&1; then
    echo "PROBLEME CLI skill-distiller inutilisable (/opt/skill-distiller)" >&2
    echo "Relancez un build avec le module actif : ./boilersuit build <projet>" >&2
    exit 1
fi

if ! python3 -c "import sys; sys.path.insert(0, '/opt/skill-distiller/src'); import mcp_server" 2>/dev/null; then
    echo "PROBLEME façade MCP skill-distiller inimportable (src/mcp_server.py)" >&2
    exit 1
fi

echo "skill-distiller opérationnel (CLI + façade MCP, python3 $(python3 --version 2>&1))"
exit 0
