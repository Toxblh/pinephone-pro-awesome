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
- Untouched, it slept through to the alarm in every test.
- Can the pin (GPIO3_B5) wake the RK3399 from deep sleep? Other wake sources of this phone sit on GPIO0 and GPIO1. One test says yes, with the touch
  interrupt as the cause, but the phone had been falling asleep for less than a second. To be repeated.
- The chip knows the gesture: in light sleep (s2idle) a double tap woke the phone and the chip reported 0xCC, without any change of its configuration.
- While nobody touches it in this mode, the chip does not answer on I2C. That is no fault: after the gesture it answers at once.
- Double tap out of deep sleep: the two halves work, both together are still to be tried.
- Power: the datasheets of the GT1151 and GT917S say 0.8 mA. Not measured here.

**Test.** As root, `cyc.sh MODE ANY SECONDS` sleeps once with an alarm as a way back, and writes what woke the phone to `log` beside it:

    cyc.sh deep 1 40      any touch wakes: tests the pin alone
    cyc.sh s2idle 0 40    double tap in light sleep: tests the chip alone
    cyc.sh deep 0 40      double tap in deep sleep: what we want

Count to five after the screen has gone dark. `Gesture 0xcc` in the log is the chip's own double tap.

If the pin turns out not to wake the phone, what is left is another TF-A (without `PMU_INPUT_CLAMP_EN`, a guess) or light sleep, which takes 1250 mW
instead of 177 mW by [megi's measurements](https://xnux.eu/log/081.html).
