# Display and backlight

The picture path works and is already efficient in two points: the screen buffer is compressed (AFBC) and a still picture causes no redraw. It lacks everything a phone does to save on top of that: a lower refresh rate when idle, backlight that follows the picture, a brightness curve for the eye, and a fast wake.
The RK3399 has its own content-adaptive backlight unit, and the backlight wire of this phone sits on the very pin that unit can drive. No mainline or megi kernel uses it. Its registers are described in a public Rockchip manual.

Marks: [M] measured or read on the phone, [C] read in code, [D] datasheet, manual or schematic, [I] inference, [?] not established.

## What it is

| Part | Chip | Wiring |
|---|---|---|
| Display controllers | VOP big (`ff900000`) and VOP little (`ff8f0000`) in the RK3399S | power domains `vopb`, `vopl` inside `vo` inside `vio`, all on the logic rail [D] |
| Link | DesignWare MIPI DSI0 (`ff960000`), 4 lanes | `MIPI_TX0_*`, schematic sheet 16. DSI1 (`ff968000`) is not a second display link here: its PHY receives the camera on ISP1 [M] kernel log |
| Panel | HannStar HSD060BHW4, 5.99", 720x1440 | controller taken to be Himax HX8394-F. The panel datasheet allows seven controllers, all "RAM less" [D] (page shown in megi's log 055); the driver does not check which one is fitted [C] |
| Panel power | `VCC28_LCD` 2.8 V (GPIO3_A1), `VCC18_LCD` 1.8 V (GPIO3_A5), two small LDOs from 3.3 V | reset on GPIO4_D1 [D][M] |
| Tearing signal | `FMARK` of the panel | ends on test point TP22, not on the SoC [D] |
| Backlight | Silergy SY7203DBC boost converter, fed from `VCC_SYS`, 4.7 uH | one LED string, sense resistor 4.7 ohm. No enable line, only `LCD_BL_PWM` [D] |
| Backlight control | GPIO4_C2 | the pin can be `pwm_0`, `vop0_pwm` or `vop1_pwm` [D] TRM part 1, GRF `gpio4c2_sel`. Now `pwm_0`, 50 us = 20 kHz [M] |

Full LED current is 0.2 V / 4.7 ohm = **42.6 mA** [D]. The LED voltage of this panel is not known; a different 5.5" HX8394-F panel states 22.4 V at 40 mA = 0.9 W [D]. So about 1 W in the LEDs at full, plus converter loss [I].

## What it can do

| Capability | By datasheet / Android | In our kernel | Used here now |
|---|---|---|---|
| Resolution | VOP big 4096x2160, little 2560x1600 [D][C] | same | 720x1440, VOP big; little is off [M] |
| Refresh rate | HX8394-F: vertical blanking has a minimum and no stated maximum; 60 Hz "typical" [D] | one mode, 59.99 Hz: 74.25 MHz, 846x1463 [C] | fixed 60 Hz, also for a still picture [M] |
| Lower rate | Android lowers it after an idle time (`ro.surface_flinger.set_idle_timer_ms`) [D] | no second mode, no switch without a full off/on. The VOP itself can take a new line total at the next frame start (`dsp_vtotal`, `sw_dsp_vtotal_imd` = 0) [D] | no |
| Above 60 Hz | link has room (535 of 1500 Mbit/s per lane at 60 Hz) [C]; the panel is the unknown | mode can be replaced by `hx8394-mode.bin` | no |
| Command mode with panel memory | not possible: controller has no frame memory [D], tearing signal not wired [D] | video mode | n/a |
| Panel self refresh | needs panel memory: not possible | helper exists for eDP | n/a |
| Burst mode | supported | on; lane rate = pixel rate x 1.2 = 535 Mbit/s [C]; low power between bursts is enabled [C] | yes |
| Clock lane stop between bursts | in the DSI block (`AUTO_CLKLANE_CTRL`) | supported by flag, not set for this panel [C] | no |
| Compressed buffer (AFBC) | VOP big: one layer; VOP little: none [C] | same | **yes**, modifier `0x0800000000000051` [M] |
| Layers | VOP big 4 windows plus a hardware cursor; two windows take YUV up to 10 bit and scale from 1/8 to 8 times [D] | 4 planes, overlays without AFBC | **one** plane used [M] |
| Gamma table | big 1024 x 10 bit, little 256 x 8 bit [C] | supported, changes without a flash [C] | idle; night light is off [M] |
| Brightness, contrast, saturation, hue (BCSH) | yes, 10 bit in VOP big [D]; Rockchip 4.4 and 4.19 have the registers [C] | no | no |
| Write-back: the finished picture goes back to memory, scaled down if wanted, as RGB or YUV420 | VOP big only [D] | no | no |
| Clock gating of idle VOP layers | on after reset (`auto_gating_en`) [D] | left as it is [C] | probably on [I] |
| **Backlight by content in the VOP (CABC)** | both VOPs: 128-entry table, step up/down, own PWM [D][C] | **no** | no |
| Backlight by content in the panel (55h, 5Eh, C9h, CAh) | yes [D] | register names only [C] | useless alone: its PWM output is not on the 24-pin connector [D] |
| 8-colour idle mode (39h) | yes [D] | not used | no |
| Panel deep standby (B1h `DSTB`) | yes [D] | not used, not needed: both rails are cut [M] | better than standby |
| Backlight PWM | at least 20 kHz [D]; internal filter about 5 kHz, so LEDs get steady current and do not flicker [D], confirmed with a photodiode by megi (log 079) | 20 kHz [C] | correct |
| Brightness curve | Android maps the slider through a gamma function (`BrightnessUtils`) [C] | ALT: 100 equal steps, 1 % to 100 % [C] | linear, level 30 of 99 = 31 % current [M] |
| Automatic brightness | from the light sensor | gsd-power follows the sensor, relative to the level the user chose [C] | on (`ambient-enabled`), sensor present [M] |

### Refresh rates that can be made

Arithmetic from the timings. "Line" is the time of one line; the gate signals inside the panel are set for a given line time.

| Pixel clock | Total | Rate | Line | Status |
|---|---|---|---|---|
| 74.25 MHz | 846x1463 | 59.99 Hz | 11.39 us | today [M] |
| 66 MHz | 840x1485 | 52.9 Hz | 12.73 us | megi's first mode, 2021. Worked with practically the same start-up commands (log 055) |
| 66 MHz | 840x1637 | 48.0 Hz | 12.73 us | not tried. Good for 24 fps film [I] |
| 74.25 MHz | 846x1711 | 51.3 Hz | 11.39 us | not tried. Only longer blanking, same line time. The front porch is then 257 lines, the most the `FP` register of the panel can hold [D] |
| 84.86 MHz | 846x1463 | 68.6 Hz | 9.97 us | not tried. Shorter line: the risky direction. megi saw corruption when he raised only the clock |

The panel is told its porches in command B2h. Ours are `BP` = 0Ch (14 lines) and `FP` = 07h (9 lines), exactly today's mode [C][D]. A longer front porch should therefore come with a new `FP` value (lines minus 2). It may work without: megi's 2021 mode had other porches than B2h said and still gave a picture. The DSI block has 10-bit porch registers; the feature list of the same manual says "up to 63" porch lines, so the long porch is not certain there either [D].

There is no safe large step above 60: the blanking has 23 lines left in total, so a higher rate needs a shorter line and new gate timing. Himax describes that only in an application note nobody has found [D][I].

## Power: why the lit screen costs about 0.5 W without backlight

Measured: screen off 2.3 W, lowest light 2.8 W, 30 % light 3.2 W [M]. megi in 2021: 2.8 W "almost not visible", 4.3 W at full light, so the light itself spans about 1.5 W (log 047). The factory Android was no better: 3.0 W idle at lowest and 4.4 W at highest brightness (same log).

**It is not the backlight.** The lowest level is 1 % of 42.6 mA, that is 0.4 mA or about 10 mW in the LEDs [I]. The converter's own current is 0.1-0.2 mA plus switching loss [D].

What is on only with the lit screen. The parts are established; **the split between them has never been measured** [?]:

| Part | Fact | Can it be lowered |
|---|---|---|
| Panel glass and controller, 2.8 V and 1.8 V | rails on only with the screen [M]. Current unknown | lower refresh rate; column inversion is already set (`NW`=0) [C][D] |
| Memory traffic | up to 249 MB/s, 60 times a second, before compression [I]. It also keeps the memory from resting | lower rate; AFBC already on; memory clock scaling ([memory-firmware-sleep.md](memory-firmware-sleep.md)) |
| VOP big and its bus | 400 MHz, for 62 million pixels a second [M] | 200 MHz should be enough [I] |
| DSI block and PHY | 535 Mbit/s x 4, clock lane always fast [C] | stop the clock lane; lower rate |
| Touch controller in full scan | works only with the screen on | see [touch-sensors-keys.md](touch-sensors-keys.md) |
| Interface wakeups | a still picture gives 0 page flips [M]; clock, sensors and services not counted | see [ux-system.md](ux-system.md) and [touch-sensors-keys.md](touch-sensors-keys.md) |

The `vio` domain is on in both states, so it is not part of the 0.5 W, but it is part of the 2.3 W (gap 1).

## Driver

| Part | Driver | Open? |
|---|---|---|
| VOP | `rockchip_drm_vop.c`, `rockchip_vop_reg.c` | open, no firmware |
| DSI | `dw-mipi-dsi-rockchip.c` and `synopsys/dw-mipi-dsi.c` | open |
| Panel | `panel-himax-hx8394.c` | open; the start-up bytes are the vendor's |
| Backlight | `pwm_bl.c`, `pwm-rockchip.c` | open |

- **ALT 6.18 = megi's patches on stock 6.18** for these files [C]. megi adds: lane rate 1.2 x for burst mode; `hx8394-mode.bin`; `lth-brightness` (a floor under the PWM, in device tree and sysfs); keeping the light level set by the boot loader. Only the brightness table is ALT's own.
- **Mainline** (December 2026): the same panel timing and commands. No megi additions. For RK3399 the VOP code has gained nothing over our kernel [C].
- **megi 7.3**: keeps the lane rate and backlight additions, has a brightness table of 52 perceptual steps from 0.5 %, but no longer has the `hx8394-mode.bin` loader [C].
- `pwm-rockchip.c` in mainline already knows the PWM inside the VOP (`rockchip,vop-pwm`) [C]; only the RK3399 device tree node is missing.
- **Rockchip 4.4** is the most complete for the VOP: CABC, BCSH, load reports to memory scaling, and a special backlight driver. In **Rockchip 4.19 the CABC registers are gone**, only remains are left [C]. Port from 4.4.

**`hx8394-mode.bin`** (`hx8394_load_mode()`, megi). First 24 bytes: clock in kHz as int32, then ten u16: hdisplay, hsync_start, hsync_end, htotal, hskew, vdisplay, vsync_start, vsync_end, vtotal, vscan. It replaces the mode. The rest, if present, replaces the start-up commands. Two traps:

1. The panel driver is built in and asks for the file before the root file system is there [M]. The file must be in the initramfs.
2. **The command part is broken.** `hsd060bhw4_init_sequence()` overwrites the length byte with the command number and then uses it as the length (`s[1] + 1`). Command B9h would send 186 bytes. Correct: `len + 1` [C]. Use only the 24-byte form until fixed.

## Gaps

1. **`vio` never powers off with the screen dark** [M]: domain "on", DSI0 "active" for the whole uptime, `aclk_vio` 400 MHz, `pclk_vio` 200 MHz. Two causes, both must go:
   - `dw_mipi_dsi_rockchip_bind()` takes a runtime PM reference and the 24 MHz PLL clock and keeps them until unbind [C]. This was done on purpose: commit 514db871922f says that without it the domain may go off between `bind()` and enable, the set-up is lost and panel commands fail [C]. Rockchip 4.4 takes the reference only in `dw_mipi_dsi_pre_enable()` [C].
   - The camera receiver `mipi-dphy-rx0` sits in the same domain and its driver never enables runtime PM [C], shown as "unsupported" [M]. `genpd_power_off()` counts such a device as not suspended [C].
2. **CABC of the VOP is unused**, although the wire allows it.
3. **Waking the screen is slow by design.** The driver waits 180 ms after reset [C]; the datasheet asks for more than 50 ms [D]. The log shows 163-220 ms from `pre_enable` to `enable` [M], and at least 120 ms more after "sleep out", which the datasheet does require [D].
4. **Dimming before screen-off does nothing here** [M][C], for two reasons. `idle-brightness` is 30 % and the screen is at 30 %. And with automatic brightness on, gsd-power goes on setting the light from the sensor while dimmed: `iio_proxy_changed()` does not check for it, so the next changed reading ends the dim.
5. **Brightness steps are linear.** 31 % current looks like about 62 % brightness to the eye (CIE lightness) [I]. The low end, needed at night, has only a few coarse steps and ends at 1 %; megi's table goes to 0.5 %.
6. **One refresh rate**, also for a still page.
7. **One layer.** phoc composes everything on the GPU; overlays for video are never used [M][C].
8. The last start-up command is `D4h ED` in mainline and ours; megi's log 055, which quotes the older driver, has `C6h ED`, and the other panels in the same file use `C6h` there [C]. Whether it matters: [?]. Neither command is described in the datasheet.
9. Power order: the driver raises 2.8 V before 1.8 V. The datasheet draws 1.8 V first for two of its power modes [C][D]. The mode of this panel is unknown and no fault is seen.

## What it can be used for

- Night light and warm colours at no GPU cost: the gamma table is in hardware and phoc passes it on [C]. Android does the same through the Hardware Composer.
- Dimming the picture below the lowest backlight step at night, through the same table.
- Colour correction of the panel if someone measures it once.
- Exact 48 Hz for films, if the mode is accepted.
- Video in a YUV layer with hardware scaling, GPU asleep. Needs work in phoc.
- Screen recording or casting through write-back: the VOP itself delivers a scaled YUV420 picture for the video encoder. No driver for it on the RK3399 in mainline.
- A second screen over USB-C on VOP little while the phone screen stays on VOP big.
- Not possible: always-on display from panel memory, variable refresh by tearing signal, 90 Hz as a simple setting. Dark themes save nothing by themselves on this LCD; they would only through CABC.

## Improvements

### 1. Faster screen wake
- **Change:** `hx8394_prepare()`: `msleep(180)` to `msleep(60)`.
- **Gain:** 120 ms off each wake; roughly a third of the display part [D].
- **Risk:** low; a dark or wrong picture after wake if this glass needs more than the datasheet says.
- **Test:** 200 off/on cycles, warm and after an hour in sleep; compare log times.
- **Needs:** new kernel (driver is built in). Eyes on the screen.

### 2. Working dim, and a curve for the eye
- **Change, dim:** in gnome-settings-daemon, `plugins/power/gsd-power-manager.c`, `iio_proxy_changed()`: return early while `manager->pre_dim_brightness >= 0`. Then `gsettings set org.gnome.settings-daemon.plugins.power idle-brightness 8`. The setting alone works only with automatic brightness off.
- **Change in the device tree:** replace ALT's table with megi's 52 steps (`<0 250 360 470 ... 47468 50000>`) or a finer one of the same shape. Start the table at 250, not 0: automatic brightness can go down to 0 % in a dark room, and level 0 of megi's table is no light at all [C].
- With such a curve the same percentage gives much less light: 30 % is about 6 % current instead of 31 %. The user's level must be set again once, and `idle-brightness` 8 would be about 1 % current; take 15-20 then [I].
- **Gain:** about 0.3 W while dimmed (30 % to 8 %, where the light costs 0.4 W at 30 %) [I]. The dim covers the second half of the idle delay, 60 s of the present 120 s [C][M]. Comfortable night levels.
- **Risk:** low. megi avoided a very small duty because the converter does not support it (log 079); 250 of 50000 is his lowest value.
- **Test:** walk all levels in the dark; read current at levels 5, 10, 20, 30.
- **Needs:** rebuilt gnome-settings-daemon for the first, new device tree for the second.

### 3. Let `vio` sleep with the dark screen
- **Change:** `dw-mipi-dsi-rockchip.c`: add runtime PM callbacks. Resume switches on `pllref_clk` and writes the lane set-up again, as `dw_mipi_dsi_rockchip_resume()` does today after system sleep; suspend switches the clock off. Only then drop the reference and the clock at the end of `bind()`, and adapt error paths and `unbind()`. The generic code already takes its own reference from `pre_enable` to `post_disable` [C].
- **Do not** just drop the reference after the set-up in `bind()`: that is the fault commit 514db871922f repaired.
- The same care for the camera side: `rk3399_dphy_tx1rx1_init()` writes the direction and source of the shared PHY once at probe. Write them again in `rk3399_dphy_tx1rx1_power_on()`. The manual puts the GRF registers in the always-on domain [D], so this may not be needed; what exactly was lost in the old fault is not established [?].
- In `phy-rockchip-dphy-rx0.c` add `pm_runtime_enable()` in probe, get/put in power on/off, matching remove.
- **Gain:** the domain with DSI, its bus and two clocks off whenever the screen is dark and the phone awake. Size not known [?]. An upper limit for all drivers without runtime PM together: megi measured 250 mW between idle and s2idle (log 081).
- **Risk:** medium: a black screen after wake or a dead ISP1 camera if some state is not written again.
- **Test:** `vio off-0` in `pm_genpd_summary` with the screen off; 100 wakes; both cameras; power by the gauge for 15 minutes before and after.
- **Needs:** new kernel; trial from a separate SD card is wise.

### 4. Backlight that follows the picture (CABC in the VOP)
- **Change:** port from Rockchip 4.4: register entries `RK3399_CABC_CTRL0..3` (0x1c0-0x1cc) and the 128-word table at 0x1c00; `vop_update_cabc()` and `vop_update_cabc_lut()`; the pin switch from `rockchip_drm_backlight.c`; pin state `vop0_pwm_pin`. Expose the CRTC properties, or fix one mild setting in the driver.
- PWM: add the node `pwm@ff9001a0` with `rockchip,vop-pwm`; the driver is there. Two traps [C]: our VOP node claims 0xff900000-0xff901fff, so the PWM driver could not map its registers; make the VOP's first region 0x600 long as Rockchip does. And the PWM needs `power-domains` of the VOP, because it is dead when that domain is off.
- **Gain:** a share of the backlight power. If CABC cuts the light by 10-30 % on usual pictures: 40-120 mW at 30 % brightness, 150-450 mW at full [I], from the 1.5 W span. Best outdoors and in video. Not measured.
- **Risk:** high as work: the parts must be joined in three drivers. The registers and a short programming guide are in TRM V1.1 part 3, chapter 3 [D]; the guide gives the table at 0x1800, the register list and Rockchip's code at 0x1c00. Rockchip's comments warn that turning CABC off with its clock gating on "will cause vop die"; keep it on with the maximum pixel count instead [C]. Visible pumping if set too strong.
- **Test:** white, dark and photo pages at fixed level; current and a lux meter; check for pumping in video.
- **Needs:** new kernel, eyes, separate SD card. First step: experiment E5.

### 5. Lower refresh when nothing moves
- **Change:** step one, no rebuild: a 24-byte `hx8394-mode.bin` for 48 Hz with megi's 66 MHz line, then 51.3 Hz, in the initramfs. Measure. Step two, only if it pays: offer both modes from the driver and let the VOP change only the total line count at a frame start (the hardware has this [D]; the DSI porch register must follow, and whether it can change while running is open [?]), so phoc can lower the rate after a second without changes, as Android does. An ordinary mode change would blank the screen for a third of a second.
- **Gain:** 14-20 % fewer frames to fetch and send; the part of the 0.5 W that scales with it is unknown [?]. Do not build step two before E3.
- **Risk:** flicker or a wrong picture; a file error is undone by removing the file, but only over the network or an SD card if the screen is dark.
- **Test:** grey 50 % page for flicker, scrolling, current for 15 minutes per mode.
- **Needs:** eyes; separate SD card.

### 6. Slower display bus clock
- **Change:** `assigned-clock-rates` of `&vopb`: `ACLK_VOP0` 400 to 200 MHz. Bandwidth needed is about 0.25 GB/s [I].
- **Gain:** probably tens of milliwatts at most [I].
- **Risk:** lines or flashes under heavy GPU load. An external monitor on this VOP needs 400 MHz.
- **Test:** full-screen video, scrolling and the camera together; watch the picture, because our driver does not report underruns.
- **Needs:** new device tree.

### 7. Clock lane rest
- **Change:** add `MIPI_DSI_CLOCK_NON_CONTINUOUS` to the HSD060BHW4 flags. Two other panels in the same driver use it.
- **Gain:** small [I]. With 1.2 x burst there is little rest time per line.
- **Risk:** no picture if the panel needs a steady clock. **Needs:** new kernel. Try together with 5.

### 8. Repair the mode file loader
- **Change:** `mipi_dsi_dcs_write_buffer_multi(dsi_ctx, s + 1, len + 1)`, and check that `s + 2 + len` stays inside the buffer.
- **Gain:** makes panel trials possible without a rebuild. **Risk:** none for normal use. **Needs:** new kernel.

Not worth doing: a rate above 60 Hz (the interface does not hold 60 yet, the panel is the risk, and it costs power); the panel's own CABC (its output is not wired); panel deep standby (rails are already cut).

## Experiments still open

- **E1, the 0.5 W split** (root, 40 min, cable out, still page, 10 min each): normal; `echo 4 > /sys/class/backlight/backlight/bl_power` (picture runs, light off); compositor stopped with `kill -STOP`, then `-CONT`; screen off. Read `current_now` every 5 s.
- **E2, light curve:** the same reading at levels 0, 10, 30, 60, 99.
- **E3, refresh rate:** E1's first two steps at 60, 51.3 and 48 Hz.
- **E4, wake delay:** improvement 1 with 180, 100, 60 ms.
- **E5, CABC proof:** a test device tree that only shortens the VOP's register region, adds the `rockchip,vop-pwm` node with the pin as `vop0_pwm`, and points the backlight at it. If the light follows, port the rest.

## Sources

- HX8394-F data sheet V01: https://community.nxp.com/pwmxy87654/attachments/pwmxy87654/imx-processors/89561/4/HX8394-F_DS_Temporary_V01_20141202%20(3).pdf
- SY7203 application note: https://static.chipdip.ru/lib/520/DOC013520452.pdf
- Other HX8394-F panel, LED figures: Rocktech RK055MHD091A0-CTG specification 1.0 (NXP's link to it is dead)
- Phone schematic, sheet 16: https://files.pine64.org/doc/PinePhonePro/PinephonePro-Schematic-V1.0-20211127.pdf
- RK3399 TRM V1.3 part 1 (clocks, pins, power domains): https://dl.ariaboard.com/rockchip_rk3399/Rockchip%20RK3399%20TRM%20V1.3%20Part1.pdf
- RK3399 TRM V1.1 part 3 (VOP with CABC, BCSH and write-back in chapter 3, DSI host in chapter 9): https://rockchip.fr/Rockchip%20RK3399%20TRM%20V1.1%20Part3.pdf
- VOP register names: https://docs.rs/rk3399-pac/0.1.4/rk3399_pac/vopb/index.html
- megi: panel https://xnux.eu/log/055.html, light and power https://xnux.eu/log/047.html, PWM and pixel speed https://xnux.eu/log/079.html, idle power https://xnux.eu/log/081.html
- Mainline: https://github.com/torvalds/linux/blob/master/drivers/gpu/drm/panel/panel-himax-hx8394.c, https://github.com/torvalds/linux/blob/master/drivers/gpu/drm/rockchip/rockchip_drm_vop.c, https://github.com/torvalds/linux/blob/master/drivers/gpu/drm/rockchip/rockchip_vop_reg.c, https://github.com/torvalds/linux/blob/master/drivers/gpu/drm/rockchip/dw-mipi-dsi-rockchip.c, https://github.com/torvalds/linux/blob/master/drivers/gpu/drm/bridge/synopsys/dw-mipi-dsi.c, https://github.com/torvalds/linux/blob/master/drivers/phy/rockchip/phy-rockchip-dphy-rx0.c
- Why DSI holds its power domain: https://github.com/torvalds/linux/commit/514db871922f103886ad4d221cf406b4fcc5e74a
- PWM of the VOP: https://github.com/torvalds/linux/blob/master/drivers/pwm/pwm-rockchip.c
- Rockchip 4.4: https://github.com/rockchip-linux/kernel/blob/develop-4.4/drivers/gpu/drm/rockchip/rockchip_drm_vop.c, https://github.com/rockchip-linux/kernel/blob/develop-4.4/drivers/gpu/drm/rockchip/rockchip_drm_backlight.c, https://github.com/rockchip-linux/kernel/blob/develop-4.4/drivers/gpu/drm/rockchip/rockchip_vop_reg.c
- megi 6.18, mode file loader: https://codeberg.org/megi/linux/src/branch/orange-pi-6.18/drivers/gpu/drm/panel/panel-himax-hx8394.c
- megi 7.3: https://codeberg.org/megi/linux/src/branch/orange-pi-7.3/arch/arm64/boot/dts/rockchip/rk3399-pinephone-pro.dts, https://codeberg.org/megi/linux/src/branch/orange-pi-7.3/drivers/video/backlight/pwm_bl.c
- Android: https://source.android.com/docs/core/graphics/multiple-refresh-rate, https://source.android.com/docs/core/display/night-light, brightness slider (`convertGammaToLinear`) https://android.googlesource.com/platform/frameworks/base/+/3c6b51a9ec14
- Dimming code: https://github.com/GNOME/gnome-settings-daemon/blob/48.1/plugins/power/gsd-power-manager.c
