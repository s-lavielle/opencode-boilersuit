#!/bin/sh
# Vérifications spécifiques du module florianbuetow/imap-mini-mcp.
#
# Contrat : exécuté dans le conteneur OpenCode par `boilersuit diagnose`
# (sh -s, entrée standard) ; l'environnement du service est disponible,
# dont IMAP_HOST / IMAP_USER / IMAP_PASS injectés par le fragment compose.
set -u

manquantes=""
for v in IMAP_HOST IMAP_USER IMAP_PASS; do
    eval "val=\${$v:-}"
    [ -n "$val" ] || manquantes="$manquantes $v"
done

if [ -n "$manquantes" ]; then
    echo "PROBLEME variable(s) IMAP absente(s) du conteneur :$manquantes" >&2
    echo "Renseignez vos identifiants IMAP dans ~/.config/opencode/florianbuetow.mailmini-mcp.env :" >&2
    echo "  IMAP_HOST=mail.exemple.fr" >&2
    echo "  IMAP_USER=adresse@exemple.fr" >&2
    echo "  IMAP_PASS=mot-de-passe-ou-mot-de-passe-d-application" >&2
    exit 1
fi

if [ ! -f /opt/mailmini/dist/index.js ]; then
    echo "PROBLEME imap-mini-mcp absent de l'image" >&2
    echo "Le module n'etait pas actif au build : activer le module puis" >&2
    echo "rebâtir l'image (./boilersuit asset enable <projet> mail-mini" >&2
    echo "--type module, puis build + restart) — voir INSTALL.md." >&2
    exit 1
fi

echo "IMAP_HOST/IMAP_USER/IMAP_PASS présents, imap-mini-mcp installé dans l'image"
exit 0
