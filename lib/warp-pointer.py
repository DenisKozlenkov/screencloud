#!/usr/bin/env python3
"""Move the XWayland pointer to the real Wayland pointer position.

ScreenCloud 1.5.3 reads QCursor::pos() inside its XWayland process. While the
physical pointer is over a native Wayland window, that X11 position can be
stale. A tiny GNOME Shell extension exposes the real position via D-Bus; this
helper warps the X pointer to it just before ScreenCloud opens its selection
overlay.

If the extension is not loaded, the helper exits 1 and the caller can fall
back to the native XDG portal picker.
"""

from __future__ import annotations

import ctypes
import re
import subprocess
import sys

BUS_NAME = "org.kozlenkov.ScreenCloud"
OBJECT_PATH = "/org/kozlenkov/ScreenCloud"
IFACE = "org.kozlenkov.ScreenCloud"


def get_pointer() -> tuple[int, int] | None:
    try:
        out = subprocess.run(
            [
                "gdbus",
                "call",
                "--session",
                "--dest",
                BUS_NAME,
                "--object-path",
                OBJECT_PATH,
                "--method",
                f"{IFACE}.GetPointer",
            ],
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=2,
            check=False,
        ).stdout
    except (OSError, subprocess.TimeoutExpired):
        return None
    match = re.search(r"\(\s*(-?\d+)\s*,\s*(-?\d+)\s*\)", out)
    if not match:
        return None
    return int(match.group(1)), int(match.group(2))


def warp(x: int, y: int) -> bool:
    try:
        x11 = ctypes.CDLL("libX11.so.6")
    except OSError:
        return False

    x11.XOpenDisplay.restype = ctypes.c_void_p
    x11.XDefaultRootWindow.restype = ctypes.c_ulong
    x11.XDefaultRootWindow.argtypes = [ctypes.c_void_p]
    x11.XWarpPointer.argtypes = [
        ctypes.c_void_p,
        ctypes.c_ulong,
        ctypes.c_ulong,
        ctypes.c_int,
        ctypes.c_int,
        ctypes.c_uint,
        ctypes.c_uint,
        ctypes.c_int,
        ctypes.c_int,
    ]

    display = x11.XOpenDisplay(None)
    if not display:
        return False
    root = x11.XDefaultRootWindow(display)
    x11.XWarpPointer(display, 0, root, 0, 0, 0, 0, x, y)
    x11.XFlush(display)
    x11.XCloseDisplay(display)
    return True


def main() -> int:
    pointer = get_pointer()
    if pointer is None:
        return 1
    if "--check" in sys.argv:
        return 0
    return 0 if warp(*pointer) else 1


if __name__ == "__main__":
    raise SystemExit(main())
