#!/usr/bin/env bash
# Démon d'ouverture d'URL côté hôte (relais tools/urlrelay.py).
#
# Pourquoi : seule une commande exécutée sur l'hôte peut lancer le
# navigateur de l'utilisateur — et les commandes tournent parfois dans un
# conteneur (mode container, image d'outillage sans navigateur). Ce démon,
# démarré par le lanceur `boilersuit start` sur l'hôte, lit la file
# d'ouverture et appelle `xdg-open`.
#
# Protocole par fichiers (conforme à tools/urlrelay.py) : <id>.url est une
# demande, <id>.done sa réponse (« ok » ou « ko <motif> »). Le client
# retire sa demande dans tous les cas.
#
# Usage : urlrelayd.sh <répertoire-de-la-file> <journal>
set -u

RELAY_DIR="${1:?usage: urlrelayd.sh <relay-dir> <log>}"
LOG="${2:-/dev/null}"

log() { printf '%s %s\n' "$(date -Is)" "$*" >> "$LOG"; }

log "démon d'ouverture démarré (pid $$, file $RELAY_DIR)"

while true; do
  for req in "$RELAY_DIR"/*.url; do
    # Aucune demande : le glob reste littéral, on passe.
    [ -e "$req" ] || continue
    # Déjà traitée (le client n'a pas encore retiré sa demande).
    done_file="${req%.url}.done"
    [ -e "$done_file" ] && continue

    url="$(cat "$req" 2>/dev/null || true)"
    if [ -z "$url" ]; then
      printf 'ko demande vide\n' > "$done_file"
      continue
    fi

    # `timeout` borne l'attente : certains xdg-open restent bloqués sur le
    # navigateur lancé. Code 124 (expiré, toujours vivant) = supposé lancé.
    timeout 5 xdg-open "$url" >/dev/null 2>&1
    code=$?
    if [ "$code" -eq 0 ] || [ "$code" -eq 124 ]; then
      printf 'ok\n' > "$done_file"
      log "ouverte : $url"
    else
      printf 'ko xdg-open code %s\n' "$code" > "$done_file"
      log "échec (code $code) : $url"
    fi
  done
  sleep 0.5
done
