#!/usr/bin/env bash
# Installer for theme-switcher: Cinnamon light/dark theme that follows sunrise/sunset.
# Safe to re-run. Installs per-user; no root needed unless deps are missing.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SRC="$SCRIPT_DIR/theme_switcher.py"

INSTALL_DIR="${INSTALL_DIR:-$HOME/.local/share/theme-switcher}"
AUTOSTART_DIR="$HOME/.config/autostart"
AUTOSTART_FILE="$AUTOSTART_DIR/theme-switcher.desktop"
TARGET="$INSTALL_DIR/theme_switcher.py"

say() { printf '\033[1;34m›\033[0m %s\n' "$*"; }
warn() { printf '\033[1;33m!\033[0m %s\n' "$*" >&2; }
die() { printf '\033[1;31m✗\033[0m %s\n' "$*" >&2; exit 1; }

[[ -f "$SRC" ]] || die "theme_switcher.py not found next to install.sh (looked in $SCRIPT_DIR)"

say "Checking dependencies"
MISSING_PKGS=()
command -v python3 >/dev/null || MISSING_PKGS+=(python3)
python3 -c "import gi; gi.require_version('Gtk','3.0'); from gi.repository import Gtk" 2>/dev/null \
  || MISSING_PKGS+=(python3-gi gir1.2-gtk-3.0)
python3 -c "import gi; gi.require_version('AppIndicator3','0.1'); from gi.repository import AppIndicator3" 2>/dev/null \
  || MISSING_PKGS+=(gir1.2-appindicator3-0.1)
python3 -c "import requests" 2>/dev/null || MISSING_PKGS+=(python3-requests)
command -v gsettings >/dev/null || MISSING_PKGS+=(libglib2.0-bin)

if (( ${#MISSING_PKGS[@]} )); then
  # de-duplicate
  mapfile -t MISSING_PKGS < <(printf '%s\n' "${MISSING_PKGS[@]}" | sort -u)
  warn "Missing: ${MISSING_PKGS[*]}"
  if command -v apt-get >/dev/null; then
    read -r -p "Install with sudo apt-get? [Y/n] " ans
    if [[ -z "$ans" || "$ans" =~ ^[Yy] ]]; then
      sudo apt-get update
      sudo apt-get install -y "${MISSING_PKGS[@]}"
    else
      die "Install the packages manually, then re-run."
    fi
  else
    die "apt-get not found — install these packages with your distro's package manager: ${MISSING_PKGS[*]}"
  fi
fi

say "Stopping any running instance"
pkill -f "theme_switcher\.py" 2>/dev/null || true

say "Removing legacy autostart entries"
rm -f "$AUTOSTART_DIR/Theme Switch.desktop" "$AUTOSTART_FILE"

say "Installing to $INSTALL_DIR"
mkdir -p "$INSTALL_DIR" "$AUTOSTART_DIR"
install -m 0755 "$SRC" "$TARGET"

say "Writing autostart entry"
cat > "$AUTOSTART_FILE" <<EOF
[Desktop Entry]
Type=Application
Name=Theme Switcher
Comment=Switches Cinnamon theme between light/dark based on sunrise/sunset
Exec=$TARGET
Icon=weather-clear
Terminal=false
X-GNOME-Autostart-enabled=true
X-GNOME-Autostart-Delay=10
EOF

say "Done. Installed to: $TARGET"
say "Config will be created at: \$HOME/.config/theme-switcher/"
echo
read -r -p "Start it now? [Y/n] " ans
if [[ -z "$ans" || "$ans" =~ ^[Yy] ]]; then
  nohup "$TARGET" >/dev/null 2>&1 &
  disown || true
  sleep 1
  if pgrep -f "theme_switcher\.py" >/dev/null; then
    say "Running. Look for the sun icon in the system tray."
  else
    warn "Did not start cleanly — check \$HOME/.config/theme-switcher/theme-switcher.log"
  fi
else
  say "It will auto-start on next login."
fi
