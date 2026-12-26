# System behaviour: sleep, background, messages, memory, start

The phone wastes most between "screen dark" and "asleep": ten minutes at 2.3 W after every use, where sleep needs about 0.2 W. Going to sleep 30 s after the screen goes dark is worth more than all the small daemons together.
The price is that no internet message arrives in sleep, so it belongs together with short timed wake-ups that keep the screen dark. phosh cannot do that yet, in 0.49 or upstream; two small patches are below.

Marks: [M] measured or read on the phone, [C] read in code, [D] in a manual or on a vendor's page, [I] inference, [?] not established. iPhone and Android cells without a mark are common knowledge, not checked here. Gestures, unlocking and notifications as seen by the finger are in [ux-interaction.md](ux-interaction.md).

| Behaviour | iPhone / Android | phosh 0.49 here | Newest upstream |
|---|---|---|---|
| **Sleep after the screen goes dark** | within seconds | 10 min after the last touch, on battery only [M] | same default way (gsd-power) |
| **Sleep on the charger** | yes | never: `sleep-inactive-ac-type 'nothing'` [M] | setting |
| **Messages in sleep** | push through one shared connection; Android lets apps work in windows that get rarer [D] | none: Wi-Fi is off in sleep [M] | none |
| **Timed wake keeps the screen dark** | yes | no: phosh and gsd-power light it at every resume [C] | same [C] |
| **Background apps** | Android 14: frozen 10 s after they become cached [D] | hidden windows are told "suspended", the process runs on [C] | same; list of background apps in main since 19 December 2026 [C] |
| **Low memory** | Android: `lmkd` ends the least important app by memory pressure [D] | kernel only, when nothing is left; `systemd-oomd` installed but off [M] | same |
| **Battery saver** | less background, dimmer, slower; pauses apps in the extreme mode [D] | name only: driver `placeholder`, does nothing to the CPU [M]; dims after 30 s [C] | same |
| **Adaptive brightness** | learns, slow fade | on [M], done by gsd-power 48 | in phosh since 0.50; steps, slow change and slider as offset since 0.51 [C] |
| **Charging limit** | iPhone 15 and later: 80-100 % in 5 % steps, or held at 80 % until needed [D] | none | none; see [pmic-charging-battery.md](pmic-charging-battery.md) |
| **Heat** | iPhone tells the user, dims, slows charging [D]; Android has 7 levels for apps [D] | silent slowdown at 65 and 68 C [M] | same |
| **App start** | process kept or prepared | cold start from eMMC; page cache only | same; better start tracking (0.56, 0.58) [C] |
| **Boot** | rare | 33.3 s: kernel and initrd 21.9, user space 11.4 [M]; loader not counted | |
| **Camera by double press of power** | Android yes | no [C] | no |
| **Torch** | yes | tile, one level [M] | same, lowest level can be set (0.51) |
| **Face down to silence** | Android yes | no; the sensor service already reports `face-down` [M] | no |
| **Lift to wake** | both | no | no; see [touch-sensors-keys.md](touch-sensors-keys.md) |
| **Always-on display** | OLED models | no, and not worth it on an LCD | no |
| **Emergency call from the lock screen** | always | **off** by setting [M] | same default |
| **Emergency warnings (cell broadcast)** | yes | key on [M]; needs a SIM and modem, not tested [?] | on by default |
| **Alarm wakes the phone** | yes | yes by design: ALT's Clocks talks to `waked`, which sets the clock chip [M, C]; not tried [?] | |
| **Storage encryption** | always, key tied to the chip [D] | none, plain ext4 [M] | the installer's choice |
| **System update** | in the background, with a way back | Software downloads, no way back [M] | panel for image based systems (0.56) |

## Driver

No chip and no blob in this layer; everything below is open.

| Part | Job | Note |
|---|---|---|
| gsd-power 48.1 | idle timers, dimming, low battery, turns the panel on after sleep | `gsd-power-manager.c` |
| phosh 0.49 | power key, lock, screen on at resume | `screen-saver-manager.c` |
| systemd-logind and systemd-sleep 257 | sleep, inhibitors; freezes all user programs during the change [D] | hooks in `/usr/lib/systemd/system-sleep/`, empty now [M] |
| waked 0.1.1 | one list of wake times for all programs, D-Bus `de.seath.Waked` | calls itself a proof of concept [C] |
| power-profiles-daemon 0.30 | the saver switch | no driver for this phone [M] |
| Linux 6.18.29 | cgroup v2 with memory controller, pressure data (`psi=1`), multi-generation LRU, `/sys/power/autosleep` and `wake_lock` [M] | enough for all proposals |

**Kernels compared.** The parts used here (cgroup freezer, pressure data, clock wake) are in mainline, so in megi's 6.18 and 7.3 too; his diffs were not searched for changes in them [?]. Android's own way is `autosleep` with wake locks. It is built into our kernel [M], but it goes around logind, so NetworkManager, eg25-manager and waked would not hear of the sleep [I]. **Do not use it here.**
**Most complete user space:** Android. On the Linux side phosh main plus systemd has all the pieces, not joined.

**Always running:** 28 system and 38 user services on an idle, unlocked-once phone [M].

| Program | CPU time in 17 h | Memory (PSS) | Needed? |
|---|---|---|---|
| avahi-daemon | 135 s | ? | only for printers and `.local` names |
| one more user service, not part of the system | 123 s | 32 MB | depends |
| dbus-daemon (one of them) | 88 s | | yes; it carries the others' chatter |
| gsd-smartcard | 83 s | 13 MB | no, there is no card reader |
| phosh, phoc | 38 s, 6 s | about 250 MB resident | yes |
| evolution (alarm, contacts, calendar) | 0 | 53 MB, without the source registry | only with calendar and contacts |
| Xwayland | 0 | 45 MB | only for X11 programs; it stays after the first one |
| phosh-antispam, goa, mission-control | 14 s | 22 MB | calls; online accounts; old messaging |
| gsd-wacom, print-notifications, printer | 0 | 10 MB | no |
| cups | 0 | ? | only to print |

In a 60 s sample with the screen dark there were 1,090 interrupts and 800 context switches a second [M]. The reading itself added some of them, so treat it as an upper limit.

## Gaps

1. **Ten minutes awake in the dark.** `sleep-inactive-battery-timeout` is 600 [M], counted from the last input [C]; earlier logs show sleeps exactly at 600 s [M]. 570 s x 2.1 W = 1,200 J = 0.33 Wh = about 3 % of the battery (11.4 Wh), each time [I, from measured watts]. Sleep takes 2 % **an hour**.
2. **Shortening that timer alone is a trap.** The same timer runs with the screen lit and starts at the last touch. With 90 s the phone would sleep while its owner is reading, since the screen itself stays on for 120 s (`idle-delay`) [M, C].
3. **Every wake lights the screen.** `on_logind_prepare_for_sleep()` in phosh sends `WakeUpScreen` and resets the idle timers; `handle_resume_actions()` in gsd-power turns the panel on. Neither asks why the phone woke. phosh main of 26 December is the same [C]. So a wake for mail would light the screen. Without a key press gsd-power turns it off again after 15 s (`POWER_UP_TIME_ON_AC`) [C]; how long the phone then stays awake was not measured [?].
4. **Many programs share one box.** The session bus is `dbus-daemon`. Programs it starts stay in its own cgroup: gnome-calls, goa-daemon and mission-control are all in `session.slice/dbus.service` [M]. 22 installed programs are started through the bus (`DBusActivatable=true`), Telegram among them [M]. They cannot be frozen, limited or killed one by one: systemd-oomd ends whole cgroups, and here that would be the bus with everything on it [I]. Programs phosh starts itself do get their own scope [C].
5. **gsd-smartcard polls about 10 times a second** (611,000 switches in one thread in 17 h) [M]. Some smart card modules (PKCS#11) are configured [M]; probably one of them does it [I].
6. **No protection against thrashing.** `min_ttl_ms` is 0 [M]. When memory runs out, the phone may stand still for long before the kernel acts [I]. The order is good: phoc 0, phosh 100, gnome-calls 200 in `oom_score_adj` [M].
7. **No Background portal.** ALT and upstream set `Background=none` in `phosh-portals.conf` [C], and the interface is missing on the bus [M]. A sandboxed app cannot ask to run or start in the background.
8. **The camera cannot appear over the lock.** Windows are below the lock surface [I], so even with a double press the PIN comes first.
9. **Emergency calls are off:** `sm.puri.phosh.emergency-calls enabled false` [M]. With the modem in airplane mode at every start ([modem-gnss.md](modem-gnss.md)) this is the honest state today.
10. **The low battery steps rest on a gauge that has been wrong** ([pmic-charging-battery.md](pmic-charging-battery.md)). The final action is a clean power off [M: `critical-action: PowerOff`].

**Not a gap.** "Suspending soon" does not light the screen here: gsd-power leaves it out on a `handset` [C], and the phone reports itself as one [M]. `NetworkManager-wait-online` takes 5.6 s but does not hold up the screen [M]. Swap in memory (zram, 2 GB) works and is empty; 3.0 of 3.86 GB are available [M]: memory is not short in normal use.

### A lost phone: data at rest

| | iPhone / Android | Here |
|---|---|---|
| Storage encrypted | always [D] | **no**: the root is plain ext4 [M] |
| Key tied to the chip, PIN guesses slowed by hardware | yes [D] | no. The kernel has an OP-TEE driver, but the device tree has no OP-TEE node [M], so no trusted system is visible to Linux [I]. The eMMC's protected area (RPMB) is unused |
| Locking or wiping from far away | yes | none |

- The PIN protects only the login. Anyone who holds the phone can start another system from an SD card with the hidden button and read the whole eMMC [I from D].
- The parts for encryption are there: `dm-crypt` as a module, file encryption (`CONFIG_FS_ENCRYPTION=y`) [M], AES instructions in all cores, and an initrd that already holds the LUKS tools and `unl0kr`, an on-screen keyboard for the passphrase.
- What Linux cannot give here is a short PIN that is safe. Without a trusted chip an attacker copies the storage and guesses on a fast computer, so only a long passphrase protects [I].
- In deep sleep the key stays in memory. Encryption protects a phone that is switched off, much less one that is only locked [I].

## What it can be used for

- **A phone that lasts by sleeping.** 40-70 mA in sleep is 1.7-3 days on paper; the time awake in the dark decides the real day.
- **Mail and chat every 15 to 60 minutes at night** for about 2 % of the battery.
- **Heavy apps left open:** a browser stays in memory but costs nothing while the screen is dark.
- **Android's own rule, at a larger scale:** what the user does not see does not run.

## Improvements

Ordered by worth. The scripts passed a syntax check, the hook also a dry run with false files; both patches pass `git apply --check` (phosh 0.49.0 and main, gsd 48.1). **Nothing was built or run on the phone.** No item needs a separate SD card.

### 1. Sleep 30 s after the screen goes dark, freeze heavy apps at once
- **Change:** `/usr/local/bin/ppp-quietd` below, and a user unit with `ExecStart=/usr/local/bin/ppp-quietd`, `ExecStopPost=/usr/bin/systemctl --user thaw 'app-gnome-*.scope'`, `Restart=on-failure`, `Slice=session.slice`, `WantedBy=graphical-session.target`. The old 600 s timer stays as a fallback.

```python
#!/usr/bin/python3
# Screen dark: freeze chosen apps, then sleep after DELAY. Screen lit: thaw at once.
import subprocess, glob
from gi.repository import Gio, GLib
DELAY = 30
FREEZE = ["app-gnome-firefox-*.scope", "app-gnome-chromium-*.scope"]
ses = Gio.bus_get_sync(Gio.BusType.SESSION); sysb = Gio.bus_get_sync(Gio.BusType.SYSTEM)
timer = 0

def call(bus, name, path, iface, method, args=None):
    return bus.call_sync(name, path, iface, method, args, None, 0, 5000, None).unpack()

def audio():
    for f in glob.glob("/proc/asound/card*/pcm*/sub*/status"):
        with open(f) as s:
            if "RUNNING" in s.read(): return True
    return False

def busy():
    # 4 = suspend inhibited: a call, caffeine, hotspot, a player or a download that asked for it
    return call(ses, "org.gnome.SessionManager", "/org/gnome/SessionManager",
                "org.gnome.SessionManager", "IsInhibited", GLib.Variant("(u)", (4,)))[0] or audio()

def may_sleep():
    if not call(sysb, "org.freedesktop.UPower", "/org/freedesktop/UPower",
                "org.freedesktop.DBus.Properties", "Get",
                GLib.Variant("(ss)", ("org.freedesktop.UPower", "OnBattery")))[0]: return False
    return not busy()

def units(verb):
    subprocess.run(["systemctl", "--user", verb, *FREEZE], stderr=subprocess.DEVNULL)

def tick():
    global timer
    try:
        if not may_sleep(): return True          # ask again after DELAY
        call(sysb, "org.freedesktop.login1", "/org/freedesktop/login1",
             "org.freedesktop.login1.Manager", "Suspend", GLib.Variant("(b)", (False,)))
    except GLib.Error as e:
        print(e.message, flush=True); return True
    timer = 0
    return False

def changed(_c, _s, _p, _i, _sig, args):
    global timer
    if timer: GLib.source_remove(timer); timer = 0
    if args.unpack()[0]:
        timer = GLib.timeout_add_seconds(DELAY, tick)
        if not busy(): units("freeze")
    else: units("thaw")

ses.signal_subscribe("org.gnome.ScreenSaver", "org.gnome.ScreenSaver", "ActiveChanged",
                     "/org/gnome/ScreenSaver", None, 0, changed)
units("thaw")
GLib.MainLoop().run()
```
- It respects a phone call, caffeine and the hotspot (all three inhibit suspend [C]), playing sound, and the charger. Whether the voice of a call shows up as a running sound stream is not established [?], so for calls it relies on the inhibitor of gnome-calls: test it. An SSH session alone does **not** hold the phone awake: `systemd-inhibit --what=sleep --mode=block sleep 1h` does.
- Freezing starts with browsers only. It uses the kernel's freezer, as Android does. A frozen program loses its connections after a while and cannot notify: never put messengers, clocks, calls or players on the list. More after item 4.
- **Gain:** up to 3 % of the battery per use of the phone, 2.1 W for 9.5 minutes [I]. The biggest saving in user space.
- **Risk:** medium. After each look at the phone Wi-Fi needs 5-9 s [M]; internet messages stop in sleep, so do item 2 as well. With a SIM do the modem fix first ([modem-gnss.md](modem-gnss.md), item 2), or each wake costs the modem 22 s. A download that does not inhibit suspend stops: in a browser at once, elsewhere after 30 s.
- **Test:** count sleeps and battery over one normal day before and after; power key at 5, 29, 31 and 35 s; music; hotspot; a phone call held to the ear for two minutes; a video call. Hands: yes. Undo: stop the unit.

### 2. Timed wake for messages with a dark screen
- **Change, three parts.** (a) phosh, `src/screen-saver-manager.c`:

```diff
--- a/src/screen-saver-manager.c
+++ b/src/screen-saver-manager.c
@@ -558,6 +558,12 @@ on_logind_prepare_for_sleep (PhoshScreenSaverManager *self,
   } else {
     PhoshIdleManager *idle_manager;
 
+    /* Woken by the clock to fetch messages: stay dark. A key press still unblanks.
+     * Take no new sleep inhibitor either: phosh drops it only when the screen
+     * goes from lit to dark, so it would delay every later sleep by 5 s. */
+    if (g_file_test ("/run/ppp-doze/quiet", G_FILE_TEST_EXISTS))
+      return;
+
     phosh_screen_saver_manager_wakeup_screen (self);
 
     idle_manager = phosh_idle_manager_get_default ();
```
(b) the same test in gsd-power, `plugins/power/gsd-power-manager.c`:

```diff
--- a/plugins/power/gsd-power-manager.c
+++ b/plugins/power/gsd-power-manager.c
@@ -2802,8 +2802,10 @@ handle_suspend_actions (GsdPowerManager *manager)
 static void
 handle_resume_actions (GsdPowerManager *manager)
 {
-        /* ensure we turn the panel back on after resume */
-        backlight_enable (manager);
+        /* ensure we turn the panel back on after resume,
+         * unless the clock woke us to fetch messages */
+        if (!g_file_test ("/run/ppp-doze/quiet", G_FILE_TEST_EXISTS))
+                backlight_enable (manager);
 
         /* set up the delay again */
         inhibit_suspend (manager);
```
(c) the hook `/usr/lib/systemd/system-sleep/ppp-doze`, executable:

```sh
#!/bin/sh
# /usr/lib/systemd/system-sleep/ppp-doze : wake by the clock, remember why we woke.
D=/run/ppp-doze; mkdir -p $D
W="busctl call --timeout=5 de.seath.Waked /de/seath/Waked/Alarm de.seath.Waked"
keys() { for w in /sys/class/wakeup/*; do [ "$(cat $w/name)" = gpio-keys ] && cat $w/event_count; done; }
case $1 in
pre)
  rm -f $D/quiet
  [ -e /etc/ppp-doze.off ] && exit 0
  n=$(cat $D/n 2>/dev/null || echo 0)
  case $n in 0|1|2|3) m=15;; 4|5|6|7) m=30;; *) m=60;; esac     # like Android: windows get rarer
  t=$(( $(date +%s) + m * 60 )); echo $t > $D/next; keys > $D/keys
  $W Update st ppp-doze $t >/dev/null ;;
post)
  now=$(date +%s); t=$(cat $D/next 2>/dev/null || echo 0)
  if [ $now -ge $((t - 2)) ] && [ $now -le $((t + 5)) ] && [ "$(keys)" = "$(cat $D/keys)" ]; then
    echo $(( $(cat $D/n 2>/dev/null || echo 0) + 1 )) > $D/n
    touch $D/quiet
    systemctl start --no-block ppp-doze.service
  else echo 0 > $D/n; $W Remove s ppp-doze >/dev/null; fi ;;   # no stale alarm in waked
esac
```
and `/usr/local/sbin/ppp-doze`, started by a unit `ppp-doze.service` (`Type=oneshot`, `TimeoutStartSec=infinity`):

```sh
#!/bin/sh
# /usr/local/sbin/ppp-doze : a short window for messages, then sleep again.
lit() { [ "$(cat /sys/class/drm/card*-DSI-1/dpms)" = On ]; }
nm-online -q -t 20 || true
i=0; while [ $i -lt 12 ]; do lit && exit 0; sleep 1; i=$((i+1)); done   # apps reconnect and fetch
while grep -qs RUNNING /proc/asound/card*/pcm*/sub*/status; do sleep 5; done   # a ringing alarm must not be cut
lit && exit 0
rm -f /run/ppp-doze/quiet
until lit || systemctl suspend; do sleep 30; done
```
- Plain `systemctl suspend` is right here: systemd 257 honours a blocking inhibitor for root too. With `--check-inhibitors=yes` it would refuse every time because a user is logged in (`logind_check_inhibitors()`) [C], and the phone would stay awake all night.
- The clock chip has one owner, `waked`, so alarms from Clocks keep working. `systemd` timers with `WakeSystem=` would work too, but cannot grow the interval so simply. Windows: 4 x 15 min, 4 x 30 min, then hourly.
- What is fetched: only what a running program fetches after the network returns. Mail and chat must be running, not frozen.
- **Gain:** messages at most 15-60 minutes late. Cost: about 25 s x 2.3 W = 57 J a window; 13 windows in 8 h = 0.2 Wh, about 2 % of the battery a night [I].
- **Risk:** medium. Without (a) and (b) the screen lights up at every window: do not install (c) alone. If a key press during waking were lost, the screen would stay dark until the next press.
- **Test:** 2 minute interval, 20 windows: panel stays `Off`, the phone sleeps again, a test mail rings. Then the power key exactly at a window. Then one night. Hands: yes. Undo: `touch /etc/ppp-doze.off`.
- **Later:** `kunifiedpush` is in ALT p11: a UnifiedPush distributor, one connection for many programs as Google and Apple do. Which installed programs support it is not checked [?]. Wake by Wi-Fi itself was shown on the older PinePhone with another chip [D]; here the wake line and the firmware stand in the way ([wifi-bluetooth.md](wifi-bluetooth.md)).

### 3. Turn off what this phone cannot use
- **Change:**
```
systemctl --user mask org.gnome.SettingsDaemon.{Smartcard,Wacom,PrintNotifications}.target
systemctl disable --now cups.service cups.path          # this also disables cups.socket (Also= in the unit)
systemctl enable --now cups.socket                      # so printing still starts it on demand
systemctl disable --now avahi-daemon.socket avahi-daemon.service
mkdir -p ~/.config/autostart
cp /etc/xdg/autostart/org.gnome.Evolution-alarm-notify.desktop ~/.config/autostart/
echo Hidden=true >> ~/.config/autostart/org.gnome.Evolution-alarm-notify.desktop
```
- The session only `Wants` the three targets [M], so masking should not stop it [I]. Upstream phosh dropped gsd-wacom itself in 0.54. If smart cards are wanted in Firefox, do not mask but add `disable-in: gsd-smartcard` to the three files in `/etc/pkcs11/modules/`; p11-kit has this option [D].
- **Gain:** 10 wake-ups a second and 220 s of CPU per 17 h, about 60 MB. In watts small, tens of milliwatts at best [I]; it counts once the board itself is quieter.
- **Risk:** low. Lost: `.local` names, network printers, calendar reminders. Skip the last three lines if the calendar is used.
- **Test:** log in again; `systemctl --user --failed`; context switches over 60 s before and after. Hands: no.

### 4. A separate box for each program: dbus-broker for the user bus
- **Change:** install `dbus-broker` 35 (in ALT p11 for aarch64), then `systemctl --user enable dbus-broker.service` for this user only, and log in again. The system bus stays as it is. It starts each bus program in its own systemd unit [I, not tried here].
- **Gain:** Telegram and the other 21 can be frozen, limited and ended one by one. Needed for freezing beyond browsers and for `systemd-oomd`.
- **Risk:** medium: without a session bus there is no session. Keep SSH open; undo with `systemctl --user disable dbus-broker.service`.
- **Test:** in `systemd-cgls`, gnome-calls has a unit of its own; start all 22; portals, keyring, search. Hands: no.

### 5. Settings

| Setting | Why | Risk |
|---|---|---|
| `gsettings set org.gnome.desktop.session idle-delay 60` | iPhone's shortest is 30 s; screen on costs 0.5-0.9 W more [M] | reading without touching |
| `gsettings set org.gnome.settings-daemon.plugins.power idle-brightness 8` | light is 30 now, so dimming to 30 does nothing [M] | **alone it does not hold**: automatic brightness is on [M] and undoes the dim at the next light reading. It needs the gnome-settings-daemon patch in [display-backlight.md](display-backlight.md), item 2, or automatic brightness off |
| `gsettings set sm.puri.phosh.notifications wakeup-screen-triggers "['urgency','category']"` and `wakeup-screen-categories "['im.received','x-phosh.sms.received','call']"` | a chat message lights the lock screen; now only `critical` does [M] | light on more often; only programs that set a category; `call` also covers `call.incoming` [C] |
| `gsettings set sm.puri.phosh.emergency-calls enabled true` | emergency button on the lock screen | **not yet:** the modem starts in airplane mode every time ([modem-gnss.md](modem-gnss.md), gap 2), so the button would promise something false. Turn it on only after a normal call has worked; **never test by calling** |
| `gsettings set org.gnome.settings-daemon.plugins.power sleep-inactive-ac-type suspend` with `sleep-inactive-ac-timeout 1800` | cooler while charging | SSH ends; charging in sleep to be confirmed (E3) |

Needs: nothing. Test: by eye.

### 6. Memory: end one program early instead of freezing the phone
- **Change:** `/etc/tmpfiles.d/ppp-memory.conf`: `w /sys/kernel/mm/lru_gen/min_ttl_ms - - - - 1000`. If the pages used in the last second no longer fit, the kernel ends a program at once. The kernel's manual gives this very value against jerks [D].
- After item 4, as a second step: `~/.config/systemd/user/app.slice.d/oomd.conf` with `[Slice]`, `ManagedOOMMemoryPressure=kill`, `ManagedOOMMemoryPressureLimit=60%`, and `systemctl enable --now systemd-oomd`. Never for the whole user: phosh would be a candidate. The keyboard's scope is in `app.slice` too [M] and has to be moved to `session.slice` first.
- **Gain:** seconds of standstill avoided under heavy load [I]; nothing in normal use.
- **Risk:** a program may end earlier than strictly needed. **Test:** on a phone with saved files, a script that takes 100 MB a second; time until the shell answers, before and after, and what was ended. Hands: no.

### 7. A battery saver that saves
- **Change:** a small root service on `ActiveProfile` of power-profiles-daemon. The CPU and GPU part is in [cpu-idle-thermal.md](cpu-idle-thermal.md), item 3. Add for `power-saver`: Bluetooth off if nothing is connected (no proven gain, see below), light at most 30, `ppp-doze` at 60 minutes from the start, and item 1 with `DELAY = 5`. Undo everything on return.
- gsd-power already asks for this profile at a low battery [C, setting on: M], so it then works by itself at 20 %. Raise `PercentageLow` in UPower only after the gauge is fixed.
- **Gain:** depends on use; the shorter delay 25 s x 2.1 W per use [I]. Do not count Bluetooth: 0.08 W was seen once with it off [M], but the chip needs under 1 mW in this state, so it is measuring noise or a program ([wifi-bluetooth.md](wifi-bluetooth.md), gap 8). **Risk:** low. **Test:** switch both ways ten times and compare all values. Needs: nothing.

### 8. Tell the user about heat
- **Change:** in the same service, only while the screen is on, read `thermal_zone0/temp` every 30 s. Over 65 C for a minute: one notification "The phone is hot and runs slower", light to 30 at most. If it is charging as well, lower `rk818-usb/input_current_limit` to 1000000 until under 58 C.
- **Gain:** the slowdown gets a reason; less heat while charging. **Risk:** low; a crash must not leave the limit low, so reset it in `ExecStopPost`. **Test:** a compile on the charger. Hands: no.

### 9. Faster first start of apps
- **Change:** measure first (E4). If a cold start is over 0.5 s slower than a warm one, a user unit 20 s after login reads the libraries of the five favourites into free memory: `ldd` on each program, then `cat` on the unique list to `/dev/null`, with `IOSchedulingClass=idle` and `Nice=19`.
- Memory keeps its content in deep sleep, so it is needed once per boot. 200 MB take about 1.5 s at the measured 138 MB/s.
- Do not start whole programs in advance: it costs memory and wake-ups all day.
- **Gain:** unknown [?]. **Risk:** none seen. Hands: no.

### 10. Camera by double press, torch by keys
- **Change, camera:** in `on_power_button_pressed()` of phosh remember the time of each press; a second one within 400 ms starts the program named in a new key `double-press-app` through `phosh_app_tracker_launch_app_info()`, and the release after it must not blank. If locked, show the PIN page at once and open the camera after it.
- **Change, torch:** a file in `/etc/hkdm/config.d/` with `keys = ["KEY_VOLUMEUP", "KEY_POWER"]`, `key_state = "released"` and a script that toggles `/sys/class/leds/white:flash/brightness` between 0 and 1. The power key must stay last in the list: hkdm takes the release from the last key [C]. Volume up **and** down together cannot work: both are on one analogue line. Switch it off after 5 minutes: there is only one, strong level.
- **Gain:** camera in one second instead of a search for the icon [I]. **Risk:** the power key is the one key that must work: test plain blank, long press and call muting. The torch combination also blanks or lights the screen. Hands: yes. Needs: a phosh build for the camera.

### 11. Face down: silence
- **Change:** a user service that claims the accelerometer **only while a call rings** (state of `org.gnome.Calls`) and, when `AccelerometerTilt` changes to `face-down`, sets `org.sigxcpu.feedbackd profile silent`, then restores the old value after the call.
- First check the sign: on this phone the Z axis differs from mainline, so `face-down` may mean face up (E5).
- **Gain:** a known gesture at no cost in idle. **Risk:** low. Hands: yes, 1 minute.

### 12. Boot
- **Change:** in `/etc/initrd.mk` remove `luks` and `luks-unl0kr`; the root is plain ext4. Not if item 14 is planned: encryption needs both. Build it as a **second** initrd with its own boot entry.
- **Gain:** some seconds of 21.9; the log has silent gaps of 5.1 and 2.3 s in the initrd [M], the cause is not known [?]. **Risk:** a phone that does not boot; keep the old entry. Low worth: with good sleep it is rarely booted. Hands: yes.

### 13. Updates
- **Change:** a daily system timer that only downloads (`apt-get update` and `apt-get -d -y dist-upgrade`) with `ConditionACPower=true`, `Persistent=true` and no wake-up, then one notification. Installing stays a choice of the user. Keep the last working kernel entry.
- **Gain:** no download in the hand on battery. A way back as on Android needs two system images or snapshots: a different installation, not a setting. **Risk:** low. Hands: no.

### 14. Encrypt the storage
- **Change, full:** reinstall with LUKS2 on the root partition and type the passphrase at boot with `unl0kr`. The swap file is then covered too.
- **Change, smaller:** encrypt only the home directory with `fscrypt` on the present ext4. Then the swap file must go or be encrypted as well, because it can hold readable memory. System files and logs stay open.
- Use a long passphrase at boot and keep the PIN for the lock screen. Do not tie the encryption key to the PIN.
- **Gain:** a lost phone that was switched off gives nothing away. **Cost:** some CPU time per read and write, done by the AES instructions; not measured [?].
- **Risk:** high: a forgotten passphrase or an error means that all data are gone. Back up first. Hands: yes. No kernel change expected [I].

**Not worth it:** always-on display (the backlight is one piece); a clock in the LED; `autosleep`; ending all background programs by timer.

## Experiments

- **E1, what a dark minute costs (root for the second half).** Battery, no SSH, screen dark: 10 min as it is, 10 min with all scopes frozen (`systemctl --user freeze 'app-gnome-*.scope'`, but not the keyboard), 10 min with item 3. Average current each. Log to a file.
- **E2, wake speed.** Root: `echo 1 > /sys/power/pm_print_times`, `echo 1 > /sys/power/pm_debug_messages`; five sleeps ended by the power key, filmed at 240 frames a second. Film gives key to light; the log says which driver takes the time. Known today: the kernel part of going down and coming up together is 0.9-2.1 s in five sleeps [M]; key to light is not known.
- **E3, charging in deep sleep.** Battery at 40 %, charger in, `rtcwake -m mem -s 1800` as root. Percentage, cell voltage and the gauge offset before and after. Good: it rises as fast as awake.
- **E4, app start.** Root: `echo 3 > /proc/sys/vm/drop_caches`, start Calculator, Chatty and Firefox, time from launch to first window with `WAYLAND_DEBUG` or film; repeat warm. Three rounds.
- **E5, tilt sign.** `monitor-sensor --accel`, phone flat with the screen up, then down.
- **E6, who holds the location service.** `geoclue` has run for 17 h with one client [M], although it should end when unused [I]. Root: `busctl get-property org.freedesktop.GeoClue2 /org/freedesktop/GeoClue2/Client/1 org.freedesktop.GeoClue2.Client DesktopId`.

## Sources

- phosh 0.49: [screen-saver-manager.c](https://gitlab.gnome.org/World/Phosh/phosh/-/blob/v0.49.0/src/screen-saver-manager.c), [app-tracker.c](https://gitlab.gnome.org/World/Phosh/phosh/-/blob/v0.49.0/src/app-tracker.c), [notify-feedback.c](https://gitlab.gnome.org/World/Phosh/phosh/-/blob/v0.49.0/src/notifications/notify-feedback.c), [phosh-portals.conf](https://gitlab.gnome.org/World/Phosh/phosh/-/blob/v0.49.0/data/phosh-portals.conf); [news to 0.59](https://gitlab.gnome.org/World/Phosh/phosh/-/blob/main/NEWS); [phoc view.c](https://gitlab.gnome.org/World/Phosh/phoc/-/blob/v0.49.0/src/view.c)
- [gsd-power-manager.c 48.1](https://gitlab.gnome.org/GNOME/gnome-settings-daemon/-/blob/48.1/plugins/power/gsd-power-manager.c), [gsd-smartcard-manager.c](https://gitlab.gnome.org/GNOME/gnome-settings-daemon/-/blob/48.1/plugins/smartcard/gsd-smartcard-manager.c); [calls-call-window.c 48.2](https://gitlab.gnome.org/GNOME/calls/-/blob/v48.2/src/calls-call-window.c)
- [waked](https://gitlab.com/seath1/waked), [hkdm](https://gitlab.com/postmarketOS/hkdm)
- systemd: [news for 257](https://github.com/systemd/systemd/blob/v257/NEWS), [sleep hooks](https://github.com/systemd/systemd/blob/v257/man/systemd-suspend.service.xml), [timers](https://github.com/systemd/systemd/blob/v257/man/systemd.timer.xml), [oomd settings](https://github.com/systemd/systemd/blob/v257/man/systemd.resource-control.xml), [freeze and thaw](https://www.freedesktop.org/software/systemd/man/latest/systemctl.html), [systemctl-logind.c](https://github.com/systemd/systemd/blob/v257.9/src/systemctl/systemctl-logind.c)
- [multi-generation LRU, thrashing](https://github.com/torvalds/linux/blob/master/Documentation/admin-guide/mm/multigen_lru.rst), [p11-kit configuration](https://p11-glue.github.io/p11-glue/p11-kit/manual/pkcs11-conf.html)
- Android: [freezer](https://source.android.com/docs/core/perf/cached-apps-freezer), [Doze for apps](https://developer.android.com/training/monitoring-device-state/doze-standby), [Doze in the platform](https://source.android.com/docs/core/power/platform_mgmt), [lmkd](https://source.android.com/docs/core/perf/lmkd), [heat levels](https://source.android.com/docs/core/power/thermal-mitigation), battery saver: [Pixel help](https://support.google.com/googlepixeltablet/answer/13554746)
- Apple: [Low Power Mode](https://support.apple.com/en-us/101604), [charge limit](https://support.apple.com/en-us/108055), [heat](https://support.apple.com/en-us/118431)
- Data at rest: Android [file encryption](https://source.android.com/docs/security/features/encryption/file-based) and [Gatekeeper](https://source.android.com/docs/security/features/authentication/gatekeeper), Apple [Data Protection](https://support.apple.com/guide/security/data-protection-overview-secf6276da8a/web), Linux [fscrypt](https://docs.kernel.org/filesystems/fscrypt.html)
- [Push messages and wake by Wi-Fi on the first PinePhone](https://uninsane.org/blog/mobile-linux-push-notifications/), [megi on sleep power](https://xnux.eu/log/081.html)
