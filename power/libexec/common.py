# SPDX-License-Identifier: GPL-3.0-or-later
"""What the two ppp-power services share: settings, paths, timers."""
import os
import shlex
import sys

from gi.repository import Gio, GLib

ROOT = os.environ.get("PPP_ROOT", "")                   # tests: a false / tree
SECOND = int(os.environ.get("PPP_SECOND_MS", "1000"))   # tests: a shorter second
DEFAULTS = {
    "DARK_SLEEP": "on", "SLEEP_DELAY": "60", "FREEZE": "on", "FREEZE_DELAY": "15", "FREEZE_APPS": "",
    "TRANSFER_NET_KBPS": "20", "TRANSFER_DISK_KBPS": "500",
    "SAVER": "on", "SAVER_CPU_KHZ": "1008000", "SAVER_GPU_HZ": "400000000",
    "GPU_POLL": "on", "GPU_POLL_MS": "20", "VOLUME_KEYS": "on", "HEAT": "on", "HEAT_INPUT_UA": "1000000",
    "DOZE_WINDOW": "25",
}


def log(*args):
    print(*args, file=sys.stderr, flush=True)


def path(p):
    return ROOT + p


def read(p, default=None):
    try:
        with open(p) as f:
            return f.read().strip()
    except (OSError, UnicodeDecodeError):
        return default


class Config:
    def __init__(self):
        self.values = dict(DEFAULTS)
        for line in (read(path("/etc/ppp-power.conf")) or "").splitlines():
            key, eq, value = line.strip().partition("=")
            if not eq or key.startswith("#"):
                continue
            try:
                self.values[key.strip()] = " ".join(shlex.split(value, comments=True))
            except ValueError:
                log(f"ppp-power.conf: cannot read this line, default used: {line}")

    def on(self, key):
        return self.values[key].lower() in ("on", "yes", "true", "1")

    def number(self, key, low, high):
        try:
            value = int(self.values[key])
        except ValueError:
            log(f"ppp-power.conf: {key} is not a number, default used")
            value = int(DEFAULTS[key])
        return min(max(value, low), high)


def after(seconds, func):
    """One call of func after some seconds; coarse on purpose, so that wake-ups fall together."""
    def once():
        func()
        return False
    if SECOND == 1000:
        return GLib.timeout_add_seconds(seconds, once)
    return GLib.timeout_add(seconds * SECOND, once)


ABSENT = ("org.freedesktop.DBus.Error.ServiceUnknown", "org.freedesktop.DBus.Error.NameHasNoOwner")


def absent(error):
    """True if the error only says that the other program is not running."""
    return Gio.DBusError.get_remote_error(error) in ABSENT


def call(bus, name, obj, iface, method, args=None, timeout=3000):
    """A D-Bus call that never starts the other program."""
    return bus.call_sync(name, obj, iface, method, args, None,
                         Gio.DBusCallFlags.NO_AUTO_START, timeout, None).unpack()


def get(bus, name, obj, iface, prop):
    return call(bus, name, obj, "org.freedesktop.DBus.Properties", "Get", GLib.Variant("(ss)", (iface, prop)))[0]
