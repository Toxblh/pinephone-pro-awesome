# Touch, sensors, keys, vibrator and LEDs

Everything here has a working Linux driver, but most of it is polled, and the low power functions of the chips (gestures, motion wake, light and proximity interrupts, FIFO batching) are hardly used.
These chips take milliwatts, not watts: this block will not repair the 2.3 W idle. Its worth is in fewer CPU wakeups, waking the phone without the power key, and a better feel.

Marks: [M] measured or read on the phone, [C] read in code, [D] datasheet or manual, [I] inference, [?] not established.

## What it is

| Part | Chip | Bus and pins | Rails | Schematic sheet |
|---|---|---|---|---|
| Touch | Goodix GT1158 [M: id 1158, version 0100]. The PINE64 wiki and an old patch say GT917S | I2C3 0x14; INT GPIO3_B5, RESET GPIO3_B4 | `vcc3v0_touch` (RK818 LDO2) | 11, 13, 16 |
| Accelerometer, gyroscope | InvenSense MPU6500 | I2C4 0x68; INT GPIO1_C6. AUX bus and FSYNC not used | `vcc_1v8` | 17 |
| Magnetometer | Voltafield AF8133J | I2C4 0x1c; only reset (GPIO1_A1), no data-ready line | `vcc_3v0`, `vcc_1v8` | 17 |
| Light, proximity | Sensortek STK3311 (the wiki and the schematic symbol say STK3311-A) with its IR LED | I2C3 0x48; INT GPIO4_D3 | `vcc_3v0` (LED too), I2C pull-ups on `vcc3v0_touch` | 17 |
| Volume keys | resistor ladder | SARADC channel 1 | 1.8 V | 8 |
| Power key | switch | GPIO0_A5 and the PMIC | always on | 4, 13 |
| Headset button | `HP_HOOK` from the microphone line | SARADC channel 2 | microphone bias | 8, 22 |
| Vibrator | DC motor, transistor, 6.8 ohm in series | GPIO3_B1, no PWM on that pin | `VCC_SYS` | 17 |
| Status LED | red, green, blue, 330 ohm each | GPIO4_D2, D5, D6, no PWM | 3.3 V | 16 |
| Flash | Awinic AW3641E, one white LED | EN = GPIO4_C6 (can be PWM1), FLASH = GPIO1_A3 | `VCC_SYS` by the schematic; the device tree names `vcc3v3_sys` | 18 |
| Privacy switches | six mechanical switches | modem, Wi-Fi and Bluetooth, microphone, rear camera, front camera, headphone or UART | - | - |

Which pins can wake the phone from deep sleep: only GPIO0 and GPIO1 are promised by the RK3399 datasheet. So the power key and the motion sensor can; touch (GPIO3), proximity and light (GPIO4) and the ADC keys cannot. For touch this was tested: the chip saw the double tap and pulled the line, the phone slept on [M]. For the motion sensor waking works [M].

There is no hall sensor, NFC or fingerprint reader in the schematic [D].

## What it can do

| Capability | By datasheet or Android | In our kernel | Used here now |
|---|---|---|---|
| **Touch:** report rate | up to 120 Hz for GT1151 and GT917S; period 5-20 ms set in the configuration [D]. No public GT1158 datasheet found | as the chip sends | rate not measured [?] |
| Touch: 10 fingers | GT1x family [D] | yes | yes |
| Touch: idle by itself ("green mode") | 32 mA normal at 120 Hz, 3 mA green, 0.8 mA gesture, 0.1 mA sleep [D, sister chips] | the chip does it alone | yes, presumably [I] |
| Touch: off when the screen is dark | Android puts it to sleep or into gesture mode | only in system suspend [C]. megi 7.3 has runtime PM | no: scans while the screen is off |
| Touch: double tap, swipes, letters | command 0x08, result in 0x814C [D] | our own patch, deep sleep cannot be left by it | works only in s2idle [M] |
| Touch: glove | GT1151Q guide: commands 0x0b (finger), 0x0c (automatic) [D] | no | no; support in this firmware [?] |
| Touch: charger noise mode | commands 0x06 and 0x07 [D], `GTP_CHARGER_SWITCH` in Rockchip's driver (off by default) [C] | no | no |
| Touch: stylus | `GTP_WITH_STYLUS` in the vendor driver, off [C] | a pen device exists if the chip reports a pen | needs an active pen and firmware [?] |
| Touch: hovering | in the GT1x driver only as `GTP_PROXIMITY` (ear detection), off [C] | no | no; the STK3311 does this job |
| Touch: water | nothing in the guides read | - | [?] |
| **MPU6500:** FIFO 512 bytes | 42 samples of accelerometer and gyroscope together, 85 of one alone [D, arithmetic] | the FIFO is used, but with one interrupt per sample; no watermark [C] | not batched |
| MPU6500: screen rotation | interrupt from the DMP [D] | polled by iio-sensor-proxy every 0.7 s [C], chosen by its udev property `iio-poll-accel` [M] | yes, with the screen on; the sample stream stays free for the camera |
| MPU6500: low power accelerometer | 6.9 uA + 0.376 uA per Hz; 450 uA in normal mode [D] | only for motion wake in suspend [C] | no |
| MPU6500: wake on motion | 4 mg steps, up to 1020 mg [D] | yes, `events/in_accel_x\|y\|z_roc_rising_*` [M] | off [M] |
| MPU6500: DMP: steps, tap, screen orientation, low power quaternion | listed in the datasheet [D]; the program is InvenSense's binary, loaded by the host | registers defined, no DMP loader [C] | no |
| **AF8133J** | datasheet not found [?] | single shots, hrtimer trigger, runtime suspend [C] | nobody reads it: no compass service |
| **STK3311:** proximity by interrupt | near and far thresholds [C] | yes, events exist [M] | no: thresholds 0 and 65535 [M], user space polls |
| STK3311: light by interrupt | window of two thresholds, registers 0x0A-0x0D, enable bit 3 of 0x04 [D] | not in the mainline driver [C] | no |
| STK3311: wait state between measurements | `EN_WAIT`, register 0x05: 5.9 ms to 1.5 s; 29 uA while waiting [D] | bit not used [C] | no |
| STK3311: light range | four gains: 1.77, 7, 28 or 113 klux full scale at 95 ms [D, arithmetic] | selectable by `in_illuminance_scale` | the most sensitive one, 1.77 klux |
| STK3311: subtract a fixed reflection of the glass | `EN_ASO`, registers 0x15-0x16 [D] | no | no |
| **Vibrator** strength | Android phones change amplitude | on or off | on or off |
| **RGB LED** brightness | software only on this board | on or off, blinking by timer | notifications |
| **Flash:** torch | 214 mA (47 mV over 0.22 ohm) [D, sheet 18] | on or off | torch button of phosh |
| Flash: strobe | about 860 mA: RSET 68 k and 0.22 ohm [D, arithmetic]; 8 levels and 220 ms or 1.3 s limit by pulses on EN [D] | full level only | [?] |

## Driver

| Part | Driver | Open | Who is most complete |
|---|---|---|---|
| Touch | `goodix.c` (`goodix_ts`) | driver open; the firmware in the chip's own flash is closed. `goodix_1158_cfg.bin` missing in the log is harmless | **megi 7.3** for power, **Goodix's gt1x** for functions |
| MPU6500 | `inv_mpu6050` | open; the optional DMP program is closed | **mainline** (motion wake, FIFO, runtime PM) |
| AF8133J | `af8133j` | open | mainline, written by Icenowy Zheng and megi |
| STK3311 | `stk3310` | open | mainline plus megi's regulators; for functions Rockchip's `ps_stk3410.c`, `ls_stk3410.c` |
| Volume keys | `adc-keys` | open | all the same: Rockchip's `rk_keys.c` polls every 100 ms too |
| Vibrator | `gpio-vibra` | open | mainline; megi only makes regulator and pin optional |
| LEDs | `leds-gpio`, `leds-group-multicolor` | open | same |
| Flash | `leds-sgm3140` as a stand-in | open | same; nobody has an AW3641E driver in the trees read |

What differs, from the code [C]:

- **Touch.** ALT's 6.18.29 equals megi's 6.18: `poweroff-in-suspend` cuts the rail in system suspend. megi's 7.3 adds runtime PM: `goodix_input_open()` and `goodix_input_close()` power the chip only while somebody has it open, 500 ms delay. It also stops announcing a Windows key and F1-F6 on touch screens that have none, because the console's keyboard handler then keeps the device open for ever. Our phone still announces them [M: key bitmap of the touch input].
- **Rockchip's gt1x** has gesture wake, charger mode, ear proximity, ESD watchdog (polls every 2 s), firmware update. All are off in its header.
- **MPU6500.** Rockchip's `mpu6500_acc.c` says "always use poll mode". It is a step back, nothing to port.
- **STK3311.** `stk3310_init()` switches light and proximity on at probe, and there is no runtime PM: proximity (IR LED included) stays on all the time the phone is awake, screen off too. Its supplies are in use on the idle phone [M]. The cost is small: 90 uA for light, 100 uA for proximity, and the LED at its default 100 mA for 0.37 ms in every 95 ms, 0.4 mA on average [D, I]. Together below 2 mW. megi's version switches the supplies in system suspend.
- **Android's way.** Sensors collect samples in their own FIFO, and the main processor is woken when the FIFO is full or the agreed delay is over. Often a small sensor processor does it. The RK3399 has two Cortex-M0; the one in the power management domain could in theory reach I2C4 [I]. No such firmware was found, and the MPU6500 can already watch for motion alone, so this is not worth doing first.

## Gaps

1. **The light sensor is read about ten times a second** while automatic brightness is on. [C] `get_interval()` in iio-sensor-proxy takes the integration time as the poll period; [M] it is 0.09472 s here. Every changed value is a D-Bus signal, and gsd-power sets the backlight again on each. One or two a second are enough: gsd-power smooths with a time constant of 1.6 s anyway [C]. `ambient-enabled` is true on this phone [M]. The share in the 1.4 % of a core once seen for iio-sensor-proxy was not separated: the accelerometer stream ran then too. With the screen off iio-sensor-proxy used no CPU time in 20 s [M], so this costs only with the screen on.
2. **Volume keys cost 9.6 interrupts a second, screen off included** [M]. The ADC of the RK3399 has no comparator or threshold interrupt, only "conversion done" [D: TRM chapter 26], so a press cannot be an interrupt. But the polling can be stopped at run time: writing 1 to `/sys/class/input/inputN/inhibited` stops the poller [C: `input_inhibit_device()`]. It cannot be slowed that way: `poll` is 100 and its limit `max` is 100 too [M], and a bigger value is refused [C: `input_dev_set_poll_interval()`]. The limit follows `poll-interval` in the device tree.
3. **Touch keeps scanning with the screen off.** By the sister chips' datasheets 3 mA x 3 V = 9 mW in green mode, more when touched in a pocket [D, I]. Each touch interrupts the CPU and is then thrown away by phoc.
4. **Proximity is polled every 0.7 s during a call** [C: `iio_poll_proximity_set_polling()`], so the screen may go dark up to 0.7 s after the phone is at the ear. The interrupt is wired and the driver sends events; iio-sensor-proxy 3.7 cannot use them, nor can 3.9 [C].
5. **Proximity threshold 100**, while 13 and 67 were read at rest on different days [M]. Mainline and megi 7.3 have 300 [C].
6. **Motion wake is off.** Tests: about 16 mg wakes from noise, 36 mg sometimes [M]. The driver takes the low pass filter out for it (`INV_MPU6050_FILTER_NOLPF`); in low power mode the chip has no filter anyway, the bandwidth is 1.1 kHz [D]. At 220-300 ug per root Hz [D] that is 7-10 mg of noise, and 10-14 mg in the difference of two samples, which is what the chip compares [I]. So 16 mg is inside the noise and 36 mg only about three times above it.
7. **The signs of the accelerometer axes disagree.** Ours: `1,0,0; 0,-1,0; 0,0,1` [M]. Mainline: last value -1. megi 7.3: `-1,0,0; 0,1,0; 0,0,-1`, which is ours with every sign turned [C]. Portrait and landscape work here, so take none blindly.
8. **Compass is raw.** 1.02 gauss was read once and 0.61 another day [M]; the Earth has 0.25-0.65. Needs offsets for each phone. iio-sensor-proxy 3.7 supports only a ready-made tilt compensated compass [C: `drv-iio-buffer-compass.c`].
9. **Headset button** wired to ADC channel 2, no node in any tree read. 504 of 1023 is read without a headset [M]: a divider of 10 k to 1.8 V and 10 k to ground. By the drawing a pressed button gives about 0.6 V, raw 340, not 0 V, and plain headphones give the same all the time [D, I], so a plain key node is not enough. See [audio.md](audio.md), gap 5.
10. **Vibration has no strength.** The shortest effects are 25-45 ms at full power [M: feedbackd theme].
11. **Flash levels** are not reachable with the SGM3140 driver, and its strobe always uses full current. The driver ends a flash after 250 ms [C]; the chip itself stops it at 220 ms after the single pulse the driver gives [D].
12. **Light sensor range and scale.** The gain is x64 with 95 ms, the chip's default. The datasheet gives 0.027 lux per count there and 1.77 klux full scale; the driver reports 0.1 lux per count, 3.7 times too much [C, D: STK3311-A]. Daylight outdoors is far above, how far depends on the dark glass [?]. Beyond the limit all bright scenes look alike to automatic brightness.

## What it can be used for

- Double tap or swipe while the screen is off but the phone is awake (music, charging). From deep sleep only with other boot firmware, not proven.
- Lift to wake from deep sleep, checked against the proximity sensor so that a pocket does not light the screen.
- Turn face down to silence, shake for torch: accelerometer, software only.
- Step counting: collecting 25 Hz in the FIFO gives 85 samples, 3.4 s. The phone would have to wake every 3 s, so in deep sleep it is not practical without the DMP [I].
- Camera stabilisation: the gyroscope stream at 200 Hz, already used by the camera program.
- Compass in maps, after calibration. Headset button for calls and music.
- A steady LED in sleep for a missed call: `leds-gpio` has `retain-state-suspended` [C]. Whether GPIO4 holds its level in this phone's sleep is not checked [?].

## Improvements

Roughly ordered by worth. "Hands" means someone must touch or hold the phone.

### 1. Read light once or twice a second
- **Change:** in iio-sensor-proxy `src/drv-iio-poll-light.c`, `get_interval()`: `return MAX (time * 1000, 800);`. No kernel change. Do not lengthen the integration time instead: the driver does not correct the lux scale for it.
- Do not drop small changes in iio-sensor-proxy. gsd-power moves its filter only when a signal comes [C: `iio_proxy_changed()`], so brightness would stop half way. A dead band belongs in gsd-power, just before the backlight write.
- **Gain:** up to 9 fewer polls a second with the screen on, with their D-Bus traffic and backlight writes [C]. Power not measured, probably tens of milliwatts at most [I].
- **Risk:** low. Brightness follows a little later, and in steps of about a third of the way [I]. If the steps are visible, take 400 instead of 800.
- **Test:** `busctl monitor net.hadess.SensorProxy` for 10 s under changing light, before and after; CPU time of iio-sensor-proxy, dbus-daemon and gsd-power. Hands: no.

### 2. Lift to wake
- **Change:** no kernel change. In a sleep hook, before suspend, as root in the MPU6500's IIO directory: `sampling_frequency` = 10, `events/in_accel_x|y|z_roc_rising_value` = 9.5, `..._rising_en` = 1, and `power/wakeup` = `enabled` on the I2C device. Set the frequency first: the driver ties the threshold to it. After resume write 0 to `..._rising_en` and restore the old frequency (50 now [M]). By the driver's arithmetic this is 8 Hz and about 120 mg in sleep [C]. A slow rate helps: the chip compares neighbouring samples, so a turn of the hand gives a bigger step [I].
- Do not leave it on while awake: the driver then keeps the accelerometer in normal mode, 0.45 mA, and every movement is an interrupt [C, D]. Skip the hook if the sample stream is in use (`buffer/enable` is 1).
- After waking find the reason by comparing the counters in `/sys/class/wakeup/*/event_count` with their values before the sleep (`/sys/power/pm_wakeup_irq` is empty on this phone [M]). Then read proximity; if covered, sleep again without lighting the screen. That needs phosh, which now lights it at every resume. Make it a user setting, off by default.
- **Gain:** the phone wakes as it is picked up. The sensor takes about 10 uA [D].
- **Risk:** false wakes in a pocket or car can cost much more than the function saves. Count them first.
- **Test:** 40 s sleeps with an alarm at 80, 120, 200 and 300 mg: ten on a table, ten lifted, then an hour of walking. Hands: yes.

### 3. Quick and safe ear detection
- **Change:** device tree `proximity-near-level = <300>`, or without a kernel a udev property `PROXIMITY_NEAR_LEVEL=300`. In iio-sensor-proxy poll at 150 ms instead of 700 ms (it polls only while a call claims it), later use the IIO threshold event.
- **Gain:** the screen goes dark in 0.15 s, not 0.7 s, and does not go dark because of a screen protector.
- **Risk:** 300 may be too high for this sensor and glass. By datasheet a grey card at 3 cm without glass gives 504-616 at the settings used here. Measure first.
- **Test:** read `in_proximity_raw` free, at 10, 5, 2 cm and at the ear. Hands: yes, 2 minutes.

### 4. Volume keys: stopped when nobody needs them
- **Change now:** a small root helper following the screen state. Dark, nothing playing and no call: write 1 to `/sys/class/input/<adc-keys>/inhibited`. Otherwise 0.
- **Slower instead of stopped** needs a change below: `poll-interval = <300>` in the device tree raises the limit, and the helper or a udev rule then writes 100 to `poll` for a lit screen. Or in `adc-keys.c`: poll at 300 ms and at 30 ms after the first reading off the resting level.
- **Gain:** 9.6 interrupts a second fewer in the dark [M]. Small in watts while the board takes 2.3 W; it counts once idle is quiet.
- **Risk:** at 300 ms a short click may be lost. If the helper dies while inhibited the keys are dead until restart, so let the service write 0 on exit.
- **Test:** interrupt counter of `ff100000.saradc` over 60 s, then clicks. Hands: for clicks.

### 5. Touch asleep when the screen is dark
- **Change:** port megi 7.3's runtime PM in `goodix.c` (`goodix_input_open/close`, `DEFINE_RUNTIME_DEV_PM_OPS`, `linux,keycodes`, `num_keys`). phoc keeps the device open, so the same screen helper must write 1 to `inhibited`, which calls `close()` [C]. In our present driver `inhibited` would only hide events, not stop the chip.
- **The port alone does not cut the power here.** With `poweroff-in-suspend` the driver holds the chip in reset and releases `vcc3v0_touch`, but the light sensor holds the same rail for its I2C pull-ups [M: three users]. The draw in reset is not in the datasheets read [?]. Better: for runtime suspend send the sleep command (0x05, 0.1 mA by sister chips), and leave by reset only. Keep the rail cut for system suspend.
- **Do not use the driver's other resume path as it is:** if the version read back does not match, `goodix_resume()` writes the whole configuration to the chip [C]. See "Do not do".
- Better later: `drm_panel_follower`, with gesture mode (our gesture patch) instead of power off, so a double tap lights the screen while the phone is awake.
- **Gain:** about 9 mW with the sleep command [D of sister chips, I] and no interrupts from a pocket.
- **Risk:** the chip needs a reset at screen on; the first touch may be lost for about 0.1 s [I]. Merge by hand with our gesture patch: both change suspend and resume. A module is enough.
- **Test:** `power/runtime_status` of 3-0014 is `suspended` when dark; 100 cycles of screen off and on, touch at once. Hands: yes.

### 6. Vibration with strength
- **Change:** enable `CONFIG_PWM_GPIO` (off now [M]); device tree: a `pwm-gpio` node on GPIO3_B1 and `pwm-vibrator` instead of `gpio-vibrator`. `CONFIG_INPUT_PWM_VIBRA` is a module already.
- **Gain:** softer key clicks; feedbackd's strength slider gets a meaning. It is still a simple motor: it will not feel like an iPhone.
- **Risk:** timer interrupts during vibration; at low duty the motor may not start.
- **Test:** 200 Hz to 1 kHz, 30-100 % duty, by hand. New kernel config and device tree.

### 7. Sensors off when not used: STK3311
- **Change:** in `stk3310.c` add runtime PM. Standby by default; light or proximity on at read or at event enable, with a delay longer than one integration.
- **Gain:** the IR LED stops pulsing; below 2 mW in all [D, I].
- **DANGER of the opposite:** never switch off light alone. Without light and without the wait state the chip repeats the 0.37 ms proximity measurement without a pause, and the LED (100 mA) is on almost all the time [D, I]. Proximity alone needs `EN_WAIT` and a wait of 100 ms or so (register 0x05 = 0x10).
- **Risk:** the first read after a pause waits for a full conversion. Events must keep proximity on.
- **Test first:** screen off, unplugged, 10 minutes with the driver bound and 10 unbound. The battery gauge's steps of 3 mA may hide it. Worth doing only once idle is far lower than today.

### 8. Batching for the motion sensor
- **Change:** in `inv_mpu_ring.c` read the FIFO by timer or every n-th interrupt, and offer `hwfifo_watermark`. The MPU6500 register map has no watermark, only overflow [D], so the data-ready interrupt has to be off and a timer used.
- **Gain:** at 200 Hz with six axes, from 200 to about 10 wakeups a second. Helps the camera and games, not idle.
- **Risk:** moderate: sample times have to be computed, and the camera program depends on them.

### 9. Headset button, compass, flash
- **Button:** as Rockchip's `rk_headset_irq_hook_adc.c` does it: at plug-in switch the microphone bias on, read ADC channel 2 to tell a headset from headphones, and poll the button only while a headset is in. A bare `adc-keys` node would report a held key with plain headphones [I]. Measure the levels first. Hands and a headset; details in [audio.md](audio.md).
- **Compass:** collect points while turning the phone, fit an ellipsoid, store offsets per phone, compensate tilt with the accelerometer. First settle the axis signs. User space only.
- **Flash:** a small AW3641E driver sending 1-8 pulses (0.75-10 us each) on EN for the level. Interrupts must be off during pulses. Torch cannot go below 214 mA by the datasheet; PWM on FLASH only raises it. Do not raise it: the LED's limit is not known.

### 10. Automatic brightness that knows daylight
- **Change:** a udev rule, no kernel: `SUBSYSTEM=="iio", ATTR{name}=="stk3310", ATTR{in_illuminance_scale}="0.4"` (7 klux full scale) or `"1.6"` (28 klux). iio-sensor-proxy reads the scale at start, so it must be set before.
- **Gain:** the sensor no longer saturates in bright light [D]. gsd-power uses the light only relative to the level the user chose, so the wrong absolute scale does not matter.
- **Risk:** coarser steps in a dark room: 0.11 or 0.43 lux per count.
- **Test:** read `in_illuminance_raw` at a window and in the sun; 65535 now means saturated. Then check a dark room. Hands: yes.

### Do not do
- **DANGEROUS: do not write the touch configuration (0x8050-0x813E) or its firmware.** The GT1158 layout is not public, a bad one can stop touch, and it may be stored in the chip. A higher report rate would need exactly this.
- Do not turn on the vendor's ESD watchdog: it polls every 2 s for a fault not seen here.
- Do not copy Rockchip's sensor drivers: they poll.

## Sources

- Touch: [mainline goodix.c](https://github.com/torvalds/linux/blob/master/drivers/input/touchscreen/goodix.c), [megi 7.3](https://codeberg.org/megi/linux/src/branch/orange-pi-7.3/drivers/input/touchscreen/goodix.c), [Rockchip gt1x](https://github.com/rockchip-linux/kernel/blob/develop-4.19/drivers/input/touchscreen/gt1x/gt1x_generic.h), [Goodix gt1x driver](https://github.com/goodix/gt1x_driver_generic), [GT1151Q programming guide](https://files.waveshare.com/upload/9/9c/GT1151Q_Application-EN.pdf)
- MPU6500: [product specification](https://cdn.eicom.ru/media/PDF/8196992.pdf), [register map](https://web.archive.org/web/2020id_/https://www.invensense.com/wp-content/uploads/2015/02/MPU-6500-Register-Map2.pdf), [driver core](https://github.com/torvalds/linux/blob/master/drivers/iio/imu/inv_mpu6050/inv_mpu_core.c), [FIFO](https://github.com/torvalds/linux/blob/master/drivers/iio/imu/inv_mpu6050/inv_mpu_ring.c), [Rockchip](https://github.com/rockchip-linux/kernel/blob/develop-4.19/drivers/input/sensors/accel/mpu6500_acc.c)
- STK3311: [mainline](https://github.com/torvalds/linux/blob/master/drivers/iio/light/stk3310.c), [megi 7.3](https://codeberg.org/megi/linux/src/branch/orange-pi-7.3/drivers/iio/light/stk3310.c), [Rockchip, sister chip STK3410](https://github.com/rockchip-linux/kernel/blob/develop-4.19/drivers/input/sensors/psensor/ps_stk3410.c). [STK3311-A datasheet 1.0](https://uploadcdn.oneyac.com/attachments/files/brand_pdf/sensortek/91/DA/Sensortek-STK3311-A.pdf)
- Magnetometer: [af8133j.c](https://github.com/torvalds/linux/blob/master/drivers/iio/magnetometer/af8133j.c). No datasheet found
- Flash: [AW3641E datasheet V1.3](https://www.ickey.cn/static-pf/datasheet/2d/92/2f28/2d922f28f77de5278411623f676d085d.pdf), [leds-sgm3140.c](https://github.com/torvalds/linux/blob/master/drivers/leds/flash/leds-sgm3140.c)
- Keys and vibrator: [adc-keys.c](https://github.com/torvalds/linux/blob/master/drivers/input/keyboard/adc-keys.c), [input.c](https://github.com/torvalds/linux/blob/master/drivers/input/input.c), [input-poller.c](https://github.com/torvalds/linux/blob/master/drivers/input/input-poller.c), [rk_keys.c](https://github.com/rockchip-linux/kernel/blob/develop-4.19/drivers/input/keyboard/rk_keys.c), [headset button](https://github.com/rockchip-linux/kernel/blob/develop-4.19/drivers/headset_observe/rk_headset_irq_hook_adc.c), [pwm-gpio.c](https://github.com/torvalds/linux/blob/master/drivers/pwm/pwm-gpio.c)
- Board: [mainline device tree](https://github.com/torvalds/linux/blob/master/arch/arm64/boot/dts/rockchip/rk3399-pinephone-pro.dts), [megi 7.3 device tree](https://codeberg.org/megi/linux/src/branch/orange-pi-7.3/arch/arm64/boot/dts/rockchip/rk3399-pinephone-pro.dts), [schematic](https://files.pine64.org/doc/PinePhonePro/PinephonePro-Schematic-V1.0-20211127.pdf), [PINE64 wiki](https://wiki.pine64.org/wiki/PinePhone_Pro), [RK3399 datasheet](https://rockchips.net/wp-content/uploads/2025/03/Rockchip-RK3399-Datasheet-V2.1-20200323.pdf), RK3399 TRM part 1 V1.4, chapters 6 and 26
- User space: [iio-sensor-proxy 3.7](https://gitlab.freedesktop.org/hadess/iio-sensor-proxy/-/tree/3.7), [Android sensor batching](https://source.android.com/docs/core/interaction/sensors/batching)
