# ppp-power: longer battery life for the PinePhone Pro

Small programs and settings that save power without a new kernel. Written for ALT Mobile p11: phosh 0.49, systemd 257,
kernel 6.18, gnome-settings-daemon 48. Needs nothing that ALT p11 does not already have there: Python 3 with `gi`.

**State: in use on a PinePhone Pro since 26 December 2026.** On the phone were tested: `on`, `off` (puts everything back exactly), sleep a minute after
dark, two timed wakes in a row with the screen dark. The "on battery" state was simulated for that, the phone stayed on its charger. Not tested there:
pausing browsers, heat, calls. Numbers marked "estimate" were calculated, not measured. Keep ssh or a cable at hand for the first day.

## Use

```
sudo ./install.sh on        # install and start; run it again after a change of the config
sudo ./install.sh status    # what is active, and the values in the kernel now
sudo ./install.sh off       # put everything back
```

Every part has a switch in `/etc/ppp-power.conf`. Set it to `off` and run `install.sh on` again.
Keep this directory: `on`, `status` and `off` run from here.

`on` first writes the old state to `/var/lib/ppp-power`: files, links of units, what was running. `off` restores exactly that.
A config you have edited stays after `off`. If you edited `avahi-daemon.conf` meanwhile, only the one line goes back.

**What to expect.** With the screen dark but the phone awake these settings gain almost nothing: tried one at a time on the stock kernel, each changed the
battery current by less than the measurement can tell (about +-10 mA of 500), `SCHEDUTIL` was the best with -4 +-3 mA. The gain comes from deep sleep
a minute after dark, and 0.1 W from the [kernel](../patches/linux-6.18.29-ppp1).

## What each part does

### With the screen dark

| Switch | What it does | Gain | Price |
|---|---|---|---|
| `DARK_SLEEP` | sleeps 60 s after the screen goes dark, on battery (`SLEEP_DELAY`). Without it: 10 minutes after the last touch | up to 3 % of the battery each time you put the phone away (estimate) | no internet messages in sleep; Wi-Fi needs 5-9 s after waking |
| `FREEZE` | pauses browsers 15 s after dark (`FREEZE_APPS`), continues them when the screen lights | a heavy page costs nothing in the dark | a paused program loses connections and cannot notify. Never list messengers, clocks, calls, players |
| `VOLUME_KEYS` | stops polling the volume keys while it is dark and silent | about 10 wake-ups a second | they do nothing then. They work again as soon as sound starts or the screen lights |
| `DOZE` (**off**, needs [patches](../patches/feel-0.49)) | wakes by the clock for 25 s to fetch messages: 4 x 15 min, 4 x 30 min, then hourly. The screen stays dark | messages at most 15-60 minutes late | about 2 % of the battery a night (estimate) |

The phone does **not** go to sleep while there is

- a phone call, or sound, also over Bluetooth;
- a Wi-Fi hotspot;
- an ssh session. A forgotten one keeps the phone awake until the battery is empty;
- a program that asked the desktop or logind not to sleep ("inhibitor");
- a file transfer: a Bluetooth one, or on average more than 20 kB/s of network or 500 kB/s of writing. A slower one is not noticed;
- a charger, or anything it could not find out.

For calls, sound, ssh, hotspot and transfers it also holds an inhibitor of its own, so the slower timer of the desktop does not cut them either.
The log says why the phone is awake: `journalctl --user -u ppp-power-dark`.

`DOZE` needs patches in phosh and gnome-settings-daemon that keep the screen dark when `/run/ppp-doze/quiet` exists. The file
`/opt/phosh-feel/quiet-wake` says that they are installed. Without it `install.sh` refuses this part, and the sleep hook checks again
at every sleep. It also needs `waked` (part of ALT Mobile), so alarms of the clock keep working, and a battery over 20 %.

### With the screen on

| Switch | What it does | Gain | Price |
|---|---|---|---|
| `SAVER` | makes "Power Saver" real: big CPU cores at most 1008 MHz, GPU at most 400 MHz | up to 37 % less energy for the same work on the big cores, by the kernel's model | apps start more slowly in this mode |
| `GPU_POLL` | the GPU looks at its load every 20 ms, not 50 | up to 30 ms earlier full speed in a swipe (estimate) | a little more energy while something moves |
| `HEAT` | over 65 C for a minute: a notice. If it is charging, the input goes down to 1 A until 58 C or until the screen goes dark | you know why it is slow; less heat | slower charging while hot |

`HEAT` never sets more than the limit that is there. If the charger changes meanwhile, the driver's new limit stays.

### Fixed settings

| Switch | What it does | Gain | Price |
|---|---|---|---|
| `WIFI_TAIL` | the Wi-Fi chip sleeps 0.2 s after traffic, not 2 s | the radio really sleeps between packets (seen in ping times); watts not measured | the first packet after a pause up to 0.1 s later |
| `EMMC_TAIL` | the same for the storage controller | none seen with the screen dark | more tuning of the bus; watch `dmesg` for "CQE recovery" |
| `SCHEDUTIL` | CPU governor schedutil, at most one change in 2 ms; light work goes to the small cores | 4 +-3 mA, 40 % fewer interrupts | the first moment of an animation may be slower |
| `LRU_GEN` | ends one program early instead of standing still when memory runs out | no long freezes | a program may end a little earlier |
| `NO_SMARTCARD`, `NO_WACOM`, `NO_PRINT_NOTIFICATIONS` | session services without use on a phone do not start. From the next login | about 10 wake-ups a second, 20 MB | no smart cards, pen tablets, printer messages |
| `CUPS_ON_DEMAND` | the print service starts when something prints | memory | the first print waits a moment |
| `FSTRIM` | weekly TRIM of the eMMC. The first run may start at once: install on the charger | steady write speed | - |
| `AVAHI_NO_IPV6` | `.local` names over IPv4 only | nearly half of the multicast packets | none in a usual home network |
| `LENS_RELEASE` (**off**) | the camera lens driver can sleep. From the next login | not measured; 20-270 mW if the lens was left in a moved position (estimate) | **browsers and Snapshot no longer see the camera.** Programs that open it directly, like camera-ppp, still do |

## How it works

| Program | Runs as | Job |
|---|---|---|
| `dark` | user service `ppp-power-dark` | screen, pausing, sleep |
| `helper` | root service `ppp-power` | limits, volume keys, heat |
| `tune` | root, once at boot, `ppp-power-tune` | fixed kernel settings |
| `doze-hook` | root, at each sleep, only with `DOZE` | sets the alarm, marks a wake by the clock |

- **Few wake-ups.** Everything waits for signals of D-Bus and the kernel. While dark there is no repeated timer, with one exception: during
  a file transfer it looks again every 60 s, because nothing tells when a transfer ends. With the screen on, the temperature is read every 30 s.
- **Always undone.** `helper` writes old values to `/run/ppp-power/saved.json` before it changes them. systemd runs `helper --restore` and
  `dark --thaw` after every end, a crash too. If `dark` dies, its socket closes and the volume keys work again at once.
- **Heat limits are not mistaken for settings.** While the phone is hot, the kernel shows the thermal limit as the maximum clock. That
  value is never saved as the old one.
- **Not touched:** thermal trip points, charge voltage and charge current, sleep on the charger, PackageKit, the modem.

**Torch by keys is not included.** The known way is volume up plus power, through `hkdm`. It needs the volume keys polled in the dark, the
power key would also switch the screen, and the lamp has a single strong level with no sign to user space that it was left on.

## Tests

```
python3 tests/test_dark.py         # needs python3-module-dbusmock; private buses, about 70 s
python3 tests/test_helper.py       # the same, a false /sys, about 20 s
python3 tests/test_freeze.py       # as a user in a session: pauses a real unit with the real systemd
sudo bash tests/test_install.sh    # a false / tree, real "systemctl --root="; compares it before and after
```

To try on the phone, in this order:

1. `install.sh status`, then the volume keys and the power key after the screen has been dark for a minute.
2. Sleep: power key at 5, 59 and 61 s. Then music, Bluetooth music, a hotspot, a download, ssh.
3. A phone call at the ear for two minutes.
4. A browser with a video: dark, lit, does it go on?
5. Power Saver on and off, `install.sh status` each time.
6. `install.sh off`, `status` again.

License: GPL-3.0-or-later.
