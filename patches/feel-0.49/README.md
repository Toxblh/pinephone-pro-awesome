# feel-0.49: touch, lock screen and power key

For ALT p11: phoc and phosh 0.49.0-alt2, gnome-settings-daemon 48.1-alt1. `phosh/0001` contains the series [phosh-0.49](../phosh-0.49).

| Part | What you notice |
|---|---|
| phoc 0001-0005 | panels follow the speed of the finger at release and do not jump when a drag starts |
| phosh 0003 | no glow at the end of the app list |
| phosh 0004 | a tap on the notification of a screenshot opens it |
| phosh 0006, 0007 | with `pin-length` set, the PIN is checked at its last digit; input is accepted sooner after a wrong PIN |
| phosh 0009 | power key twice within 400 ms opens an app; on a locked phone the PIN comes first |
| phosh 0010 | double tap wakes the dark screen, until deep sleep. phosh switches it on when the screen goes dark; the touch controller does the work. Needs kernel [ppp1](../linux-6.18.29-ppp1). Off: `double-tap-wake false` |
| gsd 0001 | the light sensor does not end the dimming before the screen goes off |
| gsd 0002 + phosh 0008 | the screen stays dark when only the clock woke the phone (`DOZE` in [ppp-power](../../power)) |
| `theme/custom.json` | feedbackd theme with short vibrations |

Tested on the phone: double press opens the camera in 0.3 s when unlocked and asks for the PIN when locked, a single press still locks at once.

`install.sh on` expects the built `phoc`, `phosh` and `gsd-power` next to it, copies them to `/opt/phosh-feel` and mounts them over the packaged
ones. It refuses other package versions and stays off after three starts without a lasting session. **Run `off` before updating these packages.**

Settings, as the user (`gsettings --schemadir /opt/phosh-feel/schemas set phosh-super KEY VALUE`): `power-double-press-app 'APP.desktop'`, `pin-length N`.
Every program of the user can read `pin-length`; it is 0, off, by default.
