#!/usr/bin/python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""ppp-power-dark against stand-ins on private D-Bus buses. A "second" lasts 40 ms here."""
import os
import re
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
import unittest

import dbus
import dbusmock

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.realpath(__file__))
PROGRAM = os.path.join(HERE, "..", "libexec", "dark")
SEC = 0.04
FIREFOX = r"app-gnome-firefox\x2desr-100.scope"
CHAT = "app-gnome-sm.puri.Chatty-101.scope"
OSK = "app-gnome-sm.puri.OSK0-102.scope"
MGR = "org.freedesktop.login1.Manager"


class DarkTest(dbusmock.DBusTestCase):
    @classmethod
    def setUpClass(cls):
        cls.start_system_bus()
        cls.start_session_bus()
        cls.sys, cls.ses = cls.get_dbus(True), cls.get_dbus(False)

    def mock(self, name, path, iface, system):
        p = self.spawn_server(name, path, iface, system_bus=system, stdout=subprocess.DEVNULL)
        self.addCleanup(p.wait)
        self.addCleanup(p.terminate)
        return dbus.Interface((self.sys if system else self.ses).get_object(name, path), dbusmock.MOCK_IFACE)

    def setUp(self):
        self.root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.root)
        self.file("/dev/snd/pcmC0D0p", "")
        self.pcm("closed")
        self.file("/sys/class/net/wlan0/statistics/rx_bytes", "1000")
        self.file("/sys/class/net/wlan0/statistics/tx_bytes", "1000")
        self.file("/sys/block/mmcblk2/stat", "1 2 3 4 5 6 7 8")
        self.file("/etc/ppp-power.conf", 'SLEEP_DELAY=20\nFREEZE_DELAY=5\nDOZE_WINDOW=10\nFREEZE_APPS="firefox* *"\n')
        os.makedirs(self.root + "/run/ppp-power")
        os.makedirs(self.root + "/runtime")
        self.listen()

        s = self.systemd = self.mock("org.freedesktop.systemd1", "/org/freedesktop/systemd1",
                                     "org.freedesktop.systemd1.Manager", False)
        row = '("{}", "", "loaded", "active", "running", "", "/", dbus.UInt32(0), "", "/")'
        rows = ",".join(row.format(u.replace("\\", "\\\\")) for u in (FIREFOX, CHAT, OSK))
        s.AddMethods("org.freedesktop.systemd1.Manager", [
            ("ListUnitsByPatterns", "asas", "a(ssssssouso)", "ret = [%s]" % rows),
            ("FreezeUnit", "s", "", ""), ("ThawUnit", "s", "", "")])
        g = self.session = self.mock("org.gnome.SessionManager", "/org/gnome/SessionManager",
                                     "org.gnome.SessionManager", False)
        g.AddMethods("org.gnome.SessionManager", [
            ("IsInhibited", "u", "b", "ret = getattr(self, 'inh', False) or bool(getattr(self, 'own', 0))"),
            ("Inhibit", "susu", "u", "self.own = 7; ret = 7"), ("Uninhibit", "u", "", "self.own = 0"),
            ("Set", "b", "", "self.inh = bool(args[0])")])
        self.saver = self.mock("org.gnome.ScreenSaver", "/org/gnome/ScreenSaver", "org.gnome.ScreenSaver", False)
        self.saver.AddMethods("org.gnome.ScreenSaver", [
            ("GetActive", "", "b", "ret = getattr(self, 'active', False)"),
            ("Put", "b", "", "self.active = bool(args[0]); "
             "self.EmitSignal('org.gnome.ScreenSaver', 'ActiveChanged', 'b', [args[0]])")])
        self.login = self.mock("org.freedesktop.login1", "/org/freedesktop/login1", MGR, True)
        self.login.AddMethods(MGR, [("Suspend", "b", "", ""), ("ListSessions", "", "a(susso)",
                              'ret = [("4", dbus.UInt32(1000), "u", "", dbus.ObjectPath("/s/4"))]')])
        self.login.AddProperty(MGR, "BlockInhibited", "handle-power-key")
        self.login.AddObject("/s/4", "org.freedesktop.login1.Session", {"Remote": False, "State": "active"}, [])
        self.upower = self.mock("org.freedesktop.UPower", "/org/freedesktop/UPower", "org.freedesktop.UPower", True)
        self.upower.AddProperty("org.freedesktop.UPower", "OnBattery", True)
        self.nm = self.mock("org.freedesktop.NetworkManager", "/org/freedesktop/NetworkManager",
                            "org.freedesktop.NetworkManager", True)
        self.nm.AddMethod("org.freedesktop.NetworkManager", "GetDevices", "", "ao",
                          'ret = [dbus.ObjectPath("/d/lo"), dbus.ObjectPath("/d/wlan0")]')
        self.nm.AddObject("/d/lo", "org.freedesktop.NetworkManager.Device", {"X": 1}, [])
        self.nm.AddObject("/d/wlan0", "org.freedesktop.NetworkManager.Device.Wireless", {"Mode": dbus.UInt32(2)}, [])
        self.start()

    # helpers

    def file(self, p, text):
        os.makedirs(os.path.dirname(self.root + p), exist_ok=True)
        with open(self.root + p, "w") as f:
            f.write(text + "\n")

    def pcm(self, text):
        self.file("/proc/asound/card0/pcm0p/sub0/status", text)

    def touch_pcm(self):
        with open(self.root + "/dev/snd/pcmC0D0p", "w"):
            pass

    def listen(self):
        self.server = socket.socket(socket.AF_UNIX)
        self.server.bind(self.root + "/run/ppp-power/sock")
        self.server.listen(4)
        self.server.settimeout(5)
        self.addCleanup(self.server.close)

    def start(self):
        env = dict(os.environ, PPP_ROOT=self.root, PPP_SECOND_MS=str(int(SEC * 1000)),
                   XDG_RUNTIME_DIR=self.root + "/runtime")
        self.env = env
        self.log = open(self.root + "/log", "a+")
        self.addCleanup(self.log.close)
        self.p = subprocess.Popen([sys.executable, PROGRAM], env=env, stderr=self.log)
        self.addCleanup(self.p.wait)
        self.addCleanup(self.p.kill)
        self.client = self.server.accept()[0]
        self.addCleanup(self.client.close)
        self.client.settimeout(3)
        self.assertEqual(self.client.recv(100), b"lit\n")
        time.sleep(0.3)

    def dark(self, on=True):
        dbus.Interface(self.ses.get_object("org.gnome.ScreenSaver", "/org/gnome/ScreenSaver"),
                       "org.gnome.ScreenSaver").Put(on)

    def inhibit(self, on):
        dbus.Interface(self.ses.get_object("org.gnome.SessionManager", "/org/gnome/SessionManager"),
                       "org.gnome.SessionManager").Set(on)
        self.session.EmitSignal("org.gnome.SessionManager", "InhibitorRemoved", "o", [dbus.ObjectPath("/i")])

    def calls(self, mock, method):
        return [[str(a) for a in c[2]] for c in mock.GetCalls() if c[1] == method]

    def slept(self):
        return len(self.calls(self.login, "Suspend"))

    def secs(self, n):
        time.sleep(n * SEC)

    def until(self, check, seconds=80):
        end = time.monotonic() + seconds * SEC
        while time.monotonic() < end:
            if check():
                return
            time.sleep(0.02)
        self.log.seek(0)
        self.fail("did not happen; log:\n" + self.log.read())

    def frozen_file(self):
        return os.path.exists(self.root + "/runtime/ppp-power-frozen")

    # tests

    def test_sleeps_once_and_thaws(self):
        self.dark()
        self.until(lambda: self.calls(self.systemd, "FreezeUnit"))
        self.assertEqual(self.slept(), 0)
        self.until(self.slept)
        # "*" is on the list, but the keyboard is never paused
        self.assertEqual(sorted(c[0] for c in self.calls(self.systemd, "FreezeUnit")), sorted([FIREFOX, CHAT]))
        self.secs(60)
        self.assertEqual(self.slept(), 1, "asked twice")
        self.dark(False)
        self.until(lambda: len(self.calls(self.systemd, "ThawUnit")) == 2)
        self.assertFalse(self.frozen_file())

    def test_lit_before_delay(self):
        self.dark()
        self.secs(12)
        self.dark(False)
        self.secs(40)
        self.assertEqual(self.slept(), 0)
        self.assertFalse(self.frozen_file())

    def test_pressed_in_the_last_moment(self):
        self.saver.AddMethod("org.gnome.ScreenSaver", "GetActive", "", "b", "ret = False")
        self.dark()
        self.secs(40)
        self.assertEqual(self.slept(), 0)

    def test_charger_then_battery(self):
        self.upower.UpdateProperties("org.freedesktop.UPower", {"OnBattery": False})
        self.dark()
        self.secs(60)
        self.assertEqual(self.slept(), 0)
        self.upower.UpdateProperties("org.freedesktop.UPower", {"OnBattery": True})
        self.until(self.slept)

    def test_inhibitor(self):
        self.inhibit(True)
        self.dark()
        self.secs(60)
        self.assertEqual((self.slept(), self.calls(self.systemd, "FreezeUnit")), (0, []))
        self.assertEqual(self.calls(self.session, "Inhibit"), [], "no need for a second inhibitor")
        self.inhibit(False)
        self.until(self.slept)

    def test_logind_inhibitor(self):
        self.login.UpdateProperties(MGR, {"BlockInhibited": "shutdown:sleep"})
        self.dark()
        self.secs(60)
        self.assertEqual(self.slept(), 0)
        self.login.UpdateProperties(MGR, {"BlockInhibited": ""})
        self.until(self.slept)

    def test_sound(self):
        self.pcm("state: RUNNING\nowner_pid   : 1")
        self.dark()
        self.assertEqual(self.client.recv(100), b"dark-sound\n")
        self.secs(60)
        self.assertEqual((self.slept(), self.calls(self.systemd, "FreezeUnit")), (0, []))
        self.assertEqual(len(self.calls(self.session, "Inhibit")), 1)
        self.pcm("closed")
        self.touch_pcm()                        # what the kernel reports when a player lets go
        self.assertEqual(self.client.recv(100), b"dark\n")
        self.until(self.slept)
        self.assertEqual(self.calls(self.session, "Uninhibit"), [["7"]])

    def test_sound_starts_in_the_dark(self):
        self.dark()
        self.assertEqual(self.client.recv(100), b"dark\n")
        self.pcm("state: RUNNING")
        self.touch_pcm()
        self.assertEqual(self.client.recv(100), b"dark-sound\n")

    def test_ssh(self):
        obj = dbus.Interface(self.sys.get_object("org.freedesktop.login1", "/s/4"), dbusmock.MOCK_IFACE)
        obj.UpdateProperties("org.freedesktop.login1.Session", {"Remote": True})
        self.dark()
        self.secs(60)
        self.assertEqual(self.slept(), 0)
        obj.UpdateProperties("org.freedesktop.login1.Session", {"State": "closing"})
        self.login.EmitSignal(MGR, "SessionRemoved", "so", ["4", dbus.ObjectPath("/s/4")])
        self.until(self.slept)

    def test_hotspot(self):
        obj = dbus.Interface(self.sys.get_object("org.freedesktop.NetworkManager", "/d/wlan0"), dbusmock.MOCK_IFACE)
        obj.UpdateProperties("org.freedesktop.NetworkManager.Device.Wireless", {"Mode": dbus.UInt32(3)})
        self.dark()
        self.secs(60)
        self.assertEqual(self.slept(), 0)

    def test_call(self):
        mm = self.mock("org.freedesktop.ModemManager1", "/org/freedesktop/ModemManager1",
                       "org.freedesktop.DBus.ObjectManager", True)
        mm.AddMethod("org.freedesktop.DBus.ObjectManager", "GetManagedObjects", "", "a{oa{sa{sv}}}",
                     'ret = {dbus.ObjectPath("/m"): {"org.freedesktop.ModemManager1.Modem.Voice": '
                     '{"Calls": dbus.Array([dbus.ObjectPath("/c")], signature="o")}}}')
        mm.AddObject("/c", "org.freedesktop.ModemManager1.Call", {"State": 4}, [])
        self.dark()
        self.secs(60)
        self.assertEqual(self.slept(), 0)
        dbus.Interface(self.sys.get_object("org.freedesktop.ModemManager1", "/c"), dbusmock.MOCK_IFACE
                       ).UpdateProperties("org.freedesktop.ModemManager1.Call", {"State": 7})
        mm.EmitSignal("org.freedesktop.ModemManager1.Modem.Voice", "CallDeleted", "o", [dbus.ObjectPath("/c")])
        self.until(self.slept)

    def test_bluetooth_sound(self):
        bz = self.mock("org.bluez", "/", "org.freedesktop.DBus.ObjectManager", True)
        bz.AddMethod("org.freedesktop.DBus.ObjectManager", "GetManagedObjects", "", "a{oa{sa{sv}}}",
                     'ret = {dbus.ObjectPath("/t"): {"org.bluez.MediaTransport1": {"State": "active"}}}')
        self.dark()
        self.assertEqual(self.client.recv(100), b"dark-sound\n")
        self.secs(60)
        self.assertEqual(self.slept(), 0)

    def test_transfer(self):
        self.dark()
        for i in range(1, 16):                  # 40 MB in every 4 of our seconds
            self.file("/sys/class/net/wlan0/statistics/rx_bytes", str(i * 40000000))
            self.secs(4)
        self.assertEqual((self.slept(), self.calls(self.systemd, "FreezeUnit")), (0, []))
        self.until(self.slept, 160)             # it has ended

    def test_unsure_means_awake(self):
        self.upower.UpdateProperties("org.freedesktop.UPower", {"OnBattery": True})
        self.nm.AddMethod("org.freedesktop.NetworkManager", "GetDevices", "", "ao",
                          'raise dbus.exceptions.DBusException("x", name="org.freedesktop.DBus.Error.TimedOut")')
        self.dark()
        self.secs(50)
        self.assertEqual(self.slept(), 0)

    def test_timed_wake(self):
        self.dark()
        self.until(self.slept)
        self.file("/run/ppp-doze/quiet", "")
        self.login.EmitSignal(MGR, "PrepareForSleep", "b", [True])
        t = time.monotonic()
        self.login.EmitSignal(MGR, "PrepareForSleep", "b", [False])
        self.until(lambda: self.slept() == 2)
        self.assertLess((time.monotonic() - t) / SEC, 19, "used the long delay")
        self.assertEqual(len(self.calls(self.systemd, "FreezeUnit")), 2, "paused programs stay paused")

    def test_crash_and_stop(self):
        for sig in (signal.SIGKILL, signal.SIGTERM):
            self.dark(True)
            self.until(self.frozen_file)
            self.systemd.ClearCalls()
            self.p.send_signal(sig)
            self.p.wait(5)
            self.assertEqual(self.frozen_file(), sig == signal.SIGKILL)
            subprocess.run([sys.executable, PROGRAM, "--thaw"], env=self.env, check=True)   # ExecStopPost
            self.assertEqual(len(self.calls(self.systemd, "ThawUnit")), 2)
            self.assertFalse(self.frozen_file())
            self.dark(False)
            self.systemd.ClearCalls()
            if sig == signal.SIGKILL:
                self.start()

    def test_thaw_fails_first(self):
        self.dark()
        self.until(self.frozen_file)
        self.systemd.AddMethod("org.freedesktop.systemd1.Manager", "ThawUnit", "s", "",
                               'self.n = getattr(self, "n", 0) + 1\n'
                               'if self.n < 5: raise dbus.exceptions.DBusException("busy", name="org.x.Busy")')
        self.dark(False)
        self.until(lambda: not self.frozen_file())

    def test_shell_dies(self):
        self.dark()
        self.until(self.frozen_file)
        pid = self.ses.get_object("org.freedesktop.DBus", "/").GetConnectionUnixProcessID("org.gnome.ScreenSaver")
        os.kill(pid, signal.SIGKILL)
        self.until(lambda: not self.frozen_file())

    def test_heat_notice_and_lost_helper(self):
        note = self.mock("org.freedesktop.Notifications", "/org/freedesktop/Notifications",
                         "org.freedesktop.Notifications", False)
        note.AddMethods("org.freedesktop.Notifications", [("Notify", "susssasa{sv}i", "u", "ret = 5"),
                                                          ("CloseNotification", "u", "", "")])
        self.client.send(b"hot-charging\n")
        self.until(lambda: self.calls(note, "Notify"))
        self.client.send(b"cool\n")
        self.until(lambda: self.calls(note, "CloseNotification") == [["5"]])
        self.client.close()                     # the helper restarts
        self.client = self.server.accept()[0]
        self.assertEqual(self.client.recv(100), b"lit\n")

    def test_no_wakeups_in_the_dark(self):
        self.dark()
        self.until(self.slept)
        self.secs(30)

        def switches():
            with open(f"/proc/{self.p.pid}/status") as f:
                return int(re.search(r"\nvoluntary_ctxt_switches:\s*(\d+)", f.read())[1])
        before = switches()
        self.secs(75)                           # 3 s of real time
        self.assertEqual(switches(), before)


if __name__ == "__main__":
    unittest.main()
