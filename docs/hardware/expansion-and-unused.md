# Expansion pins and unused blocks

Six pogo pins under the back cover (I2C, interrupt, 5 V in, 5 V out, ground) are the only expansion port besides USB-C. Most RK3399 blocks that this phone does not use have no wire at all, and they are already switched off.
Three things are worth work: a board thermometer nobody reads, the keyboard case power manager (off in the build, and off by default in its own code), and a USB controller that runs with nothing on it.

Marks: [M] read or measured on the phone, [C] read in code, [D] datasheet, manual or schematic, [I] conclusion, [?] not established. "Sheet" is a page of the phone schematic v1.0 of 27 November 2021.

## What it is

### Pogo pins (sheet 24) [D]

| Pin | Net | Goes to | Notes |
|---|---|---|---|
| 1 | TYPEC5V | VBUS_TYPEC, the same wire as USB-C VBUS | power **into** the phone; nothing separates it from the USB-C socket |
| 2 | VCC5V | VCC5V0_SYS, the RK818 5 V boost | power **out**; no switch of its own |
| 3 | SDA | GPIO3_B2, I2C5 | 2.2 ohm in series, 4.7 k pull-up to 3.3 V (sheet 11) |
| 4 | SCL | GPIO3_B3, I2C5 | the same |
| 5 | INT | GPIO3_A0 | 3.3 V bank; pull-up set in the device tree [C] |
| 6 | GND | ground | |

The nets are called I2C_SDA_HDMI and I2C_SCL_HDMI, a left-over name. In Linux the bus is `ff140000.i2c`, `/dev/i2c-5` [M].

The 5 V output is always on: `boost_otg` and `vcc5v0_sys` are `regulator-always-on` and stay on in suspend [C]. A cover therefore draws power day and night unless it sleeps by itself.

### Accessories

| Cover | Inside | On the bus | Software |
|---|---|---|---|
| Keyboard case | EM85F684A controller, IP5209 power bank chip, 6000 mAh battery (22 Wh) [D] | 0x15 keyboard; 0x75 IP5209, reached through the keyboard controller [C] | drivers in the kernel; the power manager is only in megi's tree |
| LoRa | Semtech SX1262 behind an ATtiny84 I2C-to-SPI bridge [D] | 0x28 [D, project READMEs] | user space only |
| Fingerprint | PixelAuth P2SD module behind an ATtiny84 [D] | bridge as above [D] | a Python draft; the libfprint driver was still in progress |
| Qi charging | HL6111 receiver, 5 W class [D] | SDA, SCL and INT are drawn on its schematic | none needed. PINE64 itself says **do not use it**: chips burned by reverse current |

### Other ports

- **USB.** No hub on the board. RK3399 has four USB 2.0 ports and two USB 3 ports. Wired: TYPEC0 (the socket) and HOST1 (the modem). Not wired: HOST0, TYPEC1, USIC (sheet 7) [D].
- **Debug UART.** UART2 on GPIO4_C3/C4 goes through the analogue switch U45 (UM4717) to the headphone socket. Privacy switch 6 chooses headphones or UART (sheet 22) [D]. The switch in the "off" position gives the UART. The bank runs at 3.0 V (sheet 11), so use a 3.3 V adapter, not 5 V [I]. PINE64 documents 1500000 baud [D]; our kernel uses 115200 [M].
- **Test points.** TP1 reset (sheet 4), TP8 on GPIO3_D6 (I2S0_SDO1, sheet 11), TP6 and TP7 volume keys (sheet 8), TP12 and TP13 battery, TP14 power key (sheet 13), TP22 the panel's frame signal FMARK, TP25 its ID pin (sheet 16), modem debug UART T6501/T6502 and USB_BOOT T6503 (sheet 20) [D].

## What it can do

| Block | By datasheet or Android | In our kernel | Used here now |
|---|---|---|---|
| Pogo I2C5 | up to 1 MHz bus in RK3399 | on, default speed | alive, nothing attached [M] |
| ADC, 10 bit, 6 channels | keys, headset button, thermistors | driver on | **only channel 1**, volume keys [C] |
| ADC channel 0 | board thermistor RT1, 10 k NTC with a 10 k 1 % pull-up to 1.8 V (sheet 8) | readable by anyone, described nowhere | no. It works: raw 387-400, steady [M] |
| ADC channel 2 | headset button (HP_HOOK) | not described | no. Raw 504 without a headset [M], which is its divider: 10 k to 1.8 V (sheet 8) and 10 k to ground (sheet 22) [D][I] |
| ADC channels 3, 4 | free, not wired (sheet 8) | - | no |
| Host USB 2.0 port 0 | one HS port | EHCI, OHCI and PHY on | runs, no wire [M][D] |
| USB3 port 2, Type-C PHY 1 | second full Type-C port | disabled | pads open, supplies not connected |
| PCIe 2.1 x4 | NVMe, Wi-Fi | disabled | supplies not connected (sheet 8) |
| Gigabit Ethernet | yes | disabled | its pins serve the modem UART, touch, pogo, vibrator |
| HDMI 2.0a | 4K60 | disabled | pads and supplies open (sheet 10) |
| eDP 1.3 | second internal screen | disabled | pads open (sheet 10) |
| Parallel camera and display bus | yes | - | 11 pins open; 2 used for the cameras (sheet 9) |
| I2S1, I2S2, SPDIF | more sound channels | disabled | I2S1 and SPDIF pins open; I2S2 is internal, for HDMI and DP |
| PWM0 | backlight | on | yes |
| PWM1 (GPIO4_C6) | any | disabled | the pin is the flash LED's enable, driven as plain GPIO |
| PWM2 (GPIO1_C3) | any | disabled | not wired |
| PWM3 (A: GPIO0_A6, B: GPIO1_B6) | any | disabled | pins serve the 5 V override and GPU_SLEEP |
| FM and NFC pins of the Wi-Fi module | FM_RX, N_I2C, N_WAKE | - | pins open (sheet 19), so neither can work |
| Cortex-M0 in the PMU domain | runs while the big cores sleep | not managed by Linux | firmware uses it for a moment around suspend [C] |
| Cortex-M0 in the PERILP domain | free helper core | - | no |
| Crypto engines, 2 | AES, DES, SHA-1, SHA-256, MD5, RNG | `rk3288-crypto`, on | 0 interrupts, 0 wake-ups in 16.5 h [M] |
| Hardware random generator | in the crypto block | `rockchip-rng` is built, but it knows only RK3568, RK3576 and RK3588 [C] | no |
| IEP | de-interlace, picture enhancement | no driver | off |
| Mailbox | messages to the M0 | driver built | no node |
| Watchdogs, 3 | reset after a hang | WDT0 on | not armed [M] |
| CoreSight and JTAG | trace and debug of all cores; JTAG for the big and little cores on the microSD pins GPIO4_B2/B3, for an M0 on B4/B5, for the PMU's M0 on GPIO1_B1/B2 [D] | `CONFIG_CORESIGHT` is off [M] | no. Of use only to firmware developers, with an adapter in the card slot; not tried [?] |
| DCF | a small engine that takes part in changing the memory clock: Rockchip's `rockchip_dmc.c` starts it if the device tree names it [C]. The manual shows little more than its address (`ff6a0000`) [D] | only its two clocks have names, no driver [C] | no. Open TF-A uses the PMU's M0 for this instead, see [memory-firmware-sleep.md](memory-firmware-sleep.md) [C] |

**Free GPIOs.** Not wired to anything: GPIO1_B5, C2, C3, C4, D0; GPIO2_A0-B2, D3; GPIO3_A2, A3, A7, D4, D5; GPIO4_A3-A7, C5 [D]. None has a test point, so without soldering to the BGA they are useless. TP8 (GPIO3_D6) is the only spare signal one can reach with an iron.

**What the unused blocks cost.** Nothing visible. No clock of PCIe, GMAC, HDMI, eDP, IEP, SPDIF, crypto or USB3 port 2 is in the list of running clocks; the domains `gmac`, `edp`, `tcpd1`, `iep` are off [M]. There is no saving left here, with one exception: USB host 0 (gap 3).

## Driver

| Part | File | Open? | Ours (6.18, megi + ALT) | Mainline | megi 7.3 | Rockchip BSP |
|---|---|---|---|---|---|---|
| Keyboard | `drivers/input/keyboard/pinephone-keyboard.c` | open; case firmware is open too | module with megi's changes, node present | driver yes, **no node for the Pro** | adds `disable_input`, `disable_fn`, a 100 ms wait | none |
| IP5209 | `drivers/power/supply/ip5xxx_power.c` | open | module, with megi's additions | no percentage, no USB input status, no charge inhibit | adds all three | none |
| Case power manager | `drivers/misc/ppkb-manager.c` | open | node present, **`CONFIG_PPKB_POWER_MANAGER` off** [M] | none | yes, the same file as in 6.18 | none |
| ADC | `drivers/iio/adc/rockchip_saradc.c` | open | on | same | same | same, plus a headset-button driver (`headset_observe`) |
| Thermistor on ADC | `drivers/hwmon/ntc_thermistor.c` | open | module built, no node [M] | same | same | - |
| Crypto | `drivers/crypto/rockchip/rk3288_crypto.c` | open | built in | same | same | also a random generator, `rockchip,cryptov1-rng` |
| IEP | `drivers/video/rockchip/iep` | open kernel part, private interface | none | none | none | yes |
| M0 | TF-A `plat/rockchip/rk3399/drivers/m0` | open in TF-A, closed in Rockchip's BL31 | firmware | - | - | firmware |

Most complete: megi's tree for the keyboard, Rockchip's for everything else in the chip. Mainline's device tree for this phone has no I2C5 and no USB host ports at all [C], so covers cannot work with it.

One published LoRa project says the pogo bus is `i2c@ff150000`. That is I2C6, whose pins are not wired here. Its recipe turns on **every** disabled node, which is why it appears to work. The right bus is `ff140000`, as the schematic, our tree and the Mobian LoRa project agree [C][D]. Do not copy that recipe.

## Gaps

1. **The board thermistor is not used.** RT1 sits on ADC channel 0 (sheet 8). No tree has a node for it: ours, megi 7.3 or mainline [C]. It reads sane values: raw 387-400 while the processor sensor showed 40.5-42.8 C, and the value does not change with the channel read before it, so it is not a floating input [M]. With 10 k and a typical beta of 3380-3950 that is **35-39 C** [I]. The exact part is not named on the schematic, and where it sits on the board is not known [?]. Android drives its limits from "skin" temperature, not from the chip; here only the chip sensor exists, so the phone cannot know how hot it feels in the hand.
2. **The keyboard case would be managed badly.** The case feeds the phone through the pogo pins, so USB-C detection never sees a charger and never sets an input limit. What the phone then uses depends on history [C]:
   - after a start with nothing in the USB-C socket it is 2.0 A, set by the PMIC core (`rk818_pre_init_reg[]`, `rk8xx-core.c`). The case battery then charges the phone battery, which wastes energy in two conversions [I];
   - after any USB-C charger was plugged in and out it is 450 mA (`rk818_usb_power_external_power_changed()`). At 5 V that is 2.25 W, less than the 2.3 W this phone takes with the screen off [M], so the phone battery drains while a 22 Wh battery sits below it [I].

   The manager sets 1.5 A, stops charging from battery to battery and uses the case battery first [C]. **It is also switched off by default**: `kbpwr_probe()` sets its "disabled" flag, so building it is not enough [C]. Turning the case off together with the phone is described in its comments, but `kbpwr_shutdown()` does not do it [C].
3. **USB host 0 runs with no wire.** `usb_host0_ehci` and `usb_host0_ohci` are "okay" [C]. The buses are suspended, but `hclk_host0`, `hclk_host0_arb` (74 MHz) and the 480 MHz clock of USB PHY 0 stay on [M]. The PHY clock is also held by the USB-C port, so removing host 0 alone does not stop it [C]. The host port of the PHY itself is already put to sleep by the driver when nothing is connected (`rockchip_usb2phy_sm_work()`) [C].
4. **Kernel messages wait for a serial port that nobody reads.** The device tree's `stdout-path` makes ttyS2 a kernel console at 115200 baud, and a login prompt runs on it [M]. An 80-character line takes about 7 ms to send [I]. During the start `quiet` lets only errors through; in the running system the console level reads 1, so only emergencies are printed [M]. The cost is therefore close to nothing after the start. What remains is a login prompt on the headphone socket, and a serial port that never sleeps while the prompt holds it open [M].
5. **A cover attached later is not found.** The keyboard driver looks for the case once, when it loads, and gives up [C]. There is no presence pin.
6. **GPIO3 cannot wake the phone from deep sleep** with the present firmware [M], so neither a key press on the case nor a LoRa message can, although the device tree marks the keyboard as a wake source. See [memory-firmware-sleep.md](memory-firmware-sleep.md).
7. **Hardware SHA and MD5 stand first in the kernel's list.** `rk-sha256`, `rk-sha1` and `rk-md5` have priority 300, equal to the software versions, and are listed before them [M]. The CPU has SHA instructions. Small jobs would lose by setting up DMA and an interrupt [I]. Only users of the asynchronous hash interface, such as AF_ALG, can get them [C]. Nobody uses them now: 0 interrupts [M].
8. **The headset button has no node** (ADC channel 2). By the drawing a pressed button does not give 0 V but about 0.6 V, raw 340, because 10 k resistors go to 1.8 V, to ground and to the microphone line [I]. See [audio.md](audio.md) and [touch-sensors-keys.md](touch-sensors-keys.md).

## What it can be used for

- **Skin temperature.** Slow the phone or stop fast charging before it is unpleasant to hold, and leave it fast when only the chip is warm.
- **Keyboard case.** About three times the battery, and a small laptop.
- **LoRa.** Text messages without a network. Two projects report traffic both ways through the cover, both with Meshtastic. The one on the PinePhone Pro qualifies only 0 dBm (1 mW): long frames, 126 bytes and more, were lost at 5 dBm and above, while short ones passed at 22 dBm. The one on the first PinePhone recommends 11 dBm or less. The cause is not known [?].
- **Fingerprint unlock.** Hardware exists; without a libfprint driver it is a programming project.
- **Own covers.** 5 V, 3.3 V I2C and an interrupt are enough for an e-ink note, an NFC reader or an extra sensor. The 5 V rail also feeds the speaker, the modem's USB and Type-C VCONN, so keep a cover modest; the RK818 boost is drawn as 2 A.
- **Debug console.** The only way to see why the phone hangs in U-Boot, TF-A or deep sleep, without opening it. Needed for every firmware experiment.
- **PMU M0 core.** In theory an always-on helper: by the manual it lives in the PMU domain, with its own SRAM, GPIO0/1, I2C0/4/8, SPI3 and UART4 nearby. The sensors are on I2C4. But its start address is set in secure registers, so its program must come from TF-A [C]. The motion sensor can already wake the phone by its own interrupt on GPIO1, so the M0 is not needed for "raise to wake" [I].
- **Not worth it:** IEP (television pictures), hardware crypto (the CPU is good at it), hardware random numbers (the pool is ready in the first second of start), HDMI and PCIe (no wires).

## Improvements

### 1. Read the board thermistor

- Change, device tree only; both `CONFIG_SENSORS_NTC_THERMISTOR` and thermal support are already in ALT's kernel:

```
board_ntc: thermistor {
	compatible = "murata,ncp15xh103";	/* 10 k, beta 3380: nearest known part */
	pullup-uv = <1800000>;
	pullup-ohm = <10000>;
	pulldown-ohm = <0>;
	io-channels = <&saradc 0>;
	#thermal-sensor-cells = <0>;
};
```

  Then a `skin-thermal` zone on it, asked every 10 s (2 s when hot), later a first trip, for example 43 C [I], cooling the big cores and the GPU. The board already reads up to 39 C at rest, so the number must come from data: begin with the zone and no trips. Before any kernel work a script can read it as an ordinary user: `in_voltage0_raw` of `ff100000.saradc`; R = 10000 x raw / (1024 - raw).
- Gain: the phone can hold a comfortable temperature and keep speed when only the chip is hot. No direct power saving. Size not known.
- Risk: low. A wrong table is a few degrees off. Do not attach a critical trip.
- Test: log it beside the chip sensor for a charge, a video call and an idle hour, with a contact thermometer on the back. That also shows where RT1 sits.
- Needs: new device tree; hands for the thermometer.

### 2. Turn off USB host 0

- Change, without a kernel build: as root at each start
  `echo fe380000.usb > /sys/bus/platform/drivers/ehci-platform/unbind` and
  `echo fe3a0000.usb > /sys/bus/platform/drivers/ohci-platform/unbind`. Removing the drivers also powers off the PHY port and gives the clocks back [C]. Leave `fe3c0000` and `fe3e0000`: they are the modem.
- **Do not simply disable the nodes in the device tree.** The PHY port is put to sleep only by the driver, after a controller has started it. With `usb_host0_*` or `u2phy0_host` disabled nobody writes that register, and the port stays as the loader left it, perhaps awake [C][I]. If a device tree change is wanted later, first compare GRF register 0xe458 (bits 1:0; 1 = asleep) in both cases.
- Gain: two bus clocks and two controllers less, and two fewer devices to suspend and resume. Likely milliwatts at most [I]. Together with runtime sleep of the USB-C controller ([usb-c-pd.md](usb-c-pd.md)) the 480 MHz clock of PHY 0 could stop as well.
- Risk: very low. The HOST0 pads are open. A wrong address would remove the modem until the next start.
- Test: `hclk_host0` must read 0 in the clock list; USB-C as a device and as a host with a stick, the modem present, 20 sleeps.
- Needs: root, nothing else.

### 3. Build the keyboard case manager as a module, and switch it on

- Change: `CONFIG_PPKB_POWER_MANAGER=m` in the ALT kernel configuration. The node is there, and the driver is the same in megi's 6.18 and 7.3. Then switch it on: a udev rule or a small service writes `0` to the `disabled` file of the `keyboard-power` platform device, because the driver starts disabled [C]. The driver waits (`-EPROBE_DEFER`) until the case's power supplies appear, so without a case it does nothing [C].
- Gain, only with a case: a steady 1.5 A input, no charging from battery to battery, the case battery used first, one total percentage in debugfs `kbpwr/state`.
- Risk: low without a case. Known limits [C]: the emergency shutdown is commented out, and the case is not turned off with the phone; use the button on the case. **Never connect a charger to both the case and the phone**: both are on one VBUS wire, and PINE64 warns of damage. PINE64 also advises against using the phone's own USB-C port while the case is on a charger [D].
- Test, with a case: `kbpwr/state` must show `"disabled": false` and `ph_inp_limit` 1500000; battery current idle and with the screen on.
- Needs: kernel build; a case and hands to test.

### 4. No serial console and login in the everyday boot entry

- Change: add `console=tty0` to the normal boot entry and `systemctl disable --now serial-getty@ttyS2`. If the generator brings the service back, use `mask`. Keep a second boot entry with `console=ttyS2,115200n8` for debugging.
- Gain: no login prompt on the headphone socket, UART2 can sleep, slightly less waiting during the start. No visible power gain expected [I].
- Risk: low; the console returns with the second entry.
- Test: `cat /sys/class/tty/console/active`, `systemd-analyze` before and after, five starts each.
- Needs: root, nothing else.

### 5. Find a cover after start

- Change: a small root service that runs `echo 5-0015 > /sys/bus/i2c/drivers/pinephone-keyboard/bind`, started by hand from a menu item. Do not poll and do not run it on every resume: each try holds a CPU for 100 ms (`mdelay(100)` in the probe) [C].
- Gain: the keyboard works without a restart. PINE64 advises to power off before changing covers, so this is only for bad contact.
- Risk: none seen; without a case the bind fails with "not found" in the log.
- Needs: a case to test.

### 6. Let software hashing win over the crypto block

- Change: `# CONFIG_CRYPTO_DEV_ROCKCHIP is not set`, or `CONFIG_CRYPTO_DEV_ROCKCHIP=m` and a blacklist line.
- Gain: none now; it removes a trap and two devices from suspend. Measure with `cryptsetup benchmark` and `openssl speed -engine afalg` before deciding.
- Risk: very low.
- Needs: kernel build, with another change.

### 7. Prepare a debug cable

- Change: a 3.3 V USB serial adapter with a 3.5 mm plug; tip and ring carry the two UART lines, and ground is next to them (sheet 22); check the pin order of the plug, as the socket has a microphone contact too. Set privacy switch 6 to off: PINE64 documents that as UART mode. Try 1500000 baud for the loader and 115200 for the kernel.
- Gain: one can see where a firmware, memory or deep sleep experiment hangs. It does not make a bad firmware recoverable by itself.
- Needs: hands.

Changes to PWM (vibration strength, LED brightness through `pwm-gpio`) are in [touch-sensors-keys.md](touch-sensors-keys.md); the watchdog in [cpu-idle-thermal.md](cpu-idle-thermal.md); crash logs in [memory-firmware-sleep.md](memory-firmware-sleep.md).

## Every part of the schematic

"Home" is the file that describes the part. Resistors, capacitors, coils and protection diodes are left out unless they matter.

| Sheet | Part | What | Home |
|---|---|---|---|
| 3 | U1000 | RK3399S, power pins | cpu-idle-thermal |
| 4 | U1000C, Y1 24 MHz | PMU pins, reset, clock | memory-firmware-sleep |
| 5, 12 | U3700 | LPDDR4, 4 GB, 366 balls | memory-firmware-sleep |
| 6 | U1000F, H | SD and eMMC controllers | storage |
| 7 | U1000D, S | USB 2.0 and Type-C PHY 0 | usb-c-pd, displayport |
| 7 | U1000T, U | Type-C PHY 1, USIC: not wired | this file |
| 8 | U1000V, CON6 | ADC, key board connector (power, volume) | touch-sensors-keys |
| 8 | RT1 | board thermistor, 10 k | **this file** |
| 8 | U1000O | PCIe: not wired | this file |
| 9 | U1000P, R, L | camera MIPI; parallel bus not wired | cameras |
| 10 | U1000Q | screen MIPI | display-backlight |
| 10 | U1000M, N | eDP, HDMI: not wired | this file |
| 11 | U8904 GD25LQ128 | 16 MB SPI flash (name from the drawing; the fitted chip has another maker's ID) | storage |
| 11 | U4301 SGM3157 | switch: the hidden key cuts the SPI flash clock | storage |
| 13 | U9 RK818-3, Y2 32 kHz | PMIC, charger, gauge, clock | pmic-charging-battery |
| 13 | U5 SYR837, U3 SYR838 | big core and GPU supplies | pmic-charging-battery |
| 13 | U4, U6 SY8088, U7 SY8089 | 0.9 V, logic 0.945 V, 3.3 V | pmic-charging-battery |
| 13 | U16, U118-U121 TCS2185B, U15 SGM2038 | small regulators, 1.2 to 2.8 V and 0.9 V | pmic-charging-battery |
| 13 | Q1, Q2 (Q4, Q5) | switches of the "S3" rails, driven by PMIC_SLEEP | pmic-charging-battery |
| 13 | Q7 RQ3E120, Q8 | battery to system bypass, override on GPIO0_A6 | pmic-charging-battery |
| 13 | Q9 | over-temperature pin resets the phone without software | cpu-idle-thermal |
| 13 | ED11 AZ5825 | surge protection of VBUS | usb-c-pd |
| 13 | J2 | battery connector with thermistor pin | pmic-charging-battery |
| 14 | U17 | eMMC (the drawing says KLM8G1GEAC) | storage |
| 14 | U8905 SGM3157, SW1 | the hidden key cuts the eMMC clock | storage |
| 15 | J5 SA-2202 | microSD and SIM socket | storage, modem-gnss |
| 16 | LCD1, U124, U125 | panel and its 1.8 V and 2.8 V | display-backlight |
| 16 | U25 SY7203 | backlight boost | display-backlight |
| 16 | CON2 | touch panel | touch-sensors-keys |
| 16 | U27 LED-RGB | notification light | touch-sensors-keys |
| 17 | U29 AF8133J | compass | touch-sensors-keys |
| 17 | U30 LIS3MDL | second compass: **not fitted** | touch-sensors-keys |
| 17 | U31 STK3311 | light and proximity | touch-sensors-keys |
| 17 | U32 MPU6500 | accelerometer and gyroscope | touch-sensors-keys |
| 17 | Q10, motor | vibration, plain on/off transistor | touch-sensors-keys |
| 18 | J6 IMX258, J7 OV8858 | cameras | cameras |
| 18 | U33 AW3641E, LED1 | flash | cameras |
| 19 | U34 AW-CM256SM, Y3 37.4 MHz, RF4 | Wi-Fi and Bluetooth, its clock and antenna | wifi-bluetooth |
| 19 | Q6503 GP2101 | power switch of that module, behind privacy switch 2 | wifi-bluetooth |
| 20, 21 | U36 EG25-G, RF1-RF3 | modem, GNSS, antennas | modem-gnss |
| 20 | Q2407-Q2410 | switches of the modem's battery supply and of its 5 V USB sense | modem-gnss |
| 20 | Q6501, Q6502 | modem reset and power key transistors | modem-gnss |
| 20 | U42 SGM4564 | level shifter of the modem UART | modem-gnss |
| 20 | U41 ALC5616, U123 | modem's own sound chip and its 1.8 V | audio, modem-gnss |
| 22 | U43 ALC5640, U122 | sound chip and its 1.8 V | audio |
| 22 | U5 AW8737 | loudspeaker amplifier | audio |
| 22 | U45 UM4717 | headphones or UART | audio, this file |
| 22 | J11, J7202 | headphone socket, earpiece | audio |
| 23 | U8903 FUSB302 | Type-C and Power Delivery | usb-c-pd |
| 23 | FPC4 | 40-pin cable to the USB-C board: also loudspeaker, main microphone, vibration motor | usb-c-pd, audio |
| 18-23 | U10 A-F | six privacy switches: A modem, B Wi-Fi and Bluetooth, C microphone, D rear camera, E front camera, F headphones/UART | one in each file above |
| 24 | pogo pins, shields | expansion | **this file** |

"U5" is used twice in the drawing. Hall sensor, NFC, infrared and barometer are not in it.

## Sources

- Phone: [schematic v1.0](https://files.pine64.org/doc/PinePhonePro/PinephonePro-Schematic-V1.0-20211127.pdf); RK3399 TRM V1.4 part 1, chapters 1.4, 6 (Cortex-M0), 26 (ADC)
- PINE64: [PinePhone Pro documentation](https://pine64.org/documentation/PinePhone_Pro/_full/) (switch 6 and UART)
- Android: [thermal mitigation, skin temperature](https://source.android.com/docs/core/power/thermal-mitigation)
- Covers: [PINE64 accessories page](https://pine64.org/documentation/Phone_Accessories/_full/), [keyboard schematic](https://files.pine64.org/doc/PinePhone/PinePhone%20Keyboard%20Schematic%20V1.0-20211009.pdf), [IP5209](https://files.pine64.org/doc/datasheet/pinephone/IP5209.pdf), [LoRa schematic](https://files.pine64.org/doc/PinePhone/Pinephone%20LoRa%20Back%20Cover%20Panel%20Schematic-v1.0-20210425.pdf), [fingerprint schematic](https://files.pine64.org/doc/PinePhone/Schematic_fingerprint%20driver%20board%20V3_2021-01-24.pdf), [Qi schematic](https://files.pine64.org/doc/PinePhone/PinePhone%20Q-Wireless%20Charger%20Back%20Cover%20Schematic-20210508.pdf), [HL6111](https://files.pine64.org/doc/datasheet/pinephone/HL6111RFNWP5_V1p0_20190121.pdf), [megi's keyboard FAQ](https://xnux.eu/pinephone-keyboard/faq.html)
- LoRa and fingerprint software: [puurpl/pinephonepro-lora](https://github.com/puurpl/pinephonepro-lora), [meshsat-lora-backplate](https://github.com/meshsat/meshsat-lora-backplate), [mauricecyril/pinephone-meshtastic-lora](https://github.com/mauricecyril/pinephone-meshtastic-lora) (first PinePhone), [wmehanna/pinephonepro-lora](https://github.com/wmehanna/pinephonepro-lora) (wrong bus, see above), [egormanga/pinephone-fingerprint](https://github.com/egormanga/pinephone-fingerprint)
- Mainline: [pinephone-keyboard.c](https://github.com/torvalds/linux/blob/master/drivers/input/keyboard/pinephone-keyboard.c), [ip5xxx_power.c](https://github.com/torvalds/linux/blob/master/drivers/power/supply/ip5xxx_power.c), [ntc_thermistor.c](https://github.com/torvalds/linux/blob/master/drivers/hwmon/ntc_thermistor.c), [its binding](https://github.com/torvalds/linux/blob/master/Documentation/devicetree/bindings/hwmon/ntc-thermistor.yaml), [phy-rockchip-inno-usb2.c](https://github.com/torvalds/linux/blob/master/drivers/phy/rockchip/phy-rockchip-inno-usb2.c), [ehci-platform.c](https://github.com/torvalds/linux/blob/master/drivers/usb/host/ehci-platform.c), [rk3288_crypto.c](https://github.com/torvalds/linux/blob/master/drivers/crypto/rockchip/rk3288_crypto.c), [rk3399-pinephone-pro.dts](https://github.com/torvalds/linux/blob/master/arch/arm64/boot/dts/rockchip/rk3399-pinephone-pro.dts)
- megi: [rk818_charger.c](https://codeberg.org/megi/linux/src/branch/orange-pi-6.18/drivers/power/supply/rk818_charger.c), [rk8xx-core.c](https://codeberg.org/megi/linux/src/branch/orange-pi-6.18/drivers/mfd/rk8xx-core.c), [ppkb-manager.c](https://codeberg.org/megi/linux/src/branch/orange-pi-7.3/drivers/misc/ppkb-manager.c), [rk3399-pinephone-pro.dts](https://codeberg.org/megi/linux/src/branch/orange-pi-7.3/arch/arm64/boot/dts/rockchip/rk3399-pinephone-pro.dts)
- Rockchip: [IEP driver](https://github.com/rockchip-linux/kernel/blob/develop-4.19/drivers/video/rockchip/iep/iep_drv.c), [headset button](https://github.com/rockchip-linux/kernel/blob/develop-4.19/drivers/headset_observe/rk_headset_irq_hook_adc.c)
- Firmware: [M0 suspend code in TF-A](https://github.com/ARM-software/arm-trusted-firmware/blob/master/plat/rockchip/rk3399/drivers/m0/src/suspend.c)
