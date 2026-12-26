# GPU, video codecs and 2D engines

The GPU works and powers down well when idle, but its clock and its supply rail stay on. The two video decoders are exposed and GStreamer picks them first, but browsers cannot reach them, and the 2D engine (RGA) is never used.
The best gains here are: hardware decoding in mpv and Firefox, one line in the GPU driver, and a faster GPU reaction to touch.
No hardware playback was run for this document: the decoder facts are from listings and code.

Marks: [M] measured or read on the phone, [C] read in code, [D] datasheet or manual, [I] inference, [?] not established.

## What it is

| Block | Chip part | Address, interrupt (GIC SPI) | Power domain | Rail |
|---|---|---|---|---|
| GPU | Arm Mali-T860 MP4, Midgard v5, 4 shader cores, 256 KB L2 [D] | ff9a0000, 19/20/21 [M] | `gpu` | own rail VDD_GPU, buck SYR838 at I2C address 0x41 (driver name `silergy,syr828`), schematic sheets 3 and 13 [D][M] |
| rkvdec, big video decoder | Rockchip's own | ff660000, 116 | `vdu` | shared logic rail |
| Hantro VPU2, small codec | decoder part "vdpu2", encoder part "vepu2" | ff650000, 113/114 | `vcodec` | shared logic rail |
| RGA2, 2D blitter | Rockchip | ff680000, 55 | `rga` | shared logic rail |
| IEP, picture enhancer | Rockchip | ff670000, 42 (only in the BSP tree) [C] | `iep` | shared logic rail |

All blocks are inside the RK3399S. No external pins are involved, except the GPU supply. "Shared logic rail" is [I] from the power domain list.

## What it can do

| Capability | By datasheet / Android | In our kernel | Used here now |
|---|---|---|---|
| GPU clock | 800 MHz maximum [D]; 800 MHz at 1.025-1.1 V depending on chip quality [C, BSP `rk3399-opp.dtsi`] | 200-600 MHz; 800 MHz refused [M] | of 38 s of GPU work: 84 % at 200, 9 % at 297, 5 % at 600 MHz [M] |
| GPU API | OpenGL ES 3.x, OpenCL 1.2 [D] | OpenGL ES 3.1, desktop GL 3.1 (Mesa 25.3.6) [M] | yes |
| Vulkan | not in the datasheet list | none for Midgard in Mesa's table [C, `docs/drivers/panfrost.rst`] | apps get llvmpipe = CPU rendering [M] |
| AFBC (compressed picture between GPU and screen) | one compressed layer of the display controller [D] | yes, primary plane only [C] | yes, the screen buffer is AFBC [M] |
| GPU off when idle | clock, power domain and rail off [C, BSP] | power domain only [M] | GPU suspended over 99.9 % of a 17 h uptime [M] |
| H.264 decode | High10, 4K at 30 [D] | rkvdec, to 4096x2560 [M] | ready for GStreamer apps, not used since boot |
| HEVC decode | Main and Main10, 4K at 60 [D] | rkvdec, profiles Main to Main10 [M] (added by the megi/ALT patches; stock 6.18 has none [C]) | ready for GStreamer apps, not used since boot |
| VP9 decode | profile 0 (8 bit), 4K at 60 [D] | rkvdec, profile 0 [M] | ready for GStreamer apps, not used since boot |
| VP8 decode | listed, no size given [D] | Hantro, to 3840x2160 [M] | ready for GStreamer apps, not used since boot |
| MPEG-2 decode | 1080p60 [D] | Hantro [M] | ready for GStreamer apps, not used since boot |
| MPEG-1, MPEG-4, H.263, VC-1 decode | 1080p60 [D] | no driver | CPU, cheap at small sizes [I] |
| AV1 decode | none [D] | none | CPU |
| JPEG decode | to 8176x8176, 76 Mpixel/s [D] | not exposed [M: only MPEG-2 and VP8 are listed] | CPU |
| H.264 encode | High level 4.1, 1080p30, no B frames [D] | yes, out-of-tree node [M] | for film and photos |
| VP8 encode | yes [D] | no | no |
| Scale, rotate, YUV to RGB behind the Hantro decoder (its post-processor) | output to 1920x1088 [D] | not supported for this chip [C, `rk3399_vpu_variant`] | no |
| JPEG encode | 90 Mpixel/s [D] | yes [M] | for film and photos |
| 2D: copy, scale 1/16-16, rotate 90/180/270, blend, YUV to RGB | yes, also 10-bit input [D] | yes without 10-bit input [C] | never: active time 0 ms [M] |
| De-interlace, noise reduction, sharpening (IEP) | 1080p de-interlace, 4K enhancement [D] | no driver, no node | no |

The decoders are idle-clean: both suspended, both domains off, zero interrupts since boot [M]. Their only cost when unused is leakage before the power switch [I].

## Driver

### GPU: panfrost (`drivers/gpu/drm/panfrost`), Mesa panfrost in user space
Fully open, no firmware blob. The kernel driver is built in (`CONFIG_DRM_PANFROST=y`), so a fix needs a new kernel, not a module [M].

| Kernel | State |
|---|---|
| ours, 6.18.29 | uses the generic `arm,mali-t860` entry. Runtime suspend powers the GPU down but does not stop its clock [C][M]. The code that can stop it is there, used only for the Allwinner H616 (`allwinner_h616_data`) [C] |
| megi 6.18 and 7.3 | same as ours: no `rockchip,rk3399-mali` entry [C] |
| mainline, December 2026 | has the entry with `GPU_PM_RT`: the clock is stopped in runtime suspend [C] |
| Rockchip BSP 4.4 (Arm's `midgard` driver) | stops the clock at once and turns off the domain and the regulator after 200 ms (`rk_pm_callback_power_off`, `rk_pm_power_off_delay_work`) [C]. Its user-space library was closed. |

The BSP is the most complete for power. Panfrost with Mesa is better in everything else, because it is open and maintained.

How the clock is chosen: governor `simple_ondemand`, decision every 50 ms, goes up above 45 % load [C][M]. The BSP decides every 20 ms with a 40 % limit [C].

### rkvdec (`drivers/media/platform/rockchip/rkvdec`)
Open, no firmware. V4L2 "stateless" interface: the application parses the stream. Mainline (December 2026) now has HEVC for RK3399 too, so the out-of-tree HEVC patch can be dropped on a newer kernel [C]. The BSP `mpp_rkvdec.c` sets clocks (300 MHz bus, 200 MHz core by default), and can lower them by load and temperature; ours sets no clock at all [C]. The rate that results here is [?].

### Hantro (`drivers/media/platform/verisilicon`)
Open, no firmware. It is used for film and photos ([cameras.md](cameras.md)); no change is proposed here. Mainline has JPEG encode, MPEG-2 and VP8 decode for RK3399. The H.264 encoder on this phone is an extra patch.

### RGA (`drivers/media/platform/rockchip/rga`)
Open, no firmware. megi 7.3 adds packed 10-bit input (NV15) and accepts decoder buffers that are larger than the picture [C, `rga-buf.c`, `rga-hw.c`]. Stock 6.18.29, megi 6.18 and mainline do not have this [C]. The same change for the older file layout is a patch in megi's VA-API driver; it applies to stock 6.18.29 without conflicts [C, dry run]. The BSP `rga2` driver has the widest format list, but a private interface.

### IEP
Only the BSP has a driver (`drivers/video/rockchip/iep`), again with a private interface that only Rockchip's library uses.

## Gaps

1. **GPU clock never stops.** The GPU was suspended and its domain off, yet `aclk_gpu` was enabled at 200 MHz with enable count 1 [M]. Mainline commit 63dd839b2e84 (7 December 2026) describes exactly this and fixes it with one line [C]. Also, the operating table has no `opp-suspend` point, so the GPU sleeps with the clock and voltage of its last step, up to 600 MHz and 925 mV [C, `devfreq_suspend_device`]. How often this happens is [?].
2. **GPU rail never goes off while the phone is awake.** VDD_GPU was at 875 mV with the GPU off; the tree says `regulator-always-on` [M]. The BSP turns it off [C]. In deep sleep the tree asks for it to be off, but the pin that starts this state (GPIO1_B6) is never raised, so it most likely stays on there too [C][I]; see [memory-firmware-sleep.md](memory-firmware-sleep.md).
3. **800 MHz is refused, and this is right.** The rail is limited to 975 mV, the 800 MHz point needs 1.1 V, so the kernel drops it with "OPP not supported by regulators" [M]. megi removes this point in his 7.3 tree for the same reason [C]. By the kernel's own power formula (coefficient 2640) full load would be about 1.36 W at 600 MHz and 2.56 W at 800 MHz: 89 % more power for 33 % more speed [I]. The absolute numbers are uncertain, because the BSP's coefficient is 733.
4. **Low GPU steps get more voltage than they need.** The table asks for 825 mV at 200-400 MHz, the BSP even 800 mV, the rail floor is 875 mV [M][C]. At most 11 % of the GPU's dynamic power at these steps [I]. Datasheet minimum for the rail is 0.80 V [D]. Mainline has the same floor, reason [?].
5. **The GPU reacts late to touch.** It idles at 200 MHz and the first decision comes about 50 ms after it wakes, that is three frames [C]. All 30 rises from 200 MHz went straight to 600 MHz [M], so middle steps are used only on the way down. The BSP raises memory speed on touch (`rockchip_dmc.c`, input handler) [C]; nothing similar for the GPU was found in the files read.
6. **GPU heat is paid by the CPU.** The CPU thermal zone has no GPU in its cooling map [M]; the BSP has one zone that cools CPU and GPU together with a power budget of 1000 mW [C]. One run showed the GPU at 600 MHz and 72-74 C while both CPU clusters were held at 408 MHz [M].
7. **No hardware decoding in browsers.**
   - Firefox ESR 140 knows VA-API and "stateful" V4L2 (`h264_v4l2m2m`) [C]. Our decoders are stateless, and no VA-API driver for them is installed [M]. Its media sandbox lets decoder nodes `/dev/video*` through, but not `/dev/media*` and the media requests that a stateless decoder needs [C, `AddV4l2Dependencies`, `SandboxFilter.cpp`].
   - Chromium 144 here is a VA-API build [M: many `VaapiVideoDecoder` strings, one `V4L2VideoDecoder`]. That it does not use V4L2 on this phone is [I].
   - WebKitGTK plays through GStreamer. Its sandbox blocked the decoder devices until a fix of March 2026 (WebKit bug 311007). Our WebKitGTK 2.48.1 is older, so most likely it still decodes on the CPU [I].
8. **ffmpeg is ready, mpv is half ready.** ALT builds ffmpeg 7.1.5 with `--enable-v4l2-request`; the installed `libavcodec` holds hardware paths for H.264, HEVC, VP8, VP9 and MPEG-2 [M]. mpv 0.41 from the ALT repository (not installed) has no support for passing these frames on without a copy; the request for it (14690) is still open [C]. The variant with a copy, `--hwdec=v4l2request-copy`, should work by its code (`hwdec_create_dev`), but was not run [I]. mpv does not choose it by itself.
9. **Vulkan only wastes time.** The GPU is not supported and apps fall to CPU Vulkan: GStreamer's `vulkansink` reports llvmpipe [M]. In a GTK4 test tool the start was about 0.28 s faster with Vulkan off [M].
10. **No zero copy to the screen.** The display controller can show NV12 directly and scale it 1/8 to 8 times on two of its planes [C]. phoc never uses extra planes [C]. The planes cannot rotate by 90 degrees either, so landscape video on this portrait panel always needs the GPU or RGA [C][D].

## What it can be used for

**Video, today.** Livi 0.3.1 is installed, but another app opens MP4 files by default [M]. Livi uses GStreamer and passes decoder buffers to GTK without copying; its window uses `GtkGraphicsOffload`, so phoc can get the video as its own surface [M, strings in the program]. All hardware decoders have a higher rank than the CPU ones (257, "primary + 1") [M], so they are chosen automatically for H.264, HEVC, VP8, VP9 and MPEG-2. 10-bit files are uncertain: the decoder gives packed NV15, and megi writes that nothing in the normal display path can import it [D]; use 8-bit files. The path is: decoder, shared buffer, GPU, screen. By design there is no copy by the CPU, but the GPU draws every frame [I, not traced].

**Which files to prefer.** 720p is enough for this 720x1440 panel. H.264, VP9 and HEVC are good. AV1 is always decoded by the CPU, so avoid it.

**Power benefit of hardware decode.** Not measured on this phone [?]. On the first PinePhone, megi measured about 0.2 W extra with hardware and up to 2.4 W with the CPU. On the Pinebook Pro, which has the same chip family, his VA-API driver used about 5 % CPU with every codec.

**RGA** could rotate and scale a video frame for landscape playback, make thumbnails and convert colours. megi's VA-API driver already uses it for this. It cannot help phosh much: phosh draws many small shapes with the CPU, and starting an RGA job costs more than a small copy [I].

**IEP** is for television material. No use on this phone is worth a new driver [I].

## Improvements

Ordered by worth. None needs opening the phone.

### 1. Hardware video in mpv and Firefox (value 9)
- **Step A, only packages:** install `ffmpeg` and `mpv` from ALT. Check the decoder with `ffmpeg -hwaccel v4l2request -i FILE -f null -`, then play with `mpv --hwdec=v4l2request-copy FILE`. The CPU copies each frame, which is little at 720p [I].
- **Step B, no copy:** package megi's `libva-v4l2_request` 1.2 (GPL-3.0+, one library, July 2026). Set `LIBVA_DRIVER_NAME=v4l2_request` for the session. mpv: `hwdec=vaapi`, `vo=dmabuf-wayland`, or `vo=gpu` if that fails. For landscape, `--vf=lavfi=[transpose_vaapi=dir=clock]` lets the RGA rotate.
- **Step C, Firefox:** the author's way is `MOZ_DISABLE_RDD_SANDBOX=1`. Use it only for a short test. For daily use, patch the sandbox to allow only the decoder's and RGA's `/dev/media*` nodes and media requests; the `/dev/video*` part is already there. If Firefox still refuses, set `media.hardware-video-decoding.force-enabled`.
- **Gain:** most of the CPU decoding power. For scale, 2.4 W against 0.2 W on the first PinePhone; here [?].
- **Risk:** without the sandbox, a bad media file on a web page meets less protection. Young driver. The session variable also affects GStreamer's VA plugin, which is installed: check that Livi still uses the V4L2 decoders.
- **Test:** play the same 720p30 H.264 file with and without `--hwdec`; compare `current_now`, CPU load and the active time of `ff660000.video-codec`.
- **Needs:** nothing in the kernel for 8-bit video; improvement 4 for 10-bit.

### 2. Make Livi the default player and avoid AV1 (value 7)
- **Change:** `xdg-mime default org.sigxcpu.Livi.desktop video/mp4 video/x-matroska video/webm`. For sites use `livi -Y URL` with `yt-dlp` (in the ALT repository, not installed) and this line in `~/.config/yt-dlp.conf`: `--format "b[height<=720][vcodec^=avc1]/b[height<=720]/b"`. The `b` (one file with picture and sound) matters: Livi asks yt-dlp for the address and reads only the first line [C, `livi-url-processor.c`], so separate streams would play without sound.
- **Gain:** hardware decoding today, no new software except yt-dlp.
- **Risk:** almost none. Some sites give joined files only in low resolution.
- **Test:** play a file and see that the runtime active time of `ff660000.video-codec` grows.
- **Needs:** nothing.

### 3. Stop the GPU clock when idle (value 6)
- **Change:** in `panfrost_drv.c`, table `dt_match`, add before the generic entries: `{ .compatible = "rockchip,rk3399-mali", .data = &allwinner_h616_data },`. The mainline line names `default_pm_rt_data`, which does not exist in 6.18, so the mainline commit does not build there as it is. `allwinner_h616_data` has the same content [C]. Our device tree already has the compatible string [M].
- **Gain:** small, not measured, but it applies all the time the phone is awake [I]. The commit was made to fix a hang after hibernation, not for power.
- **Risk:** low. Reviewed and merged in mainline. The power domain switches the same clock on by itself while it changes state [M, device tree; C]. The RK3399 GPU node has no reset line; the driver treats it as optional [C, `panfrost_reset_init`].
- **Test:** screen off, then `aclk_gpu` in `clk_summary` must show enable count 0. Wake 50 times and run the interface benchmark.
- **Needs:** new kernel, because panfrost is built in.

### 4. RGA with 10-bit input (value 5)
- **Change:** apply `patches/0001-media-rockchip-rga-Add-support-for-downconverting-fr.patch` from megi's `libva-v4l2_request`. It fits stock 6.18.29 as it is.
- **Gain:** 10-bit HEVC can go through the VA-API driver without the CPU; the enlarged-buffer fix also helps 8-bit frames from rkvdec.
- **Risk:** low, nothing uses the module today.
- **Test:** play a Main10 HEVC file in mpv; run `v4l2convert` on a decoder buffer.
- **Needs:** kernel module.

### 5. Faster GPU answer to touch (value 5)
- **Change:** first step without a build: `/sys/class/devfreq/ff9a0000.gpu/polling_interval` from 50 to 20, as in the BSP (to keep it: a `w` line in `/etc/tmpfiles.d`). If this helps, second step: raise `min_freq` to 400000000 for about 200 ms after a touch, from phoc or a small service, then back to 200000000.
- **Gain:** up to 30 ms earlier full speed at the start of a swipe [I]. The timer only runs while the GPU is active, so idle is not affected [C].
- **Risk:** some more energy during scrolling. Do not leave `min_freq` high.
- **Test:** same swipe script 20 times with each value, count late frames, read `trans_stat`.
- **Needs:** root setting only.

### 6. Turn Vulkan off for apps (value 4)
- **Change:** `GDK_DISABLE=vulkan` in the session environment.
- **Gain:** about 0.28 s per start, measured with a GTK4 test tool (1074 to 793 ms, median of 5) on a hot phone with large noise.
- **Risk:** none for this GPU, it has no Vulkan driver.
- **Test:** start one GTK4 app ten times with and without.
- **Needs:** nothing.

### 7. One heat budget for CPU and GPU (value 4)
- **Change:** add `&gpu` to the cooling map of the CPU thermal zone at its second passive trip (68 C), **together with** the `power_allocator` governor and a `sustainable-power` value; see [cpu-idle-thermal.md](cpu-idle-thermal.md). The GPU's own trip is 75 C [M].
- **Do not add the GPU alone.** The governor now is `step_wise` [M]. It would lower the GPU too whenever the CPU makes the heat, down to 200 MHz, and swipes would get worse [I].
- **Gain:** the budget goes to the part that needs it, as in the BSP [I].
- **Risk:** a wrong budget makes the phone slow. Test before keeping.
- **Test:** the same load on CPU and GPU for 10 minutes, before and after; log temperature and both clocks.
- **Needs:** new device tree.

### 8. Turn off the GPU rail when idle (value 3)
- **Change:** remove `regulator-always-on` from `vdd_gpu`; give the GPU power domain a `domain-supply` and set `need_regulator` for it in `pm-domains.c`, as RK3588 has (our 6.18 has this code); release the voltage request of panfrost in runtime suspend. The order must be: rail on, domain on, clock on.
- **Gain:** leakage before the power switch and the converter's own current; not measured, probably small [I].
- **Risk:** medium. A wrong order hangs the phone. Every GPU wake needs an I2C transfer. Do improvement 3 first and measure.
- **Test:** compare battery current with the screen off for 15 minutes each.
- **Needs:** new kernel and device tree; try it from a separate SD card.

### 9. Lower the GPU voltage floor (value 2)
- **Change:** `regulator-min-microvolt` of `vdd_gpu` from 875000 to 825000.
- **Gain:** at most 11 % of GPU dynamic power at 200-400 MHz [I].
- **Risk:** the reason for the floor is unknown; possible picture errors or hangs.
- **Test:** long GPU load at 200-400 MHz, look for GPU faults in the kernel log.
- **Needs:** new device tree, separate SD card.

### Not worth doing
800 MHz (gap 3), full-screen blur (about 440 ms per frame in a test), an IEP driver, a Vulkan driver for Midgard, moving phosh drawing to RGA.

### Later: video straight to a display plane
A fullscreen NV12 video in portrait could go to the second display plane without the GPU. phoc would need plane support, and only the uncommon portrait case gains. Landscape needs RGA rotation first. The gain is the GPU's share of video playback, which must be measured before starting [?].

## Sources
- RK3399 datasheet 1.8: https://rockchip.fr/RK3399%20datasheet%20V1.8.pdf (video 1.2.6, JPEG 1.2.7, enhancement 1.2.8, graphics 1.2.9, voltages)
- PinePhone Pro schematic, sheets 3 and 13; RK3399 TRM part 1 (clock and power domain chapters)
- Mainline: https://github.com/torvalds/linux/blob/master/drivers/gpu/drm/panfrost/panfrost_drv.c , https://github.com/torvalds/linux/blob/master/drivers/gpu/drm/panfrost/panfrost_devfreq.c , https://github.com/torvalds/linux/blob/master/drivers/media/platform/rockchip/rkvdec/rkvdec.c , https://github.com/torvalds/linux/blob/master/drivers/gpu/drm/rockchip/rockchip_vop_reg.c
- GPU clock fix: https://github.com/torvalds/linux/commit/63dd839b2e84
- BSP: https://github.com/rockchip-linux/kernel/blob/develop-4.4/drivers/gpu/arm/midgard/platform/rk/mali_kbase_config_rk.c , https://github.com/rockchip-linux/kernel/blob/develop-4.4/arch/arm64/boot/dts/rockchip/rk3399-opp.dtsi , https://github.com/rockchip-linux/kernel/blob/develop-4.4/arch/arm64/boot/dts/rockchip/rk3399.dtsi , https://github.com/rockchip-linux/kernel/blob/develop-4.19/drivers/video/rockchip/mpp/mpp_rkvdec.c
- megi: https://codeberg.org/megi/linux/src/branch/orange-pi-7.3/drivers/media/platform/rockchip/rga/rga-hw.c , https://xnux.eu/log/102.html (VA-API driver; code at https://xff.cz/git/libva-v4l2_request/ , read from the copy https://github.com/live-display/libva-v4l2_request ), https://xnux.eu/log/016.html (0.2 W and 2.4 W)
- Mesa 25.3.6: https://gitlab.freedesktop.org/mesa/mesa/-/blob/mesa-25.3.6/docs/drivers/panfrost.rst
- Firefox ESR 140: https://github.com/mozilla-firefox/firefox/blob/esr140/dom/media/platforms/ffmpeg/FFmpegVideoDecoder.cpp
- mpv: https://github.com/mpv-player/mpv/blob/v0.41.0/video/decode/vd_lavc.c , https://github.com/mpv-player/mpv/pull/14690
- Firefox sandbox: https://github.com/mozilla-firefox/firefox/blob/esr140/security/sandbox/linux/broker/SandboxBrokerPolicyFactory.cpp
- Livi: https://gitlab.gnome.org/guidog/livi ; PINE64: https://pine64.org/documentation/General/Mainline_Hardware_Decoding/ ; WebKit: https://bugs.webkit.org/show_bug.cgi?id=311007
