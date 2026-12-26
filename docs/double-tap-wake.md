# Double tap to wake, by the touch controller

The controller looks for the gesture on its own while the phone is in deep sleep, and pulses its interrupt line when it sees one.

**Chip.** The phone tried here has a GT1158 (`Goodix-TS 3-0014: ID 1158`), not the GT917S of the wiki. Registers are from the
[GT1151Q guide](https://files.waveshare.com/upload/9/9c/GT1151Q_Application-EN.pdf) and [Goodix's driver](https://github.com/goodix/gt1x_driver_generic),
which serves the whole family.

| What | GT1x (this phone) | GT9xx |
|---|---|---|
| enter gesture mode | 0x8041 = 00, 0x8042 = F8, then 0x8040 = 08 | 0x8046 = 08, then 0x8040 = 08 |
| the gesture | 0x814C | 0x814B |
| double tap | CC | CC |
| leave the mode | hardware reset | hardware reset |

**What stood in the way.** The driver of the pine kernels cuts the controller's power in suspend (`poweroff-in-suspend`), and the device tree switches
its rail off as well (`regulator-off-in-suspend` on `vcc3v0_touch`). 0001 and 0002 change both, but only while `power/wakeup` of the device is `enabled`
does the driver keep the chip on.

**Known so far (24 December 2026)**

- The phone sleeps and wakes with the controller in this mode; touch works afterwards and its configuration is unchanged.
- **The touch pin (GPIO3_B5) does not wake the RK3399 from deep sleep** with the firmware this phone has. The controller saw the double tap there, reported 0xCC
  and pulled the line low, but the phone slept on until the alarm. The line still being low, listening for a level instead of an edge changed nothing.
  An earlier test that seemed to say otherwise had caught the phone while it was still falling asleep.
- The chip knows the gesture: in light sleep (s2idle) a double tap woke the phone and the chip reported 0xCC, without any change of its configuration.
- While nobody touches it in this mode, the chip does not answer on I2C. That is no fault: after the gesture it answers at once.
- Power: the datasheets of the GT1151 and GT917S say 0.8 mA. Not measured here.

**Test.** As root, `cyc.sh MODE ANY SECONDS` sleeps once with an alarm as a way back, and writes what woke the phone to `log` beside it:

    cyc.sh deep 1 40      any touch wakes: tests the pin alone
    cyc.sh s2idle 0 40    double tap in light sleep: tests the chip alone
    cyc.sh deep 0 40      double tap in deep sleep: what we want

Count to five after the screen has gone dark. `Gesture 0xcc` in the log is the chip's own double tap.

## In use since 26 December 2026

While the phone is awake with a dark screen the controller is in this mode too, and a double tap lights the screen: kernel patch 0039 in
[linux-6.18.29-ppp1](../patches/linux-6.18.29-ppp1) and phosh patch 0010 in [feel-0.49](../patches/feel-0.49). Tried by hand on the phone.

## What is left for deep sleep

**Why the touch pin does not wake it.** The [RK3399 datasheet](https://rockchips.net/wp-content/uploads/2025/03/Rockchip-RK3399-Datasheet-V2.1-20200323.pdf)
promises it for two groups of pins only: "GPIO0 and GPIO1 can be used to wakeup system from low-power mode". Those two live in the power controller's own domain.
GPIO2-4 live in the logic domain, and the touch controller is on GPIO3. The power key and the motion sensor are on the right side of that line.
The Samsung Chromebook Plus (gru-kevin), for which Rockchip wrote much of this sleep code, has its touch screen on the very same GPIO3_B5: its
[device tree](https://github.com/torvalds/linux/blob/master/arch/arm64/boot/dts/rockchip/rk3399-gru-kevin.dts) marks the trackpad (GPIO1) as a wakeup source and the touch screen not.
So this is the board's wiring, not a bug of the kernel or the touch controller.

- **Another TF-A.** Not promised by the datasheet, but not ruled out. Upstream sets `PMU_INPUT_CLAMP_EN` for sleep ("clamp vd_logic when in power mode"),
  still so in November 2026, and has no setting to leave it out. In the example log of
  [Rockchip's own guide](https://github.com/mfkiwl/rk-open-docs/blob/master/TRUST/Rockchip_RK3399_Developer_Guide_System_Suspend_CN.md) for its closed firmware
  the mode register is 0x1466bf51, where that bit is off, and on waking it prints the status of all five groups of pins. Whether a pin of GPIO3 wakes the phone
  without the clamp is still a guess, and sleep may cost more. To be tried from a separate SD card, not by flashing the phone.
- **The motion sensor.** The MPU-6500 is on GPIO1, like the power chip that does wake the phone, and the kernel already knows wake on motion
  (`events/in_accel_x|y|z_roc_rising_en` and `power/wakeup`). It does wake the phone from deep sleep.
  With a threshold of about 16 mg it did so within 2-8 s in four sleeps of four, probably from the sensor's own noise. At about 36 mg the phone slept through
  40 s on a table three times, but woke early at other times, and no double tap was caught this way. More fit for waking when the phone is picked up. In a
  pocket it would wake all the time.
- **Light sleep** works today, but takes 1250 mW instead of 177 mW by [megi's measurements](https://xnux.eu/log/081.html).
