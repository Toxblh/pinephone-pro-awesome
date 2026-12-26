#!/usr/bin/python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The root helper against a false /sys and stand-ins on a private system bus. A "second" lasts 10 ms."""
import json
import os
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
PROGRAM = os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "libexec", "helper")
PPD = "org.freedesktop.UPower.PowerProfiles"
CPU = "/sys/devices/system/cpu/cpufreq/policy4/"
GPU = "/sys/class/devfreq/ff9a0000.gpu/"
KEYS = "/sys/class/input/input4/inhibited"
TEMP = "/sys/class/thermal/thermal_zone0/temp"
LIMIT = "/sys/class/power_supply/rk818-usb/input_current_limit"
SOURCE = "/sys/class/power_supply/tcpm-source-psy-4-0022/"
FILES = {
    CPU + "scaling_max_freq": 1500000, CPU + "cpuinfo_max_freq": 1500000,
    GPU + "max_freq": 600000000, GPU + "polling_interval": 50,
    GPU + "available_frequencies": "200000000 297000000 400000000 500000000 600000000",
    "/sys/class/input/input0/name": "gpio-keys", "/sys/class/input/input0/inhibited": 0,
    "/sys/class/input/input0/capabilities/key": "10000000000000 0",
    "/sys/class/input/input4/name": "adc-keys", KEYS: 0,
    "/sys/class/input/input4/capabilities/key": "c000000000000 0",
    "/sys/class/thermal/thermal_zone0/type": "cpu-thermal", TEMP: 45000,
    "/sys/class/thermal/cooling_device0/type": "devfreq-ff9a0000.gpu", "/sys/class/thermal/cooling_device0/cur_state": 0,
    "/sys/class/thermal/cooling_device2/type": "cpufreq-cpu4", "/sys/class/thermal/cooling_device2/cur_state": 0,
    "/sys/class/power_supply/rk818-battery/type": "Battery", "/sys/class/power_supply/rk818-battery/status": "Charging",
    LIMIT: 3000000, SOURCE + "online": 1, SOURCE + "current_max": 3000000,
}


class HelperTest(dbusmock.DBusTestCase):
    @classmethod
    def setUpClass(cls):
        cls.start_system_bus()
        cls.sys = cls.get_dbus(True)

    def setUp(self):
        self.root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.root)
        os.makedirs(self.root + "/run/ppp-power")
        for p, v in FILES.items():
            os.makedirs(os.path.dirname(self.root + p), exist_ok=True)
            self.put(p, v)
        self.start_values = self.values()
        self.ppd_process = None
        self.ppd("balanced")
        self.logind = self.spawn_server("org.freedesktop.login1", "/org/freedesktop/login1",
                                        "org.freedesktop.login1.Manager", system_bus=True, stdout=subprocess.DEVNULL)
        self.addCleanup(self.logind.wait)
        self.addCleanup(self.logind.terminate)
        self.sessions(os.getuid(), "seat0")
        self.p = None
        self.start()

    def ppd(self, profile):
        self.ppd_process = self.spawn_server(PPD, "/org/freedesktop/UPower/PowerProfiles", PPD, system_bus=True,
                                             stdout=subprocess.DEVNULL)
        self.addCleanup(self.ppd_process.wait)
        self.addCleanup(self.ppd_process.terminate)
        self.ppd_mock = dbus.Interface(self.sys.get_object(PPD, "/org/freedesktop/UPower/PowerProfiles"),
                                       dbusmock.MOCK_IFACE)
        self.ppd_mock.AddProperty(PPD, "ActiveProfile", profile)

    def sessions(self, uid, seat):
        dbus.Interface(self.sys.get_object("org.freedesktop.login1", "/org/freedesktop/login1"),
                       dbusmock.MOCK_IFACE).AddMethod(
            "org.freedesktop.login1.Manager", "ListSessions", "", "a(susso)",
            f'ret = [("1", dbus.UInt32({uid}), "u", "{seat}", dbus.ObjectPath("/s"))]')

    def put(self, p, v):
        with open(self.root + p, "w") as f:
            f.write(f"{v}\n")

    def val(self, p):
        with open(self.root + p) as f:
            return f.read().strip()

    def values(self):
        return {p: self.val(p) for p in FILES}

    def start(self):
        self.env = dict(os.environ, PPP_ROOT=self.root, PPP_SECOND_MS="10")
        self.p = subprocess.Popen([sys.executable, PROGRAM], env=self.env)
        self.addCleanup(self.p.wait)
        self.addCleanup(self.p.kill)
        self.until(self.connect)

    def connect(self):
        self.c = socket.socket(socket.AF_UNIX)
        self.c.settimeout(3)
        self.addCleanup(self.c.close)
        try:
            self.c.connect(self.root + "/run/ppp-power/sock")
            return True
        except OSError:
            return False

    def until(self, check, seconds=3):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            if check():
                return
            time.sleep(0.02)
        self.fail(f"did not happen; {self.values()}")

    def profile(self, name):
        self.ppd_mock.UpdateProperties(PPD, {"ActiveProfile": name})

    def is_val(self, p, v):
        self.until(lambda: self.val(p) == str(v))

    def screen(self, state):
        self.c.send(state.encode() + b"\n")

    # tests

    def test_saver_ten_times(self):
        for _ in range(10):
            self.profile("power-saver")
            self.is_val(CPU + "scaling_max_freq", 1008000)
            self.is_val(GPU + "max_freq", 400000000)
            self.profile("performance")
            self.is_val(CPU + "scaling_max_freq", 1500000)
            self.is_val(GPU + "max_freq", 600000000)
        self.assertEqual(self.values(), self.start_values)

    def test_saver_keeps_a_lower_limit(self):
        self.put(CPU + "scaling_max_freq", 816000)
        self.profile("power-saver")
        self.is_val(GPU + "max_freq", 400000000)
        self.assertEqual(self.val(CPU + "scaling_max_freq"), "816000")
        self.profile("balanced")
        self.is_val(GPU + "max_freq", 600000000)
        self.assertEqual(self.val(CPU + "scaling_max_freq"), "816000")

    def test_saver_while_heat_limits(self):
        """The file shows the thermal limit then; that must not become the old value."""
        self.put(CPU + "scaling_max_freq", 1200000)
        self.put("/sys/class/thermal/cooling_device2/cur_state", 3)
        self.profile("power-saver")
        self.is_val(CPU + "scaling_max_freq", 1008000)
        self.profile("balanced")
        self.is_val(CPU + "scaling_max_freq", 1500000)

    def test_saver_someone_raises_it(self):
        self.profile("power-saver")
        self.is_val(CPU + "scaling_max_freq", 1008000)
        self.put(CPU + "scaling_max_freq", 1416000)
        self.profile("balanced")
        self.is_val(GPU + "max_freq", 600000000)
        self.assertEqual(self.val(CPU + "scaling_max_freq"), "1416000")

    def test_ppd_dies(self):
        self.profile("power-saver")
        self.is_val(CPU + "scaling_max_freq", 1008000)
        self.ppd_process.terminate()
        self.ppd_process.wait()
        self.is_val(CPU + "scaling_max_freq", 1500000)

    def test_screen(self):
        self.screen("lit")
        self.is_val(GPU + "polling_interval", 20)
        self.assertEqual(self.val(KEYS), "0")
        self.screen("dark")
        self.is_val(KEYS, 1)
        self.is_val(GPU + "polling_interval", 50)
        self.assertTrue(os.path.exists(self.root + "/run/ppp-power/dark"))
        self.screen("dark-sound")
        self.is_val(KEYS, 0)
        self.screen("dark")
        self.is_val(KEYS, 1)
        self.assertEqual(self.val("/sys/class/input/input0/inhibited"), "0")
        self.c.close()                          # ppp-power-dark crashes
        self.is_val(KEYS, 0)
        self.until(lambda: not os.path.exists(self.root + "/run/ppp-power/dark"))
        self.assertEqual(self.values(), self.start_values)

    def test_power_key_on_the_same_device(self):
        self.p.terminate()
        self.p.wait()
        self.put("/sys/class/input/input4/capabilities/key", "1c000000000000 0")    # with bit 116
        self.start()
        self.screen("dark")
        self.until(lambda: os.path.exists(self.root + "/run/ppp-power/dark"))
        self.assertEqual(self.val(KEYS), "0")

    def test_stop_and_crash(self):
        for sig in (signal.SIGTERM, signal.SIGKILL):
            self.profile("power-saver")
            self.screen("dark")
            self.is_val(KEYS, 1)
            self.is_val(CPU + "scaling_max_freq", 1008000)
            self.p.send_signal(sig)
            self.p.wait()
            if sig == signal.SIGKILL:
                subprocess.run([sys.executable, PROGRAM, "--restore"], env=self.env, check=True)    # ExecStopPost
            self.assertEqual(self.values(), self.start_values)
            self.profile("balanced")
            self.start()
        self.assertEqual(self.values(), self.start_values)

    def test_crash_then_start_only(self):
        self.profile("power-saver")
        self.is_val(CPU + "scaling_max_freq", 1008000)
        self.p.kill()
        self.p.wait()
        self.start()
        self.is_val(CPU + "scaling_max_freq", 1008000)
        self.profile("balanced")
        self.is_val(CPU + "scaling_max_freq", 1500000)

    def heat_up(self):
        self.screen("lit")
        self.is_val(GPU + "polling_interval", 20)
        self.put(TEMP, 67000)
        self.assertEqual(self.c.recv(100), b"hot-charging\n")
        self.is_val(LIMIT, 1000000)

    def test_heat(self):
        self.heat_up()
        self.put(TEMP, 60000)
        time.sleep(1)
        self.assertEqual(self.val(LIMIT), "1000000")
        self.put(TEMP, 57000)
        self.assertEqual(self.c.recv(100), b"cool\n")
        self.is_val(LIMIT, 3000000)

    def test_heat_short(self):
        self.screen("lit")
        self.is_val(GPU + "polling_interval", 20)
        self.put(TEMP, 67000)
        time.sleep(0.35)                        # one look, at most two
        self.put(TEMP, 60000)
        self.c.settimeout(1)
        self.assertRaises(TimeoutError, self.c.recv, 100)
        self.assertEqual(self.val(LIMIT), "3000000")

    def test_heat_dark(self):
        self.heat_up()
        self.screen("dark")
        self.is_val(LIMIT, 3000000)
        self.put(LIMIT, 3000000)
        time.sleep(1)                           # no looking in the dark
        self.assertEqual(self.val(LIMIT), "3000000")

    def test_heat_never_raises(self):
        for limit in (80000, 450000, 850000, 1000000):
            self.put(LIMIT, limit)
            self.screen("lit")
            self.put(TEMP, 67000)
            self.assertEqual(self.c.recv(100), b"hot\n")
            time.sleep(0.4)
            self.assertEqual(self.val(LIMIT), str(limit))
            self.put(TEMP, 45000)
            self.assertEqual(self.c.recv(100), b"cool\n")
            self.assertEqual(self.val(LIMIT), str(limit))

    def test_heat_unplugged(self):
        self.heat_up()
        self.put(SOURCE + "online", 0)
        self.put(LIMIT, 450000)                 # the driver's own value without a charger
        self.put(TEMP, 45000)
        self.assertEqual(self.c.recv(100), b"cool\n")
        self.screen("dark")
        self.is_val(KEYS, 1)
        self.assertEqual(self.val(LIMIT), "450000")

    def test_heat_other_charger_same_value(self):
        self.heat_up()
        self.put(SOURCE + "current_max", 1000000)   # a 1 A charger: the driver sets just our value
        self.p.kill()
        self.p.wait()
        subprocess.run([sys.executable, PROGRAM, "--restore"], env=self.env, check=True)
        self.assertEqual(self.val(LIMIT), "1000000", "3 A from a 1 A charger")

    def test_heat_crash(self):
        self.heat_up()
        self.p.kill()
        self.p.wait()
        with open(self.root + "/run/ppp-power/saved.json") as f:
            self.assertIn(self.root + LIMIT, json.load(f))
        subprocess.run([sys.executable, PROGRAM, "--restore"], env=self.env, check=True)
        self.assertEqual(self.values() | {TEMP: "45000"}, self.start_values)

    @unittest.skipIf(os.getuid() == 0, "root is always let in")
    def test_no_seat(self):
        self.sessions(os.getuid(), "")
        self.connect()
        self.assertEqual(self.c.recv(10), b"")


if __name__ == "__main__":
    unittest.main()
