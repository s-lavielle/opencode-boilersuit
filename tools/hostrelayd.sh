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
# Protocole par fichiers (conforme à tools/hostrelay.py) :
#   <id>.req  demande : ligne 1 « v1 », ligne 2 jeton, ligne 3 délai (s),
#             puis un argument par ligne (jamais de retour à la ligne
#             dans un argument — le client l'interdit) ;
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

if [ ! -r "$TOKEN_FILE" ]; then
  echo "jeton illisible : $TOKEN_FILE" >&2
  exit 1
fi
TOKEN="$(tr -d '[:space:]' < "$TOKEN_FILE")"
if [ -z "$TOKEN" ]; then
  echo "jeton vide : $TOKEN_FILE" >&2
  exit 1
fi

log "démon de relais démarré (pid $$, file $RELAY_DIR)"

while true; do
  for req in "$RELAY_DIR"/*.req; do
    # Aucune demande : le glob reste littéral, on passe.
    [ -e "$req" ] || continue
    # Déjà traitée (le client n'a pas encore retiré sa demande).
    done_file="${req%.req}.done"
    [ -e "$done_file" ] && continue

    mapfile -t lines < "$req"

    reply() { # $1 = statut (« ok » ou « ko … »), stdin = sortie de la commande
      local tmp="$done_file.tmp"
      { printf '%s\n' "$1"; cat; } > "$tmp"
      mv "$tmp" "$done_file"
    }

    # Protocole : v1 / jeton / délai / argv.
    if [ "${lines[0]:-}" != "v1" ]; then
      log "refusée (protocole) : $req"
      printf 'demande illisible\n' | reply "ko protocole"
      continue
    fi
    if [ "${lines[1]:-}" != "$TOKEN" ]; then
      log "refusée (jeton) : $req"
      printf 'jeton refusé\n' | reply "ko jeton"
      continue
    fi

    delay="${lines[2]:-}"
    if ! [[ "$delay" =~ ^[0-9]+$ ]] \
       || [ "$delay" -lt "$TIMEOUT_MIN" ] || [ "$delay" -gt "$TIMEOUT_MAX" ]; then
      delay="$TIMEOUT_DEFAULT"
    fi

    argv=("${lines[@]:3}")
    if [ "${#argv[@]}" -eq 0 ]; then
      log "refusée (sans commande) : $req"
      printf 'demande sans commande\n' | reply "ko argv"
      continue
    fi

    # `timeout` borne l'exécution ; stdin fermé : une commande qui attend
    # une entrée expire au lieu de bloquer le démon.
    log "exécution (${#argv[@]} args, délai ${delay}s) : ${argv[*]}"
    output="$(timeout "$delay" "${argv[@]}" 2>&1 </dev/null)"
    code=$?
    printf '%s' "$output" | head -c "$MAX_OUTPUT" | reply "$([ "$code" -eq 0 ] && echo ok || echo "ko $code")"
    log "fin (code $code) : ${argv[*]}"
  done
  sleep 0.5
done
