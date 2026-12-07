#!/bin/bash
# Remove the ScreenCloud Wayland bridge.
set -euo pipefail

VERSION="1.5.3"
SC_DIR="${SCREENCLOUD_DIR:-$HOME/.local/opt/screencloud-$VERSION}"
BIN_DIR="$HOME/.local/bin"
LIB_DIR="$HOME/.local/lib/screencloud"
APP_DIR="$HOME/.local/share/applications"
STATE_DIR="$HOME/.local/state/screencloud"
BACKUP_DIR="${1:-}"

say() { printf '%s\n' "$*"; }

if [ -x "$LIB_DIR/sync-hotkeys.py" ]; then
    "$LIB_DIR/sync-hotkeys.py" --remove || true
fi

for pattern in \
    '^/opt/screencloud/.*\.AppImage' \
    '^/tmp/\.mount_Screen.*/usr/bin/screencloud' \
    "^$SC_DIR/usr/bin/screencloud"
do
    for pid in $(pgrep -f "$pattern" 2>/dev/null || true); do
        kill "$pid" 2>/dev/null || true
    done
done
sleep 1

rm -f "$BIN_DIR/screencloud" "$BIN_DIR/screencloud-trigger"
rm -rf "$LIB_DIR" "$SC_DIR" "$STATE_DIR"
rm -f "$APP_DIR/screencloud.desktop"

if [ -n "$BACKUP_DIR" ] && [ -f "$BACKUP_DIR/ScreenCloud.conf" ]; then
    mkdir -p "$HOME/.config/screencloud"
    cp -a "$BACKUP_DIR/ScreenCloud.conf" "$HOME/.config/screencloud/ScreenCloud.conf"
    say "Restored $HOME/.config/screencloud/ScreenCloud.conf"
fi

say "Removed ScreenCloud Wayland bridge."
say "The original ScreenCloud AppImage was not changed."
