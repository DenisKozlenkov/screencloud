#!/bin/bash
# Install the ScreenCloud Wayland hotkey/selection bridge (1.5.x / 1.6.x).
set -euo pipefail

REPO_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
CURRENT_LINK="$HOME/.local/opt/screencloud"
BIN_DIR="$HOME/.local/bin"
LIB_DIR="$HOME/.local/lib/screencloud"
DATA_HOME="${XDG_DATA_HOME:-$HOME/.local/share}"
STATE_HOME="${XDG_STATE_HOME:-$HOME/.local/state}"
APP_DIR="$DATA_HOME/applications"
STATE_DIR="$STATE_HOME/screencloud"
EXT_DIR="$DATA_HOME/gnome-shell/extensions/screencloud-pointer@kozlenkov"
EXT_UUID="screencloud-pointer@kozlenkov"
APPIMAGE="${1:-${SCREENCLOUD_APPIMAGE:-}}"

say() { printf '%s\n' "$*"; }
die() { printf 'Error: %s\n' "$*" >&2; exit 1; }

if [ -z "$APPIMAGE" ]; then
    candidates=()
    for candidate in \
        /opt/screencloud/ScreenCloud-v*-x86_64.AppImage \
        "$HOME"/ScreenCloud-v*-x86_64.AppImage \
        "$HOME"/Downloads/ScreenCloud-v*-x86_64.AppImage
    do
        if [ -f "$candidate" ]; then
            candidates+=("$candidate")
        fi
    done
    if [ "${#candidates[@]}" -gt 0 ]; then
        APPIMAGE="$(printf '%s\n' "${candidates[@]}" | sort -V | tail -n 1)"
    fi
fi

[ -n "$APPIMAGE" ] || die "ScreenCloud AppImage not found. Pass its path as the first argument."
[ -f "$APPIMAGE" ] || die "File not found: $APPIMAGE"
[ -x "$APPIMAGE" ] || die "File is not executable: $APPIMAGE (chmod +x it first)"

VERSION="${SCREENCLOUD_VERSION:-}"
if [ -z "$VERSION" ]; then
    VERSION="$(basename "$APPIMAGE" | sed -n 's/^ScreenCloud-v\([0-9][0-9.]*\)-.*/\1/p')"
fi
[ -n "$VERSION" ] || die "Cannot detect ScreenCloud version from filename: $APPIMAGE"
SC_DIR="${SCREENCLOUD_DIR:-$HOME/.local/opt/screencloud-$VERSION}"

missing=0
for cmd in python3 gsettings gdbus xclip notify-send; do
    if ! command -v "$cmd" >/dev/null 2>&1; then
        say "Missing command: $cmd"
        missing=1
    fi
done

if ! python3 - <<'PY' >/dev/null 2>&1
import gi
gi.require_version("Gio", "2.0")
from gi.repository import Gio
PY
then
    say "Missing Python GObject bindings (python3-gi / gir1.2-glib-2.0)."
    missing=1
fi

if ! gdbus introspect --session \
    --dest org.freedesktop.portal.Desktop \
    --object-path /org/freedesktop/portal/desktop >/dev/null 2>&1; then
    say "XDG desktop portal is not available. Install xdg-desktop-portal-gnome."
    missing=1
fi

if [ "$missing" -ne 0 ]; then
    say ""
    say "Install the required packages and run the installer again:"
    say "  sudo apt update"
    say "  sudo apt install python3-gi gir1.2-glib-2.0 xdg-desktop-portal-gnome xclip libnotify-bin libglib2.0-bin libxcb-cursor0 dconf-cli"
    exit 1
fi

BACKUP_DIR="$HOME/screencloud-backup-$(date +%Y%m%d-%H%M%S)"
mkdir -p "$BACKUP_DIR"
cp -a "$APPIMAGE" "$BACKUP_DIR/" 2>/dev/null || true
cp -a "$HOME/.config/screencloud/ScreenCloud.conf" "$BACKUP_DIR/" 2>/dev/null || true
dconf dump /org/gnome/settings-daemon/plugins/media-keys/ > "$BACKUP_DIR/dconf-media-keys.txt" 2>/dev/null || true
cat > "$BACKUP_DIR/README.txt" <<EOF
Резервная копия перед установкой ScreenCloud Wayland bridge.
Дата: $(date '+%Y-%m-%d %H:%M:%S')
AppImage: $APPIMAGE

Откат:
  ./uninstall.sh "$BACKUP_DIR"
или вручную:
  ~/.local/lib/screencloud/sync-hotkeys.py --remove
  cp "$BACKUP_DIR/ScreenCloud.conf" ~/.config/screencloud/ScreenCloud.conf
EOF

say "Backup: $BACKUP_DIR"

stop_screencloud() {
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
}

stop_screencloud
say "Extracting $APPIMAGE -> $SC_DIR"

mkdir -p "$(dirname "$SC_DIR")"
rm -rf "$SC_DIR"
TMP_DIR="$(mktemp -d "$HOME/.local/opt/.screencloud-extract.XXXXXX")"
(
    cd "$TMP_DIR"
    "$APPIMAGE" --appimage-extract >/dev/null
)
mv "$TMP_DIR/squashfs-root" "$SC_DIR"
rmdir "$TMP_DIR"

if [ -L "$CURRENT_LINK" ] || [ -e "$CURRENT_LINK" ]; then
    rm -rf "$CURRENT_LINK"
fi
ln -s "$SC_DIR" "$CURRENT_LINK"

install -d "$BIN_DIR" "$LIB_DIR" "$APP_DIR" "$STATE_DIR" "$EXT_DIR"
install -m 755 "$REPO_DIR/bin/screencloud" "$BIN_DIR/screencloud"
install -m 755 "$REPO_DIR/bin/screencloud-trigger" "$BIN_DIR/screencloud-trigger"
install -m 755 "$REPO_DIR/lib/area-portal.py" "$LIB_DIR/area-portal.py"
install -m 755 "$REPO_DIR/lib/sync-hotkeys.py" "$LIB_DIR/sync-hotkeys.py"
install -m 755 "$REPO_DIR/lib/warp-pointer.py" "$LIB_DIR/warp-pointer.py"
install -m 644 "$REPO_DIR/README.md" "$LIB_DIR/README.md"
install -m 644 "$REPO_DIR/gnome-shell-extension/$EXT_UUID/metadata.json" "$EXT_DIR/metadata.json"
install -m 644 "$REPO_DIR/gnome-shell-extension/$EXT_UUID/extension.js" "$EXT_DIR/extension.js"

# Make the extension acceptable on the GNOME Shell version that is actually
# running on this machine, even if the repo metadata does not list it yet.
SHELL_MAJOR="$(gnome-shell --version 2>/dev/null | awk '{print $3}' | cut -d. -f1)"
if [ -n "$SHELL_MAJOR" ]; then
    python3 - "$EXT_DIR/metadata.json" "$SHELL_MAJOR" <<'PY'
import json
import sys

path, version = sys.argv[1], sys.argv[2]
with open(path, encoding="utf-8") as handle:
    data = json.load(handle)
versions = data.get("shell-version", [])
if version not in versions:
    versions.append(version)
data["shell-version"] = versions
with open(path, "w", encoding="utf-8") as handle:
    json.dump(data, handle, ensure_ascii=False, indent=2)
    handle.write("\n")
PY
fi

# The pointer bridge extension has to be enabled in GNOME. It becomes active
# after one logout/login (GNOME scans new extension directories at startup).
python3 - "$EXT_UUID" <<'PY'
import ast
import subprocess
import sys

uuid = sys.argv[1]
schema, key = "org.gnome.shell", "enabled-extensions"
out = subprocess.check_output(["gsettings", "get", schema, key], text=True).strip()
try:
    values = list(ast.literal_eval(out))
except Exception:
    values = []
if uuid not in values:
    values.append(uuid)
    subprocess.run(["gsettings", "set", schema, key, repr(values)], check=True)
PY

# If the shell already knows this UUID (e.g. a reinstall after the first
# login), enable it immediately. For a brand-new extension the shell only
# discovers it on session start, so this may fail harmlessly.
gnome-extensions enable "$EXT_UUID" >/dev/null 2>&1 || true
sleep 1
BRIDGE_ACTIVE=0
if gdbus call --session \
    --dest org.kozlenkov.ScreenCloud \
    --object-path /org/kozlenkov/ScreenCloud \
    --method org.kozlenkov.ScreenCloud.GetPointer >/dev/null 2>&1; then
    BRIDGE_ACTIVE=1
fi

cat > "$APP_DIR/screencloud.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=ScreenCloud
GenericName=Screenshot sharing tool
Comment=Capture and share screenshots easily
Exec=$CURRENT_LINK/AppRun --disable-background-timer
Icon=$CURRENT_LINK/screencloud.png
Terminal=false
Categories=Graphics;
StartupNotify=false
EOF
chmod 644 "$APP_DIR/screencloud.desktop"

"$LIB_DIR/sync-hotkeys.py"

if [ "${SCREENCLOUD_NO_RESTART:-0}" != "1" ]; then
    say "Starting ScreenCloud from $SC_DIR"
    nohup setsid "$CURRENT_LINK/AppRun" --disable-background-timer >>"$STATE_DIR/screencloud.log" 2>&1 </dev/null &
    sleep 2
fi

say ""
say "Done. ScreenCloud $VERSION"
say "App:     $CURRENT_LINK -> $SC_DIR"
say "Backup:  $BACKUP_DIR"
say "Log:     $STATE_DIR/screencloud.log"
say "Hotkeys: see Settings -> Keyboard -> Custom Shortcuts"
say "Area:    Ctrl+1 always opens ScreenCloud's overlay with the editor."
if [ "$BRIDGE_ACTIVE" = "1" ]; then
    say "Pointer bridge: active (Ctrl+1 follows the real cursor monitor)."
else
    say "Pointer bridge: installed, but GNOME Shell has not loaded it yet."
    say "One-time step: log out and log back in once. After that Ctrl+1"
    say "follows the real cursor monitor and keeps the editor."
    if command -v notify-send >/dev/null 2>&1; then
        notify-send -a ScreenCloud "ScreenCloud" \
            "Log out and back in once to activate the pointer bridge" >/dev/null 2>&1 || true
    fi
fi
say ""
say "After changing hotkeys in ScreenCloud, run:"
say "  $LIB_DIR/sync-hotkeys.py"
