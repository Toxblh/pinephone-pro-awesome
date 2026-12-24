# What Android does, and whether this phone could

| On Android | Here |
|---|---|
| Double tap to wake | the controller has it, see [double-tap-wake.md](double-tap-wake.md) |
| Draw a letter or swipe on a dark screen: camera, torch | the family's guide lists swipes too, the same patch could report them |
| Lift to wake | the motion sensor (MPU-6500) has wake on motion. It does wake the phone from deep sleep; the threshold is still to be found, see [double-tap-wake.md](double-tap-wake.md) |
| Turn face down to silence | accelerometer and proximity are there, it is a matter of software; the Z axis has to be checked first |
| Double press of the power key for the camera, volume keys for the torch | software only |
| Screen off at the ear | works through the proximity sensor, better with the threshold of mainline |
| Touch boost: a higher clock for a moment after a touch | `CONFIG_UCLAMP_TASK` is off in ALT's kernel. On a OnePlus 6T a constant hint gave about 10 frames a second more |
| Doze: wake now and then, fetch messages, sleep again | the clock wakes the phone. Estimate: 20 s every 15 minutes cost 13 mA |
| Messages at once in sleep | needs Wi-Fi to wake the phone. The line is wired, but known to break with some firmware |
| Memory clock by load | needs Rockchip's boot firmware |
| Adaptive charging, stop at 80 % | the charger is under the kernel's control, there is no knob for it yet |
| Always-on display | an LCD with one backlight: possible but wasteful |
| Fingerprint, NFC | no hardware |
