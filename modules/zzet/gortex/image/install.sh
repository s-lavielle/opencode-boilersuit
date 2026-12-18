#!/bin/sh
# Installation du module zzet/gortex dans l'image Docker.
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
# Bornes le heap Go (graphe, cache SQLite) — pas les allocations CGO du
# parse tree-sitter, d'où les exclusions ci-dessous.
export GOMEMLIMIT="${GORTEX_MEMLIMIT:-2GiB}"
# Exclusions de sécurité (couche globale, ajout idempotent) : archives et
# fichiers de données ne sont pas du code indexable ; leur parse peut
# allouer des Go de mémoire à chaque reindex (et être retenté indéfiniment
# en cas d'échec). Les exclusions projet (ex. dumps SQL bruts) se gèrent
# avec `gortex config exclude add` à la racine du projet.
for p in '*.gz' '*.zip' '*.tar' '*.tgz' '*.7z' '*.rar' '*.dump' \
         '*.sqlite' '*.sqlite3' '*.db' '*.bak'; do
    gortex config exclude add --global "$p" >/dev/null 2>&1 || true
done
# Garde-fou taille : gortex n'a pas de limite de taille de fichier, or un
# fichier de données géant est parsé en entier (mémoire C, hors
# GOMEMLIMIT). Tout fichier au-delà du seuil est auto-exclu, chemin ancré
# à la racine du projet. Seuil ajustable via GORTEX_MAX_FILE_SIZE.
# Les exclusions sont poussées à chaud vers le daemon (retirées de l'index,
# ignorées par le watcher) : le ré-scan périodique capte donc les fichiers
# volumineux créés en cours de session.
MAX="${GORTEX_MAX_FILE_SIZE:-50M}"
scan_oversized() {
    find "$PWD" \( -type d \( -name .git -o -name vendor -o -name node_modules \) -prune \) \
         -o -type f -size +"$MAX" -print 2>/dev/null | head -100 | while IFS= read -r f; do
        gortex config exclude add --global "/${f#"$PWD"/}" >/dev/null 2>&1 || true
    done
}
scan_oversized
( while sleep 300; do scan_oversized; done ) >/dev/null 2>&1 &
gortex track "$PWD" >/dev/null 2>&1 || true
exec gortex mcp
EOF
chmod 755 /usr/local/bin/gortex-mcp-serve

gortex version
