#!/bin/sh
# Vérifications spécifiques du module mail-imap.
#
# Contrat : exécuté dans le conteneur OpenCode par `opencode-project
# diagnose` (sh -s, entrée standard) ; l'environnement du service est
# disponible, dont EMAIL_CREDENTIALS injecté par le fragment compose.
set -u

if [ -z "${EMAIL_CREDENTIALS:-}" ]; then
    echo "PROBLEME variable EMAIL_CREDENTIALS absente du conteneur" >&2
    echo "Renseignez vos identifiants IMAP dans ~/.config/opencode/imap-mcp.env :" >&2
    echo "  EMAIL_CREDENTIALS=adresse:mot-de-passe:hote-imap" >&2
    echo "Utilisez un mot de passe d'application si le fournisseur en propose." >&2
    exit 1
fi

if [ ! -x /opt/imap-draft-mcp/imap-draft-mcp-linux-amd64 ]; then
    echo "PROBLEME binaire imap-draft-mcp absent du conteneur" >&2
    echo "Téléchargez la release (avec vérification SHA256SUMS) dans" >&2
    echo "~/imap-draft-mcp/ sur l'hôte — voir INSTALL.md." >&2
    exit 1
fi

echo "EMAIL_CREDENTIALS présent, binaire imap-draft-mcp en place"
exit 0
