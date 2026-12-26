# Phone interface: gestures, motion, lock, keyboard, notifications

phosh 0.49 draws its main movements at 58-60 fps here, so what separates it from iPhone and Android is behaviour, not frame rate: movement after lifting the finger ignores the finger's speed, fast flicks are often not recognised, and there is no app switch, back or reach gesture.
Several fixes already exist upstream; the movement fix is about 60 lines in the compositor (phoc). Most items cost no energy, some save a little.

Marks: [M] measured or read on the phone, [C] read in code, [D] in a manual, [I] inference, [?] not established. "px" below is a logical pixel; at scale 1.75 one is 1.04 Android dp on this 269 ppi panel [I, arithmetic].

Checked versions: phone has phosh and phoc 0.49.0, stevia (keyboard) 0.50.1, feedbackd 0.8.4 [M]. This is also the newest ALT p11 offers [M]. Upstream: phosh, phoc and stevia 0.59 (November 2026) plus later commits until 26 December 2026; feedbackd 0.8.11 [C]. phosh and iio-sensor-proxy on the phone are our own patched builds, with faster drawing and rotation [M].

| Behaviour | iPhone / Android | phosh 0.49 here | Newest upstream |
|---|---|---|---|
| **Frame rate** | 60 or more | app list 60, top panel 58-59, home fold 58-60 fps [M] | same, plus cheaper app list [C] |
| **Finger tracking** | content sticks to the finger | sticks, but in whole px (1.75 screen dots a step), and jumps up to 16 px at the start [C] | same; open MR 828 removes the jump, draft 515 the steps |
| **Letting go** | speed of the finger continues in a spring [D: WWDC18 803; C: Launcher3] | fixed ease-out curve, at most 300 ms, starts from its own speed [C] | same |
| **Flick recognised from** | Android: 500 dp/s [C] | 1500 px/s [C] | same |
| **Position threshold** | Apple: projected end point, position plus speed [D] | 30 % of the way, position only [C] | same |
| **Catch a moving surface** | yes | yes [C] | yes |
| **App shrinks into its card on swipe up** | yes | no: overview slides over the app | exists, off by default: flickers [C] |
| **Quick switch along the bottom edge** | yes, both | none | draft MR 1341 |
| **Back from the screen edge** | iOS in apps; Android system wide with preview | only inside libhandy/libadwaita apps | draft MR 829 |
| **Reach the top with one hand** | iPhone lowers the screen [D]; Android has a one-handed mode [C] | none | none; issue 385 |
| **App launch** | icon grows into the app, can be interrupted | splash with icon, 200 ms fade [C] | launching apps get a card in the overview (0.53) |
| **Rotation** | animated turn | picture jumps; settles 0.65-1.06 s after the command, before the patch [M] | no animation |
| **Unlock** | screen lifts away, PIN confirmed by itself | OK button needed; lock screen vanishes in one step [C] | self-confirm (0.59, only with systemd-homed); fade: MR 2024 |
| **Double tap to wake, lift to wake** | yes | no; power key only | no |
| **Notification groups** | stack per app, expandable | grouped per app, expandable [C] | same |
| **Swipe notification away, buttons** | yes | yes [C] | yes |
| **Reply in the notification** | yes | no | no |
| **Pop-up** | queue, 5 s in Android [C] | one, 5 s; a new one replaces the old [C] | same |
| **Hide text on the lock screen** | yes | key `details-in-lock-screen` exists, phosh never reads it [C] | same |
| **Quick settings** | tiles, long press for details | tiles, detail pages, plugins [C] | + location, screenshot, app tray, SSH |
| **Keyboard: word suggestions** | always | only when the app asks [M: `completion-mode ['hint']`]; a menu switch works until the next text field [C] | same default |
| **Keyboard: autocorrect, glide typing** | yes | no [C] | no; speech input in 0.59 |
| **Keyboard: move the cursor** | hold space | hold space, then drag [C] | same |
| **Screenshot** | power + volume | hold power 1 s, then Screenshot in the menu [C]; no two-button shortcut | + tile in 0.59 |
| **Vibration** | short, graded | 45 ms for a key, on or off only [M, C] | same theme for this phone |
| **Dark style** | by schedule | a tile, no schedule [C] | same |
| **Text selection** | handles, magnifier | GTK4 has both [C]; per app toolkit | same |

## Driver

There is no chip here: this is the user space on top of touch, display and vibrator (see the touch and display pages). All parts are open; there are no blobs in this layer.

| Part | Does what | Files that matter |
|---|---|---|
| phoc | moves panels with the finger, flicks, animations | `src/layer-shell-effects.c`, `src/gesture-swipe.c`, `src/cursor.c` |
| phosh (GTK3, drawn by the CPU) | overview, panel, lock screen, notifications | `src/home.c`, `src/lockscreen.c`, `src/notifications/` |
| stevia | keyboard | `src/pos-input-surface.c`, `src/pos-osk-widget.c` |
| feedbackd and its themes | sounds, vibration, LED | `pine64,pinephone-pro.json` |
| iio-sensor-proxy | rotation, light | our fast rotation patch |

**One kernel difference matters:** GPU priority. panfrost in Linux 6.19 and later lets a program with `CAP_SYS_NICE` (or the DRM master of the GPU device) have its GPU jobs run first [C: `panfrost_high_prio_allowed()`; 7 mentions of `JM_CTX` in 6.19, none in 6.18]. Mesa has the matching code since 25.3 [C], and the phone has 25.3.6 [M]. Android gives this to its compositor. phoc asks for it at start and is refused on our 6.18: "Failed to obtain a high priority context" [M: journal]. megi's 7.3 is newer than 6.19 and his patches do not touch this, so it should have it [I]; Rockchip's BSP uses ARM's own Mali driver instead, not this one. Most complete: mainline.

## Gaps

1. **Speed is thrown away on release.** `phoc_draggable_layer_surface_slide()` sets `anim_t = 0` and runs ease-out-cubic for 300 ms x cube root of the remaining way. The speed from `on_swipe()` only decides the direction [C]. That curve starts at 3 x distance / time. With 576 px left it leaves at about 6450 px/s: 4 times faster than a finger at 1500 px/s, 21 times faster than one at 300 px/s [I, arithmetic]. The eye sees a kick.
2. **Flicks need 1500 px/s** (`FLING_V_MIN`) [C]. Android's launcher uses 0.5 dp/ms (`quickstep_fling_threshold_speed`) [C]. A normal flick between the two, over less than 30 % of the way, springs back [I].
3. **Jump at the start.** Nothing moves until 16 px, then the surface leaps to the finger [C]. Known upstream: phoc issue 374.
4. **Steps of whole px.** Margins are `int32_t` in drag and animation [C]. Phoc issue 293 compares it with Android on the same phone.
5. **Whole screen redrawn on every step**, two "way too much damage" notes, still in upstream main [C]. It holds 60 fps, but the GPU works more than needed [I].
6. **PIN needs an extra tap** and the wrong-PIN shake blocks input for about 0.7 s: 300 ms of movement plus 400 ms wait [C: `shake_entry()`].
7. **Privacy.** Message text is shown on the lock screen: `show-in-lock-screen` is true [M] and `details-in-lock-screen` appears nowhere in phosh, new or old [C].
8. **Keyboard suggestions are mostly off.** `hint` waits for the app's request [C: `on_im_hint_changed()`]. Hunspell support is built in, `ru` and `en_US` dictionaries are installed [M]. The keyboard menu has a switch in both modes, but in `hint` the next text field overrides it. In `manual` it stays until the keyboard restarts: the switch is not saved, and every login starts with suggestions off [C].
9. **Keyboard draws too much.** Stevia repaints all keys for one pressed key, and the pop-up letter repaints the whole keyboard. Both fixed upstream in December [C].
10. **Key click of 45 ms.** The default theme uses 7 ms; this phone's theme overrides it because the motor is plain on/off [C, M]. At 8 keys a second the motor would run 36 % of the time [I, arithmetic]. Whether shorter pulses can be felt is not known [?].
11. **Power menu after "1 s"** uses `g_timeout_add_seconds()`, which is allowed to round [C]; real delay not measured [?].
12. **Carousel wakes apps.** Scrolling the open apps activates each one as it comes to the middle, before a tap [C: `page_changed_cb()`]. Each redraws; cost not measured [?].

Not a gap: catching a moving panel, grouping, swipe away, folders, media player on the lock screen, torch and call page all work in code [C]. They were not tried by hand here.

## What it can be used for

- A phone that follows the hand: the panel is 60 Hz, the touch report rate was not measured here [?], and the compositor has time left (phoc about 4 ms, patched phosh 3-7 ms of a 16.7 ms frame [M]).
- Energy: the shortest way through each task is also the cheapest. With the screen on the phone takes about 3 W [M], so 2 s saved at each unlock is about 6 J [I, arithmetic].
- The accelerometer for lift to wake, face down to silence, rotation. The motor for confirmation. The LED for missed messages.

## Improvements

Ordered by worth. None except item 10 needs a new kernel. Our patched phosh replaces the packaged one by a bind mount [M]; the same way works for phoc [I]. Removing the mount and logging in again restores the old one. Two rules:

- A new phosh binary must keep group `chkpwd` and the setgid bit, as the file on the phone has now (`-rwx--s--x root chkpwd`) [M]. phosh needs it to check the PIN; without it the lock screen may refuse the right PIN [I].
- The login screen starts the same `phoc` [M: greeter script]. A broken phoc means no login screen either, so keep SSH open and know the command that removes the mount.

### 1. Real motion for home and top panel (phoc)
Four small changes in one patch against 0.49. Written from the code, **not compiled**.

- **a.** Take open [MR 828](https://gitlab.gnome.org/World/Phosh/phoc/-/merge_requests/828) (41 lines): no jump. `git apply --check` passes on 0.49. **Fix it first:** `phoc_draggable_layer_surface_drag_start()` returns early when the finger catches a moving surface, before the new `accept_off_x/y` are set to 0. The offset of the previous drag is then used and the caught surface jumps by 16 px or more [C]. Set both to 0 at the top of that function.
- **b.** Take commit `6ee0709` (wrong key in `phoc_gesture_get_sequence_state()`); applies cleanly.
- **c.** `FLING_V_MIN` 1500 -> 500.
- **d.** Spring with the finger's speed instead of the fixed curve. Android uses stiffness 400 and damping ratio 0.95 (`swipe_up_rect_y_*` in Launcher3 [C]). Here start with stiffness 800 and the same ratio (damping 54), because 400 is slower than today's curve, see Gain:

```c
/* struct drag: add */ double pos, vel;

/* phoc_draggable_layer_surface_slide(): */
drag_surface->drag.pos = margin;
drag_surface->drag.vel = 0;          /* a tap or key starts at rest */

/* phoc_draggable_layer_surface_fling(), before the FLING_V_MIN test.
 * The drag gesture ends first, so the slide is already running here. */
if (drag_surface->state == PHOC_DRAGGABLE_SURFACE_STATE_ANIMATING)
  drag_surface->drag.vel = from_bottom_or_right ? -v : v;
/* If the direction changes below, set vel again after slide(). */

/* on_output_frame_callback(), instead of anim_t and easing: */
double dt = MIN ((now - last_frame) / 1e6, 0.05);
for (double h; dt > 0; dt -= h) {
  h = MIN (dt, 0.002);
  drag_surface->drag.vel += h * (-800.0 * (drag_surface->drag.pos - end)
                                 - 54.0 * drag_surface->drag.vel);
  drag_surface->drag.pos += h * drag_surface->drag.vel;
}
margin = CLAMP (drag_surface->drag.pos, folded, unfolded);
done = fabs (drag_surface->drag.pos - end) < 0.5 && fabs (drag_surface->drag.vel) < 20;
/* When done: margin = end. This test replaces the old one at the top of the function. */
```

- **Trap:** `on_swipe()` looks for the surface under the finger at release. After change (a) the edge stays up to 16 px behind the finger, so the finger may be outside and the flick is lost [I]. Use `priv->drag_surface` first and look up only if it is NULL. Set it to NULL in `on_drag_update()` after a rejected drag, otherwise a slanted sideways flick on the bar can also open the overview (matters for item 6) [C]. `point_is_handle()` must accept a point beyond the edge (it does [C]).
- **Gain:** no kick, no jump, flicks work. Simulated from 250-700 px, finger at 0-3000 px/s [I]:

| | within 1 % of the end | finished |
|---|---|---|
| now | 159-224 ms | 203-286 ms |
| spring 800 / 54 | 194-212 ms | 243-290 ms |
| spring 400 / 38 (Android) | 252-296 ms | 315-398 ms |

- **Risk:** low to medium. A panel could stop half way if the end test is wrong: keep a 600 ms limit that forces the end state.
- **Test:** nested phoc on a PC or the VM first. On the phone scripted swipes (a virtual touch device) at 300, 700, 1500 and 3000 px/s with a count of late frames; log position per frame: the first step after release must be near the last finger step. Then by hand. Hands: yes, 5 minutes.

### 2. Settings that need no code
- Suggestions while typing: in Mobile Settings, On-Screen Keyboard, or `gsettings set sm.puri.phosh.osk completion-mode "['manual']"`, then switch them on in the keyboard menu. In `manual` the app's hint no longer changes the choice, but the switch must be set again after each login [C]. To make it last, a few lines in stevia: save the switch in a setting, or start with it on in `manual`. Suggestions appear only in plain text fields, not for passwords or addresses [C].
- Lock screen: until item 5, `gsettings set org.gnome.desktop.notifications show-in-lock-screen false` hides messages completely. A matter of taste.
- Incoming call silenced by volume down: `gsettings set sm.puri.phosh quick-silent true`. It switches the whole phone to silent, and stays so [C].
- Tiles for dark style and night light: add `dark-mode-quick-setting` and `night-light-quick-setting` in Mobile Settings. Dark style saves nothing much on an LCD.
- **Gain:** documented functions. **Risk:** very low; `gsettings reset` undoes. With `quick-silent` you can forget that the phone is silent. **Test:** type in Chatty. Hands: yes.

### 3. Unlock without the OK button
- **Change:** phosh `ba40224f` (property `pin-length`, submits when the length is reached, hides the button) does not apply to 0.49 as is; merge by hand, about 40 lines. Upstream takes the length from systemd-homed, which this phone does not have [M]. Add a key `pin-length` (0 = off) to the lock screen schema and bind it.
- With it: wait after a wrong PIN 400 -> 150 ms, and the fade of [MR 2024](https://gitlab.gnome.org/World/Phosh/phosh/-/merge_requests/2024) over 150-200 ms (also needs a hand merge).
- **Gain:** one tap less at each unlock; time not measured.
- **Risk:** the setting tells the PIN's length to every program of the user. A wrong length sends a wrong attempt each time: keep upstream's escape (no self-submit while the keyboard is open). Do not touch authentication itself.
- **Test:** right PIN, wrong PIN, longer PIN, delete key, a call on the lock screen. Always with SSH open. Hands: yes.

### 4. Lighter keyboard and app list
- **Change:** stevia `59641a8` applies to 0.50.1; `f832df3` needs a small merge. phosh `0c31539a` (no glow at the end of the list) applies to 0.49. `c7d8f097` (icons loaded in idle) is upstream's version of a patch our build already has: take one, not both.
- **Gain:** the author reports app list 20 -> 45 fps at the end of the list on a Galaxy S4. Here the list already holds 60 [M], so expect less CPU per frame, not more frames. Upstream saw only the pressed key and the pop-up redrawn.
- **Risk:** low. **Test:** CPU time of stevia for 100 scripted key presses; `PHOC_DEBUG=damage-tracking` or the `DamageTracking` property. Hands: no.

### 5. Respect "hide details" on the lock screen
- **Change:** in `create_notification_row()` of `lockscreen.c` read `details-in-lock-screen` of the application (`org.gnome.desktop.notifications.application`, path by app id); if false show app name and count only. The key exists on the phone [M].
- **Gain:** what iPhone and Android do. **Risk:** unknown app id: then follow a global default. **Test:** `notify-send` with and without. Hands: no.

### 6. Switch apps along the bottom bar
- **Change:** in phosh's home bar a horizontal flick activates the next or previous app: draft [MR 1341](https://gitlab.gnome.org/World/Phosh/phosh/-/merge_requests/1341), 115 lines in `home.c` and `home.ui`. It does not apply to 0.49 as is. phoc gives up its vertical drag after 24 px sideways, so both can live together [C].
- This is a switch, not a drag of the window with the finger. That needs the compositor to draw both apps: a later step.
- **Gain:** the most used gesture of both big systems. The bar is only 15 px high [C]; `PHOSH_HOME_BAR_HEIGHT` 15 -> 20 may be needed.
- **Risk:** with the keyboard toggle (long press) on the same bar. **Test:** two and three apps, keyboard open. Hands: yes.

### 7. Screenshot with power + volume down
- A screenshot is possible today without a computer: hold power for a second, then Screenshot in the menu [C: `power-menu.ui`, `on_screenshot_activated()`]. This item only adds the two-button shortcut.
- **Change:** phosh owns the power key (`screen-saver-manager.c`). If volume down comes while power is held, cancel `long_press_id`, set a flag so the release does not blank, and call the screenshot manager. Volume keys arrive through `gnome-shell-manager.c`, so the volume step must be dropped there. Take `f4acba2d` too (open the picture from the notification; applies cleanly). Upstream's tile (`852429ae`, a new plugin) is the alternative without button logic.
- **Gain:** one step instead of two, and open menus can get into the picture [I]. **Risk:** power key logic: test plain blank, long press menu and call muting afterwards. Hands: yes.

### 8. Back from the edge
- **Change:** draft [MR 829](https://gitlab.gnome.org/World/Phosh/phoc/-/merge_requests/829) recognises the edge swipe in phoc. Wayland has no "back" message; the discussion is open (phoc issue 437). It does not apply to 0.49.
- **Gain:** large for Android users, but only if apps understand what is sent. **Risk:** high: steals touches from maps, drawers and games, and can act twice in libadwaita apps, which have their own edge swipe. Wait for upstream, or try it as an option that is off.

### 9. Calmer vibration
- **Change:** `~/.config/feedbackd/themes/custom.json` with `"name": "custom"`, `"parent-name": "default"` and only the changed entries: `key-pressed` and `button-pressed` (every button in phosh) at 20-25 ms. Then `gsettings set org.sigxcpu.feedbackd theme custom`; `gsettings reset` undoes it [D]. (A user file named `default.json` replaces the whole default theme instead of extending it.) Try 15, 20, 25, 30 and 45 ms by hand. Real strength control needs PWM on the motor pin: see the touch and keys page.
- **Gain:** softer typing, less motor time. Power not measured. **Risk:** too weak to feel. Hands: yes, 5 minutes.

### 10. GPU priority for the compositor
- **Change:** backport the JM context commits (panfrost, 6.19) to 6.18, then give phoc the right: `setcap cap_sys_nice+ep` on the phoc binary (again after each package update). This makes the program "secure", and some libraries then ignore environment variables. Do not use an ambient capability instead: phoc starts the whole session as its child [M], so every app would inherit the right to raise its priority. Being DRM master does not help here: display and GPU are two DRM devices, and phoc is master only of the display [I]. Mesa needs no change.
- **Gain:** panels stay smooth while an app loads the GPU [I]; nothing in idle.
- **Risk:** medium. panfrost is built into this kernel (`CONFIG_DRM_PANFROST=y` [M]), so it needs a whole new kernel, not a module: use a second boot entry or a separate SD card. **Test:** a heavy GL program plus the scripted swipes, before and after. The log line must be gone.

### 11. Move to phosh 0.59 and phoc 0.59
- **Brings:** app shrinks into its card, drawn by the compositor (still behind `PHOSH_DEBUG=thumbnail-overlay`), cards for launching apps, better automatic brightness, slider as an offset, two column panel in landscape, correct start of notifications' apps, and screenshot, location and tray tiles.
- Card animation alone cannot be cherry-picked: `c9919cb` (phoc) and `f63c9838` (phosh) fail on 0.49 and need a private protocol change on both sides.
- **Cost:** wlroots 0.20, settings moved from `sm.puri.phosh` to `mobi.phosh` (migrated once), all plugins rebuilt, our own patches moved. Update phosh and phoc together.
- **Risk:** medium: a session that does not start. Keep the 0.49 files and test in the VM first.

### Not worth it now
- Blur behind panels (draft MR 788): full-screen blur took about 440 ms in a GTK test on this GPU [M]. Phoc's method was not measured, but it costs power on every frame.
- Animated rotation: phosh needs most of a second to redraw everything; make that short first.
- Reachability: possible as an offset of the output in phoc, but every app, popup and touch point has to follow. Nobody has written it.
- Glide typing: no open engine is wired to stevia.

## Sources

- phoc 0.49: [layer-shell-effects.c](https://gitlab.gnome.org/World/Phosh/phoc/-/blob/v0.49.0/src/layer-shell-effects.c), [cursor.c](https://gitlab.gnome.org/World/Phosh/phoc/-/blob/v0.49.0/src/cursor.c), [gesture-swipe.c](https://gitlab.gnome.org/World/Phosh/phoc/-/blob/v0.49.0/src/gesture-swipe.c)
- phoc issues [374](https://gitlab.gnome.org/World/Phosh/phoc/-/issues/374), [293](https://gitlab.gnome.org/World/Phosh/phoc/-/issues/293), [437](https://gitlab.gnome.org/World/Phosh/phoc/-/issues/437), [385](https://gitlab.gnome.org/World/Phosh/phoc/-/issues/385); merge requests [828](https://gitlab.gnome.org/World/Phosh/phoc/-/merge_requests/828), [829](https://gitlab.gnome.org/World/Phosh/phoc/-/merge_requests/829), [519](https://gitlab.gnome.org/World/Phosh/phoc/-/merge_requests/519), [515](https://gitlab.gnome.org/World/Phosh/phoc/-/merge_requests/515), [788](https://gitlab.gnome.org/World/Phosh/phoc/-/merge_requests/788)
- phosh 0.49: [home.c](https://gitlab.gnome.org/World/Phosh/phosh/-/blob/v0.49.0/src/home.c), [lockscreen.c](https://gitlab.gnome.org/World/Phosh/phosh/-/blob/v0.49.0/src/lockscreen.c), [overview.c](https://gitlab.gnome.org/World/Phosh/phosh/-/blob/v0.49.0/src/overview.c); [news up to now](https://gitlab.gnome.org/World/Phosh/phosh/-/blob/main/NEWS); merge requests [1341](https://gitlab.gnome.org/World/Phosh/phosh/-/merge_requests/1341), [2024](https://gitlab.gnome.org/World/Phosh/phosh/-/merge_requests/2024)
- [stevia](https://gitlab.gnome.org/World/Phosh/stevia), [feedbackd](https://gitlab.freedesktop.org/feedbackd/feedbackd), [device themes](https://gitlab.freedesktop.org/feedbackd/feedbackd-device-themes)
- Android: [Launcher3 thresholds](https://android.googlesource.com/platform/packages/apps/Launcher3/+/refs/heads/main/quickstep/res/values/dimens.xml), [springs](https://android.googlesource.com/platform/packages/apps/Launcher3/+/refs/heads/main/res/values/config.xml), [AbsSwipeUpHandler.java](https://android.googlesource.com/platform/packages/apps/Launcher3/+/refs/heads/main/quickstep/src/com/android/quickstep/AbsSwipeUpHandler.java), [SystemUI settings](https://android.googlesource.com/platform/frameworks/base/+/refs/heads/main/packages/SystemUI/res/values/config.xml), [predictive back](https://developer.android.com/guide/navigation/custom-back/predictive-back-gesture)
- Apple: [Designing Fluid Interfaces, WWDC18 803](https://developer.apple.com/videos/play/wwdc2018/803/), [Reachability](https://support.apple.com/guide/iphone/reachability-iph145eba8e9/ios), [switching apps](https://support.apple.com/guide/iphone/switch-between-open-apps-iph1a1f981ad/ios)
- Kernel: [panfrost_device.h](https://github.com/torvalds/linux/blob/master/drivers/gpu/drm/panfrost/panfrost_device.h), [panfrost_drv.c](https://github.com/torvalds/linux/blob/master/drivers/gpu/drm/panfrost/panfrost_drv.c)
- Frame rates and rotation times were measured on the phone. General iPhone and Android rows without a mark in the table are common knowledge of the two systems, not tested here
