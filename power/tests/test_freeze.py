#!/usr/bin/python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Pause and continue a real unit with the real user manager. Run as an ordinary user in a session."""
import importlib.machinery
import importlib.util
import os
import sys
import tempfile
import time

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.realpath(__file__))
os.environ["XDG_RUNTIME_DIR"] = tempfile.mkdtemp()          # only for the list of paused units
loader = importlib.machinery.SourceFileLoader("dark", HERE + "/../libexec/dark")
dark = importlib.util.module_from_spec(importlib.util.spec_from_loader("dark", loader))
loader.exec_module(dark)
Gio, GLib = dark.Gio, dark.GLib

NAMES = {
    r"app-gnome-firefox\x2desr-12.scope": "firefox-esr", "app-gnome-org.gnome.Epiphany-7.scope": "org.gnome.Epiphany",
    "app-firefox-7.scope": "firefox", "app-flatpak-org.mozilla.firefox-77.scope": "org.mozilla.firefox",
    "app-gnome-firefox@autostart.service": "firefox", r"app-gnome\x2dsession\x2dmanager.slice": None, "dbus.service": None,
}
for unit, app in NAMES.items():
    assert dark.app_id(unit) == app, (unit, dark.app_id(unit))
for unit in (r"app-gnome-at\x2dspi\x2ddbus\x2dbus-2682.scope", r"app-gnome-gnome\x2dkeyring\x2dsecrets-2665.scope",
             "app-gnome-sm.puri.OSK0-2786.scope", r"app-gnome-org.gnome.Evolution\x2dalarm\x2dnotify-2917.scope",
             "app-gnome-org.gnome.Calls-1.scope"):
    assert not dark.freezable(unit, ["*"]), unit
print("ok: names")

bus = Gio.bus_get_sync(Gio.BusType.SESSION)
UNIT = "app-ppptest-ppptest@1.service"
dark.call(bus, *dark.SYSTEMD, "StartTransientUnit", GLib.Variant("(ssa(sv)a(sa(sv)))", (UNIT, "replace", [
    ("ExecStart", GLib.Variant("a(sasb)", [("/bin/sh", ["sh", "-c", "while :; do :; done"], False)]))], [])))
try:
    time.sleep(1)
    obj = dark.call(bus, *dark.SYSTEMD, "GetUnit", GLib.Variant("(s)", (UNIT,)))[0]

    def state():
        return dark.get(bus, dark.SYSTEMD[0], obj, "org.freedesktop.systemd1.Unit", "FreezerState")

    def cpu():
        return dark.get(bus, dark.SYSTEMD[0], obj, "org.freedesktop.systemd1.Service", "CPUUsageNSec")

    def runs():
        a = cpu()
        time.sleep(0.5)
        return cpu() - a > 50e6
    assert state() == "running"
    for _ in range(5):
        dark.freeze(bus, ["ppptest"])
        assert state() == "frozen" and not runs(), state()
        assert dark.thaw(bus) and state() == "running" and runs(), state()
    print("ok: paused and continued 5 times")
    dark.freeze(bus, ["ppptest"])
    dark.thaw_by_hand(bus, UNIT)                            # what happens if systemd refuses
    assert runs()
    assert dark.thaw(bus) and state() == "running"
    print("ok: continued through the control group")
finally:
    dark.thaw(bus)
    dark.call(bus, *dark.SYSTEMD, "StopUnit", GLib.Variant("(ss)", (UNIT, "replace")))
