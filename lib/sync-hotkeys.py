#!/usr/bin/env python3
"""Synchronise ScreenCloud hotkeys with GNOME custom keyboard shortcuts.

ScreenCloud's built-in global hotkeys use XGrabKey (X11). On a Wayland session
they only fire in XWayland applications, so GNOME itself has to own the key
combinations. Each shortcut calls screencloud-trigger, which forwards the
action to the running ScreenCloud tray process over its local socket.

The script is idempotent: it replaces only the three ScreenCloud entries and
leaves all other custom shortcuts untouched.
"""

from __future__ import annotations

import ast
import configparser
import datetime as _dt
import json
import os
import re
import shutil
import subprocess
import sys

MEDIA_KEYS_SCHEMA = "org.gnome.settings-daemon.plugins.media-keys"
CUSTOM_SCHEMA = MEDIA_KEYS_SCHEMA + ".custom-keybinding"
BASE_PATH = "/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/"
TRIGGER = os.path.expanduser("~/.local/bin/screencloud-trigger")
STATE_DIR = os.path.join(
    os.environ.get("XDG_STATE_HOME", os.path.expanduser("~/.local/state")),
    "screencloud",
)

# key in ScreenCloud.conf -> (path suffix, GNOME name, trigger mode)
SHORTCUTS = [
    ("captureFullScreen", "screencloud-fullscreen", "ScreenCloud: Fullscreen", "fullscreen"),
    ("captureSelection", "screencloud-selection", "ScreenCloud: Selection", "area"),
    ("captureWindow", "screencloud-window", "ScreenCloud: Window", "window"),
]

DEFAULTS = {
    "captureFullScreen": "Shift+Alt+1",
    "captureSelection": "Shift+Alt+2",
    "captureWindow": "Shift+Alt+3",
}

MODIFIERS = {
    "ctrl": "<Control>",
    "control": "<Control>",
    "alt": "<Alt>",
    "shift": "<Shift>",
    "meta": "<Super>",
    "super": "<Super>",
    "win": "<Super>",
    "cmd": "<Super>",
    "command": "<Super>",
}

SPECIAL_KEYS = {
    "print": "Print",
    "prtsc": "Print",
    "space": "space",
    "tab": "Tab",
    "escape": "Escape",
    "esc": "Escape",
    "return": "Return",
    "enter": "Return",
    "backspace": "BackSpace",
    "delete": "Delete",
    "insert": "Insert",
    "home": "Home",
    "end": "End",
    "pageup": "Page_Up",
    "pagedown": "Page_Down",
    "up": "Up",
    "down": "Down",
    "left": "Left",
    "right": "Right",
}

# With Shift the X11/GTK keyval is the shifted symbol, not the digit. A custom
# shortcut for "<Shift><Alt>1" therefore never fires; it has to be
# "<Shift><Alt>exclam". This is why ScreenCloud's Shift+Alt+1/3 did nothing.
SHIFTED_DIGITS = {
    "1": "exclam",
    "2": "at",
    "3": "numbersign",
    "4": "dollar",
    "5": "percent",
    "6": "asciicircum",
    "7": "ampersand",
    "8": "asterisk",
    "9": "parenleft",
    "0": "parenright",
}

PUNCTUATION = {
    "+": "plus",
    "-": "minus",
    "=": "equal",
    ",": "comma",
    ".": "period",
    "/": "slash",
    ";": "semicolon",
    "'": "apostrophe",
    "[": "bracketleft",
    "]": "bracketright",
    "\\": "backslash",
    "`": "grave",
}

OURS_RE = re.compile(r"/screencloud-(?:fullscreen|selection|window)/?$")


def gsettings(*args: str) -> str:
    proc = subprocess.run(
        ["gsettings", *args],
        check=False,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    if proc.returncode != 0:
        raise RuntimeError(
            "gsettings " + " ".join(args) + " failed: " + proc.stderr.strip()
        )
    return proc.stdout.strip()


def parse_string_array(value: str) -> list[str]:
    value = value.strip()
    if value.startswith("@as "):
        value = value[4:].strip()
    if value in ("[]", "@as []", ""):
        return []
    try:
        parsed = ast.literal_eval(value)
        if isinstance(parsed, (list, tuple)):
            return [str(item) for item in parsed]
    except (SyntaxError, ValueError):
        pass
    return re.findall(r"'([^']*)'", value)


def read_config_hotkeys() -> dict[str, str]:
    config_home = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
    path = os.path.join(config_home, "screencloud", "ScreenCloud.conf")

    parser = configparser.RawConfigParser(strict=False)
    parser.optionxform = str  # keep camelCase keys
    try:
        parser.read(path, encoding="utf-8")
    except OSError:
        pass

    result: dict[str, str] = {}
    for key, default in DEFAULTS.items():
        value = default
        if parser.has_section("hotkeys") and parser.has_option("hotkeys", key):
            value = parser.get("hotkeys", key).strip()
        result[key] = value
    return result


def to_gtk_accelerator(sequence: str) -> str:
    sequence = sequence.strip()
    if not sequence:
        return ""

    # QKeySequence may contain alternatives separated by commas; ScreenCloud
    # uses a single combination, so the first one is enough.
    sequence = sequence.split(",", 1)[0].strip()
    parts = [part.strip() for part in sequence.split("+") if part.strip()]
    if not parts:
        return ""

    key = parts[-1]
    modifiers: list[str] = []
    for part in parts[:-1]:
        modifier = MODIFIERS.get(part.lower())
        if modifier and modifier not in modifiers:
            modifiers.append(modifier)

    lowered = key.lower()
    if lowered in SPECIAL_KEYS:
        key = SPECIAL_KEYS[lowered]
    elif re.fullmatch(r"f\d{1,2}", lowered):
        key = lowered.upper()
    elif len(key) == 1:
        if key.isalpha():
            key = key.lower()
        elif key in PUNCTUATION:
            key = PUNCTUATION[key]
        if "<Shift>" in modifiers and key in SHIFTED_DIGITS:
            key = SHIFTED_DIGITS[key]
    elif key in ("PageUp", "PageDown"):
        key = {"PageUp": "Page_Up", "PageDown": "Page_Down"}[key]

    return "".join(modifiers) + key


def read_current_array() -> list[str]:
    return parse_string_array(gsettings("get", MEDIA_KEYS_SCHEMA, "custom-keybindings"))


def read_custom_entry(path: str) -> dict[str, str]:
    schema = f"{CUSTOM_SCHEMA}:{path}"
    entry: dict[str, str] = {}
    for key in ("name", "command", "binding"):
        try:
            entry[key] = gsettings("get", schema, key)
        except RuntimeError:
            entry[key] = ""
    return entry


def save_backup(current: list[str]) -> str:
    os.makedirs(STATE_DIR, exist_ok=True)
    stamp = _dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    backup_path = os.path.join(STATE_DIR, f"hotkeys-backup-{stamp}.json")
    data = {
        "custom-keybindings": current,
        "entries": {path: read_custom_entry(path) for path in current},
    }
    with open(backup_path, "w", encoding="utf-8") as handle:
        json.dump(data, handle, indent=2, ensure_ascii=False)
        handle.write("\n")
    return backup_path


def existing_bindings(exclude_paths: set[str]) -> list[tuple[str, str, str]]:
    found: list[tuple[str, str, str]] = []
    for path in read_current_array():
        if path in exclude_paths:
            continue
        entry = read_custom_entry(path)
        found.append((path, entry.get("name", ""), entry.get("binding", "")))
    return found


def warn_about_conflicts(
    desired: list[tuple[str, str, str, str, str]],
) -> None:
    desired_bindings = {binding: name for _, _, binding, name, _ in desired if binding}
    if not desired_bindings:
        return

    for path, name, binding in existing_bindings(
        {path for _, path, _, _, _ in desired}
    ):
        if binding in desired_bindings:
            print(
                f"Warning: {desired_bindings[binding]} uses {binding}, "
                f"which is already assigned to '{name}' ({path}).",
                file=sys.stderr,
            )

    # Also warn about built-in GNOME shortcuts with the same combination.
    try:
        recursive = gsettings("list-recursively", MEDIA_KEYS_SCHEMA)
    except RuntimeError:
        return
    for line in recursive.splitlines():
        parts = line.split(None, 2)
        if len(parts) != 3:
            continue
        _, key, raw_value = parts
        if key == "custom-keybindings":
            continue
        try:
            value = ast.literal_eval(raw_value)
        except (SyntaxError, ValueError):
            value = raw_value.strip("'")
        if isinstance(value, str) and value in desired_bindings:
            print(
                f"Warning: {desired_bindings[value]} uses {value}, "
                f"which is already used by GNOME setting '{key}'.",
                file=sys.stderr,
            )


def remove_ours() -> int:
    current = read_current_array()
    known = {
        f"{BASE_PATH}screencloud-fullscreen/",
        f"{BASE_PATH}screencloud-selection/",
        f"{BASE_PATH}screencloud-window/",
    }
    ours = [path for path in current if OURS_RE.search(path) or path in known]
    kept = [path for path in current if path not in ours]
    backup_path = save_backup(current)
    gsettings("set", MEDIA_KEYS_SCHEMA, "custom-keybindings", repr(kept))
    for path in ours:
        try:
            gsettings("reset-recursively", f"{CUSTOM_SCHEMA}:{path}")
        except RuntimeError:
            pass
    print(f"Backup before removal: {backup_path}")
    print(f"Removed {len(ours)} ScreenCloud shortcut(s).")
    return 0


def main() -> int:
    if shutil.which("gsettings") is None:
        print("gsettings not found; this fix requires a GNOME session.", file=sys.stderr)
        return 1

    if "--remove" in sys.argv:
        return remove_ours()

    hotkeys = read_config_hotkeys()
    desired: list[tuple[str, str, str, str, str]] = []
    for config_key, suffix, name, mode in SHORTCUTS:
        binding = to_gtk_accelerator(hotkeys.get(config_key, ""))
        path = f"{BASE_PATH}{suffix}/"
        desired.append((config_key, path, binding, name, mode))

    desired_paths = {path for _, path, _, _, _ in desired}
    current = read_current_array()
    backup_path = save_backup(current)

    kept = [path for path in current if not OURS_RE.search(path) and path not in desired_paths]
    wanted = [path for _, path, binding, _, _ in desired if binding]
    new_array = kept + wanted

    gsettings("set", MEDIA_KEYS_SCHEMA, "custom-keybindings", repr(new_array))
    for _, path, binding, name, mode in desired:
        if not binding:
            continue
        schema = f"{CUSTOM_SCHEMA}:{path}"
        command = f"{TRIGGER} {mode}"
        gsettings("set", schema, "name", name)
        gsettings("set", schema, "command", command)
        gsettings("set", schema, "binding", binding)

    print(f"Backup of previous GNOME shortcuts: {backup_path}")
    for config_key, path, binding, name, _ in desired:
        source = hotkeys.get(config_key, "")
        if binding:
            print(f"{name}: {binding}  (from ScreenCloud '{source}')")
            if re.fullmatch(r"<(?:Control|Alt|Shift|Super)>.", binding):
                print(
                    f"Warning: {name} uses {binding} as a global shortcut. "
                    "It will intercept this key combination in every application.",
                    file=sys.stderr,
                )
        else:
            print(f"{name}: disabled (ScreenCloud hotkey is empty)")

    warn_about_conflicts(desired)
    print("Done. Press the ScreenCloud hotkeys to test them.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
