# PMIC, charging, battery (RK818)

Charging works: 12 % to 82 % in 81 minutes, 12 % to full in 2 h 04 min, about 1.5 A into the cell. But the "1.2 A" in sysfs really means 2.4 A on this board, the battery temperature is not read, no charge timer runs, and the reaction to an empty battery is late and weak.
The best step is megi's rewritten 7.3 driver plus four additions: limits by temperature, the chip's own temperature cut-off, a charge limit done by voltage, and a safer zero calibration of the gauge.

Marks: [M] measured or read on the phone, [C] read in code, [D] datasheet, manual or schematic, [I] inference, [?] not established.

## What it is

| Part | Chip | Where |
|---|---|---|
| PMIC: 4 bucks, boost, 9 LDOs, 3 switches, charger, power path, gauge, RTC | Rockchip RK818-3, QFN68 | i2c0, address 0x1c, interrupt GPIO1_C5; schematic v1.0 sheet 13 [D][C] |
| Battery current sensor | R107, **0.01 ohm 1 %**, between BAT- and ground, to SNSP/SNSN | sheet 13 [D] |
| Battery thermistor | battery connector pin 3, through R23057 (0 ohm) to BAT_TS1 (pin 67) | sheet 13 [D] |
| Second temperature input TS2 | not connected | sheet 13 [D] |
| USB input | VBUS_TYPEC to pins 8, 9; the charger buck (L10) feeds VCC_SYS | sheet 13 [D] |
| Battery switch | inside RK818, 50 mOhm, VCC_BAT+ to VCC_SYS | [D] |
| 5 V boost | pins 6, 7 to VCC5V0_SYS (2 A on the schematic) | sheet 13 [D] |
| CPU big, GPU bucks | SYR837 (0x40), SYR838 (0x41), 6 A | i2c0 [D][M] |
| VCC_0V9, VDD_LOG | 2 x SY8088AAC, 1 A, fixed by resistors: 0.90 V, and 0.945 V for VDD_LOG (115k / 200k, 0.6 V reference; the drawing says "default 0.9 V"; not measured) | not visible to Linux [D][I] |
| VCC3V3_SYS | SY8089AAC, 2 A | shown as a fixed regulator [D] |
| Small LDOs | TCS2185B (1.8 V PMUPLL, VCCA1V8_S3, camera 1.2 and 2.8 V, LCD, codec), SGM2038 (VCCA0V9_S3) | sheets 13, 16, 20, 22 [D] |

Battery: 2800 mAh rated, 3000 mAh typical, 11.4 Wh, Samsung J7 shape ([PINE64 wiki](https://wiki.pine64.org/wiki/PinePhone_Pro)) [D]. The block diagram on schematic sheet 2 says "2A" next to the charging path [D]. No data sheet of the cell was found, so its own maximum current and voltage are not established [?].

## What it can do

| Capability | Datasheet / Android | In our kernel | Used here now |
|---|---|---|---|
| Input voltage | 4 to 5.5 V recommended, cut-off at 6 V [D] | one 5 V sink profile [M] | 5 V. **9 or 12 V fast charging is impossible on this board** [D] |
| Input current | 0.08, 0.45, 0.85, 1.0 ... 3.0 A in 0.25 A steps [D] | same steps [C] | 3 A from a 3 A Type-C source [M] |
| Input by charger type | BSP: PC port 0.45, CDP 1.5, wall charger up to the board maximum [C] | from Type-C/PD; for an A-to-C cable from BC1.2: 0.5 / 1.5 / 2.0 A [C]. Before detection the PMIC core sets **2.0 A for any source** (`rk818_pre_init_reg[]`) [C] | yes |
| Charge current | 1.0 to 3.0 A with a 20 mOhm sensor. **With 10 mOhm every value doubles: 2.0 to 6.0 A** [D: Rockchip gauge guide] | the driver does not know about doubling [C] | register 1.2 A = real limit 2.4 A |
| Charge voltage | 4.05 to 4.35 V, 50 mV steps, 1 % [D] | same [C] | 4.30 V [M] |
| End current | 100 to 250 mA, doubled here [D][I] | fixed at 100, should be 200 mA real [C][I] | **charging stopped from about 0.5 A**: 499 mA, then "finished" within 3 min; another charge also ended after 496 mA [M] |
| Weak battery | under 2 V: 70 mA; under 3 V: 10 % of the charge current [D] | hardware | yes [I] |
| Recharge | 0.15 V under the charge voltage [D] | hardware | yes [I] |
| Safety timers | trickle 30 to 210 min; main 4 to 16 h [D] | main timer switched off by the driver [C] | **no main timer** |
| Battery temperature | thermistor ADC, plus hardware limits BAT_HTS_TS1 / BAT_LTS_TS1 that pause charging alone [D] | ADC only if a table is given [C]; hardware limits never written by any driver read here [C] | **no**: constant 20.0 C [M] |
| Current by temperature (like JEITA) | BSP: `temperature_chrg_table_v2`, any number of ranges; outside the thermistor table the input falls to 80 mA [C] | none, also none in megi 7.3 [C] | no |
| Chip heat | charge current falls at 85/95/105/115 C; full stop at 140 or 160 C [D] | 105 C [C] | yes [C] |
| Power path | the phone first, the rest to the battery; the battery helps if the input is too small [D] | hardware | yes |
| 5 V out (OTG) | boost 2.5 A; OTG switch 0.8 A maximum; limit 0.7 to 1.0 A [D] | on/off only [C] | we promise 0.9 A to devices [M], default limit is 0.8 A [D] |
| Gauge | current, voltage, coulomb counter, resting voltage [D] | old BSP code [C] | yes, with known faults |
| Low voltage | interrupt or power-off at 2.8 to 3.5 V; hard stop at 2.7 V [D] | interrupt at 3.4 V, handler only prints [C]; BSP 4.19 sets 0 % and wakes the phone, so Android shuts down [C] | late: the gauge itself goes to 0 % only under 3.33 V [C] |
| RTC | clock, alarm, 32 kHz x 2, drift correction registers [D] | clock and alarm; mainline does not use the correction [C] | yes |

## Charging today: the answers

**How is it?** One full charge with a correct gauge offset, phone awake, 3 A source [M]:

| Minutes from start | Internal charge | Cell voltage | Cell current |
|---|---|---|---|
| 0 | 12 % | 4.03 V | 1.28 A |
| 4 | 16 % | 4.08 V | 1.55 A (highest seen) |
| 25 | 35 % | 4.12 V | 1.47 A |
| 44 | 52 % | 4.15 V | 1.42 A |
| 62 | 67 % | 4.19 V | 1.30 A |
| 81 | 82 % | 4.27 V | 1.23 A |
| 100 | 94 % | 4.28 V | 0.80 A |
| 121 | "100 %" | 4.29 V | 0.50 A |
| 124 | finished | 4.17 V | 0 |

The cell is not quite full at "finished": 4.17 V is about 91 % in the device tree's voltage table [M][I]. Charging stops near 0.5 A although the register asks for 0.2 A; the reason is not established [?]. It costs some capacity but is kind to the cell.

**Is it really 2.4 A?** The limit is, the flow is not. Rockchip's gauge guide gives the 10 mOhm list as 2000, 2400, 2800 ... mA, and both BSP drivers and megi 7.3 calculate this way [D][C]. The phone agrees: 1.55 A flowed while sysfs said the maximum was 1.2 A [M].

**What limits it to 1.5 A?** Not the charge current setting, not the input limit (cell 6.3 W plus an awake phone is about 10 W from the cable, not 15 W [I]), and not chip heat: the heat flag was 0 on every line [M]. The numbers fit a plain resistance: from minute 4 to 81 the current is close to (5.0 V - cell voltage) / 0.6 ohm. That is what a step-down charger does when 5 V minus the losses is hardly above the cell voltage. Cable, connector, coil and switches share the 0.6 ohm [I]. So the cable is the first suspect; experiment E1 can prove it. The driver also switches off the chip's input voltage control [C], so it does not protect a weak source.

**How fast can it go?** 15 W is the board's ceiling. At about 89 % efficiency and with 2 to 3 W for the phone, 2.4 to 2.8 A could reach the cell [I]. For this 3 Ah cell 2.0 A (0.67 C) is the sensible limit: it is the schematic's figure and also the lowest step the chip has here. From empty that would give 50 % in roughly 40 to 45 minutes instead of 55 [I]. With the resistance above it needs a total under about 0.45 ohm. Not worth more heat.

**While in use?** Good with a 3 A or 1.5 A source. From a computer port (0.5 A, 2.5 W) the phone with the screen on (3.2 W, measured earlier) loses charge while plugged in [I].

**Is it safe?** Normal charging is: 4.30 V is below the 4.35 V maximum in the device tree, the chip stops by itself and guards its own heat. Four things are missing: battery temperature, a main timer, a true current value, and a prompt action when the battery is empty. The battery sits beside a processor that was measured at 71 C. This is acceptable with someone near, not at the level of Android.

**4.30 V?** Right for daily use. megi 7.3 also sets 4.30; ALT's device tree says 4.35, but the old driver ignores it and writes 4.30 [C]. Do not raise it.

## Driver

Everything is open; the RK818 has no firmware file. The start-up order of the rails is fixed inside the chip (OTP) [D].

| | Gauge | Charger | State |
|---|---|---|---|
| ALT 6.18.29 = megi 6.18 | `rk818_battery.c`, the BSP code with small changes | `rk818_charger.c`, megi 2021 | works; no temperature action, wrong current scale. `CONFIG_CHARGER_RK818=y`, so it is built in and needs a new kernel |
| Mainline | none | none | only regulators, RTC, clock ([rk8xx-core.c](https://github.com/torvalds/linux/blob/master/drivers/mfd/rk8xx-core.c)) |
| megi 7.3 | one new file `rk818_battery.c`, 2685 lines | in the same file | **best base** |
| Rockchip BSP 4.4 / 4.19 | the original | [rk818_charger.c](https://github.com/rockchip-linux/kernel/blob/develop-4.19/drivers/power/supply/rk818_charger.c) | **most complete in protection** |

Line-by-line differences [C]:

| Function | ALT / megi 6.18 | megi 7.3 | BSP 4.19 |
|---|---|---|---|
| Scale for 10 mOhm | gauge yes, charger **no** | both | both |
| Real lowest current | shown as 1.0 A | 2.0 A, warns when asked for less | 2.0 A |
| Limits from the battery node | ignored: 1.2 A and 4.3 V are constants | used; asked 1.5 A, so the chip gets 2.0 A | from its own node |
| Main timer | off | 12 h | off |
| Thermistor | code present, table missing | table for this battery, -20 to 60 C | code present |
| Action on temperature | none | none, only reports | current table and 80 mA stop |
| Hardware temperature limits | not written | not written | not written |
| Offset calibration | after "finished", up to 6 runs, one success per charge, old value restored if it fails; only above 4.20 V | the same idea, up to 5 runs, **no voltage condition** | like ALT |
| Empty battery | the interrupt prints a line; the gauge goes to 0 % after the voltage stays under 3.33 V, or at wake-up under 3.33 V; **programs are not notified** | 0 % after three readings under 3.4 V without load, so the system shuts down | 0 % at once and a wake-up key, so Android shuts down |
| Wake at 3.4 V in sleep | requested, then only a line is printed | yes, then the state is refreshed and programs are told | yes, 0 % and a wake-up key |
| Percentage | several smoothing modes, lags by tens of percent | follows the counter, 1 % per 5 s | several smoothing modes |
| Supply without a battery, OTG switching, slow search for the input limit (TS2) | no | no | yes; the slow search needs TS2, which is not wired here |

megi 7.3 regulators for this phone are identical to ALT's [C].

## Gaps

1. **The charge current is reported and set at half its real value.** `rk818_charger_set_current_max()` has no sensor scale; R107 is 10 mOhm; 1.55 A was measured against a shown limit of 1.2 A. [C][D][M]
2. **Battery temperature is a constant.** `rk818_bat_update_temperature()` starts from 200 (20.0 C) and the live tree has no `ntc_table`. The code to read the sensor is there: `ntc_table` and `ntc_degree_from` in the device tree switch it on. The thermal zone and UPower show 20 C always. [C][M]
3. **Nothing limits charging of a hot or cold battery.** No software table. The hardware limits have reset values 0x00 and 0xFF, which means "never" [D][I]; their live values need a root read (E2).
4. **No main charge timer.** `rk818_bat_init_chrg_config()` clears CHRG_TIMER_CCCV_EN. [C]
5. **The gauge can store a wrong zero.** Offsets from 26 to 202 were seen within hours, a spread of 530 mA. It holds at 26 now and reads 0 to -9 mA when full. [M] Cause: at "finished" the driver takes any current as zero. [C] megi 7.3 does the same in `rk818_auto_calib_coffset()`, without even the voltage check, so **moving to 7.3 does not remove this fault**. [C]
6. **Shutdown when empty is late and not certain.** The gauge steps to 0 % under 3.33 V for 30 s (`rk818_bat_calc_zero_linek()`, 3.40 V minus 70 mV), but it never calls `power_supply_changed()` for the battery, because `di->bat` is never set, so UPower learns it only at its next poll. [C] The 3.4 V interrupt fired 1016 times in one boot at shown levels of 75 % and lower. [M] UPower switches off at 2 % and has the right to do it [M], but the percentage was wrong. The BSP handler has two more lines, `di->dsoc = 0` and `rk_send_wakeup_key()`; they are missing in ALT and megi 6.18. [C]
7. **No stop at 80 %.** No `charge_control_end_threshold`. `charge_behaviour` = `inhibit-charge` exists, but Rockchip's guide says CHRG_EN "does not work properly" and must **never** be 0, because the supply may become too weak. [D] A forum user runs it that way; stability is not established [?].
8. **Wrong values for programs.** `charge_counter` counts charge starts (42) instead of uAh; `charge_full` returns the design value 2916, the driver itself uses 2708; status stays "Full" at 100 % even without a cable. [C][M]
9. **OTG promise is above the limit.** Source profile 0.9 A [M], switch rated 0.8 A, reset limit 0.8 A [D]. A hungry device may drop out. [I]
10. **An empty phone can loop at boot** on a charger: the chip always starts when USB is present and the input is 0.45 A in the boot loader ([megi's log](https://xnux.eu/log/059.html)). [D] Not checked with the boot loader here [?].
11. **Too much current from a weak port at boot.** The PMIC core sets the input limit to 2.0 A before the source is known, and the charger driver keeps it until the first detection. [C] A 0.5 A computer port may cut off. [I]
12. **"Full" is about 91 % by voltage**, because charging ends at about 0.5 A. [M][I]

### Own consumption of the regulators

| Group | Current with no load [D] |
|---|---|
| RK818 bucks, 4 x 70 uA | 280 uA |
| RK818 boost | 250 uA |
| RK818 LDOs, 28 to 52 uA each | 324 uA |
| SYR837 + SYR838, 65 uA each | 130 uA |
| SY8088 x 2 (40 uA), SY8089 (55 uA) | 135 uA |
| **Sum** | **about 1.1 mA, 4 mW** |
| Gauge ADC when active | 0.6 mA, 2 mW |
| TCS2185 LDOs | [?] |

This is 0.2 % of the 2.3 W idle and 2 to 3 % of a 177 mW deep sleep. **Changing regulators will not save the idle battery**; what hangs on them will. The bucks choose PWM/PFM automatically by default [D]. The boost runs always, also in sleep, for VCC5V0_SYS (modem 5 V, USB PHYs, speaker amplifier) [M]; the datasheet table reads as about 90 % efficiency at 100 mA and 71 % at 10 mA [D], so a small 5 V load costs about 40 % more than it uses.

### Small rails and I/O voltages

| Rail | State here | Feeds | Verdict |
|---|---|---|---|
| `vcc3v3_s0`, RK818 switch output | always on, also marked on in suspend [M] | no consumer in the live device tree [M]; the net name appears only once in the schematic, at the RK818 itself [D] | probably feeds nothing [I]. Can be tried off; expect no visible gain |
| `vcc_1v5`, RK818 LDO6 | always on, 1.5 V [M] | `APIO4_VDDPST`, the second supply of the SoC's GPIO4 pins [D] | **must stay on**, although the device tree shows no user |
| `rk818_pwr_on`, RK818 LDO4 | always on, 3.3 V [M] | enables the separate regulators [D] | must stay on |

Every group of SoC pins has its own supply, and the SoC must be told whether it is about 1.8 V or about 3 V. The driver `io-domain.c` (built in [M]) follows the regulators and sets this bit [C]:

| Pins | Name in the device tree | Rail | Voltage [M] |
|---|---|---|---|
| APIO2: camera clock and control | `bt656` | `vcc1v8_dvp` | 1.8 V |
| APIO5: sound | `audio` | `vcca1v8_codec` | 1.8 V |
| SDMMC0: microSD | `sdmmc` | `vccio_sd` | 1.8 or 3.3 V, follows the card |
| APIO4: light sensor, LED, jack | `gpio1830` | `vcc_3v0` | 3.0 V |
| PMUIO2: PMIC, sensors, SPI flash | `pmu1830` | `vcc_1v8` | 1.8 V |

- The other groups have a fixed supply on the board and no entry in the device tree [D][M].
- Do not change the voltage of such a rail without this driver: the bit would be wrong. The driver itself warns that a too high voltage may damage the SoC [C].
- Switching off a rail that supplies pins also takes the pins away. For `vcc1v8_dvp` this is harmless ([cameras.md](cameras.md), gap 1).

## What it can be used for

- Long battery life: charge to 4.20 V (or 4.10 V) at home, 4.30 V before a trip.
- Quiet slow charging at night: input limit 0.85 or 1.0 A. This is the only way to go below 2.0 A here.
- A desk mode: the cable feeds the phone while the battery rests at 4.10 V.
- Real battery temperature for the thermal manager and for a warning on screen.
- Exact power tests: the current ADC has 3 mA steps; read the offset first.
- RTC alarms from deep sleep.
- 5 V for a small USB device, up to 0.8 A.

## Improvements

Ordered by worth.

**1. Move to megi's 7.3 driver.**
Change: add `drivers/power/supply/rk818_battery.c` from orange-pi-7.3, remove the old gauge and charger files, take its `rk818s[]` cell in `rk8xx-core.c`, the `RK818_*` definitions in `rk808.h`, Kconfig and Makefile lines. In the device tree replace the `battery` and `charger` nodes with the 7.3 ones (10 mOhm, table, 2708 mAh, 4.30 V).
Add one guard for gap 5: in `rk818_auto_calib_coffset()` refuse a new offset that differs from the stored one by more than about 10 steps (30 mA), and print it.
Gain: closes gaps 1, 2, 4, 6 and most of 8 [C]; gap 5 only with the guard.
Risk: medium; a new gauge starts from the stored values. Its limit becomes 2.0 A, lower than today's 2.4 A.
Test: a separate SD card with the new kernel; warm the phone in the hand and see the temperature move; charge fully; sleep 8 h; run down to shutdown with files saved.
Needs: new kernel and device tree, SD card.

**1a. If the old driver stays for now: three small patches.**
Change: (a) in the device tree node `pmic@1c/battery` add `ntc_table` (the 81 resistances from megi's 7.3 tree, without the temperatures) and `ntc_degree_from = <1 20>`; in `rk818_bat_update_temperature()` multiply the two out-of-range values by 10, they are in whole degrees by mistake [C]. (b) Let the gauge tell programs: call `power_supply_changed()` on the `rk818-battery` supply of the charger driver whenever the percentage changes. (c) In `rk818_battery_work()`: after three polls with the cable out and the voltage without load (measured voltage plus 0.15 ohm x discharge current) under 3.4 V, set `di->dsoc = 0`; UPower then powers off.
Gain: real battery temperature and a clean shutdown, without a new gauge. Percentage changes also reach the screen at once.
Risk: low; do not set 0 % on the first interrupt, because a short load peak also triggers it.
Test: temperature moves in a warm hand; run down with files saved and see a normal shutdown.
Needs: new kernel and device tree; the table alone needs only the device tree.

**2. Charge by temperature, on top of 1.**
Change: in `rk818_battery_work()` add ranges as in BSP `rk818_cg_temperature_notifier_call()`. Proposed start: under 0 C and over 50 C input 80 mA; 0 to 10 C input 0.85 A; 10 to 45 C normal; 45 to 50 C charge voltage 4.10 V. Use 2 C hysteresis. The numbers are common practice, not this cell's data sheet [I]. Do not use CHRG_EN.
Gain: Android-level safety, less wear.
Risk: a wrong reading stops charging; ignore single jumps, as 7.3 already does.
Test: false thresholds near room temperature and look at the input limit.
Needs: new kernel.

**3. The chip's own temperature cut-off.**
Change: write BAT_HTS_TS1 (0xA8) and BAT_LTS_TS1 (0xA9), keep TS1_FUN = 0 and ADC_TS1_EN = 1, in the same driver. If the register is the upper 8 bits of the 12-bit ADC and the current is 80 uA, the values are about 0x0B for 50 C and 0x56 for 0 C [I]; confirm with E2.
Gain: protection that needs no software, so also when Linux hangs; in deep sleep only if the ADC keeps running, to be checked [I].
Risk: coarse near 50 C, about 4 C per step; while charging, the 10 mOhm sensor raises the reading, so the hot limit acts late, by about 4 C at 1.5 A [I]. Take 0x0D rather than 0x0B.
Test: set the limit just above the present reading; status must become "temperature fault".
Needs: new kernel, or root I2C for the trial.

**4. A charge limit by voltage. Possible today.**
Change now: as root write 4200000 to `/sys/class/power_supply/rk818-battery/constant_charge_voltage`. Because charging ends at about 0.5 A, the cell rests about 0.11 V lower: 4.20 V gives about 4.09 V at rest, **about 80 %**; 4.10 V gives about 3.99 V, about 70 % by the voltage table [I]. To keep it after a reboot use a `w` line in `/etc/tmpfiles.d/`; the driver is built in and writes its 4.30 V only once, at probe [C]. Later: `charge_control_end_threshold` in the driver mapped to the voltage, and a switch in Settings.
Gain: slower ageing of a phone that lives on the cable. Size in years: [?].
Risk: low for the cell, medium for the gauge. Old and 7.3 drivers both set the counter to 100 % at the end of **any** charge [C]. So the phone shows 100 % at a real 80 %, and the figure can stay up to 20 points too high on the way down. The old driver corrects it under 3.95 V by voltage, and both go to 0 % at the end [C], but expect a fast fall of the last part. Do 1 or 1a first, or charge again above 25 %. The driver change must set the counter from the voltage table instead. The chip starts again 0.15 V below the limit, so on the cable the cell moves slowly between two levels [D]. The old offset calibration needs more than 4.20 V, so it stays off [C]; in 7.3 it would run, one more reason for the guard.
Test: charge to the end, wait 30 min; the cell should show about 4.05 to 4.10 V.
Needs: nothing.

**5. Until the new kernel: true lower limit.**
Change: write 1000000 to `constant_charge_current` (= 2.0 A real).
Gain: a cap at 0.67 C. At today's 1.5 A nothing changes; it matters with a better cable and a cool phone.
Risk: none seen. Test: E1. Needs: nothing.

**6. Prove the 1.5 A brake (E1).** If a short thick cable gives more: write that in the guide. If not, the loss is inside the phone and 1.5 A is near its limit. Do not raise 105 C or the voltage.

**7. Small fixes for upstream.** OTG profile 0.8 A instead of 0.9 A; `charge_counter` in uAh; "Full" only with the cable in. A 0.45 A input limit instead of 2.0 A in `rk818_pre_init_reg[]` when the source is unknown needs care: an empty battery then cannot feed the boot. The HDMI 5 V switch, turned on in `rk818_pre_init_reg[]`, can stay off on this phone (small gain) [I].

**8. Smart night charging.** User service: hold 4.20 V until about 1.5 h before the alarm, then 4.30 V. Do it after 1 and 4.

**Not worth doing:** replacing regulators, 9 V charging, 4.35 V, more than 2 A, `inhibit-charge` without E3.

## Experiments

- **E1, what limits charging (root, about 15 min).** Battery at 20 to 40 %, screen off, 3 A source. Log cell voltage and current every 5 s. Set `rk818-usb/input_current_limit` to 1000000, 1500000, 2000000, 2500000, 3000000 for 2 min each; restore 3000000. If current stops growing at 2 A, look at the source and cable; repeat with a short thick cable and compare the current at the same cell voltage. Measure VBUS at the phone end if a USB meter is at hand. Then `constant_charge_current` 1000000 against 1200000. Read register 0x22 bit 1 (chip hot) through the regmap debugfs of 0-001c.
- **E2, temperature registers (root, read only).** From the same regmap read 0x21, 0x22, 0xA0, 0xA1, 0xA3 to 0xA6, 0xA8, 0xA9, 0xAC, 0xAD and the TS1 ADC pair.
- **E2a, why charging ends at 0.5 A.** During the last 15 minutes of a charge read 0xA0, 0xA4, 0xA5 and the current every 5 s. Then set the end current register 0xA4 bits 7-6 and see whether the end moves. Low priority.
- **E3, is `inhibit-charge` stable.** Only with saved files: battery at 60 %, input 1 A, write `inhibit-charge`, run a full CPU load 2 min, watch VCC_SYS alarms and resets, write `auto`.
- **E4, real capacity.** After 1: full charge, slow run-down, integral of the current. Replaces the assumed 2708 mAh.

## Sources

- RK818 datasheet Rev 1.1: https://atta.szlcsc.com/upload/public/pdf/source/20240425/B8BA9A15B62B7A1B1C63517F25B83C7E.pdf
- Rockchip gauge developer guide (10 mOhm lists, CHRG_EN warning, temperature table), Chinese: https://yvcherl.github.io/newpdf/Common/PMIC/Rockchip_RK818_RK816_Developer_Guide_Fuel_Gauge_CN.pdf
- BSP charger: https://github.com/rockchip-linux/kernel/blob/develop-4.19/drivers/power/supply/rk818_charger.c
- BSP gauge: https://github.com/rockchip-linux/kernel/blob/develop-4.19/drivers/power/supply/rk818_battery.c
- megi 7.3 driver: https://codeberg.org/megi/linux/src/branch/orange-pi-7.3/drivers/power/supply/rk818_battery.c
- megi 6.18 charger: https://codeberg.org/megi/linux/src/branch/orange-pi-6.18/drivers/power/supply/rk818_charger.c
- Mainline PMIC core: https://github.com/torvalds/linux/blob/master/drivers/mfd/rk8xx-core.c
- I/O voltages: https://github.com/torvalds/linux/blob/master/drivers/soc/rockchip/io-domain.c
- megi on charging: https://xnux.eu/log/059.html and on the gauge error: https://xnux.eu/log/081.html
- Phone specification: https://wiki.pine64.org/wiki/PinePhone_Pro
- Charge limit by script: https://forum.pine64.org/printthread.php?tid=19716
- SYR837/838: https://static.chipdip.ru/lib/930/DOC012930029.pdf , SY8089: https://static.chipdip.ru/lib/930/DOC012930027.pdf , SY8088: https://static.chipdip.ru/lib/486/DOC014486487.pdf
- PinePhone Pro mainboard schematic v1.0, sheets 2, 13, 16, 20, 22
