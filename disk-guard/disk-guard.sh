#!/usr/bin/env bash
# disk-guard: stop new qBittorrent downloads when the media disk gets too full,
# and start them again once there is room. Seeding is not touched.
#
# Runs from cron (see README.md in this folder). Settings live in disk-guard.conf.
# How you know it acted:
#   - stopped downloads carry the tag "disk-guard-paused" in the qBittorrent WebUI
#   - every action is written to disk-guard.log next to this script
#   - optional phone/desktop push via ntfy if NTFY_URL is set in disk-guard.conf
set -euo pipefail

DIR="$(cd "$(dirname "$0")" && pwd)"
[ -f "$DIR/disk-guard.conf" ] && . "$DIR/disk-guard.conf"

MOUNT="${MOUNT:-/srv/share}"          # disk that holds downloads + library
STOP_AT="${STOP_AT:-85}"              # % used: stop downloading at or above this
RESUME_AT="${RESUME_AT:-83}"          # % used: resume below this (gap avoids flapping)
QBIT="${QBIT:-http://127.0.0.1:5080}" # qBittorrent WebUI (host access is auth-whitelisted)
NTFY_URL="${NTFY_URL:-}"              # optional, e.g. a private ntfy topic URL
TAG="disk-guard-paused"
LOG="$DIR/disk-guard.log"
STATE="$DIR/.state"

log()    { echo "$(date '+%F %T') $*" >> "$LOG"; }
notify() {
  log "$1"
  if [ -n "$NTFY_URL" ]; then
    curl -fsS -m 10 -H "Title: Media server disk" -d "$1" "$NTFY_URL" >/dev/null || log "ntfy send failed"
  fi
}
hashes() { # $1 = query string for torrents/info; prints hashes joined by |
  curl -fsS -m 20 "$QBIT/api/v2/torrents/info?$1" |
    python3 -I -c 'import json,sys; print("|".join(t["hash"] for t in json.load(sys.stdin)))'
}
count() { [ -z "$1" ] && echo 0 || tr '|' '\n' <<<"$1" | wc -l; }

used=$(df --output=pcent "$MOUNT" | tail -1 | tr -dc '0-9')
prev=$(cat "$STATE" 2>/dev/null || echo ok)

if [ "$used" -ge "$STOP_AT" ]; then
  [ "$prev" = full ] || notify "Disk ${used}% full (limit ${STOP_AT}%). New downloads are stopped until it drops below ${RESUME_AT}%."
  echo full > "$STATE"
  h=$(hashes "filter=downloading")
  if [ -n "$h" ]; then
    curl -fsS -m 20 -X POST --data-urlencode "hashes=$h" --data-urlencode "tags=$TAG" "$QBIT/api/v2/torrents/addTags"
    curl -fsS -m 20 -X POST --data-urlencode "hashes=$h" "$QBIT/api/v2/torrents/stop"
    notify "Disk ${used}% full: stopped $(count "$h") download(s), tagged '$TAG' in qBittorrent."
  fi
elif [ "$used" -lt "$RESUME_AT" ] && [ "$prev" = full ]; then
  h=$(hashes "tag=$TAG")
  if [ -n "$h" ]; then
    curl -fsS -m 20 -X POST --data-urlencode "hashes=$h" "$QBIT/api/v2/torrents/start"
    curl -fsS -m 20 -X POST --data-urlencode "hashes=$h" --data-urlencode "tags=$TAG" "$QBIT/api/v2/torrents/removeTags"
  fi
  notify "Disk back to ${used}%. Resumed $(count "$h") download(s)."
  echo ok > "$STATE"
fi
