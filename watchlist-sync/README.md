## watchlist-sync (cron)

- Installed in the user crontab:

      * * * * * /home/kg/media-stack/watchlist-sync/watchlist-sync.sh

  (Every minute. `MISSING_MINUTES` and `DELETED_GRACE_MINUTES` are
  time-based, so the safety delays stay the same whatever the interval.)

- `watchlist-sync.sh` runs `watchlist_sync.py` under a lock (`flock`), so runs
  never overlap.
- **Adding:** each run sends Radarr a per-list `ImportListSync` command. That
  skips Radarr's 6-hour minimum (tested on 7.0.3); the normal scheduled sync
  does not.
- **Removing:** a film tagged `plex-watchlist` that has been missing from the
  watchlist for **10 minutes** is removed:
  1. its queued or active download is cancelled;
  2. any torrent Radarr grabbed for it is deleted from qBittorrent, with its
     files;
  3. the Radarr movie is deleted with its files, and no exclusion is added, so
     adding it to the watchlist again works;
  4. Plex rescans Films.
- **Deleting in Plex:** use ⋯ → **Delete** on a film (owner account; the server
  setting "Allow media deletion" is on). Plex only deletes the files, so the
  script cleans up the rest. Once a Radarr film's file has been gone for
  **2 minutes**:
  1. the film is taken off the Plex watchlist, if it's there, so it isn't
     re-added;
  2. it is removed exactly as above, including torrents, so hardlinked space is
     really freed.

  The Films library deliberately scans all of `/data` (= `/srv/share`), so
  unfinished downloads show in Plex and can be watched while they download.
  Radarr's qBittorrent client is set to sequential order, first and last
  pieces first. This means Plex sometimes lists a film by its **download
  copy**, which is hardlinked to the library copy. When a torrent's video is
  deleted:
  - **The torrent belongs to a Radarr film, and Plex does NOT list the film's
    library copy:** the deleted item *was* the film in Plex, so the whole film
    is removed, as above. This decision is made when the deletion is first
    noticed, before a Plex rescan can show the library copy.
  - **Plex does list the library copy** (the deleted item was a duplicate,
    such as "Www UIndex Org …"), or the torrent isn't a Radarr film (a loose
    manual download): only the torrent is removed.
  - Unfinished downloads count once they are 2% done. For those, any remaining
    video file, however small, means "still there".

  Any film can be deleted this way, tagged or not.
  - Radarr's "Unmonitor deleted movies" is on, so it doesn't re-download during
    the 2 minutes.
  - TV shows aren't handled yet; Sonarr isn't covered by this.
- Safety rules:
  - The un-request path only touches films with the tag.
  - If the watchlist can't be fetched completely, or `/srv/share/movies` is
    missing or empty (disk not mounted), nothing is removed that run.
  - Only completed torrents are checked for missing files, so new or
    disk-guard-stopped downloads are safe.
  - At most 3 removals per run. If more are due, it logs a warning and removes
    nothing.
  - Right after a removal the list sync is skipped for that run, so the removed
    film can't be re-added from an out-of-date read.
- Log: `watchlist-sync/watchlist-sync.log`. State: `.missing.json`. Both are
  git-ignored.
- Settings are environment variables: `MISSING_MINUTES` (10),
  `DELETED_GRACE_MINUTES` (2), `MAX_DELETE` (3), and `DRY_RUN=1` (log what it
  would do, change nothing).
  `FAKE_EMPTY_WATCHLIST=1`, `FAKE_MISSING_TMDB=<id,...>` and
  `FAKE_GONE_HASHES=<hash,...>` are for testing only; use them with
  `DRY_RUN=1`.
- The Radarr API key and Plex token are read from the containers at run time,
  so they aren't stored in the repo.
- To turn it off, remove the line with `crontab -e`. Adding still works every
  6 hours through Radarr's own sync, but removal stops.
