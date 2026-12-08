#!/bin/bash
# Remove the ScreenCloud Wayland bridge.
set -euo pipefail

CURRENT_LINK="$HOME/.local/opt/screencloud"
BIN_DIR="$HOME/.local/bin"
LIB_DIR="$HOME/.local/lib/screencloud"
DATA_HOME="${XDG_DATA_HOME:-$HOME/.local/share}"
STATE_HOME="${XDG_STATE_HOME:-$HOME/.local/state}"
APP_DIR="$DATA_HOME/applications"
STATE_DIR="$STATE_HOME/screencloud"
EXT_DIR="$DATA_HOME/gnome-shell/extensions/screencloud-pointer@kozlenkov"
EXT_UUID="screencloud-pointer@kozlenkov"
BACKUP_DIR="${1:-}"

say() { printf '%s\n' "$*"; }

if [ -x "$LIB_DIR/sync-hotkeys.py" ]; then
    "$LIB_DIR/sync-hotkeys.py" --remove || true
fi

for pattern in \
    '^/opt/screencloud/.*\.AppImage' \
    '^/tmp/\.mount_Screen.*/usr/(local/)?bin/screencloud' \
    "^$HOME/\.local/opt/screencloud(-[^/]+)?/usr/(local/)?bin/screencloud"
do
    for pid in $(pgrep -f "$pattern" 2>/dev/null || true); do
        kill "$pid" 2>/dev/null || true
    done
done
sleep 1

rm -f "$BIN_DIR/screencloud" "$BIN_DIR/screencloud-trigger"
rm -rf "$LIB_DIR" "$STATE_DIR" "$EXT_DIR"
rm -f "$APP_DIR/screencloud.desktop"
rm -f "$CURRENT_LINK"
rm -rf "$HOME/.local/opt"/screencloud-*

python3 - "$EXT_UUID" <<'PY'
import ast
import subprocess
import sys

uuid = sys.argv[1]
schema, key = "org.gnome.shell", "enabled-extensions"
out = subprocess.check_output(["gsettings", "get", schema, key], text=True).strip()
try:
    values = [value for value in ast.literal_eval(out) if value != uuid]
except Exception:
    values = []
subprocess.run(["gsettings", "set", schema, key, repr(values)], check=False)
PY

if [ -n "$BACKUP_DIR" ] && [ -f "$BACKUP_DIR/ScreenCloud.conf" ]; then
    mkdir -p "$HOME/.config/screencloud"
    cp -a "$BACKUP_DIR/ScreenCloud.conf" "$HOME/.config/screencloud/ScreenCloud.conf"
    say "Restored $HOME/.config/screencloud/ScreenCloud.conf"
fi

say "Removed ScreenCloud Wayland bridge."
say "The original ScreenCloud AppImage was not changed."
