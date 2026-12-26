# Cameras: ISP0, ISP1, IMX258, OV8858, DW9714, flash

Both cameras work, and the camera program already goes far beyond stock Linux: merged RAW bursts, phase focus, 1080p30 film with stabilisation.
What is missing: the lens driver and all camera rails stay powered whenever the phone is awake, the phase pixels have no clean path, the flash is only a fixed lamp, 60/120 frames a second are not in use, and the ISP's own wide dynamic range unit was never tried.

Marks: [M] measured or read on the phone, [C] read in code, [D] datasheet, manual or schematic, [I] inference, [?] not established.
"Our kernel" is 6.18.29-pine-alt1. Where its own source was not at hand, code was read in plain Linux 6.18, which is said in place.

## What it is

| Part | Chip | Wiring | Mark |
|---|---|---|---|
| Rear sensor | Sony IMX258, 4208x3120, 1/3.06", 10 bit RAW, phase pixels | I2C1 address 0x1a, 4 MIPI lanes, reset GPIO1_A0, 24 MHz clock from CIF_CLKO | [D] sheet 18, [M] live device tree |
| Front sensor | OmniVision OV8858, 3264x2448 | I2C1 address 0x36, 4 lanes, reset GPIO1_A4, power down GPIO2_B4, the same 24 MHz clock | [D] sheet 18, [M] |
| Lens motor driver (rear) | DW9714, 10 bit current sink | I2C1 address 0x0c, inside the rear module, coil fed from pin AF | [D] sheet 18, [M] |
| Flash | Awinic AW3641E charge pump, one LED | EN on GPIO4_C6 (can also be PWM1), FLASH on GPIO1_A3 (can also be the ISP's FLASHTRIGOUT), VIN from VCC_SYS, RSENSE 0.22 ohm, RSET 68 kohm | [D] sheets 11, 18 |
| ISP0, ISP1 | Two equal image processors in RK3399 (`rkisp1`, version V10) | each has its own power domain, IOMMU and MIPI receiver | [C], [M] |

**The receivers are crossed on the board.** On sheet 9 the SoC pins `MIPI_TX1/RX1` go to the nets named `MIPI_RX0`, and the other way round. So the rear camera (net `MIPI_RX0`) really sits on TX1/RX1 and ISP1, the front one on RX0 and ISP0 [D]. The device tree is right [M]. Do not "correct" it from sheet 18 alone.

The reset lines of both sensors go through two contacts of the hardware switch block (U10D, U10E) [D, sheet 18]. With them open the cameras get no reset signal from the SoC, so a camera that is missing after boot may simply be switched off by hand.

**Rails: one regulator switches everything.** Sheet 13 [D]:

| Rail | Made by | Enabled by | Feeds |
|---|---|---|---|
| VCC1V8_DVP | RK818 LDO7 | the driver, over I2C | I/O of both sensors, GPIO2 A/B pins of the SoC |
| VCC2V8_DVP | U119, from VCC3V3_SYS | **VCC1V8_DVP** | lens coil (pin AF) |
| AVDD2V8_DVP | U120, from VCC3V3_SYS | **VCC1V8_DVP** | analog part of both sensors |
| VCC1V2_DVP | U118, from VCC1V8_S3 | **VCC2V8_DVP** | digital core of both sensors |

The device tree calls the last two `regulator-always-on` and does not know VCC2V8_DVP at all [M]. In hardware all three follow LDO7 [D]. Whoever holds LDO7 powers both camera modules.

## What it can do

| Capability | By datasheet / Android | In our kernel | Used here now |
|---|---|---|---|
| Rear full size | 4208x3120 at 30 [D, module sheet] | yes, 29.0 at 1224 Mbit/s a lane [M] | photos from RAW, 8 to 20 frames merged |
| Rear 60 frames a second | 1080p60 [D]; Samsung's kernel has 2000x1128 and 2000x1500 at 60 [C] | no; the mode table has 4208x3120, 2104x1560, 1048x780 [C] | driver with 2104x1480 at 60 is written, **never run** |
| Slow motion | Samsung's kernel: 1000x750 at 120 [C] | no | no |
| 4K film | sensor: 4K at 30 [D] | sensor and ISP: enough pixels | the encoder is the limit: 1080p takes 16.5-16.8 ms [M], so 4K would take about 66 ms, 15 frames a second [I]. Not worth pursuing |
| Phase focus | sensor sends phase samples as separate MIPI packets, type 0x2f [C, megi, Rockchip] | no | taken from the phase pixels left in the full-size RAW, 0.3-0.5 s [M] |
| HDR in the sensor | yes, "Normal / HDR" [D] | control `WIDE_DYNAMIC_RANGE` exists [C] | no; the program brackets frames and writes a gain map |
| ISP: black level, defects, lens shading, demosaic, noise filter, colour matrix, tone curve | yes [D, SoC datasheet] | yes, all of them [C] | film uses them; photos are developed by the CPU |
| ISP statistics: exposure, white balance, focus, histogram | yes | yes [C] | film uses its own measure of the picture |
| ISP wide dynamic range (one tone curve for the whole picture) | listed in the RK3399 datasheet as "Global Tone Mapping with wide dynamic range unit (WDR)" [D]; Rockchip's 4.19 driver leaves its functions for V10 empty [C] | **yes**: Linux 6.18 has a WDR block and does not limit it to other chips [C]. Whether it works on RK3399: [?] | no |
| ISP correction of colour fringes | listed in the RK3399 datasheet [D] | not in 6.18; newer mainline has it (CAC block) [C] | no; done in software |
| "Demosaic LP" and the newer sharpening | the V10 functions are empty in Rockchip's code [C], the datasheet does not list them by these names | no | no |
| Movement measurement for video stabilisation | listed in the RK3399 datasheet [D] | register addresses only, no code [C] | no; the gyroscope does this better |
| Noise reduction over time (3DNR) in the ISP | not in the RK3399 datasheet [D], nor in Rockchip's driver for this ISP [C] | no | done on the GPU, by the camera program |
| RAW from memory through the ISP | yes: "Read port provided to read back a picture from system memory" [D]; Rockchip `isp1/dmarx.c`, 8 bit and 16 bit containers [C] | no | no |
| Both cameras at once | two ISPs and two receivers [D] | should work [I] | not used; front noise gets five times worse when the rear one streams [M] |
| Factory calibration in the modules | Rockchip reads white balance, shading and focus ends from it [C] | no driver support | read once with an own tool |
| Flash | 859 mA by RSENSE and RSET, 8 levels of 30-100 %, cut off after 220 ms (180-310) or 1.3 s (1.05-1.85) [D, calculated]. The rating of the LED itself: [?] | on/off only, by a driver for another chip | not used for photos |
| Torch | 214 mA fixed. A 20-50 kHz PWM on the FLASH pin can only make it **brighter** (mix of torch and flash current, 350 mA at most) [D] | on/off (`white:flash`, maximum 1) [M]. The FLASH pin has no PWM function on this SoC [D, sheet 11] | on/off lamp |

## Driver

| Part | Driver | Open? | Which code is most complete |
|---|---|---|---|
| ISP | `rkisp1` | open, no firmware | kernel side: megi 7.3 (additional data, memory priority). Rockchip's has RAW from memory and clock choice by load |
| Exposure, white balance, focus logic (3A) | libcamera (open) or the camera program (open). Rockchip's Android library is closed | mixed | camera-ppp for this phone. libcamera's `rkisp1` module has no autofocus file at all [C] |
| IMX258 | `imx258` | open | megi 7.3 for focus samples; camera-ppp's copy for 60 frames |
| OV8858 | `ov8858`, ours is an own build with a pixel filter switch | open | megi 7.3 for the digital gain fix, ours for the filter switch |
| DW9714 | `dw9714` | open | Rockchip: soft landing modes (slope control), move time reported to user space, start and rated current of the coil |
| Flash | `leds-sgm3140`, stands in for AW3641E | open | none found that knows this chip's current steps |

Differences that matter:

- **megi 7.3, `rkisp1-addata.c`** (new file, 711 lines): delivers the phase samples of every frame through a node of their own. The FIFO holds 8 KB a frame. His comment says reading it while the sensor is sending **freezes the whole machine**, so it is read only at the end of the frame [C].
- **megi 7.3, `rkisp1-dev.c`, `rkisp1_qos_apply()`**: raises the memory priority of the ISP at every power up. His reason: the ISP starts at the lowest priority, and a full-size picture is corrupted when memory is busy [C]. Plain Linux 6.18 has nothing of this [C].
- **Rockchip, `isp1/dev.c`, `__isp_pipeline_s_isp_clk()`**: picks 300, 400 or 600 MHz for the ISP from the pixel rate (times 10 bit / 8) plus 25 %. Mainline never sets it [C]; on the phone ISP1 ran at 500 MHz [M]. By this rule **every mode we use asks for 600**: rear full size (508.8 Mpixel/s), rear binned (256.8, just over the 400 step) and front (288) [C, calculated]. So Rockchip's rule would cost power here, not save it. At full size the sensor sends 489.6 Mpixel/s against 500 MHz, which leaves only 2 % [I].
- **Rockchip boards** raise memory to 600-856 MHz, depending on the board, while a camera runs (`SYS_STATUS_ISP`) [C]. We have no memory scaling, so nothing to do now. Remember it if scaling is ever switched on.
- **mainline and megi 7.3** name the sensor `sony,imx258-pdaf`, ours `sony,imx258` [C], [M]. The `-pdaf` variant makes the sensor hide its phase pixels: cleaner for ordinary programs, but it **would break the present phase focus**, which reads them from the RAW.

## Gaps

1. **The lens driver is on all the time the phone is awake.** Runtime state: active 60,417 s, suspended 14 s [M]. The holder is `wireplumber`, which has `/dev/v4l-subdev11` open [M]. Why: libcamera's `CameraLens::init()` opens the lens when it lists the cameras and does not close it [C], and `dw9714_open()` takes a power reference for as long as the file is open [C]. LDO7 has one user, `1-000c-vcc` [M], so the lens alone keeps **all four camera rails** and both (stopped) sensors under power [D+M]. The GPIO2 A/B pins on the same rail carry only the camera clock and the front camera's power down [D, sheet 9], so switching the rail off harms nothing else.
2. **After the camera program has been used, the coil may keep pulling current.** The program closes the lens without returning it to 0 [C, `camera.c`], and the driver does not ramp down because wireplumber still holds the file [C]. Full scale is 100-120 mA (120 mA for DW9714V [D]; which version is fitted: [?]). At position 350 of 1023 that is 34-41 mA, or 110-135 mW from the 3.3 V rail [I]; the program's range of 60 to 700 gives 20 to 270 mW [I]. System sleep switches it off, but waking restores the old position [C]. At the time of reading the position was 0 [M], so this is not part of the 2.3 W measured with the screen off.
3. **Digital gain of the front camera is wrong between steps.** `ov8858_set_ctrl()` in plain 6.18 puts the low six bits in the wrong place [C]. Asked for 1.25x minus one step, it gives 1.06x: up to 15 % too dark, with jumps [C, calculated]. megi 7.3 has the fix, mainline does not. From 1024 (4x) up the top bits land where the sensor ignores them, by megi's comment, so exactly 1024 would arrive as 0 [C, calculated]; camera-ppp stays near 512 at most. The program meets this only when the analog gain is already at its limit, that is in the dark.
4. **Phase samples have no path of their own.** They are cut out of the full-size RAW, so film (binned mode) must search by contrast.
5. **No memory priority for the ISP** (see above). Whether our phone shows torn frames under load: [?]. One "irq delay is too long" warning was logged while the camera was in use [M]; that is a late interrupt, not proof of this.
6. **No 60 or 120 frames a second in use.** The driver is ready and not tried.
7. **The flash is not used with the picture**, has one brightness, and the LED adds little light, with visible flicker, by reports from use. Cause: [?].
8. **Exposure is 3.9 % longer than programs think** in full size: the driver states 508.8 Mpixel/s, the sensor runs at 489.6 [M]. megi 7.3 still differs only in the link clock; the stated rate comes from the 636 MHz link entry.
9. **Device tree does not match the board**: "always on" rails that are not, the coil's rail missing, no supplies for the front sensor (dummy regulators in the log [M]).
10. **DW9714 is given 1 ms after power up in plain 6.18; newer mainline waits 12 ms** [C]. This can show as failed I2C writes on the first move. Today it is hidden, because the lens is never switched off; it matters as soon as improvement 1 is in.
11. **The photo viewfinder is the most expensive way to show a preview.** It streams full-size RAW at 29 frames a second [C]: 13.1 Mpixel in 2 bytes each, about 760 MB/s written to memory and then read by the GPU [I]. The binned film mode writes 140 MB/s. It buys pictures taken before the press and quick phase focus, but it runs at full rate also when the phone just lies there. Cost in watts: [?].
12. **The ISP's wide dynamic range unit is untouched**, though our kernel has the code for it. Film gets its tone curve from the ordinary gamma block and the GPU.

## What it can be used for

- Photos near a mid-range Android phone in good and medium light; Night, Tripod, Stars: working today.
- 1080p at 50 or 60 frames, or calmer 30 with half the rolling shutter: ready to try.
- 120 frames a second slow motion at 1000x750: 90 Mpixel/s, about 72 % of what the encoder does at 1080p [I].
- Torch (one brightness), a real flash, document and code scanning.
- Presence or light sensing with the front camera: possible, but a running ISP and sensor cost far more than the proximity and light sensor. Not advised.

## Improvements

1 to 8 are ordered by worth. 9 to 11 are tries whose result is open; 10 is the one that can save power while the camera is in use.

### 1. Let go of the lens when nobody films
Two steps, both useful. Neither has been tried on the phone.

a) Now, no kernel. File `~/.config/wireplumber/wireplumber.conf.d/50-no-libcamera.conf`:
```
wireplumber.profiles = {
  main = {
    monitor.libcamera = disabled
  }
}
```
then `systemctl --user restart wireplumber` (sound stops for a second).
**Price:** programs that get the camera through PipeWire or the portal (browser calls, Snapshot) no longer see it. camera-ppp opens the devices directly and is not affected. WirePlumber's plain V4L2 monitor stays on, so programs may now list raw `rkisp1` nodes that do not give a usable picture [I].

b) Lasting fix, in `dw9714.c`: power follows use, not an open file.
- Remove the power reference from `dw9714_open()`/`dw9714_close()`; count open handles instead.
- `dw9714_set_ctrl()`: going from 0 to a value above 0 takes one reference (`pm_runtime_resume_and_get`), going back to 0 ramps down and releases it (`pm_runtime_put`). `dw9714_vcm_suspend()` already ramps to 0.
- When the **last** handle closes with the lens above 0: set 0 and release. Without this a crashed program would leave the coil on until the next start, which is worse than today's driver.
- Raise the delay in `dw9714_power_up()` from 1 ms to 12 ms as mainline did.

After this, (a) can be removed and browsers see the camera again. It needs item 2 to be useful: as long as wireplumber holds the file, only a written 0 switches the lens off.

- Gain: all camera rails off in idle. Size not measured; with the coil at 0 probably only a few mW [I], with the coil parked at a position 20-270 mW [I].
- Risk: low. (a) is undone by deleting the file. (b): a program that never writes 0 keeps the lens on while another one has the file open, which is today's behaviour.
- Test: `/sys/bus/i2c/devices/1-000c/power/runtime_status` is `suspended`, `vcc1v8_dvp` shows 0 users, then the camera still focuses. Current: 10 minutes each way on battery, screen off, awake.
- Needs: nothing for (a), a kernel module for (b).

### 2. Camera program: put the lens to 0 on exit
In `ppp_camera_free()` before `close(c->lfd)`: `ppp_set_ctrl(c->lfd, V4L2_CID_FOCUS_ABSOLUTE, 0)`. Call it directly, `ppp_lens()` does not go below 60. Step down by 16 every 1 ms to avoid a click. A hidden window goes the same way, because the program frees the camera then [C, `window.vala`].

- Gain: up to 20-270 mW after every use of the camera, until the next restart or until (1) is in [I].
- Risk: none seen; the last position is already remembered in `last_focus`.
- Test: use the camera, close it, read the lens position: must be 0. Needs: nothing.

### 3. Fix the front digital gain
Smallest change, keeps 256 = 1x so programs need no change: write `(ctrl->val & 0x3ff) << 2` to 0x350a and set the maximum to 0x3ff. Not megi's version as it stands: his unit is 1024 = 1x, which would make camera-ppp's pictures four times too dark.

- Gain: correct brightness and no jumps in the dark, up to 15 % [C].
- Risk: low. Test: a test picture with gain values 256, 300, 319, 320: the mean must rise evenly (keep the analog gain fixed). Needs: kernel module (the phone already runs an own `ov8858.ko`).

### 4. Run the 60 frames driver
Already written in `camera-ppp/driver/imx258`. Order from `docs/sixty.md`: old modes, then `PPP_RATE=30`, noise in the dark, 50, 60. 1080p **50** is the better target: the encoder needs 16.5-16.8 ms and has 17 % to spare, and lamps on 50 Hz mains do not flicker.

- Gain: rolling shutter halved at 30 [C]; smoother film. Price: at 50 the exposure is 20 ms at most, so it needs light. Risk: no picture if the MIPI receiver dislikes the new rate, back by restart. Costs heat: the phone halves the GPU clock near 75 C.
- Needs: kernel module, hands (somebody must look at and move the phone).

### 5. Bring phase samples from megi 7.3
Port `rkisp1-addata.c` with its hooks in `rkisp1-csi.c`, `rkisp1-isp.c`, `rkisp1-dev.c`, `rkisp1-common.h`, `rkisp1-regs.h`, `rkisp1-config.h`, and the second pad with `get_frame_desc` in `imx258.c`. Keep our 24 MHz / 1224 Mbit/s table and the 60 frames modes. The samples then come from an area chosen by a tap.

- Gain: focus without taking pixels out of the photo; the sensor may then hide its phase pixels (8 per 32x32 cell) and the masking for them goes away [I]. megi enables it for full size only (`has_pdaf`), so film does not profit at once.
- Risk: **a wrong port freezes the phone** (FIFO rule above). Test with a serial console or on a separate card.
- Needs: new kernel or a full `rockchip_isp1` + `imx258` build, separate SD card, hands.

### 6. Memory priority for the ISP
Port `rkisp1_qos_init()` and `rkisp1_qos_apply()` plus `rockchip,qos = <&qos_isp0_m0>, <&qos_isp0_m1>;` (and `isp1`) in the device tree. About 50 lines.

- Gain: no corrupted full-size frames under load, if we have them [?]. First count: shoot 100 bursts while a compile runs, compare torn rows.
- Risk: display underruns if the ISP wins too much [I]. Needs: kernel module and new device tree.

### 7. Use the flash for photos
First try, no new code. The camera program opens the flash subdevice (`white:flash`), sets `V4L2_CID_FLASH_LED_MODE` to flash and fires `V4L2_CID_FLASH_STROBE`. (`flash_strobe` in sysfs can be written by root only [M].) The driver raises FLASH, then EN once, which this chip reads as 100 % with a 220 ms cut-off [C], [D]: about 859 mA against 214 mA for the torch, **about four times the LED current**.
- **Switch the torch off first.** With the torch on, the driver ignores the strobe without an error [C].
- While the flash node is open the torch switch in sysfs is locked [C], so open it only for the shot.

Then a driver: an `awinic,aw3641e` variant of `leds-sgm3140.c`. 1 to 8 pulses on EN give 100 % to 30 % with 220 ms cut-off, 9 to 16 pulses the same with 1.3 s [D]. High and low times must be 0.75-10 us [D], so send them with interrupts off. Offer 8 steps as `flash_brightness` and **do not offer the 1.3 s range**: the LED's limit is not known. The torch stays at 214 mA.

FLASH is on a pin that can be the ISP's own trigger output, and the ISP has a flash timer (registers are named in `rkisp1-regs.h`) [D], [C]. No driver uses them; a strobe from the program covering 2-3 frames is enough.

- Gain: usable flash photos in the dark for faces and documents. Four times the current gives less than four times the light [I].
- Risk: **the LED type and its pulse limit are not established** (the schematic only says LED-C0675). In 2x mode the battery gives up to twice the LED current, about 1.7 A [I]. Start with one single strobe, not below 20 % charge, at least some seconds between shots.
- Test: one strobe in a dark room with frames recorded; compare brightness with the torch.
- Needs: nothing for the first try, kernel module for the levels, hands.

### 8. Device tree in line with the board
Describe VCC2V8_DVP; drop `always-on` from `avdd2v8_dvp` and `vcc1v2_dvp`; `dw9714` `vcc-supply` = the 2.8 V rail; `avdd` and `dvdd` for the front sensor as megi does.
The fixed regulator binding has no field for "enabled by another rail"; naming `vcc1v8_dvp` as `vin-supply` of the three gives the right behaviour, though not the true input. Gain: truth and correct power-up order, no power by itself. Risk: camera does not start if the order is wrong. Needs: new device tree.

Drop `always-on` in the same change: an always-on rail with `vcc1v8_dvp` as its input would keep LDO7 on for ever.

### 9. Try the ISP's wide dynamic range unit for film
Linux 6.18 accepts the block `RKISP1_EXT_PARAMS_BLOCK_TYPE_WDR` on every ISP version [C, `rkisp1-params.c`]. camera-ppp sends the older fixed parameter structure (`struct rkisp1_params_cfg`) [C], which has no WDR part, so it has to move to the extensible format (`V4L2_META_FMT_RK_ISP1_EXT_PARAMS`). libcamera's `wdr.cpp` shows how to build the curve: expose for the bright parts, then lift the rest with a 33 point curve. 6.18's version is enough, nothing to port.

- Gain: brighter shadows and fewer burnt windows in film, done by the ISP instead of the GPU, so also a little less heat [I]. Shadow noise is lifted as well.
- Risk: may do nothing on RK3399, because Rockchip left it empty in its driver [?].
- Test: film a scene with a window, a strong curve on and off; read the parameter registers back if there is no change. Needs: nothing (camera program only).

### 10. Slow the photo viewfinder when nothing happens
Longer pause between frames (`V4L2_CID_VBLANK`) gives 15 frames a second without changing the mode: same RAW, same phase focus. Go to 15 when the gyroscope and the picture are still and nobody has touched the screen for some 10 s; back to 29 at the first touch or movement.

- Gain: half of the memory traffic, the ISP work and the GPU preview in that state; watts not measured [?]. Also less heat, so developing a photo is slowed down less.
- Risk: the frames kept in memory for a photo before the press are further apart. Low.
- Test: battery current for 5 min at 29 and at 15, same scene and light, unplugged. If the difference is under 0.1 W, drop it. Needs: nothing (camera program only).

### 11. ISP clock
Low priority, two opposite tries with `clk_set_rate()` in `rkisp1` at stream start: 400 MHz for the binned film mode (256.8 Mpixel/s, below Rockchip's own margin by a hair) to save power, 600 for full size if torn frames are found. Gain [?]. Risk: too low a clock loses lines. Needs: kernel module.

### Not worth doing
4K film (encoder), a dimmable torch (no PWM on that pin, and it would only get brighter), libcamera autofocus (camera-ppp already does better on this phone), switching to `sony,imx258-pdaf` before item 5.

## Sources

Code
- https://github.com/torvalds/linux/blob/master/drivers/media/i2c/dw9714.c, `imx258.c` and `ov8858.c` beside it
- https://github.com/torvalds/linux/tree/master/drivers/media/platform/rockchip/rkisp1
- https://github.com/rockchip-linux/kernel/blob/develop-4.19/drivers/media/platform/rockchip/isp1/dmarx.c, `dev.c` and `isp_params.c` beside it
- https://github.com/rockchip-linux/kernel/blob/develop-4.19/drivers/media/i2c/imx258.c and https://github.com/rockchip-linux/kernel/blob/develop-4.19/drivers/media/i2c/dw9714.c
- https://codeberg.org/megi/linux/src/branch/orange-pi-7.3/drivers/media/platform/rockchip/rkisp1/rkisp1-addata.c and https://codeberg.org/megi/linux/src/branch/orange-pi-7.3/drivers/media/i2c/imx258.c
- https://github.com/torvalds/linux/blob/v6.18/drivers/media/platform/rockchip/rkisp1/rkisp1-params.c (WDR block)
- https://github.com/torvalds/linux/blob/master/drivers/leds/flash/leds-sgm3140.c
- https://github.com/libcamera-org/libcamera/blob/master/src/libcamera/camera_lens.cpp and https://github.com/libcamera-org/libcamera/blob/master/src/ipa/rkisp1/algorithms/wdr.cpp
- the camera program named here is the open source project camera-ppp; file names like `driver/imx258` and `docs/sixty.md` are paths in its repository

Documents
- PinePhone Pro schematic 20211127, sheets 9 (receivers), 11 (flash pins), 13 (rails), 18 (cameras, flash)
- RK3399 datasheet V1.8, "Image Signal Processer": https://rockchip.fr/RK3399%20datasheet%20V1.8.pdf
- RK3399 TRM part 1: clock tree. It has no ISP chapter
- WirePlumber features (`monitor.libcamera`): https://pipewire.pages.freedesktop.org/wireplumber/daemon/configuration/features.html
- AW3641E datasheet V1.3: https://www.ickey.cn/static-pf/datasheet/2d/92/2f28/2d922f28f77de5278411623f676d085d.pdf
- IMX258 module sheet: https://storage.microchipusa.com/musadev/datasheetpdf/INV-IMX258FF-13MP.PDF
- DW9714V summary (2 pages): https://e2e.ti.com/cfs-file/__key/communityserver-discussions-components-files/38/DW9714V.pdf
- Sensor variant patch: https://lists.infradead.org/pipermail/linux-rockchip/2026-January/066895.html
