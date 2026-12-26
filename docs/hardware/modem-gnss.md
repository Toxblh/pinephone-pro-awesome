# Modem and GNSS (Quectel EG25-G)

The modem is switched on, visible on USB and asleep 99.95 % of the time, so it costs almost nothing now. It started in airplane mode every time until 26 December 2026 (gap 2, fixed), and it reports no SIM, so calls, SMS and data have never worked or been tested here.
The main work left: take it out of airplane mode, keep it alive across deep sleep (now it is lost and found again at every wake, about 22 s), and make power-off really power it off.

Marks: [M] measured or read on the phone, [C] read in code, [D] datasheet or schematic, [I] inference, [?] not established.

## What it is

- Quectel EG25-G, LTE Cat 4 module (150 Mbit/s down, 50 up), 3G and 2G, voice, and a GNSS receiver: GPS, GLONASS, BeiDou, Galileo, QZSS [D, hardware design V1.6]. Inside is a complete Linux computer (Qualcomm 9x07) with its own closed firmware.
- Firmware here: stock, `EG25GGBR07A08M2G_30.202.30.202`, carrier profile `ROW_Generic_3GPP` [M].
- Schematic: sheet 20 "4G Module"; the control pins are on sheet 4 (GPIO0) [D].

| Signal | Phone side | Module pin | Notes |
|---|---|---|---|
| USB 2.0 | USB host 1 (`fe3c0000.usb`, EHCI) | USB_DP / USB_DM | data, QMI, AT, GNSS text (NMEA) [M] |
| VCC_4G | GPIO4_C7 opens a MOSFET from VCC_SYS | VBAT, 3.3-4.3 V, 2.6 A peak | It is a load switch, not a 3.8 V regulator as the device tree suggests [D] |
| VCC_4G_5V | GPIO1_C7 opens a MOSFET from VCC5V0_SYS (RK818 boost) | USB_VBUS | only tells the module that a USB host is present [D] |
| 4G_RI | GPIO0_A1 | RI | wakes the phone; low = event; pulled up to the module's own 1.8 V [D] |
| 4G_DTR | GPIO0_A3 | DTR | high = the modem may sleep [D] |
| 4G_DISABLE | GPIO0_B0 | W_DISABLE# | low = airplane mode, if that function is enabled; no inverter on the Pro [D] |
| AP_READY | GPIO0_B4 | AP_READY | low = the phone is awake, with our settings |
| 4G_REG_ON | GPIO0_B5, through a transistor | PWRKEY | power button of the module |
| 4G_RST | GPIO3_B0, through a transistor | RESET_N | |
| 4G_Status | GPIO3_A6, pull-up 33 k to VCC3V3_S3 | STATUS | low = running |
| 4G_WAKEUP_OUT | GPIO0_A2 | WAKEUP_IN | **not connected**: R185 is marked NC [D] |
| UART3, 4 wires | `/dev/ttyS3`, level shifter U42 | main UART | AT commands from eg25-manager [M] |
| PCM + I2C | ALC5616 codec, which belongs to the modem | PCM, I2C | analogue sound goes on to the phone's codec (IN3 and LOUT). The codec's master clock input from the phone is not fitted (R194 is DNP), so it needs no clock from us [D] |
| SIM | slot | USIM | USIM_PRESENCE (card detection) has no net, so no hot-plug: restart the modem after inserting a SIM [D] |

The hardware privacy switch SW-6 is in the VCC_4G switch circuit, so it cuts the modem **and** GNSS together [D].

## Is it on now, and what does it cost

State read on an idle phone after 16.8 h of uptime:

- `eg25-manager` enabled and running; modem on USB as 2c7c:0125; drivers `option` ×4 and `qmi_wwan` [M].
- ModemManager: `failed`, reason `sim-missing`, power state `low` [M].
- USB: the device was active 28 s out of 60,387 s; its host controller is suspended too [M]. DTR is high and `QSCLK=1` was accepted, so all three datasheet conditions for modem sleep are met [M, D].
- CPU: ModemManager 0.8 s and eg25-manager 0.35 s in 16.8 h [M]. No wasted work.
- UART3 is held open, so its controller and clock never stop [M]. The cost is probably tiny [?].

Quectel's typical current [D, tables 35 and 36], converted at 3.8 V:

| State | mA | mW |
|---|---|---|
| Off (PWRKEY off, supply on) | 0.015 | 0.06 |
| Asleep, radio off (CFUN=0, USB disconnected) | 1.8 | 7 |
| Asleep on LTE, PF=64, USB suspended | 3.4 | 13 |
| Asleep on 2G / 3G, USB suspended | 2.5 / 2.9 | 10 / 11 |
| Registered on LTE but **not** asleep, USB disconnected / connected | 18 / 29 | 68 / 110 |
| GNSS tracking, passive antenna, open sky | 30 | 114 |
| GNSS searching | 47 | 179 |
| LTE upload at full power | 600-750 | 2300-2850 |

- Our present state (radio off by airplane mode, asleep) should be near the 7 mW line [I]. Its real draw was never measured separately [?].
- Compared with deep sleep of the whole phone (40-70 mA), a healthy sleeping LTE modem adds 5-9 %. A modem that does not sleep adds 18-29 mA, that is 25-70 % [I from D].
- With screen off, an app with GNSS running gave 2.00 W; two runs without it gave 1.84 and 1.89 W [M]. The difference fits the datasheet, but the CPU load also differed, so it is not a clean measurement.

## What it can do

| Capability | Datasheet / Android phone | In our kernel and system | Used here now |
|---|---|---|---|
| LTE / 3G / 2G data | Cat 4 | yes, QMI (`wwu1i4`) | never, no SIM |
| Voice and VoLTE | yes; VoLTE per carrier profile | yes, `ims` = 1 | never tested |
| SMS / MMS | yes | yes | no: the Chatty and mmsd-tng user services are off |
| Sleep while registered | 3.4 mA on LTE | yes, `QSCLK=1` | yes, without network |
| Wake the phone by a call or SMS | RI pin | yes, `gpio-key-ri` on GPIO0 (a bank that can wake the chip) | armed, never tested with a call |
| Stay connected while the phone sleeps | normal in Android | **no**: the USB device is lost and found again | gap 1 |
| USB remote wake-up | yes | enabled for normal USB suspend | yes |
| Hold messages while the phone sleeps | AP_READY, up to 15 | yes, `apready` = 1 | armed |
| GNSS | 5 systems, 2.5 m | GPS + GLONASS set here | heard 2-3 satellites, no fix in 10 min in one run |
| GNSS start with XTRA help data | cold 33 s → 10 s, open sky | upload works | yes, uploaded at each boot |
| GNSS help from the network (SUPL) | yes | possible, off | no, for privacy |
| Airplane mode by a pin | W_DISABLE# | pin held low all the time | **yes, by mistake**: the radio is off, gap 2 |
| Fast power-off | `fast/poweroff`, about 1 s by megi's notes | set to 0 | gap 3 |
| Digital call sound over USB | `usbcfg` has a UAC (USB audio) field | not used, sound goes the analogue way | no |

## Driver

There are two ways to control the module. They take the same GPIOs and the same UART, so only one can be used.

| | eg25-manager (used here) | megi's `modem-power` |
|---|---|---|
| Where | userspace, 0.5.2-alt5 | kernel, `drivers/misc/modem-power.c`, 2045 lines |
| Supply rails | cannot switch them; `regulator-always-on` in ALT's tree | off when the modem is off |
| W_DISABLE# | requested as output, never set, so stays low = airplane mode [C, M] | driven high; `airplanecontrol` = 1 |
| Before sleep | sets AP_READY | sets AP_READY and turns on `urc/cache` |
| After waking | waits for ModemManager, else resets USB | turns the cache off after 1 s |
| Power-off | waits 30 s, then reset pin | `fast/poweroff` = 1, waits for STATUS up to 30 s, cuts the rail |
| Kill switch, rfkill | no rfkill, so airplane mode misses the modem ([issue 32](https://gitlab.com/mobian1/eg25-manager/-/issues/32)) | `killswitched` file and rfkill |
| GNSS help data | yes | no |

- **Our kernel** (6.18.29-pine-alt1): `CONFIG_MODEM_POWER` is not set, no modem node; `option` and `qmi_wwan` are modules, so they can be replaced without a new kernel [M]. [Its `option.c`](https://git.altlinux.org/gears/k/kernel-image-pine.git?a=blob_plain;f=drivers/usb/serial/option.c;hb=refs/tags/kernel-image-pine-6.18.29-alt1) already has megi's `reset_resume` line; [its `qmi_wwan.c`](https://git.altlinux.org/gears/k/kernel-image-pine.git?a=blob_plain;f=drivers/net/usb/qmi_wwan.c;hb=refs/tags/kernel-image-pine-6.18.29-alt1) does not set DTR again after a reset [C].
- **Mainline**: has the USB drivers, but no modem parts in the PinePhone Pro device tree. A [patch of January 2026](https://lkml.iu.edu/2601.1/03435.html) adds the rails, always on, like ALT.
- **megi 7.3**: the fullest. Besides `modem-power` it has two small USB patches that mainline does not have: `reset_resume` in `option.c` (also in his 6.18 and in our kernel), and a new `reset_resume` in `qmi_wwan.c` that sets DTR again (only in 7.3) [C].
- **Rockchip BSP**: `drivers/net/lte/lte_rm310.c`, 247 lines, only drives supply, power and reset GPIOs of another module. Nothing to take [C].
- **Closed parts**: the whole module firmware. The [community firmware](https://github.com/the-modem-distro/pinephone_modem_sdk) 0.8.0 (May 2024) replaces its Linux side; the radio (ADSP) and TrustZone stay closed. It lowers the minimum clock to 100 MHz (stock 800 awake, 400 asleep) and by default keeps no state, so a sudden power cut does no harm. Its authors still list USB resets as unsolved and ask for new power measurements. No numbers were found that show it saves power on this phone [?].

## Gaps

**1. The modem is lost at every deep sleep.** [M] After 23 of 23 deep sleeps with the modem on, the kernel logged `USB disconnect` and found a new device; ModemManager then starts from zero and is ready about 21-22 s after waking. When the phone sleeps again after 10-15 s, as often happens in use, it is never ready. Reasons [C]:
  - the udev rule of eg25-manager sets `power/persist` = 0 for stock firmware;
  - `persist` = 1 alone would make it worse: our `option` survives a bus reset, but `qmi_wwan` does not set DTR again, and then this modem stops answering QMI without any error (megi's comment in the patch).
  
  ModemManager already runs with `--test-quick-suspend-resume` [M], which needs the device to survive. The earlier fix (`recovery_timeout` = 30 s) works: 0 forced resets in 23 later wakes, compared with 25 of 25 before [M]. It removes the harm, not the 22 s.

**2. The modem is in airplane mode.** At all 12 logged starts the module says `+CFUN: 4` right after `RDY`, before ModemManager touches it, and never `+CFUN: 1`; once it also sent `+QIND: airplanestatus,1` [M]. `4` means radio off, and by the manual `airplanestatus` is sent only when `airplanecontrol` is enabled and the W_DISABLE# pin is low [D]. Our pin is low: GPIO0_B0 reads `out lo`, owner eg25-manager [M]. So the module obeys the pin and keeps its radio off [I from M and D]; the setting itself was not read back.
  - eg25-manager stopped driving this pin high in [commit 99aa7e2b](https://gitlab.com/mobian1/eg25-manager/-/commit/99aa7e2bf7c3b93a84929ebc1ddc46ae881fde65), yet still requests it as an output, which gives 0 [C].
  - The factory default of `airplanecontrol` is off, but the module **saves** the value, and megi's `modem-power` writes 1 [C, D]. ALT 6.6 to 6.12.0 had that driver. Who set it on this phone is not known [?].
  - With this setting the module does not let `AT+CFUN=1` end airplane mode while the pin is low [D]. So a good SIM would still get no network.
  - **Fixed on 26 December 2026** with `airplanecontrol` = 0 in [the config](../../config): the next start says `+CFUN: 1` [M]. A network with a SIM is still to be tried.
  - It does not explain "no SIM": in `CFUN=4` only the radio is off, the SIM works [D].

**3. Power-off fails and reboots leave the modem running.** [M] In all logged stops the 30 s wait ends without "successfully powered down", then the reset pin is pulled. The datasheet gives **at least 29.5 s** from releasing PWRKEY to off, so the 30 s loop ends right at the edge [D]. After a quick reboot the log then says "STATUS is low, modem already powered" (3 of 3 starts about 40 s after the stop). Likely the module boots again by itself when the reboot lets go of the reset pin [I]. So:
  - every shutdown is 30 s longer, for nothing;
  - the module is reset while writing its flash, which the datasheet warns about;
  - the next boot gets a modem in an old state. Another Pro owner measured silent first calls in 3 of 3 such boots, and 10 of 10 good ones after a modem reset ([giorez](https://codeberg.org/giorez/pinephone-pro-fixes));
  - after `systemctl stop` the module is held in reset with its supply on, not switched off [I]. Its draw in that state is unknown [?].

**4. No SIM is seen.** [M] `+CPIN: NOT INSERTED` at every start. Empty slot or unread card: only looking decides.

**5. Incoming SMS would be silent.** [M] Chatty's daemon does not run; its service and mmsd-tng are disabled.

**6. Call sound is untested, and the microphone is set too high.** `VoiceCall.conf` sets `ADC Capture Volume` to 160 with the comment "0dB", but the control ends at 127 = +30 dB [M]; the normal profile `HiFi.conf` uses 47 = 0 dB. Two sources report a distorted microphone on the Pro: giorez settled on 25 % (value 30), the community firmware guide lowers `IN1 Boost`. The second should not matter here: in this file the internal microphone is the digital input DMIC1, not IN1 [C]. Also both WirePlumber and callaudiod switch the call profile.

**7. The phone's codec may have no correct clock in a call.** The microphone reaches the modem through the digital part of the ALC5640, which needs its master clock `SCLK_I2S_8CH_OUT`. `rt5640_set_bias_level()` switches this clock on when the codec leaves idle, but its rate is set only when a sound stream opens (`rt5640_set_dai_sysclk()`) [C]. A call opens no stream by itself: the sound passes through the codec. After a deep sleep the other side may then hear nothing [I]. This fits an outside report: 3 of 3 first calls after waking were silent for the other side, and 12 of 12 calls were good with a service that opens the microphone and an output for 2 s (giorez). The modem's own codec is not involved: its clock link to the phone is not fitted. Not tested here [?].
A second, separate suspect is the divider of the digital microphone in the first call after **boot** ([audio.md](audio.md), gap 6). Neither is proven, so test both cases.

**8. GNSS runs with old settings.** [C] Our 0.5.2 uses GPS + GLONASS and the 7-day `xtra2.bin`. Newer eg25-manager code adds BeiDou and QZSS and uses the 24-hour file `xtra3grc_24h.bin`. The help data is fetched once per start or wake, over any network, also mobile ([issue 18](https://gitlab.com/mobian1/eg25-manager/-/issues/18)).

**9. The 5 V boost stays on for the modem's USB sense pin.** `vcc_4g_5v` is always on and is one of the users of `vcc5v0_sys` [M]. Others are the USB PHYs and the codec speaker supply, so the modem alone does not decide. The cost of the boost is not measured [?].

**10. Never used**: SUPL, modem-side firewall and always-on data (community firmware), the modem's echo and noise profiles for earpiece, headset and loudspeaker (`AT+QAUDMOD`), call sound over USB, ADC inputs, the module's Bluetooth UART and SDIO pins (not wired).

**GNSS without a SIM works.** ModemManager starts GNSS in the `failed` state [M], and geoclue's current code offers a modem's GPS even when the modem is not enabled [C]. With no fix in the only long test, the open question is the place (indoors or not) and the antenna, not the software.

## What it can be used for

- A normal phone: calls, SMS, data, hotspot, and VoLTE where the operator allows it.
- Position without Google and without a SIM; time from satellites.
- Waking a sleeping phone for a call or SMS for about 3.4 mA. This is the way to "always reachable" that Wi-Fi cannot give at such a price.
- Cell-tower position as a cheap first guess (geoclue has `3g` switched off now).
- With community firmware: alarms and calls handled in the modem while the phone sleeps.

## Improvements

**1. Take the modem out of airplane mode (nothing else on the network side can work before this).**
- Change: in `/etc/eg25-manager/pine64,pinephone-pro.toml` add an `[at]` section with the whole system `configure` list plus `{ cmd = "QCFG", subcmd = "airplanecontrol", value = "0" }`, then restart the modem. A `configure` list in `/etc` **replaces** the system list, so copy all of it. Use `value`, not `expect`: `expect` only looks for the text "0" anywhere in the answer, and the answer also holds the pin state. Cleaner for everybody: set the `disable` line high on the Pro in `gpio.c`.
- To see the present value first: `AT+QCFG="airplanecontrol"`. The answer should be `1,1` or `2,1`.
- Gain: the radio can work at all. Risk: very low for the module, but without a SIM a module with its radio on uses more (18 mA instead of 1.8 if it does not sleep [D]). So do it together with the SIM, or check that ModemManager puts it back to power state `low`.
- Test, no SIM needed: at the next start the log must say `+CFUN: 1`, not `+CFUN: 4`. Then registration with a SIM. Needs: root.

**2. Keep the modem across sleep (worth most once a SIM is used).**
- Change: take one patch of megi's 7.3 into 6.18.29: in `drivers/net/usb/qmi_wwan.c` add `qmi_wwan_reset_resume()` with the `nopm` form of `qmi_wwan_change_dtr()`. `option.c` needs nothing. Build only this module. Then add `/etc/udev/rules.d/81-modem-persist.rules`: `ACTION=="add", SUBSYSTEM=="usb", ENV{DEVTYPE}=="usb_device", ATTR{idVendor}=="2c7c", ATTR{idProduct}=="0125", ATTR{power/persist}="1"`. Do not add the rule without the module.
- eg25-manager accepts this: if ModemManager still has its modem object at waking, `signal_cb()` in `suspend.c` finishes at once and starts no recovery timer [C].
- Gain: modem usable at once instead of after 22 s; less awake time per wake. Expected from the code, not measured.
- Risk: medium. The stock firmware may keep dropping off USB. Undo: delete the rule, load the old module.
- Test: 20 sleeps of 60 s through logind. Good: no new `USB disconnect`, same ModemManager object number, `mmcli -m any` answers within 2 s.
- Needs: one kernel module, no hands.

**3. Make power-off clean.**
- Change: in `quit_app()` (`src/manager.c`) wait up to 45 s instead of 30, **and** add a systemd drop-in `TimeoutStopSec=60`: the limit is 45 s on this phone [M], so systemd would kill the daemon first. Then try `fast/poweroff` = 1 as megi does; that also makes shutdown about 30 s shorter. Known side effect: with fast power-off the module's own restart (`AT+CFUN=1,1`) is broken by megi's notes, so send 0 before such a reset. The `configure` list also sets `fast/poweroff` back to 0 at each start; change that line too.
- Gain: no resets while flash is written, a fresh modem at each boot, 30 s faster shutdown with the second step. Risk: low.
- Test: stop the service; the log must say "Modem successfully powered down"; after a reboot it must say "Starting modem...", not "already powered". Needs: a rebuilt package.

**4. SIM and first real test.** Hands: look at the slot, insert a SIM, check switch 1, restart the modem. Then: call both ways, SMS, data, and a call to the sleeping phone 20 times.

**5. SMS alerts.** `systemctl --user enable --now sm.puri.Chatty-daemon.service` (and `mmsd-tng` for MMS). No measurable cost expected [I]. Test: SMS with the app closed and with the phone asleep.

**6. Call microphone.** In `VoiceCall.conf` set both capture volumes to 47 (0 dB). **The file alone may not be enough:** WirePlumber's source volume is 1.0, which puts the same control back to the top of its range ([audio.md](audio.md), gap 1). So also `wpctl set-volume @DEFAULT_AUDIO_SOURCE@ 0.32`, and read the control during a call. Then adjust by ear. Gain: no distortion, by two reports. Needs a SIM for the test.

**7. Set up the codec clock for calls.** Simple form: a user service that opens a silent output and the microphone for 2 s after waking and at the start of each call; giorez publishes one, `call-audio-clock`. Clean form: a kernel change that sets the rate of `SCLK_I2S_8CH_OUT` again after waking, without waiting for a stream. Gain: no silent calls, if the explanation holds. Risk: low. Test: 10 calls straight after waking with it and 10 without; in each, read `clk_i2sout` in `/sys/kernel/debug/clk/clk_summary`. Needs a SIM.

**8. Update eg25-manager to current git** (BeiDou, QZSS, 24-hour XTRA). Gain: more satellites and a fresher start; size unknown. Test: time to first fix outdoors, three cold starts each way. Needs hands (going outside).

**9. No SIM and no GNSS wanted? Then switch the module off.** Clean power-off (item 3) saves about 7 mW, 2.5-4.5 % of deep sleep [I from D]. To cut the rail fully, the device tree must drop `regulator-always-on` from `vcc_4g` and `vcc_4g_5v`. Low worth.

**Leave alone**
- `QSCLK=1`. Setting 0 reduced USB drops for one owner (9 of 50 wakes against 0 of 34, later 1 of 30; [issue 52](https://gitlab.com/mobian1/eg25-manager/-/issues/52)), but by the datasheet it costs 15-26 mA more, all night. This phone shows 0 such drops ("disabled by hub") in 48 wakes [M].
- `modem-power`: good code, but it needs the device tree node back and eg25-manager removed.
- Flashing community firmware: a broken flash needs test points inside the phone. Consider it only if item 2 fails.
- Forcing VoLTE everywhere: it can break emergency calls with some operators ([issue 41](https://gitlab.com/mobian1/eg25-manager/-/issues/41)).

## Sources

- [Quectel EG25-G Hardware Design V1.6](https://www.quectel.com/content/uploads/2021/03/Quectel_EG25-G_Hardware_Design_V1.6.pdf): sleep, power-off timing, tables 26, 35, 36
- [Quectel QCFG AT Commands Manual V1.0](https://quectel.com/content/uploads/2024/02/Quectel_EC2xEG2xEG9xEM05_Series_QCFG_AT_Commands_Manual_V1.0.pdf): `apready`, `airplanecontrol`, `fast/poweroff`, `urc/ri/ring`, `usbcfg`
- PinePhone Pro schematic 20211127, sheets 4 and 20
- [megi: modem-power.c](https://codeberg.org/megi/linux/src/branch/orange-pi-7.3/drivers/misc/modem-power.c), [option.c](https://codeberg.org/megi/linux/src/branch/orange-pi-7.3/drivers/usb/serial/option.c), [qmi_wwan.c](https://codeberg.org/megi/linux/src/branch/orange-pi-7.3/drivers/net/usb/qmi_wwan.c)
- [Mainline option.c](https://github.com/torvalds/linux/blob/master/drivers/usb/serial/option.c), [qmi_wwan.c](https://github.com/torvalds/linux/blob/master/drivers/net/usb/qmi_wwan.c), [USB core driver.c](https://github.com/torvalds/linux/blob/master/drivers/usb/core/driver.c)
- [Mainline rt5640.c](https://github.com/torvalds/linux/blob/master/sound/soc/codecs/rt5640.c)
- [Rockchip lte_rm310.c](https://github.com/rockchip-linux/kernel/blob/develop-4.19/drivers/net/lte/lte_rm310.c)
- [eg25-manager](https://gitlab.com/mobian1/eg25-manager): `src/gpio.c`, `src/manager.c`, `src/suspend.c`, `udev/80-modem-eg25.rules`
- [geoclue gclue-modem-manager.c](https://gitlab.freedesktop.org/geoclue/geoclue/-/blob/master/src/gclue-modem-manager.c)
- [Community firmware: settings](https://github.com/the-modem-distro/pinephone_modem_sdk/blob/HEAD/docs/SETTINGS.md)
- [giorez: PinePhone Pro fixes](https://codeberg.org/giorez/pinephone-pro-fixes)
- [PINE64: PinePhone Pro modem](https://pine64.org/documentation/PinePhone_Pro/Modem)
