#!/usr/bin/env bash
# Bundles the theme-switcher into a tarball for distribution.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
OUT="${1:-$SCRIPT_DIR/theme-switcher.tar.gz}"
STAGE="$(mktemp -d)"
trap 'rm -rf "$STAGE"' EXIT

DEST="$STAGE/theme-switcher"
mkdir -p "$DEST"

for f in theme_switcher.py install.sh uninstall.sh README.md; do
  [[ -f "$SCRIPT_DIR/$f" ]] || { echo "missing: $f" >&2; exit 1; }
  cp "$SCRIPT_DIR/$f" "$DEST/$f"
done

chmod 0755 "$DEST/theme_switcher.py" "$DEST/install.sh" "$DEST/uninstall.sh"

tar -czf "$OUT" -C "$STAGE" theme-switcher

printf '\033[1;32m✓\033[0m Wrote %s (%s)\n' "$OUT" "$(du -h "$OUT" | cut -f1)"
echo "Recipient runs:"
echo "  tar xzf $(basename "$OUT")"
echo "  cd theme-switcher"
echo "  ./install.sh"
