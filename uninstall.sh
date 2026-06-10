#!/usr/bin/env bash
# Uninstaller for theme-switcher. Removes binary + autostart. Asks before deleting user data.
set -euo pipefail

INSTALL_DIR="${INSTALL_DIR:-$HOME/.local/share/theme-switcher}"
AUTOSTART_FILE="$HOME/.config/autostart/theme-switcher.desktop"
DATA_DIR="$HOME/.config/theme-switcher"

say() { printf '\033[1;34m›\033[0m %s\n' "$*"; }

say "Stopping daemon"
pkill -f "theme_switcher\.py" 2>/dev/null || true

say "Removing autostart entry"
rm -f "$AUTOSTART_FILE" "$HOME/.config/autostart/Theme Switch.desktop"

say "Removing $INSTALL_DIR"
rm -rf "$INSTALL_DIR"

if [[ -d "$DATA_DIR" ]]; then
  read -r -p "Also delete config/cache/log at $DATA_DIR? [y/N] " ans
  if [[ "$ans" =~ ^[Yy] ]]; then
    rm -rf "$DATA_DIR"
    say "Removed $DATA_DIR"
  else
    say "Kept $DATA_DIR"
  fi
fi

say "Restoring light theme as a sane default"
gsettings set org.cinnamon.desktop.interface icon-theme 'Mint-Y' 2>/dev/null || true
gsettings set org.cinnamon.theme name 'Mint-Y' 2>/dev/null || true
gsettings set org.cinnamon.desktop.interface gtk-theme 'Mint-Y' 2>/dev/null || true

say "Done."
