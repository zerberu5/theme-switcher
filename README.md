# Theme Switcher (Linux Mint / Cinnamon)

Auto-switches the Cinnamon desktop between **Mint-Y** (light) and **Mint-Y-Dark**
based on the sunrise / sunset times of a configurable city. Lives in the system
tray with a one-click manual toggle.

## What it does

- On boot: applies the correct theme for the current time of day.
- While running: schedules a flip at the next sunrise (→ light) or sunset (→ dark).
- Offline: falls back to the light theme; retries the network every minute.
- Manual override: one click in the tray toggles light/dark; the next scheduled
  flip re-aligns it.

City defaults to `Ingolstadt, Germany`. Change it from the tray menu
(`Change city…`) — it geocodes via OpenStreetMap Nominatim and fetches
sunrise/sunset from sunrise-sunset.org. No API keys, no accounts.

## Files

| Path | Purpose |
|---|---|
| `~/.local/share/theme-switcher/theme_switcher.py` | the daemon |
| `~/.config/autostart/theme-switcher.desktop` | runs it on login |
| `~/.config/theme-switcher/config.json` | `{ "city": "…" }` |
| `~/.config/theme-switcher/cache.json` | geocode + per-day sun times |
| `~/.config/theme-switcher/theme-switcher.log` | activity log |

## Install

```bash
./install.sh
```

The installer checks dependencies and offers `sudo apt-get install` if any are
missing (`python3-gi`, `gir1.2-appindicator3-0.1`, `python3-requests`). Then it
copies the daemon to `~/.local/share/theme-switcher/`, writes the autostart
entry, and offers to start it immediately.

Re-running `install.sh` is safe — it stops the running daemon, replaces the
files, and (optionally) starts it again.

Custom install path:

```bash
INSTALL_DIR=~/apps/theme-switcher ./install.sh
```

## Uninstall

```bash
./uninstall.sh
```

Stops the daemon, removes the binary and autostart entry, and asks before
deleting the config/cache/log directory.

## Share / migrate

```bash
./package.sh
```

Produces `theme-switcher.tar.gz` in the current directory. Send it to a
friend (or to future-you on a fresh install). They run:

```bash
tar xzf theme-switcher.tar.gz
cd theme-switcher
./install.sh
```

## Requirements

- Linux Mint with Cinnamon (other Cinnamon distros should work too — it only
  uses `gsettings` keys that ship with Cinnamon).
- Python 3.6+, GTK 3, AppIndicator3, `requests`.

## Tray menu

| Item | Action |
|---|---|
| Status line | Current mode + next sunrise + next sunset |
| `City: <name>` | Shows online/offline state |
| Toggle theme | Flip light/dark immediately |
| Change city… | Set a new city; clears the cache and re-fetches |
| Refresh now | Force a re-fetch |
| Quit | Stop the daemon (won't restart until next login) |
