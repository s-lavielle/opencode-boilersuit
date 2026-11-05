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
# Deux enseignements empiriques (v0.64.11) :
# - `gortex mcp` auto-démarre le daemon partagé et ignore --index/--watch
#   (dépréciés) ; le mode embarqué (repli sans daemon) exige l'autorisation
#   explicite ci-dessous, la config étant propre à chaque instance
#   (HOME = volume persistant).
# - le projet doit être enregistré dans le workspace gortex, sinon le MCP
#   répond "repository not tracked" : `gortex track` est idempotent et
#   supprime cette friction.
cat > /usr/local/bin/gortex-mcp-serve <<'EOF'
#!/bin/sh
set -e
mkdir -p "$HOME/.gortex"
if [ ! -f "$HOME/.gortex/config.yaml" ]; then
    printf 'mcp:\n  allow_embedded: true\n' > "$HOME/.gortex/config.yaml"
fi
# Plafond mémoire souple (Go) : le daemon auto-démarré hérite de
# l'environnement. Défaut 2GiB ; ajustable par projet via GORTEX_MEMLIMIT.
export GOMEMLIMIT="${GORTEX_MEMLIMIT:-2GiB}"
gortex track "$PWD" >/dev/null 2>&1 || true
exec gortex mcp
EOF
chmod 755 /usr/local/bin/gortex-mcp-serve

gortex version
