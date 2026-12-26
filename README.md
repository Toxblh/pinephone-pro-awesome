# pinephone-pro-awesome

Patches, settings and measurements that make a PinePhone Pro (RK3399S) faster, cooler and handier.
Made on ALT Mobile p11: kernel 6.18.29-pine, phosh 0.49, GTK 3.24.51. Most of it is not tied to ALT, and the phosh and GTK
parts help other phones too.

## What there is

| Series | What it does | State |
|---|---|---|
| [phosh-0.49](patches/phosh-0.49) + [gtk-3.24.51](patches/gtk-3.24.51) | less CPU work per frame, app icons decoded ahead, faster rotation | in use on the PinePhone Pro |
| [phosh-0.59](patches/phosh-0.59) + [gtk-3.24.52](patches/gtk-3.24.52) | the same for newer versions | in use on a OnePlus 6T |
| [librsvg-alt](patches/librsvg-alt) | ALT p11 ships librsvg without optimization: SVG icons about 10 times slower | in use |
| [iio-sensor-proxy-3.7](patches/iio-sensor-proxy-3.7) | the screen notices a turn in about 0.1-0.2 s, not in up to 0.7 s | in use, gain not measured |
| [linux 0001, 0002](patches/linux-6.18-pine) | double tap to wake by the touch controller itself, with the phone asleep | **experiment**: works from light sleep only; in deep sleep the chip sees the tap, the processor does not |
| [linux 0003](patches/linux-6.18-pine) | front camera: a switch for the sensor's pixel filter, which smears detail in the dark | in use by [camera-ppp](https://github.com/Toxblh/camera-ppp) |
| [linux 0004](patches/linux-6.18-pine) | rear camera: 60 frames a second | **experiment**, builds, never run on a phone |
| [linux-6.18.29-ppp1](patches/linux-6.18.29-ppp1) | whole kernel series: less power with the screen dark, clean wake-ups, real battery temperature, faster USB-C | in use; of the USB-C part only a plain charger was tested |
| [feel-0.49](patches/feel-0.49) | touch, lock screen, double press of the power key opens the camera, double tap wakes the dark screen | in use |
| [power](power) | sleep soon after dark, paused browsers, timed wake for messages, kernel settings | in use |
| [config](config) | see below | see below |

What was found along the way, with numbers: [docs/findings.md](docs/findings.md).
What else a phone could do, as Android does: [docs/ideas.md](docs/ideas.md).
Every chip of the phone, what it can do, what drives it and what is missing: [docs/hardware](docs/hardware/README.md).

## Results

PinePhone Pro, 720x1440 at scale 2, real touches through uinput, frames counted at the display:

| | stock | patched |
|---|---|---|
| app list: CPU of phosh per frame | 6.8-7.6 ms | 5.5-6.0 ms |
| app list: frames a second | 58.6-59.5 | 60 |
| top panel: CPU of phosh per frame | 6.5 ms | 2.7 ms |
| top panel: frames a second | 56.6-57.4 | 58.4-59 |
| home screen fold: CPU of phosh per frame | 7.0-8.2 ms | 6.8-7.3 ms |
| 94 SVG app icons | 13-14 s | 1.3 s |
| the greeter closes after the PIN | 5.0 s | 1.65 s |
| from PIN to a ready phosh | about 10.5 s | 7.3 s |

OnePlus 6T, 1080x2340 at 60 Hz, frames a second: list 40-43 -> 48-51, top panel 47-48 -> 49-54. With a minimum clock hint for
phosh and phoc on top (`uclampset -a -R -m 700`, needs `CONFIG_UCLAMP_TASK`): 59-60 and 58. What that costs in battery is not measured.

Rotation: before, the picture froze for 344-634 ms and settled after 653-1061 ms, a third of that time spent scaling the wallpaper.
There is no clean measurement after the change yet.

## Use

Each directory in `patches` is a series for `git am` (or `patch -p1`), in order, on top of the version in its name. The librsvg one is for the
spec file of ALT's package. The whole series are tested, not every step of them.

What you will see change in phosh: no shadow around slider knobs, the top bar switches without a crossfade, the lock screen arrow pulses fewer times.
Leave out 0006-0008 if you want those back. phosh 0003 needs the second GTK patch to have an effect and does no harm without it.

The base of `linux-6.18-pine` is ALT's kernel-image-pine 6.18.29-alt1, whose touch driver is the one of megi's `orange-pi-6.18`. 0001 and 0004
do not apply to plain Linux.

### Settings

| File | Goes to | Why |
|---|---|---|
| `zram-swap.service` | `/etc/systemd/system/` | compressed swap in memory before the swap file: 407 MB of phosh had been on the eMMC |
| `pine64,pinephone-pro.toml` | `/etc/eg25-manager/` | the modem is no longer reset 9 s after every wake, while ModemManager is still busy with it; and it starts with its radio on, not in airplane mode |
| `phrog-greetd-session` | in place of `/usr/libexec/phrog-greetd-session` | greetd waited its full 5 s for a session that had nothing left to do |
| `50-wifi-retry.conf` | `/etc/NetworkManager/conf.d/` | **not tried yet**: Wi-Fi was once given up for good after a few rejected attempts on waking |

### Double tap to wake

Read [docs/double-tap-wake.md](docs/double-tap-wake.md) first. `tools/double-tap-wake/build.sh` builds the module and the device tree,
`install.sh on` adds a **separate boot entry** with its own initrd and device tree, `install.sh off` removes it. The usual entry stays as it was, but
the new one becomes the default: have ssh working. The patch never writes the controller's configuration, and neither should you: the layout
for this chip is not public and a bad one may leave the phone without touch.

## See also

- [camera-ppp](https://github.com/Toxblh/camera-ppp), [gallery-ppp](https://github.com/Toxblh/gallery-ppp), [stevia-touch](https://github.com/Toxblh/stevia-touch): camera, gallery and keyboard
- [megi's kernel](https://codeberg.org/megi/linux) and [notes](https://xnux.eu/log/), the ground under all of this
- [PINE64 wiki](https://wiki.pine64.org/wiki/PinePhone_Pro)
- [eg25-manager](https://gitlab.com/mobian1/eg25-manager)

## License

Every patch is under the license of the project it changes: Linux GPL-2.0, phosh GPL-3.0-or-later, GTK and librsvg LGPL-2.1-or-later,
iio-sensor-proxy GPL-3.0. Everything else here: GPL-3.0-or-later. No warranty: these are patches for a phone you may need tomorrow.
