#!/usr/bin/env bash
# Démon de relais de commandes côté hôte (client : tools/hostrelay.py).
#
# Pourquoi : seule une commande exécutée sur l'hôte bénéficie de son
# identité (clés SSH, agent, entrée passwd) — et les commandes tournent
# parfois dans un conteneur (mode container, image d'outillage où ssh
# refuse de démarrer faute d'entrée passwd pour l'uid). Ce démon,
# démarré par le lanceur `boilersuit start` sur l'hôte, exécute les argv
# reçus SANS shell, avec les droits de l'utilisateur : rien de plus.
#
# Confiance : la validation des alias et des paramètres est en amont,
# dans le serveur host-runner (élément de confiance). Le démon n'ajoute
# qu'un contrôle de canal : le jeton (fichier 0600 hors des montages des
# conteneurs de session). Toute demande sans jeton valide est refusée et
# journalisée — sans ce jeton, la file partagée deviendrait une porte
# d'exécution ouverte sur l'hôte.
#
# Deux règles de vie, apprises de l'incident de 2026-12 (refus « jeton »
# permanents de `git.push` et double exécution d'un même push) :
#   - UN SEUL DÉMON PAR FILE : verrou kernel (flock) sur la file. Un
#     contrôle de pid ne franchit ni les espaces de PID ni les montages ;
#     le verrou, si. Deux démons aux jetons divergents partageant la
#     file, le plus rapide refusait les demandes légitimes de l'autre ;
#   - RÉCLAMATION ATOMIQUE d'une demande (`mv` avant traitement) : une
#     demande n'est traitée par un seul démon, une seule fois. Sans cela,
#     deux démons exécutaient le même `git push` et couraient vers la
#     réponse `.done`.
# Le démon démarre aussi UNIQUEMENT sur l'hôte : dans un conteneur, il ne
# servirait à rien (identité SSH hors de portée) et briguerait la file
# avec un jeton qui n'est pas celui de l'hôte.
#
# Protocole par fichiers (conforme à tools/hostrelay.py) :
#   <id>.req  demande : ligne 1 « v1 », ligne 2 jeton, ligne 3 délai (s),
#             puis un argument par ligne (jamais de retour à la ligne
#             dans un argument — le client l'interdit) ;
#   <id>.run  demande réclamée par le démon en cours de traitement ;
#   <id>.done réponse : « ok » ou « ko <code> », puis la sortie bornée.
# Écritures atomiques (tmp puis rename) des deux côtés ; le client
# retire sa demande dans tous les cas.
#
# Usage : hostrelayd.sh <répertoire-de-la-file> <journal> <fichier-jeton>
set -u

RELAY_DIR="${1:?usage : hostrelayd.sh <relay-dir> <log> <token-file>}"
LOG="${2:-/dev/null}"
TOKEN_FILE="${3:?usage : hostrelayd.sh <relay-dir> <log> <token-file>}"

# Sortie rapportée, bornée : le canal rapporte à l'agent, ce n'est pas
# un puits de journalisation (le journal du démon garde la trace).
MAX_OUTPUT=32768
TIMEOUT_MIN=1
TIMEOUT_MAX=600
TIMEOUT_DEFAULT=120

log() { printf '%s %s\n' "$(date -Is)" "$*" >> "$LOG"; }

# Hôte seulement : dans un conteneur, le démon ne pourrait exécuter avec
# l'identité SSH de l'utilisateur et détiendrait un jeton qui n'est pas
# celui de l'hôte — la source de l'incident de 2026-12. Forçage expert
# et test : HOSTRELAY_FORCE=host|container remplace la détection (les
# tests du protocole tournent dans un conteneur).
detect_container() {
  case "${HOSTRELAY_FORCE:-}" in
    host) return 1 ;;
    container) return 0 ;;
  esac
  [ -e /.dockerenv ] && return 0
  [ -e /run/.containerenv ] && return 0
  grep -qE '(docker|containerd|kubepods|lxc)' /proc/1/cgroup 2>/dev/null && return 0
  return 1
}

if detect_container; then
  echo "hostrelayd : exécution dans un conteneur — le démon de relais sert l'identité de l'hôte et ne s'y démarre pas (boilersuit start depuis l'hôte)." >&2
  exit 1
fi

# Un seul démon par file : le verrou kernel franchit les espaces de PID
# et les montages bind (même système de fichiers), contrairement à un pid
# fichier. Déjà tenu : laisser le démon en place, ce n'est pas une erreur.
mkdir -p "$RELAY_DIR"
LOCK_FILE="$RELAY_DIR/.hostrelayd.lock"
exec 9>"$LOCK_FILE"
if ! flock -n 9; then
  echo "hostrelayd : la file $RELAY_DIR a déjà son démon (verrou tenu) — un seul démon par file." >&2
  exit 0
fi

# Le jeton se crée ici — côté hôte, 0600, une seule fois par machine —
# jamais depuis un conteneur : client et démon doivent partager le même.
if [ ! -s "$TOKEN_FILE" ]; then
  mkdir -p "$(dirname "$TOKEN_FILE")"
  if ! (umask 077; python3 -c 'import secrets; print(secrets.token_hex(32))' > "$TOKEN_FILE"); then
    echo "hostrelayd : jeton impossible à créer : $TOKEN_FILE" >&2
    exit 1
  fi
fi
if [ ! -r "$TOKEN_FILE" ]; then
  echo "jeton illisible : $TOKEN_FILE" >&2
  exit 1
fi
TOKEN="$(tr -d '[:space:]' < "$TOKEN_FILE")"
if [ -z "$TOKEN" ]; then
  echo "jeton vide : $TOKEN_FILE" >&2
  exit 1
fi

# Demandes réclamées par un démon précédent avorté : sans lui pour les
# terminer, le client attendrait une réponse qui ne viendra pas.
for stale in "$RELAY_DIR"/*.run; do
  [ -e "$stale" ] || continue
  log "demande avortée par un démon précédent, écartée : $stale"
  rm -f "$stale"
done

log "démon de relais démarré (pid $$, file $RELAY_DIR)"

# Traite une demande réclamée (fichier $1), répond dans $2.
treat() {
  local run_file="$1" done_file="$2"

  mapfile -t lines < "$run_file"

  reply() { # $1 = statut (« ok » ou « ko … »), stdin = sortie de la commande
    local tmp="$done_file.tmp"
    { printf '%s\n' "$1"; cat; } > "$tmp"
    mv "$tmp" "$done_file"
  }

  # Protocole : v1 / jeton / délai / argv.
  if [ "${lines[0]:-}" != "v1" ]; then
    log "refusée (protocole) : $run_file"
    printf 'demande illisible\n' | reply "ko protocole"
    return
  fi
  if [ "${lines[1]:-}" != "$TOKEN" ]; then
    log "refusée (jeton) : $run_file"
    printf 'jeton refusé\n' | reply "ko jeton"
    return
  fi

  local delay="${lines[2]:-}"
  if ! [[ "$delay" =~ ^[0-9]+$ ]] \
     || [ "$delay" -lt "$TIMEOUT_MIN" ] || [ "$delay" -gt "$TIMEOUT_MAX" ]; then
    delay="$TIMEOUT_DEFAULT"
  fi

  local argv=("${lines[@]:3}")
  if [ "${#argv[@]}" -eq 0 ]; then
    log "refusée (sans commande) : $run_file"
    printf 'demande sans commande\n' | reply "ko argv"
    return
  fi

  # `timeout` borne l'exécution ; stdin fermé : une commande qui attend
  # une entrée expire au lieu de bloquer le démon.
  local output code
  log "exécution (${#argv[@]} args, délai ${delay}s) : ${argv[*]}"
  output="$(timeout "$delay" "${argv[@]}" 2>&1 </dev/null)"
  code=$?
  printf '%s' "$output" | head -c "$MAX_OUTPUT" | reply "$([ "$code" -eq 0 ] && echo ok || echo "ko $code")"
  log "fin (code $code) : ${argv[*]}"
}

while true; do
  for req in "$RELAY_DIR"/*.req; do
    # Aucune demande : le glob reste littéral, on passe.
    [ -e "$req" ] || continue
    # Déjà traitée (le client n'a pas encore retiré sa demande).
    done_file="${req%.req}.done"
    [ -e "$done_file" ] && continue

    # Réclamation atomique : `mv` sur le même système de fichiers ne
    # réussit que pour un seul démon — une demande, un traitement.
    run_file="${req%.req}.run"
    mv "$req" "$run_file" 2>/dev/null || continue

    treat "$run_file" "$done_file"
    rm -f "$run_file"
  done
  sleep 0.5
done
