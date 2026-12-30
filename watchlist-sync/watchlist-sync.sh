#!/usr/bin/env bash
# Cron entry point for watchlist_sync.py (two-way Plex watchlist <-> Radarr sync).
# The lock makes sure only one run happens at a time, so a slow run is skipped
# rather than overlapped by the next one.
set -euo pipefail
DIR="$(cd "$(dirname "$0")" && pwd)"
exec flock -n "$DIR/.lock" python3 -I "$DIR/watchlist_sync.py"
