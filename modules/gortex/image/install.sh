#!/bin/sh
# Installation du module gortex dans l'image Docker.
#
# Exécuté en root pendant le build (voir Dockerfile), uniquement si le
# module figure dans l'ensemble des modules actifs (ARG MODULES).
set -e

# Version épinglée : la mettre à jour est une décision explicite,
# jamais "latest".
GORTEX_VERSION="0.64.11"
BASE_URL="https://github.com/zzet/gortex/releases/download/v${GORTEX_VERSION}"

cd /tmp
curl -fsSLO "${BASE_URL}/gortex_linux_amd64.tar.gz"
curl -fsSLO "${BASE_URL}/checksums.txt"

# Vérification SHA256 de l'archive (release également signée Sigstore).
grep 'gortex_linux_amd64.tar.gz$' checksums.txt | sha256sum -c -

tar -xzf gortex_linux_amd64.tar.gz gortex
install -m 0755 gortex /usr/local/bin/gortex
rm -rf /tmp/gortex /tmp/gortex_linux_amd64.tar.gz /tmp/checksums.txt

# Wrapper de lancement du MCP.
#
# `gortex mcp` attend un daemon partagé par défaut ; le mode embarqué
# (pas de cycle de vie de daemon à gérer dans le conteneur) exige une
# autorisation explicite dans la config utilisateur — écrite ici, l'HOME
# étant propre à chaque instance (volume persistant).
cat > /usr/local/bin/gortex-mcp-serve <<'EOF'
#!/bin/sh
set -e
mkdir -p "$HOME/.gortex"
if [ ! -f "$HOME/.gortex/config.yaml" ]; then
    printf 'mcp:\n  allow_embedded: true\n' > "$HOME/.gortex/config.yaml"
fi
exec gortex mcp --watch --index "$PWD"
EOF
chmod 755 /usr/local/bin/gortex-mcp-serve

gortex version
