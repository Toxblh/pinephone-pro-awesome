# USB-C port: FUSB302, USB-PD, USB controller, charger detection

One USB-C port does charging, USB device, USB host and DisplayPort. The basic parts work: a 3 A source is accepted 0.2 s after the cable is seen.
The long waits come from the PD retry rules, from slow handling of the FUSB302 in Linux, and from DisplayPort that starts before the monitor is ready.

Marks: [M] measured or read on the phone, [C] read in code, [D] datasheet, schematic or manual, [I] inference, [?] not established.
Kernel here: 6.18.29-pine-alt1. Only one attach was recorded: boot with the cable already in, on a 3 A source that does not speak PD (BC1.2 reported it as a USB data port that can charge, CDP). Times for a PD charger and a dock are calculated from code, not measured.

## Short answer: why does it take so long?

| Case | Until it is useful | Until the port is "ready" | Main reason |
|---|---|---|---|
| Plain charger, 3 A Rp | 0.20 s after the cable is seen [M] | 2.55 s [M] | Linux asks three times for PD and sends two hard resets. Charging already runs. |
| PD charger | about the same [I] | about 0.5 to 1 s if no message is lost [I]; about 1 to 1.5 s more for each lost one [I] | One missed or late message costs a full hard reset |
| Dock with monitor | about 1.5 to 3 s in a good case [I] | up to 5 s more, or never | DP starts without waiting for "monitor present" (HPD), then polls for up to 5 s [C] |

Not the USB-PD rules but our software is the largest part of the bad cases.

## What it is

| Part | Chip | Wiring |
|---|---|---|
| Type-C and PD controller | onsemi FUSB302BMPX (U8903) | I2C4 address 0x22, interrupt GPIO1_A2 (low level). VDD from VCC3V3_SYS (always on), VCONN from VCC5V0_SYS [D, sheet 23] |
| USB3 and DP PHY | RK3399 Type-C PHY 0 | `ff7c0000.phy` [M] |
| USB2 PHY and charger detection (BC1.2) | RK3399 inno-usb2 PHY 0 | [C] |
| USB controller | DesignWare DWC3, host and device | `fe800000.usb` [M] |
| 5 V input and output | RK818, pins 8 and 9 "USB/OTG_0.8A" | same VBUS net as the connector and the pogo pins [D, sheets 13, 23, 24] |
| Connector | on a daughter board, 40-pin flex cable | [D, sheet 23] |

- I2C4 is shared with the compass (0x1c) and the motion sensor (0x68). The device tree has no `clock-frequency`, so the bus runs at 100 kHz [M, C `i2c_parse_fw_timings`].
- The chip has no processor. It does CC detection, the PD bit level, GoodCRC and retries. All decisions are made in Linux (TCPM) [D, C].

## What it can do

| Capability | Datasheet / Android | Our kernel | Used now |
|---|---|---|---|
| Role toggle in hardware, 25 uA typical | yes [D] | yes [C] | yes |
| Automatic GoodCRC | yes, within 195 us [D] | yes [C] | yes |
| Automatic retries | up to 3 [D] | 2 for PD 3, 3 for PD 2 [C] | yes |
| Automatic soft reset / hard reset after failed retries | yes [D] | not used, TCPM does it [C] | no |
| I2C speed | 1 MHz [D] | any the bus allows | **100 kHz** [M] |
| Talk to the cable chip (SOP') | yes [D] | FUSB302 driver handles SOP and hard reset only [C] | no |
| VCONN for active cables | 560 mA, switch cut-off at 600 to 1000 mA [D] | on/off [C] | ? |
| PD charging above 5 V | chip: VBUS to 21 V [D] | one profile, 5 V 3 A [M] | no, and **not allowed by the board**, see below |
| Input from USB | RK818: 80 mA to 3 A [D] | up to 3 A [M] | 3 A |
| Power out | RK818 switch: rated 0.8 A; its current limit can be set to 0.7, 0.8 (default), 0.9 or 1 A, register A6H [D] | announces 5 V 0.9 A [M]; nothing sets the limit [C] | when a device is attached |
| USB host, USB3 | 5 Gbit/s | yes, both plug directions ([megi](https://xnux.eu/log/071.html)) | not tested here |
| USB device | network, serial, disk, MTP and others | modules are built [C, kernel config] | controller ready; no function was checked |
| DisplayPort | 4 lanes, or 2 lanes with USB3 | pins C, D, E [C] | not tested here |
| Audio adapter accessory | chip detects it [D] | "not supported" in the driver [C] | no |
| Water / dirt detection | voltage on CC can be measured [D] | no [C] | no |
| BC1.2 detection of old chargers | yes | yes [C] | saw CDP [M] |

### Why only 5 V

**Do not enable 9 V or 12 V. It can destroy the RK818.** VBUS goes to the RK818 USB pins [D, sheets 13 and 23]. Its datasheet says [D]:

| RK818 USB pin | Value |
|---|---|
| Recommended | 4 to 5.5 V |
| Operating range | up to 6 V |
| Over-voltage lockout | 5.7 / 6.0 / 6.3 V |
| **Absolute maximum** | **6.5 V** |

Also, the VBUS capacitors are 10 V types, and the VBUS detect divider (10K/20K) would give about 6 V to an SoC pin at 9 V [D, I]. The FUSB302 itself could take 21 V, but it is not the limit.
So the ceiling is 5 V x 3 A = 15 W. This is a board limit, not missing software. PPS and fast charge above 5.5 V are out for the same reason.

## Time lines

Timer values come from [`include/linux/usb/pd.h`](https://github.com/torvalds/linux/blob/master/include/linux/usb/pd.h). Limits were checked against the Zephyr definitions for [PD](https://docs.zephyrproject.org/latest/doxygen/html/group__usb__power__delivery.html) and [Type-C](https://docs.zephyrproject.org/latest/doxygen/html/group__usb__type__c.html). The USB-IF text itself was not read.

### (a) Plain charger: measured at boot

Zero is the moment when TCPM sees the 3 A signal on CC1.

| Time, s | Length | What | Where the wait comes from |
|---|---|---|---|
| -1.07 | 0.11 | TCPM forces a port reset at start | Linux. tErrorRecovery is at least 25 ms, Linux takes 100 ms |
| -0.96 | 0.92 | Waits for VBUS to go away, although the charger cannot switch it off | Linux (`PORT_RESET_WAIT_OFF`), uses tPSSourceOff, 920 ms |
| -0.04 | 0.04 | Toggle, first interrupt, read CC | chip and I2C |
| 0.00 | 0.20 | Debounce | spec: tCCDebounce 100 to 200 ms. Linux takes the maximum |
| **0.20** | | **5 V 3 A allowed. Charging can start** | |
| 0.21 | 0.31 | Wait for the source to offer its profiles | spec: tTypeCSinkWaitCap 310 to 620 ms. Linux takes the minimum |
| 0.52 | 0.02 | Soft reset sent, nobody answers | Linux |
| 0.53 | 0.66 | Hard reset 1, wait for VBUS | tSafe0V, 650 ms |
| 1.20 | 0.31 | Wait again | tTypeCSinkWaitCap |
| 1.51 | 0.02 | Get_Source_Cap sent, nobody answers | Linux |
| 1.54 | 0.67 | Hard reset 2, wait | tSafe0V; nHardResetCount is 2 |
| 2.21 | 0.32 | Wait again, last try fails | tTypeCSinkWaitCap |
| **2.55** | | **Ready, "no PD"** | |

- The 2.35 s after charging starts are harmless for charging. They do delay "ready" and keep the CPU and the bus busy.
- The boot-only part is 1.03 s. It is not there on a normal plug-in [C, `tcpm_init`].
- On a real plug-in, add up to about 0.1 s for the hardware toggle [D, I].
- If the charger shows only the default Rp (old A-to-C cable), Linux must also ask BC1.2. The driver does this **inside the TCPM thread**, 50 ms per turn, for up to 1 s, and **before** it turns PD reception on [C, `tcpm_get_current_limit`]. BC1.2 itself needs about 0.14 to 0.7 s [C, `phy-rockchip-inno-usb2.c`].

### (b) PD charger: calculated, not measured

| Step | Good case | Source of the wait |
|---|---|---|
| Hardware toggle finds Rp | 0 to 0.1 s | chip, tDRP 50 to 100 ms |
| Debounce | 0.2 s | tCCDebounce |
| Charger turns VBUS on (runs in parallel after its own debounce) | up to 0.275 s | tVBUSON |
| Charger sends Source_Capabilities | repeats every 0.1 to 0.2 s | tTypeCSendSourceCap |
| Phone sends Request | must be fast: 15 ms allowed | tReceiverResponse. The charger gives up after 24 to 30 ms, tSenderResponse |
| Accept, then PS_RDY | some ms to 0.5 s | tPSTransition 450 to 550 ms is the limit |
| Discover identity | 0.1 s and more | Linux retries every 100 ms when busy |

**The weak place is the Request.** At 100 kHz one register read takes about 0.4 to 0.5 ms [M]. One interrupt makes 11 register reads before the message is even read, 7 of them only for a debug line [C]. The message itself then takes 4 more transfers (token, header, data, CRC) [C]. These debug reads took 3.4 to 7.9 ms [M].
The whole reply is estimated at 12 to 17 ms. The limit is 15 ms [I]. A busy CPU or a busy bus can push it over the charger's own limit of 24 to 30 ms.
Then the charger sends a hard reset, turns 5 V off and on (tSrcRecover plus tSrcTurnOn, about 1 s), and everything starts again.

At 400 kHz without the debug reads the estimate is 3 to 4 ms [I].

### (c) Dock with DisplayPort: calculated, not measured

| Step | Dock without its own power | Dock with a charger | Source of the wait |
|---|---|---|---|
| Debounce | 0.2 s | 0.2 s | tCCDebounce |
| "Try to be sink" first | 0.1 s, then up to 0.1 s, then a new toggle and debounce: 0.3 to 0.5 s in total | none | tDRPTry 75 to 150 ms; **Linux and driver add the rest** |
| 5 V on | up to 0.48 s | done by the charger | tPSSourceOn |
| PD contract | 0.1 to 0.3 s | as in (b) | messages |
| Swap data role: phone must be the host | not needed | one more message pair, up to 60 ms timeout | the dock must ask, or user space: TCPM accepts the swap but never asks by itself [C] |
| Discover identity, SVIDs, modes, enter, status, configure | 6 message pairs, about 0.1 to 0.3 s | same | messages, I2C speed |
| USB controller changes role | 0.1 s | 0.1 s | Linux, `msleep(100)` in `__dwc3_set_mode` |
| Load DP firmware into its small CPU, set up the PHY | up to 1 s limit | same | `cdn_dp_load_firmware` |
| **Wait for the monitor** | **0 to 5 s** | same | **Linux**: DP started without HPD, `CDN_DPCD_TIMEOUT_MS` |
| Link training | 0.02 to 0.5 s | same | `cdn_dp_training_start` |

- After the 5 s nobody tries again until the state changes. The user must replug [C].
- A monitor connected **later** to a dock that is already plugged in is not noticed [C]. Not tested with a monitor.
- With a weak dock, steps in (b) can fail too. megi writes that some PD docks still have trouble and that cheap simple docks work better ([log](https://xnux.eu/log/071.html)).
- The display side (training, resolution, firmware) is in [displayport.md](displayport.md).

### How Android code avoids this

| Problem | Rockchip BSP `fusb302.c` | TCPM (Google's design, also ours) | megi 7.3 |
|---|---|---|---|
| Debounce | about 70 to 100 ms (34 polls) | 200 ms, can be set in the device tree | 200 ms |
| Charger without PD | one hard reset, then gives up | two hard resets | two |
| Debug reads per interrupt | none | none in mainline; **7 in ours** | removed |
| CC-level interrupts during PD | always masked | left on; needed for PD 3, see improvement 2 | left on |
| Register writes | cached, no read first | read, then write | read, then write |
| Message read | 2 transfers | 4 transfers | 4 transfers |
| Messages per interrupt | one | one; the rest stays in the chip, see gap 5 | one |
| BC1.2 | does not block PD | mainline has the same wait loop | still waits in the TCPM thread |
| HPD | DP on = alt mode **and** HPD | sent as a hotplug event | yes, no DP lanes until HPD |
| USB3 PHY without a cable | off, through runtime PM | board specific | **off** |

All cells are [C]. The BSP is quick, but it breaks some PD rules. TCPM is more correct, and 6.18 has PD 3 features the BSP does not have. The best result is TCPM with the BSP's fast hardware access.

## Driver

| Function | File | Our kernel compared with others |
|---|---|---|
| FUSB302 | `drivers/usb/typec/tcpm/fusb302.c` | megi's version with debug output. It already has his fixes: stable CC reads, interrupts cleared before toggling, missed VBUS changes noticed. megi 7.3 drops the debug reads, turns VBUS and VCONN off at reboot, and passes HPD to the display driver |
| Policy | `drivers/usb/typec/tcpm/tcpm.c` | nearly mainline. Later 6.18 versions have several fixes, see improvement 7 |
| Glue to old drivers | `drivers/usb/typec/typec-extcon.c` | only in megi/ALT kernels. Dropped in megi 7.3 |
| DP alt mode | `drivers/usb/typec/altmodes/displayport.c` | megi 7.3 informs the PHY before the display |
| Type-C PHY | `drivers/phy/rockchip/phy-rockchip-typec.c` | megi 7.3: the PHY itself gets orientation and DP pins |
| USB2 PHY, BC1.2 | `drivers/phy/rockchip/phy-rockchip-inno-usb2.c` | megi 7.3: steadier charger detection |
| USB controller | `drivers/usb/dwc3/` | megi's dual-role patches. megi 7.3 turns the USB3 PHY off without a cable and keeps the USB device side registered on unplug |

Everything here is open, without firmware. Only DisplayPort needs closed `dptx.bin`.
**Most complete for this phone: megi 7.3.** Fastest PD hardware access: Rockchip BSP.

## Gaps

1. **DP ignores HPD.** `typec_extcon_sync_extcon()` sets DP for pins C, D, E and never looks at the HPD bit. A later HPD message changes nothing, so no event is sent [C].
2. **I2C4 at 100 kHz** [M]. FUSB302 allows 1 MHz [D]. A Rockchip tablet with the same RK3399, RK818 and FUSB302 runs the same bus, I2C4, at 400 kHz [C, [`rk3399-mid-818-android.dts`](https://github.com/rockchip-linux/kernel/blob/develop-4.4/arch/arm64/boot/dts/rockchip/rk3399-mid-818-android.dts)].
3. **Debug code in the time-critical path.** `fusb302_print_state()` reads 7 registers at every interrupt [C] and takes 3.4 to 7.9 ms [M].
4. **Extra interrupts.** While a message is on the wire the CC level changes and causes interrupts that carry no news [M in the log, C].
5. **Only one message is read per interrupt** [C, `fusb302_irq_work`]. The chip can hold several. If two arrive close together, or one comes without an interrupt, every later read returns the previous message. Answers then go to the wrong message until a hard reset. A reviewed fix is on the [kernel mailing list](https://lore.kernel.org/linux-usb/20261102-fusb302-drain-rxfifo-v1-1-bd9b232ab345@flipper.net/); its author saw a hard reset every 1.5 s with one monitor. Not in our kernel, megi 7.3 or the mainline copy read here [C]. Whether it happens on this phone is not known [?].
6. **Shared work queue.** The interrupt handler only starts work on `system_wq` with normal priority [C]. Under load, the reply can be late [I].
7. **BC1.2 blocks PD** for up to 1 s with default Rp [C].
8. **"Try sink" takes a detour with docks.** While we show Rp the driver reports only "detached", never "device found", so TCPM's short wait should run out and the port start again [I from code].
9. **USB never sleeps.** `power/control` is `on` because the driver calls `pm_runtime_forbid()`. The glue driver `dwc3-of-simple` takes a reference at start and never gives it back. The Type-C PHY was active for the whole uptime and the `usb3` and `tcpd0` power domains are on [M]; a cable was in when this was read. After unplug nothing changes: `__dwc3_set_mode()` switches the PHY off and at once on again [C].
10. **USB controller restarts on each plug and unplug**, with 100 ms sleep, and the USB device side is removed and added again [C].
11. **Source current.** We announce 0.9 A; the RK818 switch is rated for 0.8 A and limits there by default [M, D].
12. **5 V is not switched off at reboot** by the FUSB302 driver; megi 7.3 has `fusb302_shutdown` [C].
13. **Forced reset at boot** costs 1 s and needs a charger that keeps VBUS on [M].
14. **Only SOP messages.** The cable chip is not asked, so the cable's limits are unknown [C]. At 3 A and 5 V this does not matter much [I].
15. **17 attaches in one minute** were once seen. Cause unknown [M, ?].
16. **Bug on unplug:** `typec-extcon.c` compares two values that were never set. The result is not used when switching off, so it does no harm today. `remove()` has no stored driver data and would crash if the driver is unbound [C].

## What it can be used for

- **One cable for a desk:** charge, screen, keyboard and network through a dock.
- **Charging sound and screen after 0.2 s.** User space should react to the "online" supply event, not to the end of PD.
- **"Charging slowly / normally" text**, like Android. The source limit is in `tcpm-source-psy-*` [M].
- **USB menu as on Android:** charge only, network, files (MTP), serial console, webcam. Kernel modules for all of these are built [C]. A user-space part is needed.
- **Power out:** charge earbuds or run a small device, up to 0.8 A.
- **USB3 disk or Ethernet** in both plug directions.
- **Dirty or wet port warning:** the chip can measure CC voltage. Needs new code.
- **Pogo pins** use the same 5 V, but have their own USB2 [D].

## Improvements

Order is by worth. Nothing below was built or tested.

### 1. Start DisplayPort on HPD
- **Change:** in `typec-extcon.c`, store the DP status in `typec_extcon_mux_set()` from `struct typec_displayport_data`, and set DP only if `DP_STATUS_HPD_STATE` is set. Set `prop_ss` and `prop_or` to 0 at the start of `typec_extcon_sync_extcon()`. Details in [displayport.md](displayport.md).
- **Gain:** removes the wait of up to 5 s and the need to replug; monitors connected later will work [C, I].
- **Risk:** low. If a dock never reports HPD, there is no picture; add a module parameter for the old way.
- **Test:** dock first, monitor 10 s later; then both together, 10 times.
- **Needs:** new kernel (`CONFIG_TYPEC_EXTCON=y`, so not a loadable module), and hands with a dock.

### 2. Make PD replies fast
- **Change in `fusb302.c`:**
  - remove the `fusb302_print_state()` call from the interrupt work, or run it only with a module parameter;
  - read registers 0x3E to 0x42 as one block, and the message FIFO in at most 2 transfers;
  - use a thread with real-time priority instead of `system_wq`.
- **Gain:** reply about 12 to 17 ms down to about 6 to 8 ms at 100 kHz [I]. Fewer hard resets with strict chargers and docks [I].
- **Do not mask the CC-level interrupt (`BC_LVL`) during a contract**, as the BSP does. In PD 3 the source uses the CC level to say "you may start a message". TCPM checks the last level it knows (`tcpm_sink_tx_ok`) before it starts DisplayPort discovery or a role swap. With an old value it can refuse for the whole contract, or talk at the wrong time [C, I].
- **Risk:** low for the first point, medium for the others.
- **Test:** compare times between "PD RX" and "PD TX" in the TCPM log.
- **Needs:** new kernel.

### 3. Read all waiting PD messages
- **Change:** take the "Drain the RX FIFO on each PD interrupt" patch into `fusb302.c` ([patch](https://lore.kernel.org/linux-usb/20261102-fusb302-drain-rxfifo-v1-1-bd9b232ab345@flipper.net/)). It reads until the chip says "empty".
- **Gain:** no lasting mix-up of messages, so fewer hard resets with busy docks and monitors [I]. It costs one or two more register reads per message, so do improvement 2 too.
- **Risk:** low; small patch, reviewed upstream.
- **Test:** same docks before and after, count hard resets in the TCPM log.
- **Needs:** new kernel.

### 4. I2C4 at 400 kHz
- **Change:** in `rk3399-pinephone-pro.dts`, `&i2c4 { clock-frequency = <400000>; };`. Keep rise 600 ns and fall 20 ns: the driver adds them to its timing and still gets about 397 kHz from the 200 MHz clock [C, `rk3x_i2c_v1_calc_timings`, I]. If the real rise time is as slow as 600 ns, it is above the 300 ns limit of fast mode, so measure it. The Rockchip tablet uses 345 and 11 ns [C].
- **Gain:** about 3 times shorter transfers [I]. Together with improvement 2: a reply in 3 to 4 ms [I]. Sensors also use the bus for less time.
- **Risk:** medium-low. If the pull-ups are too weak, there will be I2C errors on FUSB302, compass and motion sensor. Keep the old device tree as a second boot entry.
- **Test:** 30 min of sensor reading and 20 plug-ins, then count I2C errors in the log.
- **Needs:** new device tree.

### 5. Do not block PD while BC1.2 runs
- **Change:** `tcpm_get_current_limit()` returns the known value at once; when the extcon event arrives, the driver calls `tcpm_cc_change()` so that TCPM reads the new limit. TCPM keeps a detected CC level, so its handler must accept this case. This is a real change, not a one-liner.
- **Gain:** up to 1 s with default-Rp sources, and no lost first offer [C, I].
- **Risk:** medium: a wrong order can leave the phone at 0.5 A.
- **Test:** A-to-C cable on a computer, on an old charger, on a PD charger.
- **Needs:** new kernel and hands.

### 6. Let USB sleep without a cable
- **Change, best:** take `usb3-phy-power-cycle-on-role-change` from megi 7.3 (`dwc3/core.c`, `drd.c`, `gadget.c`, `core.h`, `rk3399-base.dtsi`) in place of our `snps,usb3-phy-reset-quirk`. Its extcon path still works with our glue driver [C, `dwc3_drd_update`]. Then `power/control = auto` by udev, and release the reference in `dwc3-of-simple`.
- **Quick trial:** `echo auto` only. It cannot stop the glue clocks [C].
- **Gain:** up to 0.1 W was measured for the USB3 block as an upper limit [M]; the real part is unknown [?].
- **Risk:** medium: a plug-in that is not noticed, or USB3 in one direction only. The reset with a powered PHY exists for this reason ([megi](https://xnux.eu/log/071.html)).
- **Test:** power without a cable, before and after; then plug in both directions as device and host.
- **Needs:** quick trial: root. Full: new kernel and device tree.

### 7. Take the TCPM fixes from newer 6.18
- **Change:** move to the current ALT 6.18 kernel (6.18.71 was read), or pick its `tcpm.c`.
- **What it brings [C]:** one failed "Discover Modes" no longer stops the search for DisplayPort; correct Enter_Mode header; soft reset clears the old contract state; length checks for messages.
- **Gain:** more docks work [I]. **Risk:** low. **Test:** same dock list. **Needs:** new kernel.

### 8. Move to megi 7.3 wiring
- **Change:** drop `typec-extcon`; the PHY gets orientation and DP pins directly, the connector points to `cdn_dp`.
- **Gain:** solves gaps 1, 3, 12 and 16 and the PHY part of gap 9. In gap 10 the USB device side stays registered, but the 100 ms reset remains [C].
- **Risk:** high: many drivers change at once. **Test:** full. **Needs:** separate SD card.
- Do 1 to 7 first. They are small and can be undone.

### 9. Shorter waits in the device tree
- **Change in the connector node:** `cc-debounce-time-ms = <120>;` (spec allows 100 to 200) [C, `tcpm_fw_get_timings`]. Optional: `ps-source-off-time-ms = <750>;`.
- **Gain:** 80 ms per plug-in, twice that with a dock [C]; 170 ms at boot.
- **Risk:** low; a badly inserted plug can cause one more attach. The second property also shortens the wait in a power role swap.
- **Not advised:** a longer `sink-wait-cap-time-ms` makes plain chargers slower.
- **Needs:** new device tree.

### 10. Safe 5 V output
- **Change:** source profile 5 V 0.8 A instead of 0.9 A (`source-pdos`), and take `fusb302_shutdown` from megi 7.3.
- **Gain:** the announced current matches the chip; no 5 V left on after reboot. The number reaches only PD devices; a plain USB3 device may still expect 0.9 A. **Risk:** low; a device that insists on 0.9 A may refuse. **Needs:** new kernel and device tree.

### 11. USB menu
- **Change:** a small user service: charge only by default, then network (NCM), MTP, serial. Reconnect the function when `/sys/class/udc` changes, because our driver re-creates the controller at each plug-in.
- **Gain:** the Android behaviour. **Risk:** data access over a cable; ask before enabling, and only when unlocked. **Needs:** user space only.

### Leave alone
- More than 5 V: dangerous, see above.
- Fewer hard resets for plain chargers (as in the BSP): saves about 1 s of "ready", but charging has already started, and a slow PD charger could be missed.
- Replacing TCPM by the BSP driver: loses PD 3 and correct behaviour.

## Open experiments

1. **Real PD charger.** As root, save `/sys/kernel/debug/usb/tcpm-*` and `/sys/kernel/debug/usb/fusb302-*` after five plug-ins. Look for hard resets and for the time from "PD RX" to "PD TX".
2. **Simple HDMI adapter and powered dock**, same logs plus `dmesg | grep -i -E 'cdn|dp'`. Plug the monitor before and after.
3. **USB power without a cable.** As root, `echo auto > /sys/bus/platform/devices/fe800000.usb/power/control`, battery current for 5 min before and after, screen off. Then plug in and check that the phone sees it. Put `on` back.
4. **Trial of `reset_on_mux`** (`/sys/module/typec_extcon/parameters/reset_on_mux`, write 1), then plug the dock. It may help as a workaround.
5. **Rise time of I2C4** with an oscilloscope on SCL and SDA before raising the speed. Needs hands.
6. **Default-Rp source** (A-to-C cable): log how long BC1.2 holds TCPM.
7. **Many attaches:** plug in at an angle, with a hub, with a low battery, and log CC changes. This may explain the 17 attaches.

## Sources

- FUSB302B datasheet: <https://www.onsemi.com/pdf/datasheet/fusb302b-d.pdf>
- RK818 datasheet V1.0: <https://rockchip.fr/RK818%20datasheet%20V1.0.pdf> (sections 3.1 to 3.3, registers A0H and A1H)
- PinePhone Pro schematic, sheets 13, 23, 24
- Mainline: [tcpm.c](https://github.com/torvalds/linux/blob/master/drivers/usb/typec/tcpm/tcpm.c), [fusb302.c](https://github.com/torvalds/linux/blob/master/drivers/usb/typec/tcpm/fusb302.c), [pd.h](https://github.com/torvalds/linux/blob/master/include/linux/usb/pd.h)
- megi 7.3: [tcpm.c](https://codeberg.org/megi/linux/src/branch/orange-pi-7.3/drivers/usb/typec/tcpm/tcpm.c), [fusb302.c](https://codeberg.org/megi/linux/src/branch/orange-pi-7.3/drivers/usb/typec/tcpm/fusb302.c), [phy-rockchip-typec.c](https://codeberg.org/megi/linux/src/branch/orange-pi-7.3/drivers/phy/rockchip/phy-rockchip-typec.c), [dwc3/core.c](https://codeberg.org/megi/linux/src/branch/orange-pi-7.3/drivers/usb/dwc3/core.c), [rk3399-pinephone-pro.dts](https://codeberg.org/megi/linux/src/branch/orange-pi-7.3/arch/arm64/boot/dts/rockchip/rk3399-pinephone-pro.dts)
- Rockchip BSP: [mfd/fusb302.c](https://github.com/rockchip-linux/kernel/blob/develop-4.19/drivers/mfd/fusb302.c)
- megi's notes: [Type-C on the PinePhone Pro](https://xnux.eu/log/053.html), [both plug directions, docks](https://xnux.eu/log/071.html)
- Timer limits: Zephyr [PD](https://docs.zephyrproject.org/latest/doxygen/html/group__usb__power__delivery.html) and [Type-C](https://docs.zephyrproject.org/latest/doxygen/html/group__usb__type__c.html)
- Our kernel: source package tag `kernel-image-pine-6.18.29-alt1`; `typec-extcon.c` exists only there and in megi's 6.18 tree
