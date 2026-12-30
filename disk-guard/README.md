# disk-guard

Stops new qBittorrent downloads when `/srv/share` reaches 85% used, and starts
them again once it is below 83%. Seeding and existing files are never touched.

## How you know
- **qBittorrent WebUI**: stopped downloads get the tag `disk-guard-paused`.
- **Log**: `disk-guard.log` in this folder (one line per action).
- **Push (optional)**: set `NTFY_URL` in `disk-guard.conf` to get a phone or
  desktop notification through ntfy.

## Settings
Copy `disk-guard.conf.example` to `disk-guard.conf` and edit. `disk-guard.conf`
can hold a private ntfy URL, so keep it out of git.

## Install / remove
Runs every 10 minutes from the user crontab:

    */10 * * * * /home/kg/media-stack/disk-guard/disk-guard.sh

To turn it off, delete that line with `crontab -e`. If it had stopped any
downloads, start them in qBittorrent by filtering on the tag.
