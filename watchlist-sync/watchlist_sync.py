#!/usr/bin/env python3
"""Plex <-> Radarr sync: request, un-request and delete films from inside Plex.

Add:     "+ Watchlist" in any Plex app -> Radarr's "Plex Watchlist" import list adds the
         film (HD-1080p, no Remux), tags it `plex-watchlist`, and searches for it.
         Radarr only refreshes import lists every 6 h, so each run sends a per-list
         ImportListSync command, which skips that limit.

Un-request: a `plex-watchlist`-tagged film that has been off the watchlist for
         MISSING_MINUTES is removed cleanly (see remove_movie). Untagged films are
         never touched by this path.

Delete in Plex: Plex's "Delete" removes only the files. When a Radarr film's file has
         been gone for DELETED_GRACE_MINUTES, the film is taken off the Plex
         watchlist (so it isn't re-added) and removed cleanly. A completed qBittorrent
         torrent whose files are gone (e.g. a loose film Radarr doesn't manage, deleted
         in Plex) is removed from qBittorrent.

remove_movie: cancel queued download, delete every torrent Radarr grabbed for the film
         (with files, so hardlinked space is really freed), delete the Radarr movie and
         files (no exclusion, so it can be requested again), then Plex rescans Films.

Safety:  nothing is removed if the watchlist can't be read completely, or if the media
         disk looks unmounted. At most MAX_DELETE removals per run; more means
         "something is wrong", so it logs a warning and removes nothing. Only completed
         torrents are checked for missing files. DRY_RUN=1 logs what it would do
         without changing anything.

Secrets: the Radarr API key and Plex token are read from the containers at run time
         and never written anywhere.
"""
import json, os, subprocess, sys, time, urllib.error, urllib.parse, urllib.request

DIR = os.path.dirname(os.path.abspath(__file__))
LIST_NAME = os.environ.get("LIST_NAME", "Plex Watchlist")
TAG = os.environ.get("TAG", "plex-watchlist")
MISSING_MINUTES = float(os.environ.get("MISSING_MINUTES", "10"))
DELETED_GRACE_MINUTES = float(os.environ.get("DELETED_GRACE_MINUTES", "2"))
MAX_DELETE = int(os.environ.get("MAX_DELETE", "3"))      # removals per run (rest wait 1 min)
MAX_MISSING = int(os.environ.get("MAX_MISSING", "10"))   # more missing files at once = fault, stop
DRY_RUN = os.environ.get("DRY_RUN", "0") == "1"
# testing only (use with DRY_RUN=1):
FAKE_EMPTY_WATCHLIST = os.environ.get("FAKE_EMPTY_WATCHLIST", "0") == "1"
FAKE_MISSING_TMDB = {int(x) for x in os.environ.get("FAKE_MISSING_TMDB", "").split(",") if x.strip()}
FAKE_GONE_HASHES = {x.strip().lower() for x in os.environ.get("FAKE_GONE_HASHES", "").split(",") if x.strip()}

RADARR = "http://127.0.0.1:7878/api/v3"
QBIT = "http://127.0.0.1:5080/api/v2"
PLEX = "http://127.0.0.1:32400"
DISCOVER = "https://discover.provider.plex.tv"
FILMS_SECTION = os.environ.get("FILMS_SECTION", "1")
HOST_MEDIA, CONTAINER_MEDIA = "/srv/share", "/downloads"   # same folder, host vs container view
STATE = os.path.join(DIR, ".missing.json")
LOG = os.path.join(DIR, "watchlist-sync.log")


def log(msg):
    line = f"{time.strftime('%F %T')} {'[dry-run] ' if DRY_RUN else ''}{msg}"
    with open(LOG, "a") as f:
        f.write(line + "\n")
    if sys.stdout.isatty():
        print(line)


def secret(cmd):
    return subprocess.run(cmd, capture_output=True, text=True, check=True).stdout.strip()


RADARR_KEY = secret(["docker", "exec", "radarr", "sh", "-c",
                     "grep -o '<ApiKey>[^<]*' /config/config.xml | cut -d'>' -f2"])
PLEX_TOKEN = secret(["docker", "exec", "plex", "sh", "-c",
                     "grep -o 'PlexOnlineToken=\"[^\"]*' "
                     "'/config/Library/Application Support/Plex Media Server/Preferences.xml' | cut -d'\"' -f2"])
DISCOVER_HEADERS = {"X-Plex-Token": PLEX_TOKEN, "Accept": "application/json",
                    "X-Plex-Client-Identifier": "media-stack-watchlist-sync", "X-Plex-Product": "media-stack"}


def http(method, url, headers=None, body=None, form=None, timeout=60):
    data = None
    headers = dict(headers or {})
    if body is not None:
        data = json.dumps(body).encode()
        headers["Content-Type"] = "application/json"
    elif form is not None:
        data = urllib.parse.urlencode(form).encode()
    req = urllib.request.Request(url, data=data, method=method, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        raw = r.read()
        return json.loads(raw) if raw and r.headers.get_content_type() == "application/json" else raw


def radarr(method, path, body=None):
    return http(method, RADARR + path, {"X-Api-Key": RADARR_KEY}, body=body)


def host_path(p):
    return HOST_MEDIA + p[len(CONTAINER_MEDIA):] if p.startswith(CONTAINER_MEDIA) else p


def media_mounted():
    movies = os.path.join(HOST_MEDIA, "movies")
    return os.path.isdir(movies) and len(os.listdir(movies)) > 0


VIDEO_EXT = (".mkv", ".mp4", ".avi", ".m4v", ".mov", ".ts", ".m2ts", ".wmv", ".webm")


def video_gone(content_path, complete=True):
    """True if a torrent's content has no video file left.

    Plex's Delete removes only the video file, so a torrent folder can remain with
    leftovers (.txt, .nfo, subtitles, samples). For a completed torrent, treat the
    content as deleted when no video file other than a small sample (< 200 MB)
    remains. For an unfinished one any video file counts, however small, because a
    partly downloaded film can legitimately be small on disk."""
    p = host_path(content_path)
    if not os.path.exists(p):
        return True
    if os.path.isfile(p):
        return False
    min_size = 200 * 2**20 if complete else 1
    for root, _, files in os.walk(p):
        for f in files:
            if f.lower().endswith(VIDEO_EXT) and os.path.getsize(os.path.join(root, f)) >= min_size:
                return False
    return True


def plex_film_paths():
    """Host paths of every file the Plex Films library currently lists."""
    mc = http("GET", f"{PLEX}/library/sections/{FILMS_SECTION}/all",
              {"X-Plex-Token": PLEX_TOKEN, "Accept": "application/json"})["MediaContainer"]
    return {"/srv/share" + p["file"][len("/data"):] if p["file"].startswith("/data") else p["file"]
            for m in mc.get("Metadata", []) for md in m.get("Media", []) for p in md.get("Part", [])}


def fetch_watchlist():
    """{tmdb_id: plex ratingKey} for every movie on the owner's watchlist; raises if incomplete."""
    if FAKE_EMPTY_WATCHLIST:
        return {}
    found, start, size = {}, 0, 100
    while True:
        q = urllib.parse.urlencode({"includeGuids": 1, "X-Plex-Container-Start": start, "X-Plex-Container-Size": size})
        mc = http("GET", f"{DISCOVER}/library/sections/watchlist/all?{q}", DISCOVER_HEADERS)["MediaContainer"]
        items = mc.get("Metadata", [])
        for m in items:
            if m.get("type") == "movie":
                for g in m.get("Guid", []):
                    if g["id"].startswith("tmdb://"):
                        found[int(g["id"][7:])] = m["ratingKey"]
        total = int(mc.get("totalSize", len(items)))
        start += len(items)
        if not items or start >= total:
            return found


def remove_from_watchlist(rating_key, title):
    log(f"  take off Plex watchlist: {title}")
    if not DRY_RUN:
        http("PUT", f"{DISCOVER}/actions/removeFromWatchlist?ratingKey={rating_key}", DISCOVER_HEADERS)


def trigger_list_sync():
    lists = [l for l in radarr("GET", "/importlist") if l["name"] == LIST_NAME and l["enabled"]]
    if lists and not DRY_RUN:
        radarr("POST", "/command", {"name": "ImportListSync", "definitionId": lists[0]["id"]})


def remove_movie(m):
    mid, title = m["id"], f'{m["title"]} ({m.get("year")})'
    for q in radarr("GET", f"/queue?movieIds={mid}&pageSize=50").get("records", []):
        log(f"  cancel queued download: {q.get('title')}")
        if not DRY_RUN:
            radarr("DELETE", f"/queue/{q['id']}?removeFromClient=true&blocklist=false&skipRedownload=true")
    hashes = {h["downloadId"].lower() for h in radarr("GET", f"/history/movie?movieId={mid}") if h.get("downloadId")}
    if hashes:
        present = [t["hash"] for t in http("GET", f"{QBIT}/torrents/info?hashes={'|'.join(hashes)}")]
        if present:
            log(f"  delete {len(present)} torrent(s) + files from qBittorrent")
            if not DRY_RUN:
                http("POST", f"{QBIT}/torrents/delete", form={"hashes": "|".join(present), "deleteFiles": "true"})
    log(f"  delete Radarr movie + files: {title}")
    if not DRY_RUN:
        radarr("DELETE", f"/movie/{mid}?deleteFiles=true&addImportExclusion=false")


def main():
    try:
        watchlist = fetch_watchlist()
    except (urllib.error.URLError, KeyError, ValueError, TimeoutError) as e:
        log(f"watchlist fetch failed ({e.__class__.__name__}): no removals this run")
        trigger_list_sync()
        return
    if not media_mounted():
        log(f"{HOST_MEDIA}/movies missing or empty (disk not mounted?): no removals this run")
        return

    state = {}
    if os.path.exists(STATE):
        with open(STATE) as f:
            state = json.load(f)
    now, new_state = time.time(), {}
    due_deleted, due_unrequested, due_torrents = [], [], []

    def track(key, label, grace_min, note):
        since = state.get(key, now)
        new_state[key] = since
        if since == now:
            log(f"{note}: {label}; removing after {grace_min:g} min")
        return now - since >= grace_min * 60

    movies = radarr("GET", "/movie")
    tag_id = next((t["id"] for t in radarr("GET", "/tag") if t["label"] == TAG), None)
    for m in movies:
        label = f"{m['title']} ({m.get('year')})"
        file_gone = m.get("hasFile") and (
            m["tmdbId"] in FAKE_MISSING_TMDB or not os.path.exists(host_path(m["movieFile"]["path"])))
        if file_gone:
            if track(f"deleted:{m['id']}", label, DELETED_GRACE_MINUTES, "file deleted (e.g. in Plex)"):
                due_deleted.append(m)
        elif tag_id in m.get("tags", []) and m["tmdbId"] not in watchlist:
            if track(f"unrequested:{m['tmdbId']}", label, MISSING_MINUTES, "not on watchlist any more"):
                due_unrequested.append(m)

    # Which Radarr film each torrent belongs to (from Radarr's grab history).
    by_id = {m["id"]: m for m in movies}
    torrent_film = {}
    for h in radarr("GET", "/history?pageSize=5000&sortKey=date&sortDirection=descending").get("records", []):
        if h.get("downloadId") and h.get("movieId") in by_id:
            torrent_film.setdefault(h["downloadId"].lower(), by_id[h["movieId"]])
    plex_paths = None   # fetched only if needed
    due_film_ids = {m["id"] for m in due_deleted}
    film_torrents = {}  # film id -> hashes of its deleted torrents (state cleared once removed)

    for t in http("GET", f"{QBIT}/torrents/info"):
        complete = t.get("progress", 0) >= 1
        # unfinished downloads count once they have some data (2%); before that a torrent
        # may legitimately have no file on disk yet
        if not (complete or t.get("progress", 0) >= 0.02) or not (t["hash"] in FAKE_GONE_HASHES or video_gone(t["content_path"], complete)):
            continue
        key, film = f"torrent:{t['hash']}", torrent_film.get(t["hash"].lower())
        if key not in state:
            # Decide now, before a Plex rescan can change what it lists: if Plex also shows the
            # film's library copy, the deleted item was a duplicate -> drop only the torrent;
            # otherwise the deleted item *was* the film in Plex -> remove the whole film.
            mode = "torrent"
            if film:
                plex_paths = plex_paths if plex_paths is not None else plex_film_paths()
                lib = host_path(film["movieFile"]["path"]) if film.get("hasFile") else None
                mode = "torrent" if lib and lib in plex_paths else "film"
        else:
            mode = state.get(f"mode:{t['hash']}", "torrent")
        new_state[f"mode:{t['hash']}"] = mode
        what = f"film {film['title']} ({film.get('year')})" if mode == "film" else "torrent only"
        if track(key, f"{t['name'][:60]} -> {what}", DELETED_GRACE_MINUTES, "torrent files deleted"):
            if mode == "film":
                if film["id"] not in due_film_ids:
                    due_deleted.append(film)
                    due_film_ids.add(film["id"])
                film_torrents.setdefault(film["id"], []).append(t["hash"])
            else:
                due_torrents.append(t)

    # Up to MAX_DELETE removals per run; anything beyond waits for the next run (1 min).
    # Emergency stops for patterns that look like a fault rather than a person:
    #  - more than MAX_MISSING files missing at once (bad mount, path mapping change)
    #  - more than MAX_DELETE watchlist removals at once (watchlist read glitch)
    missing_now = sum(1 for k in new_state if k.startswith(("deleted:", "torrent:")))
    if missing_now > MAX_MISSING:
        log(f"WARNING: {missing_now} films/torrents have missing files (limit {MAX_MISSING}); "
            f"not cleaning up deleted files. If intended, run once with MAX_MISSING={missing_now}.")
        due_deleted, due_torrents = [], []
    if len(due_unrequested) > MAX_DELETE:
        log(f"WARNING: {len(due_unrequested)} films off the watchlist at once (limit {MAX_DELETE}); "
            f"removing none of them. If intended, run once with MAX_DELETE={len(due_unrequested)}.")
        due_unrequested = []

    removed = 0
    for m in due_deleted:
        if removed >= MAX_DELETE:
            break
        log(f"removing {m['title']} ({m.get('year')}): deleted in Plex (library or download copy)")
        if m["tmdbId"] in watchlist:
            remove_from_watchlist(watchlist[m["tmdbId"]], m["title"])
        remove_movie(m)
        new_state.pop(f"deleted:{m['id']}", None)
        for h in film_torrents.get(m["id"], []):
            new_state.pop(f"torrent:{h}", None)
            new_state.pop(f"mode:{h}", None)
        removed += 1
    live = {t["hash"] for t in http("GET", f"{QBIT}/torrents/info")}
    for t in due_torrents:
        if removed >= MAX_DELETE:
            break
        new_state.pop(f"torrent:{t['hash']}", None)
        new_state.pop(f"mode:{t['hash']}", None)
        if t["hash"] in live:   # may already be gone with a movie above
            log(f"removing torrent whose files were deleted: {t['name'][:60]}")
            if not DRY_RUN:
                http("POST", f"{QBIT}/torrents/delete", form={"hashes": t["hash"], "deleteFiles": "true"})
            removed += 1
    for m in due_unrequested:
        if removed >= MAX_DELETE:
            break
        log(f"removing {m['title']} ({m.get('year')}): taken off the Plex watchlist")
        remove_movie(m)
        new_state.pop(f"unrequested:{m['tmdbId']}", None)
        removed += 1
    if removed:
        if not DRY_RUN:
            http("GET", f"{PLEX}/library/sections/{FILMS_SECTION}/refresh", {"X-Plex-Token": PLEX_TOKEN})
            log("Plex Films rescan requested")

    # Ask Radarr to pick up new watchlist films, except right after a removal: the film
    # just taken off the watchlist must not be re-added from a stale read. Next run does it.
    if not removed:
        trigger_list_sync()

    if not DRY_RUN:
        with open(STATE + ".tmp", "w") as f:
            json.dump(new_state, f)
        os.replace(STATE + ".tmp", STATE)


if __name__ == "__main__":
    main()
