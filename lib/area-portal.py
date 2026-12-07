#!/usr/bin/env python3
"""Take an area screenshot through the XDG desktop portal.

ScreenCloud 1.5.3 chooses the screen for its own selection overlay from
QCursor::pos() inside an XWayland process. On a multi-monitor Wayland desktop
that position can be stale while the pointer is over a native Wayland window,
so the overlay sometimes opens on the wrong monitor.

The desktop portal runs inside the compositor, so its area picker always uses
the real pointer position and works across all monitors.
"""

from __future__ import annotations

import configparser
import os
import re
import shutil
import subprocess
import sys
import time
from urllib.parse import unquote, urlparse

import gi

gi.require_version("Gio", "2.0")
from gi.repository import Gio, GLib  # noqa: E402

PORTAL_BUS = "org.freedesktop.portal.Desktop"
PORTAL_PATH = "/org/freedesktop/portal/desktop"
PORTAL_IFACE = "org.freedesktop.portal.Screenshot"
REQUEST_IFACE = "org.freedesktop.portal.Request"
SCREENCLOUD_DIR = os.environ.get(
    "SCREENCLOUD_DIR", os.path.expanduser("~/.local/opt/screencloud-1.5.3")
)
SCREENCLOUD_BIN = os.path.join(SCREENCLOUD_DIR, "AppRun")
ICON = os.path.join(SCREENCLOUD_DIR, "screencloud.png")


def notify(summary: str, body: str) -> None:
    if shutil.which("notify-send"):
        subprocess.run(
            ["notify-send", "-a", "ScreenCloud", "-i", ICON, summary, body],
            check=False,
        )
    else:
        print(f"{summary}: {body}")


def read_config() -> configparser.RawConfigParser:
    config_home = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
    parser = configparser.RawConfigParser(strict=False)
    parser.optionxform = str
    try:
        parser.read(os.path.join(config_home, "screencloud", "ScreenCloud.conf"), encoding="utf-8")
    except OSError:
        pass
    return parser


def config_value(parser: configparser.RawConfigParser, section: str, key: str, default: str) -> str:
    if parser.has_section(section) and parser.has_option(section, key):
        return parser.get(section, key).strip()
    return default


def request_screenshot(interactive: bool = True) -> str | None:
    bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
    proxy = Gio.DBusProxy.new_sync(
        bus,
        Gio.DBusProxyFlags.NONE,
        None,
        PORTAL_BUS,
        PORTAL_PATH,
        PORTAL_IFACE,
        None,
    )

    unique = bus.get_unique_name() or ""
    token = f"screencloud_{os.getpid()}_{int(time.time() * 1000)}"
    sender = unique.lstrip(":").replace(".", "_")
    handle = f"{PORTAL_PATH}/request/{sender}/{token}"

    result: dict[str, object] = {}
    loop = GLib.MainLoop()

    def on_response(_conn, _sender, _path, _iface, _signal, params):
        response, values = params.unpack()
        result["response"] = response
        result["values"] = values
        loop.quit()

    subscription = bus.signal_subscribe(
        PORTAL_BUS,
        REQUEST_IFACE,
        "Response",
        handle,
        None,
        Gio.DBusSignalFlags.NONE,
        on_response,
    )

    options = {
        "handle_token": GLib.Variant("s", token),
        "interactive": GLib.Variant("b", interactive),
        "modal": GLib.Variant("b", True),
    }

    try:
        proxy.call_sync(
            "Screenshot",
            GLib.Variant("(sa{sv})", ("", options)),
            Gio.DBusCallFlags.NONE,
            -1,
            None,
        )
    except GLib.Error as error:
        bus.signal_unsubscribe(subscription)
        print(f"Portal Screenshot call failed: {error.message}", file=sys.stderr)
        return None

    if os.environ.get("SCREENCLOUD_PORTAL_DEBUG"):
        print(f"request handle: {handle}", file=sys.stderr, flush=True)

    def on_timeout():
        loop.quit()
        return False

    timeout_id = GLib.timeout_add_seconds(300, on_timeout)
    loop.run()
    GLib.source_remove(timeout_id)
    bus.signal_unsubscribe(subscription)

    if result.get("response") != 0:
        return None

    values = result.get("values") or {}
    uri = values.get("uri") if isinstance(values, dict) else None
    if not uri:
        print("Portal returned no screenshot URI", file=sys.stderr)
        return None

    parsed = urlparse(str(uri))
    if parsed.scheme != "file":
        print(f"Unexpected screenshot URI: {uri}", file=sys.stderr)
        return None
    return unquote(parsed.path)


def copy_image_to_clipboard(path: str) -> bool:
    if not shutil.which("xclip"):
        return False
    try:
        subprocess.Popen(
            ["xclip", "-selection", "clipboard", "-t", "image/png", "-i", path],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
        return True
    except OSError:
        return False


def main() -> int:
    interactive = "--non-interactive" not in sys.argv
    path = request_screenshot(interactive=interactive)
    if not path:
        return 1

    parser = read_config()
    show_save_dialog = config_value(parser, "main", "show-save-dialog", "true").lower() == "true"
    uploader = config_value(parser, "main", "current-uploader", "clipboard")

    copied = copy_image_to_clipboard(path)

    uploaded_url = ""
    if not show_save_dialog and uploader not in ("clipboard", "localfile"):
        try:
            proc = subprocess.run(
                [SCREENCLOUD_BIN, "-c", "-fl", path, "-s", uploader],
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                timeout=120,
                check=False,
            )
            match = re.search(r'URL:\s*"?([^"\n]+)"?', proc.stdout)
            if match:
                uploaded_url = match.group(1).strip()
        except (OSError, subprocess.TimeoutExpired):
            pass

    body = path
    if uploaded_url:
        body = f"{uploaded_url}\n{path}"
    elif copied:
        body = f"{path}\nСкопировано в буфер обмена"
    notify("Скриншот готов", body)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
