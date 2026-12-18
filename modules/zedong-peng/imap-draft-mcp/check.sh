#!/bin/sh
# Vérifications spécifiques du module zedong-peng/imap-draft-mcp.
#
# Contrat : exécuté dans le conteneur OpenCode par `opencode-project
# diagnose` (sh -s, entrée standard) ; l'environnement du service est
# disponible, dont EMAIL_CREDENTIALS injecté par le fragment compose.
set -u

if [ -z "${EMAIL_CREDENTIALS:-}" ]; then
    echo "PROBLEME variable EMAIL_CREDENTIALS absente du conteneur" >&2
    echo "Renseignez vos identifiants IMAP dans ~/.config/opencode/zedong-peng.imap-mcp.env :" >&2
    echo "  EMAIL_CREDENTIALS=adresse:mot-de-passe:hote-imap" >&2
    echo "Utilisez un mot de passe d'application si le fournisseur en propose." >&2
    exit 1
fi

if [ ! -x /usr/local/bin/imap-draft-mcp ]; then
    echo "PROBLEME binaire imap-draft-mcp absent de l'image" >&2
    echo "Le module n'etait pas actif au build : activer le module puis" >&2
    echo "rebâtir l'image (./boilersuit asset enable <projet> mail-imap" >&2
    echo "--type module, puis build + restart) — voir INSTALL.md." >&2
    exit 1
fi

echo "EMAIL_CREDENTIALS présent, binaire imap-draft-mcp installé dans l'image"
exit 0
