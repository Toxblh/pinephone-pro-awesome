# DisplayPort over USB-C

The RK3399S has one Cadence DisplayPort 1.2 transmitter behind the USB-C PHY: up to 4 lanes at 5.4 Gbit/s, 4K at 60 Hz, sound, HDCP.
Our kernel has the whole chain, but it was never tried here with a monitor. The bridge that starts it ignores the monitor's "I am ready" signal, so a slow monitor can be waited for under a lock for 5 s, or lost until replug.

Marks: [M] measured or read on the phone, [C] read in code, [D] datasheet or schematic, [I] inference, [?] not established.
"Our kernel" is 6.18.29-pine-alt1. The USB-C, PHY and cdn-dp files were read at the source package tag `kernel-image-pine-6.18.29-alt1` [C]. The clock and VOP files were read in the current ALT package, 6.18.71 [C].

## What it is

| Part | What and where | Source |
|---|---|---|
| Transmitter | Cadence DP TX with its own small CPU ("uCPU"), `dp@fec00000`, power domain `hdcp` (inside `vio`), core clock 100 MHz | [M] live device tree |
| Firmware | `rockchip/dptx.bin`, 98,320 bytes: 64 KiB code and 32 KiB data. Closed, redistributable, version 3.1 | [C] file header and linux-firmware WHENCE |
| PHY | Type-C PHY 0, `phy@ff7c0000`, power domain `tcpd0`. Shared by USB 3 and DP | [M] |
| Connector | TX1, RX1, TX2, RX2 pairs and AUX go to the 40-pin connector FPC4 | [D] schematic, sheet 23 |
| AUX | SoC `TYPEC0_AUXP/AUXM` through 100 nF (C8905, C8906), 100 k bias resistors on `TYPEC0_AUXP_PD_PU/AUXM_PU_PD` | [D] schematic, SoC USB sheet |
| USB-C controller | FUSB302B (U8903), I2C4 address 0x22, interrupt GPIO1_A2, supplied by VCC3V3_SYS, VCONN from VCC5V0_SYS | [D] sheet 23, [M] |
| Picture source | VOP big (`ff900000`, 4096x2160, 10 bit, AFBC) or VOP lit (`ff8f0000`, 2560x1600) | [D] [C] |

There is no HPD wire. In alt mode HPD is a message on the CC line. The SoC gets a "forced high" HPD through `GRF_SOC_CON26` [C, `cdn_dp_enable_phy`].

## What it can do

| Capability | By datasheet / Android | In our kernel | Used here now |
|---|---|---|---|
| DP version, link | DP 1.2; 1, 2 or 4 lanes; up to HBR2 5.4 Gbit/s [D] | same; 2 lanes (pin D) or 4 lanes (pin C) [C] | never tried with a monitor [M] |
| Resolution | 4K at 60 Hz; pixel clock 25-600 MHz [D] | link formula allows 4K60 with 4 lanes, but clocks and the choice of VOP limit it, see gaps [C] | no |
| Colour | RGB, YCbCr 4:2:2, 4:2:0, 8/10 bit [D] | RGB only, 6/8/10 bit [C] | no |
| Pin assignments | PHY code has one setting for C and E, one for D and F [C] | port offers C and D only (`vdo = 0xc46`) [M] | no |
| Sound | PCM and compressed, I2S2 or SPDIF, up to 8 channels [D]; the driver allows 192 kHz [C] | driver has it; I2S2 disabled, no sound card for DP; SPDIF driver not built [M] | no |
| HDCP | 2.2 and 1.3 [D]. Rockchip's 4.4 kernel has HDCP 1.x with keys through secure firmware [C] | none [C] | no |
| Link training | Rockchip: by the kernel, PHY values from device tree, firmware as fallback [C] | firmware only, fixed PHY values [C] | no |
| Many monitors on one cable (MST) | not in the datasheet; Rockchip code sets `SST_MODE` [C] | none; one CRTC is left for DP anyway | no |
| Waking the link when the monitor asks (HPD, IRQ_HPD) | Rockchip: DP state = alt mode entered AND HPD high [C] | HPD is ignored [C] | no |

### Which modes can work

Calculated from the code [I]. The link column uses the formula of `cdn_dp_bridge_mode_valid`: lanes x 5.4 Gbit/s x 0.8. The clock column takes the PLLs seen on the phone (GPLL 594 MHz, CPLL 800 MHz [M]) and whole-number dividers. The third possible parent, VPLL, has no active user and its rate was not read [?].

| Mode | Pixel clock wanted | Clock we get now | Real refresh | 2 lanes (with USB 3) | 4 lanes |
|---|---|---|---|---|---|
| 1080p60 (TV timing) | 148.5 MHz | 148.5 | 60 Hz | yes | yes |
| 1080p60 (reduced blanking) | 138.5 | 133.3 | 57.7 Hz | yes | yes |
| 1920x1200 | 154 | 148.5 | 57.8 Hz | yes | yes |
| **2560x1440** | 241.5 | **200** | **49.7 Hz** | yes | yes |
| 2560x1600 | 268.5 | 266.7 | 59.6 Hz | yes | yes |
| 4K30 | 297 | 297 | 30 Hz | 8 bit only | yes |
| 4K60 (TV timing) | 594 | 594 | 60 Hz | no | 8 bit only |
| 4K60 (reduced blanking) | 533.25 | 400 | 45 Hz | no | yes |

4K also needs VOP big, which the phone's own panel occupies now [M].

## Driver

Path of one plug-in event in our kernel:
`fusb302.c` -> `tcpm.c` -> `altmodes/displayport.c` (module `typec_displayport`, loaded on demand) -> `typec-extcon.c` -> extcon `DISP_DP` -> `cdn-dp-core.c` `cdn_dp_pd_event_work` -> DRM hotplug event -> phoc.

| | Our kernel (ALT, from megi 6.18) | Mainline master | megi 7.3 | Rockchip 4.4 / 4.19 |
|---|---|---|---|---|
| Type-C to DP link | extra driver `typec-extcon.c` | none for this phone | PHY itself is mux and switch, hotplug direct to the bridge | own USB-C stack in `drivers/mfd/fusb302.c` sets extcon |
| HPD used | **no** | mux is updated after the hotplug event | **yes**, lanes stay 0 until HPD; mux before event | **yes**, `dp && hpd` |
| IRQ_HPD (link lost, monitor woke) | no | no | not handled: event is dropped if the state is unchanged | attention goes to the notify function; extcon change only if the state differs |
| Block switched off when the cable is pulled | yes | only when the compositor disables the output | yes | only when the compositor disables the output |
| Link training | firmware | firmware | firmware | kernel, then firmware |
| AUX channel as a DRM device | no | no | no | yes |
| HDCP | no | no | no | 4.4 only |
| EDID | read on every probe | same | same | read once and cached (4.4) |
| Pixel clock from a free PLL | no | no | no | yes, `CLK_SET_RATE_PARENT` and a VPLL table |

Most complete for the chip: Rockchip 4.4. Best for USB-C hotplug on this phone: megi 7.3. The uCPU firmware is the only closed part.

### Time line with every wait

Fixed waits are from code [C]. Lines marked [M] were seen in the phone's log, with a non-PD USB port.

**A. USB-C attach and power**

| Step | Time | Where |
|---|---|---|
| Debounce, powered dock or monitor | 200 ms | `SNK_ATTACH_WAIT`; 200 ms [M] |
| Debounce, unpowered adapter | 200 + 100 + 200 ms | `SRC_ATTACH_WAIT` -> `SNK_TRY` -> `SRC_TRYWAIT_DEBOUNCE`, because the device tree has `try-power-role = "sink"` |
| Source gives only default current (Rp default) | up to 1000 ms in steps of 50 ms, inside the TCPM worker | `tcpm_get_current_limit` in `fusb302.c`, waits for USB 2 charger detection |
| Unpowered adapter not ready | new try every 150 ms | `PD_T_SEND_SOURCE_CAP` |
| Source sends no capabilities | 310 ms, then hard reset 650 ms, twice | whole detour took 2.5 s [M] |
| Contract as source | 35 ms | `PD_T_SRC_TRANSITION` |

**B. Alt mode**

| Step | Time | Where |
|---|---|---|
| Discover Identity, SVIDs, Modes, Enter, Status, Configure | 6 or more exchanges; each reply must come in 30 ms | `PD_T_VDM_SNDR_RSP` |
| Partner says busy, or port not idle | 100 ms per retry | `PD_T_VDM_BUSY`, `SEND_DISCOVER_RETRY_MS` |
| Every FUSB302 interrupt | 3.4-7.9 ms from first to second log line [M] | `fusb302_print_state` reads 7 registers only for a debug log. I2C4 has no `clock-frequency`, so it runs at the driver default of 100 kHz |
| First DP partner after boot | module load, time unknown [?] | `CONFIG_TYPEC_DP_ALTMODE=m` |

**C. cdn-dp worker, all under `dp->lock`**

| Step | Time | Where |
|---|---|---|
| Firmware not loaded yet | sleeps 1, 2, 4, 8, 16, 32, 64 s. The 64 s limit is checked only between sleeps, so it gives up after about 127 s. The lock is released during the sleeps | `cdn_dp_request_firmware` |
| Upload 96 KiB, wait for alive | poll 2 ms, limit 1 s; repeated on each enable | `cdn_dp_load_firmware` |
| PHY ready, A2, A0 | poll, limit 100 ms each | `rockchip_dp_phy_power_on` |
| AUX calibration | 10 ms | `tcphy_dp_aux_calibration` |
| **Wait for the monitor to answer** | **pause 5-10 ms between tries, limit 5 s** | `cdn_dp_check_sink_connection` |
| Monitor count is 0 | gives up at once, **no timed retry** | same |
| One mailbox byte | poll 1 ms, limit 5 s | `cdn_dp_mailbox_read` |

**D. Compositor**

| Step | Time | Where |
|---|---|---|
| EDID | up to 4 tries per block | `cdn_dp_get_edid_block` |
| Link training | at least 20 ms, step 20 ms, limit 500 ms | `cdn_dp_training_start` |
| New mode, first frame | unknown [?] | phoc |

A good plug-in should take about 1.5 to 3 s from the cable to the picture [I]; the steps are added up in [usb-c-pd.md](usb-c-pd.md), time line (c). This is calculated, not measured. Anything longer means that one of the failure paths ran.

## Gaps

1. **HPD is ignored. This is the best candidate for "it takes long".** `typec_extcon_sync_extcon` sets `DISP_DP` as soon as the pins are configured (states C, D, E), without looking at `DP_STATUS_HPD_STATE` [C]. Two results:
   - cdn-dp starts before the monitor is ready and polls up to 5 s.
   - When HPD comes later, the extcon state is already 1 and nothing changed, so no event is sent [C, `typec_extcon_set_cable`]. If the first try failed, DP stays dead until replug [I].

   Rockchip uses `dp && hpd` [C, `platform_fusb_notify`]. Armbian carries a patch for the same problem. ALT added the parameter `reset_on_mux` ("Set DP=0 on each type-c mux change"); it is off on the phone [M].
2. **The 5 s poll holds `dp->lock`, and `cdn_dp_bridge_detect` takes the same lock** [C]. If phoc asks for the connector state in that time, it has to wait, and the phone's own screen can freeze with it [I]. Reading the EDID takes the same lock. The worker also sets `dp->connected = true` before it knows the result [C].
3. **A failed first start is not repeated** [C, `cdn_dp_pd_event_work`]. Only an output that was already running gets a second try, when the compositor switches it off (`cdn_dp_bridge_atomic_disable`). Typical victims: a dock whose monitor is still waking, an HDMI adapter without a cable.
4. **Boot with a monitor attached: about 34 s to the first try.** The driver is built in, the firmware (`dptx.bin.xz`) is on the root file system. The log has 5 failed loads; the worker finished at 34.3 s [M]. This fits the sleeps 1+2+4+8+16 = 31 s after a start near 3.3 s [I]. (The early log lines all carry the time when the journal started, 22.65-22.72 s, not the real one.)
5. **IRQ_HPD is lost.** After a monitor sleeps, wakes or changes input, nobody retrains the link [C]. A black screen until replug is likely [I].
6. **Pixel clock.** The DP output cannot retune a PLL: `DCLK_VOP0_DIV` and `DCLK_VOP1_DIV` have flags 0 in ALT and in mainline. The driver accepts the nearest lower clock and does not reject the mode [C, `vop_crtc_mode_fixup`]. 1440p would run at about 50 Hz [I].
7. **The panel sits on VOP big** [M]. DP gets VOP lit, limited to 2560 pixels in width [C]. A 4K monitor lists 4K as its best mode, because one of the two VOPs could do it. phoc's first try may fail [I]; its fallback was not checked [?].
8. **10-bit monitors lose modes.** `cdn_dp_bridge_mode_valid` counts 10 bit if the EDID says so and rejects, it does not fall back to 8 bit [C]. 4K30 on 2 lanes and 4K60 on 4 lanes disappear [I]. On VOP lit the output is forced to 8 bit while the DP block is still told 10 bit [C]; the effect on colours is unknown [?].
9. **No DP sound.** `i2s@ff8a0000` is `disabled` and no card links to the DP codec [M].
10. **Slow USB-C chip access.** 7 extra register reads per interrupt at 100 kHz, while a reply must arrive in 30 ms [C] [M]. The FUSB302B allows up to 1 MHz [D].
11. **No picture while the phone is the USB device.** A powered dock or monitor makes the phone a power sink, and a sink starts as USB device. TCPM accepts a data role swap but never asks for one by itself [C]. Without the swap DP cannot work: `tcphy_get_mode` looks at `EXTCON_USB` first and ignores DP, so `rockchip_dp_phy_power_on` returns `-ENODEV` [C]. ALT removed the host check in `dp_altmode_probe` ("FIXME"), so the phone still sends Enter Mode in the wrong role [C]. Many docks ask for the swap themselves [?].
12. **Pin assignment E is not offered.** It is meant for USB-C to DisplayPort cables [?]. The PHY code treats C and E alike [C].
13. **USB 3 is lost unless the dock asks for it.** The kernel picks pin assignment D (2 lanes + USB 3) only when the dock sets "multi-function preferred"; otherwise it takes C, 4 lanes and USB 2 only [C, `dp_altmode_configure`]. Root can change it by hand: `echo D > .../displayport/pin_assignment` of the partner alt mode [C].
14. **Reports from users:** on the Pine64 forum some PinePhone Pro owners had keyboard and mouse but no picture, even with the output listed as enabled. It was not checked which kernels they had.

### Power when nothing is attached

- cdn-dp costs nothing visible: domain `hdcp` is off and `dp@fec00000` was suspended all the time [M].
- The PHY is on whenever a USB cable is in: `tcpd0` on, `clk_uphy0_*` running [M]. In USB mode `tcphy_phy_init` also sets up the DP PLL and two DP lanes that nobody uses [C]. The cost is unknown [?]; all of USB 3 was measured at up to 0.1 W [M].
- `aclk_hdcp_noc`, `hclk_hdcp_noc` and `pclk_hdcp_noc` stay enabled (400/200 MHz) with the domain off [M], because `clk-rk3399.c` lists them as critical clocks [C]. Cost unknown [?].

## What it can be used for

- **Desktop mode.** phosh 0.49 turns docked mode on by itself when an external display and a mouse are present; a keyboard is not needed [C, `PHOSH_MODE_DOCKED_PHONE_MASK`]. It then makes the external display the main one. When only the external output was on and it goes away, phosh turns the phone's panel back on [C, `phosh_monitor_manager_enable_fallback`].
- Video, photos and slides on a TV or projector, through a USB-C to HDMI adapter that uses DP alt mode. Adapters with "HDMI alt mode" or DisplayLink do not work this way.
- Lapdocks, with a charging dock so that the phone does not feed it.
- 1080p60 with 2 lanes leaves USB 3 for the hub, if the dock gets pin assignment D (gap 13). It is the best working point for this SoC [I].
- Not possible: a second external monitor by MST, protected 4K streams (no HDCP).

## Improvements

Ordered by worth. "Hands" means that somebody must plug in a monitor.

### 1. Start DP on HPD, not on pin configuration

In `drivers/usb/typec/typec-extcon.c` keep the DP status and use it:

```c
/* struct typec_extcon */
	u32 dp_status;

/* typec_extcon_mux_set(), under tce->lock */
	tce->dp_status = 0;
	if (alt && alt->svid == USB_TYPEC_DP_SID && state->data &&
	    state->mode >= TYPEC_STATE_MODAL)
		tce->dp_status =
			((struct typec_displayport_data *)state->data)->status;

/* typec_extcon_sync_extcon(), after the switch */
	has_dp = has_dp && (tce->dp_status & DP_STATUS_HPD_STATE);

/* typec_extcon_mux_set(), after typec_extcon_sync_extcon() */
	if (tce->dp_status & DP_STATUS_IRQ_HPD)
		extcon_sync(tce->extcon, EXTCON_DISP_DP);
```

- The last part also closes gap 5: `extcon_sync` runs the notifier even when the state is the same [C].
- `prop_ss` must stay as it is, so that USB keeps knowing whether it has SuperSpeed.
- Gain: no blind 5 s wait; late monitors work [I]. The snippet is a sketch, it was not compiled. Every attention message and the end of Configure call the mux again [C, `dp_altmode_attention`, `dp_altmode_configured`], so the new status does arrive. Risk: a dock that never reports HPD would show nothing; keep a module parameter to restore the old way.
- Test: a slow dock, monitor off, then on. Look for `dp=1` in the log only after HPD. Needs: new kernel (`CONFIG_TYPEC_EXTCON=y`), hands.
- **Test without a build:** as root `echo 1 > /sys/module/typec_extcon/parameters/reset_on_mux`, then replug. It makes every alt mode message restart the check. Not good for permanent use, because every attention message can drop a working picture for a moment [I].

### 2. No long wait under the lock, and retry

In `cdn-dp-core.c`:
- `cdn_dp_pd_event_work`: keep the result in a local variable and write `dp->connected` once, at the end. Now it is `true` during the whole wait. Without this step a lock-free detect would report a monitor that is not there, and the EDID read would block on the same lock.
- After that, `cdn_dp_bridge_detect`: `return READ_ONCE(dp->connected) ? connected : disconnected;` without the mutex.
- `CDN_DPCD_TIMEOUT_MS` from 5000 to 200. One silent mailbox read can still take 5 s (`MAILBOX_TIMEOUT_US`), but only if the DP CPU itself hangs.
- Make `event_work` a `delayed_work`. After `-ENODEV` or a timeout, and while `cdn_dp_connected_port(dp)` is still true, queue it again after 100, 200, 400, 800, then 1000 ms, for 15 s in total. After that IRQ_HPD from point 1 has to wake it. Reset the counter on each new extcon event.
- Change `schedule_work`, `cancel_work_sync` and `INIT_WORK` for it, and cancel the work in `cdn_dp_suspend` and `cdn_dp_unbind` before taking the lock.

Gain: the UI does not wait for a slow monitor any more; slow docks connect by themselves. Risk: low, more log lines. Test: adapter without an HDMI cable, plug the cable after 10 s. Needs: new kernel, hands.

### 3. Firmware ready at boot

Either put it in the initramfs: add `PUT_FILES += /lib/firmware/rockchip/dptx.bin.xz` to `/etc/initrd.mk` and run `make-initrd` (keep the old image as a second boot entry). The kernel can read the `.xz` file itself, `CONFIG_FW_LOADER_COMPRESS_XZ=y` [M]. Or build it in: `CONFIG_EXTRA_FIRMWARE="rockchip/dptx.bin"` with an unpacked copy in the firmware directory. In addition cap the back-off in `cdn_dp_request_firmware`: `sleep = min(sleep * 2, 1000UL)`.

- Gain: up to about 30 s when the phone boots in a dock. Cost: 32 KiB in the initramfs, or 96 KiB in the kernel. Risk: very low.
- Test: no "Direct firmware load ... failed" lines; "Not connected" near 3 s and not 34 s. No hands. The initramfs way needs no new kernel.

### 4. Faster USB-C messages

- Remove `fusb302_print_state()` from `fusb302_irq_work`, or hide it behind a parameter.
- Add `clock-frequency = <400000>;` to `&i2c4`. The device tree gives a slow rise time of 600 ns, and the 400 kHz standard asks for 300 ns or less, so check the bus first.
- Add `cc-debounce-time-ms = <120>;` to the connector node. The code comment gives 100-200 ms as the allowed range; 120 keeps a small margin.
- In `tcpm_get_current_limit` (`fusb302.c`), do not block: return 500 mA at once and update the limit when charger detection ends.

Gain: about 3-8 ms per interrupt from the first point (from the log), 80 ms from each debounce, up to 1 s with default-current ports [I]. It also saves CPU time in every interrupt. Risk: I2C errors at 400 kHz would also hit the compass and the motion sensor. Test: compare the time stamps in `/sys/kernel/debug/usb/fusb302-*/log`. Needs: new kernel and device tree.

### 5. Right pixel clock

Give VPLL to VOP lit. Nothing active uses it, and there is no HDMI on this phone [M].
- `clk-rk3399.c`: `DCLK_VOP1_DIV` flags `CLK_SET_RATE_PARENT | CLK_SET_RATE_NO_REPARENT`.
- `clk-rk3399.c`: `DCLK_VOP0_DIV` flag `CLK_SET_RATE_NO_REPARENT`. Needed: VPLL is the first parent in the list, so without it the panel clock may move to VPLL and then change with every DP mode [C, `clk_composite_determine_rate`].
- Device tree, `&vopl`: in the existing `assigned-clock-parents` replace `PLL_GPLL` by `PLL_VPLL`.
- No new PLL code is needed. The current rate table with the divider already gives good clocks, see below. One added line makes 1440p exact: `RK3036_PLL_RATE(966000000, 2, 161, 2, 1, 1, 0)`. Rockchip's `rk3399_vpll_rates` has TV clocks only and would not help here.
- Return `MODE_CLOCK_RANGE` in `vop_crtc_mode_valid` when the rounded clock is more than 1 % off.

| Pixel clock wanted | Now | With VPLL and the current table [I] |
|---|---|---|
| 138.5 MHz (1080p reduced blanking) | 133.3 | 138.46 (1800 / 13) |
| 154 (1920x1200) | 148.5 | 154 (1848 / 12) |
| 241.5 (1440p) | 200 | 240 (960 / 4), 59.6 Hz; 241.5 with the added line |
| 268.5 (2560x1600) | 266.7 | 268 (1608 / 6) |
| 533.25 (4K60 reduced blanking) | 400 | 533.25 |

Gain: 60 Hz at 1440p and 1920x1200. Risk: medium, the clock tree is shared; the panel stays on GPLL. Test: `clk_summary` (the panel's `dclk_vop0` must stay 74.25 MHz under `gpll`), monitor's own info menu. Needs: new kernel, hands, best on a separate SD card.

### 6. Safe modes by default

- `cdn_dp_bridge_mode_valid` and `cdn_dp_display_info_update`: use at most 8 bit. The desktop is 8 bit anyway.
- For a 4K monitor choose 1080p60. Until gap 7 is solved: a `[output:DP-1]` section in `/etc/phosh/phoc.ini` with `mode = 1920x1080` and `scale = 1`.
- 1080p60 has four times fewer pixels per frame than 4K, so less memory traffic and GPU work, which is what costs power [I].

Risk: none for the config line. Needs: nothing for the config, new kernel for the 8-bit part, hands for the test.

### 7. Load the alt mode driver early

`/etc/modules-load.d/typec-dp.conf` with the line `typec_displayport`. Removes the module load from the first plug-in. Gain unknown, probably small [?]. Risk: none. Needs: nothing.

### 8. DP sound

Enable `&i2s2` and add a card:

```dts
dp-sound {
	compatible = "simple-audio-card";
	simple-audio-card,name = "DisplayPort";
	simple-audio-card,format = "i2s";
	simple-audio-card,mclk-fs = <256>;
	simple-audio-card,cpu { sound-dai = <&i2s2>; };
	simple-audio-card,codec { sound-dai = <&cdn_dp 0>; };
};
```

`&i2s2` must have no pins, it is connected inside the chip [D]. The machine settings are untested [?]. PipeWire needs a profile that appears only when a monitor is present, or calls may be routed to a silent output. Risk: a wrong default output. Test: `speaker-test` on the new card. Needs: new device tree, hands.

### 9. Phone panel off when docked

With the screen on, the whole phone takes about 0.5 W more at minimum light and 0.9 W more at 30 % (2.8 and 3.2 W against 2.3 W with the screen off) [M]. Part of this is the GPU, the VOP and memory, which stay in use for the monitor, so the real saving is smaller [I]. `wlr-randr` is installed [M]. phosh keeps it on when docked. Add a switch "turn off phone screen" to docked mode, or use a small script: when `DP-1` is enabled and docked, `wlr-randr --output DSI-1 --off`; on unplug phosh brings the panel back. Risk: if the external picture fails, the user sees nothing; switch off only after 5 s of a stable picture and let the power key bring the panel back. Needs: hands.

### 10. Take megi's 7.3 design

Port from megi 7.3: `phy-rockchip-typec.c` (mux, switch, lane count), `cdn-dp-core.c` (`hpd_notify`), `displayport.c` (mux before event, clean remove), and the device tree part. This drops `typec-extcon.c`. Then add IRQ_HPD to it: in `cdn_dp_bridge_hpd_notify` also queue the work when the state stays "connected", with a guard against the event that the worker itself sends.

Gain: one path instead of two; mainline direction. Risk: medium, it touches charging, USB role and DP together. Needs: new kernel and device tree, separate SD card, hands. Points 2-6 are still needed, megi's tree keeps the 5 s poll and the clock flags. In 7.3 the PHY no longer refuses DP in the USB device role, but its `dp_altmode_probe` requires the host role again.

### 11. Later

- **Ask for the data role** (gap 11): when the partner is a source, has DP and we are the device, send DR_Swap once, before Enter Mode. Raise its place if a dock shows no picture and `data_role` reads `[device]`. A test needs no code: as root write `host` to `/sys/class/typec/port0/data_role`.
- **Kernel link training from Rockchip** (`cdn-dp-link-training.c`, PHY setters, AUX device): better with poor cables, and it could choose the lowest sufficient rate. Large port; only if training fails in tests.
- **VOP big for DP:** bind the panel to VOP lit. Gives 4K, but the panel loses AFBC (compressed picture memory), which only VOP big has here [C]. That is bad for daily power use, so not recommended.
- **Pin assignment E:** `vdo = <0x1c46>`. Only as an experiment with a USB-C to DP cable that fails today; lane order for E on this PHY is not verified [?].
- **HDCP:** not worth it. It needs keys and secure firmware, and gives nothing to a Linux desktop.

### Test plan for the first monitor session

Prepare: a powered dock with HDMI, an unpowered adapter, a 1080p monitor. Before each plug-in note the time. After each one save as root:

```sh
cat /sys/kernel/debug/usb/tcpm-*/log /sys/kernel/debug/usb/fusb302-*/log
journalctl -k -b -o short-precise | grep -Ei 'cdn|typec|displayport'
cat /sys/class/drm/card0-DP-1/{status,modes}
grep -E 'dclk_vop|vpll' /sys/kernel/debug/clk/clk_summary
```

Cases: monitor already on; monitor in standby; adapter first and HDMI cable 10 s later; both cable orientations; pull during picture; monitor off and on; boot in the dock; sleep and wake in the dock.
Where the time goes is then clear: attach to `SNK_READY`/`SRC_READY` is part A, up to `MUX SET` with mode 4 or 5 is part B, up to a changed connector status is part C, the rest is D.

## Sources

- Mainline: [cdn-dp-core.c](https://github.com/torvalds/linux/blob/master/drivers/gpu/drm/rockchip/cdn-dp-core.c), [cdn-dp-reg.c](https://github.com/torvalds/linux/blob/master/drivers/gpu/drm/rockchip/cdn-dp-reg.c), [phy-rockchip-typec.c](https://github.com/torvalds/linux/blob/master/drivers/phy/rockchip/phy-rockchip-typec.c), [displayport.c](https://github.com/torvalds/linux/blob/master/drivers/usb/typec/altmodes/displayport.c), [tcpm.c](https://github.com/torvalds/linux/blob/master/drivers/usb/typec/tcpm/tcpm.c), [clk-rk3399.c](https://github.com/torvalds/linux/blob/master/drivers/clk/rockchip/clk-rk3399.c), [rockchip_vop_reg.c](https://github.com/torvalds/linux/blob/master/drivers/gpu/drm/rockchip/rockchip_vop_reg.c)
- megi 7.3: [cdn-dp-core.c](https://codeberg.org/megi/linux/src/branch/orange-pi-7.3/drivers/gpu/drm/rockchip/cdn-dp-core.c), [phy-rockchip-typec.c](https://codeberg.org/megi/linux/src/branch/orange-pi-7.3/drivers/phy/rockchip/phy-rockchip-typec.c), [displayport.c](https://codeberg.org/megi/linux/src/branch/orange-pi-7.3/drivers/usb/typec/altmodes/displayport.c), [device tree](https://codeberg.org/megi/linux/src/branch/orange-pi-7.3/arch/arm64/boot/dts/rockchip/rk3399-pinephone-pro.dts)
- Rockchip: [cdn-dp-core.c 4.19](https://github.com/rockchip-linux/kernel/blob/develop-4.19/drivers/gpu/drm/rockchip/cdn-dp-core.c), [cdn-dp-link-training.c 4.19](https://github.com/rockchip-linux/kernel/blob/develop-4.19/drivers/gpu/drm/rockchip/cdn-dp-link-training.c), [cdn-dp-core.c 4.4, HDCP](https://github.com/rockchip-linux/kernel/blob/develop-4.4/drivers/gpu/drm/rockchip/cdn-dp-core.c), [fusb302.c 4.4](https://github.com/rockchip-linux/kernel/blob/develop-4.4/drivers/mfd/fusb302.c), [clk-rk3399.c 4.19](https://github.com/rockchip-linux/kernel/blob/develop-4.19/drivers/clk/rockchip/clk-rk3399.c)
- ALT kernel package: [git.altlinux.org, kernel-image-pine](https://git.altlinux.org/gears/k/kernel-image-pine.git)
- Armbian: [HPD through extcon](https://raw.githubusercontent.com/armbian/build/main/patch/kernel/archive/rockchip64-6.18/rk3399-usbc-notify-typec-dp-hpd-state-through-extcon.patch), [typec-extcon bridge](https://raw.githubusercontent.com/armbian/build/main/patch/kernel/archive/rockchip64-7.4/rk3399-usbc-usb-typec-typec-extcon-Add-typec-extcon-bridge-drive.patch), [FUSB302 receive queue fix](https://raw.githubusercontent.com/armbian/build/main/patch/kernel/archive/rockchip64-7.4/rk35xx-1248-usb-typec-fusb302-drain-rx-fifo-v1.patch)
- [RK3399 datasheet 1.8](https://rockchip.fr/RK3399%20datasheet%20V1.8.pdf), sections 1.2.10-1.2.16; RK3399 TRM part 1, register `GRF_SOC_CON26`; PinePhone Pro schematic 2021-11-27, sheet 23
- FUSB302B datasheet: <https://www.onsemi.com/pdf/datasheet/fusb302b-d.pdf>
- [linux-firmware WHENCE](https://gitlab.com/kernel-firmware/linux-firmware/-/raw/main/WHENCE)
- [megi's log on DP pin assignments](https://xnux.eu/log/063.html), [Pine64 forum thread](https://forum.pine64.org/showthread.php?tid=15946)
- phosh 0.49: [mode-manager.c](https://gitlab.gnome.org/World/Phosh/phosh/-/blob/v0.49.0/src/mode-manager.c), [monitor-manager.c](https://gitlab.gnome.org/World/Phosh/phosh/-/blob/v0.49.0/src/monitor-manager.c)
