# Findings

Measured on one PinePhone Pro in December 2026 unless a source is given. "Not tried" means just that.

## Interface

- **librsvg without optimization.** ALT's `%meson` passes `-Doptimization=2` but leaves `debug=true`, so cargo uses its `dev` profile. The wrapper then sets
  `CARGO_PROFILE_DEBUG_OPT_LEVEL`, while cargo reads `CARGO_PROFILE_DEV_OPT_LEVEL`. Every program with SVG icons pays. Worth a check in other distributions.
- GTK repositions the hidden context menu of every app button at each scroll step.
- App icons were decoded in the middle of the first scroll.
- What is left of the time in the app list is about half pixman, copying pixels: phosh is drawn by the CPU, only phoc uses the GPU.
- greetd waits 5 s for the greeter's gnome-session after the PIN.
- iio-sensor-proxy polls the accelerometer every 0.7 s, and phosh scaled the full wallpaper anew at each turn, in its main loop.

## Heat and speed

- The big cores were held below 1.5 GHz for 53 % of the time awake, the small ones below 1.0 GHz for 41 %, compiling and tests included. 1.0 and 1.5 GHz are the
  rated clocks of the RK3399S, there is no hidden reserve.
- The top step of the big cores costs 18 % of their power for 6 % of speed (calculated from the device tree).
- Screen off but awake the phone takes about 2.3 W; megi measured 1.5 W. Switching things off one by one: Wi-Fi 0.26 W, USB3 allowed to sleep 0.1 W,
  Bluetooth 0.08 W, sensors and a lower CPU clock next to nothing. About 2 W remain with the memory and the board.
- The memory always runs at 800 MHz. Scaling needs a boot firmware with Rockchip's own TPL. **Do not just enable the node in the device tree**:
  by megi's notes the phone locks up on boot.
- The energy aware scheduler is off, probably because of the `ondemand` governor; `schedutil` may turn it on. No gain measured.
- `CONFIG_RT_GROUP_SCHED=y` keeps PipeWire from real-time priority. `rt_group_sched=0` on the kernel command line should help. Not tried.

## Sleep

- Deep sleep works and takes about 40-70 mA, that is 2 % an hour or less.
- Wi-Fi is back 5-9 s after waking. Once NetworkManager gave up after a series of rejected connections and stayed off until Wi-Fi was toggled by hand.
- About 2 s of those are brcmfmac surveying every channel for wpa_supplicant. Returning `-EOPNOTSUPP` from `brcmf_cfg80211_dump_survey()` outside AP mode
  should save them. Not tried.

## Battery gauge

- After a full charge the driver takes whatever current flows for zero and **stores** it. In one evening it stored values from 26 to 202, a spread of 530 mA.
  With a bad one the gauge counted 330 mA in sleep instead of about 65, and the percentage after waking was fiction.
- After a sleep it may correct itself by an old voltage: 91 % at 3.7 V.
- **The battery's temperature is a constant**, 20.0 degrees. A sensor is wired, but without a table in the device tree the driver does not read it.
- The alarm for a low battery (3.4 V) only prints a line.
- megi has rewritten the driver in his later branches, with a table for the sensor. Backport not tried.

## Modem

- eg25-manager gives ModemManager 9 s after waking and then resets the modem. ModemManager needs about 22 s. In 25 of 25 wakes a healthy modem was reset.
  `recovery_timeout = 30`, see `config`.
- Kernels with the ring key in the device tree (`gpio-key-ri`) are meant for eg25-manager. Do not enable `CONFIG_MODEM_POWER` along with it.

## Described wrongly or not at all in the device tree

Not tried, all of it:

- Proximity threshold 100, while 67 is read with nothing near. Mainline has 300.
- The button of a headset is wired (`HP_HOOK` on ADC channel 2) but has no node.
- The accelerometer's Z axis has the opposite sign to mainline.

## Camera

- The front sensor's own pixel filter smears the noise along the rows at high gain. Linux 0003.
- The rear sensor states 508.8 Mpixel/s in full size and runs at 489.6: exposures are 3.9 % longer than programs think.
- The rear sensor can do 2x2 binning at 60 frames a second by its data. Linux 0004, never run.
- The motion sensor is one chip with one stream for one reader. Let iio-sensor-proxy poll it (`IIO_SENSOR_PROXY_TYPE=iio-poll-accel`) and the stream is free
  for a camera with stabilisation.
