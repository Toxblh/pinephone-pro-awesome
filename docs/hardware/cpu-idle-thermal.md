# CPU, idle states, thermal and SoC service blocks

The CPU side works and the cores do sleep: when the phone is quiet each core spends 87-100 % of the time in the deepest state. The CPU is therefore not the main reason for the 2.3 W drawn with the screen off.
What is missing is policy: an old frequency governor that does extra work at every sample, no energy-aware scheduling, a voltage floor no other RK3399 board has, a thermal controller that jumps in steps, and power profiles that do nothing.

Marks: [M] measured or read on the phone, [C] read in code, [D] datasheet or manual, [I] inference, [?] not established. Paths without a link are in the kernel tree.

## What it is

| Block | Chip and wiring |
|---|---|
| Little cluster | 4x Cortex-A53, 32+32 KB L1, 512 KB L2, crypto extension [D]. Clock ARMCLKL from LPLL. Rail VDD_CPU_L = RK818 buck 1 (4.5 A), I2C0 [D schematic, power sheets] |
| Big cluster | 2x Cortex-A72, 1 MB L2, crypto extension [D]. Clock ARMCLKB from BPLL. Rail VDD_CPU_B = separate buck, drawn as "SYR837 / XZ3216", I2C0 address 0x40; its VSEL pin is driven by the net CPU_B_SLEEP [D schematic]. The device tree calls it `silergy,syr827` [M] |
| Temperature | TSADC, 2 channels (CPU, GPU), -40..125 C, 10 bit; in rail VD_LOGIC [D] |
| Timers | ARM generic timer 24 MHz; Rockchip timer `ff850000`, used as the wake-up timer while cores are off [M] |
| Two Cortex-M0 | PERILPM0 (general) and PMUM0 (power management) [D] |
| Mailbox | 2 units, 4 channels each, between A53/A72 and the M0s [D] |
| eFuse | 2 x 1024 bit, `ff690000`: one open, one secure [D]. The open one is readable without root [M] |
| Crypto | 2 units, `ff8b0000` and `ff8b8000`; the second also has the random generator in Rockchip's tree [C] |
| Watchdog | WDT0 and WDT1 in the always-on area, WDT2 in the PMU [D] |
| DMA | 2x PL330, 6 and 8 channels [M] |

Frequencies here: A53 408-1008 MHz, A72 408-1500 MHz (`rk3399-s.dtsi`) [M]. The ordinary RK3399 is specified for 1.4 and 1.8 GHz [D]. No public RK3399S datasheet was found, so whether the S part can go higher is [?].

## What it can do

| Capability | Datasheet / Android | In our kernel | Used here now |
|---|---|---|---|
| Lowest CPU voltage | 0.80 V minimum [D]; Rockchip's table uses 0.825 V [C] | Table 0.825 V, regulator floor 0.875 V [C] | 0.875 V always, also in idle [M] |
| Voltage matched to each chip | A speed sensor in the chip (PVTM) chooses 1 of 4 (A53) or 1 of 5 (A72) voltage sets [C, BSP] | None; worst-case table [C] | No |
| Frequency governor | `interactive` [C, BSP config] | ondemand, schedutil, performance [M] | ondemand, 2 ms sampling [M] |
| Energy-aware placement (EAS) | Yes: cost tables in the device tree, on by default in the 4.4 Android config [C, BSP] | Energy model loaded [M], needs schedutil | Off [M] |
| Minimum speed for the UI | schedtune groups [C, BSP config] | UCLAMP not built [M] | No |
| Timer tick when busy | 300 Hz [C, BSP Android config] | 1000 Hz [M] | 1000 Hz |
| Core sleep | 120 us in, 250 us out | Same | Yes [M] |
| Cluster sleep | 400 us in, 500 us out | Same | Yes [M], but only a light state, see gap 6 |
| Cluster SCU + L2 off | PMU has separate domains pd_scu_l, pd_scu_b [D] | Only in system suspend [C, TF-A] | Only in deep sleep |
| Thermal control | IPA (`power_allocator`), one budget for CPU and GPU | Built in [M] | `step_wise`, CPU and GPU apart [M] |
| Hardware over-temperature reset | Yes [D] | Yes | On, 95 C [M] |
| Memory speed tied to load | Yes, plus touch boost in the DMC driver [C, BSP] | Driver built, node disabled; needs other boot firmware, see the memory document | No, 800 MHz fixed [M] |
| AES / SHA | Crypto unit and ARMv8 instructions [D] | Both | Instructions; the crypto unit sleeps [M] |
| Random generator | Yes [C, BSP] | No driver for RK3399 | No |
| Watchdog | 3 [D] | WDT0 | Loaded, "inactive" [M] |
| M0 cores, mailbox | Own firmware possible [D] | TF-A uses only the PMU M0 [C]; no Linux side | Suspend |

### Why the clusters sit at 600 and 816 MHz

This is correct behaviour, not a fault.

- `scaling_min_freq` is 408 MHz on both clusters [M]. But 408 and 600 MHz (A53) and 408, 600 and 816 MHz (A72) share one voltage, 825 mV [M]. A lower clock at the same voltage does not make the work cheaper.
- The energy model marks such steps. The kernel log says: `cpu4: EM: OPP:600000 is inefficient`, `cpu4: EM: OPP:408000 is inefficient`, `cpu0: EM: OPP:408000 is inefficient` [M].
- `od_update()` in `cpufreq_ondemand.c` asks for a frequency with `CPUFREQ_RELATION_CE`; "E" means "skip inefficient steps" [C]. So 408 MHz got exactly 0 ms since boot on both clusters [M].
- schedutil uses the same rule. The low steps come back only when a thermal cap goes below them, as in the hot sessions before [M].

This agrees with the measurement that a cap at 408 MHz saves nothing in idle.

There is one twist. The rail never goes below 875 mV, so on this phone 816 MHz (A53) and 1008 MHz (A72) really use the same voltage as the steps under them. The model does not know this.

### Dynamic power from the kernel's own model

Computed from `dynamic-power-coefficient` x f x V^2, one fully busy core. It is a model, not a measurement [C].

| Core, MHz | mW at table voltage | mW at the 875 mV floor | mW per unit of speed (table) |
|---|---|---|---|
| A53 600 | 41 | 46 | 0.21 |
| A53 816 | 59 | 62 | 0.22 |
| A53 1008 | 86 | 86 | 0.26 |
| A72 816 | 242 | 272 | 0.43 |
| A72 1008 | 336 | 336 | 0.49 |
| A72 1416 | 649 | 649 | 0.67 |
| A72 1500 | 791 | 791 | 0.77 |

The same work costs about twice as much on an A72 as on an A53, and the last 84 MHz of the A72 cost 22 % more power for 6 % more speed.

### Idle, measured

20 s, screen off, phone quiet except for the ssh session that measured it [M]:

| CPU | In deepest state | Entries/s | Mean stay | Entries that were too short |
|---|---|---|---|---|
| 0 | 87 % | 68 | 13 ms | 40/s |
| 1 | 95 % | 31 | 30 ms | 15/s |
| 2 | 98 % | 19 | 51 ms | 4/s |
| 3 | 99 % | 12 | 85 ms | 4/s |
| 4 | 99 % | 31 | 32 ms | 6/s |
| 5 | 100 % | 32 | 32 ms | 6/s |

In a busier 20 s sample CPU0 entered cluster sleep 967 times a second and 951 of these ended too early (the state pays off only after 2 ms) [M]. Over a long record that included heavy work, the mean stay in cluster sleep on CPU0 was 1.4 ms, below break-even, against 7.8 ms on CPU4 [M]. Over 17 mostly quiet hours it was 14 ms on CPU0, and still 54 % of the entries were too short [M]. CPU0 is special because every device interrupt goes there [M].

Interrupts per second on the idle phone [M]: ARM timer 158, IRQ-work IPI 128, function-call IPI 98, Rockchip timer 83, I2C0 34, Wi-Fi SDIO 34, eMMC 12, timer broadcast IPI 12, ADC 9.6.

What they are:

- **IRQ work.** ondemand does not wake a sleeping core by itself; it runs when the scheduler is already active on that core [C]. But then it queues an IRQ work item and a kernel worker at each sample (`dbs_update_util_handler`, `dbs_irq_work`) [C], even if the frequency stays the same. The kernel workers of the "events" queue were at the top of the context switch list [M]. That most of the 128/s come from ondemand is [I]; experiment 1 proves or disproves it.
- **Rockchip timer.** The ARM timers stop when a core is powered off, so a wake-up from deep idle comes through this timer. Normal.
- **I2C0.** The regulators, the PMIC and its battery driver share this bus. The ADC interrupts come from polling the volume keys every 100 ms, also with the screen off.
- `rcu_preempt` had the most context switches of any single thread [M].

### Clocks of the fabric: CCI, NoC, GIC, PLLs

The cores sleep, but the wires between them, the memory and the devices keep running at full speed. With the screen off [M]:

| Clock | Rate | What it is |
|---|---|---|
| `aclk_cci_pre` | 594 MHz | CCI-500, the coherent link between both clusters, memory and the rest |
| `aclk_vio`, `aclk_hdcp` and their NoC parts | 400 MHz | display bus; `aclk_hdcp_noc` runs although its domain is off |
| `aclk_gic_pre` | 200 MHz | interrupt controller |
| `aclk_perihp` / `aclk_perilp0` / `hclk_perilp1` | 148.5 / 100 / 100 MHz | peripheral buses |
| CPLL, GPLL, PPLL | 800, 594, 676 MHz | sources of all of the above |

- After reset the CCI divider is 1, that is GPLL / 2, about 297 MHz [D, TRM `CRU_CLKSEL_CON5`, `aclk_cci_div_con`]. Here it runs undivided. Who raises it is not established [?].
- Our device tree and mainline's ask for 600 MHz [M][C]. Rockchip's `rk3399-vop-clk-set.dtsi` asks for 300 MHz in 4.4 and 600 MHz in 4.19 [C].
- **Trap:** these requests go to the clock `ACLK_CCI`, a plain gate without `CLK_SET_RATE_PARENT` in ALT, mainline and both Rockchip trees. The clock core then keeps the old rate and reports no error [C, `clk_calc_new_rates()`]. So a new number in the device tree alone changes nothing [I].
- `aclk_cci_pre` is on the list of critical clocks, so Linux never stops it [C]. The CCI-500 can gate its own clock when idle (`PMU_CCI500_CON`, bits 6 and 7) [D], but TF-A sets this only on the way into system suspend and takes it back on waking [C].
- Measured on 26 December 2026: kernel ppp1, which switches off the display domain, the GPU clock and more, draws about 0.1 W less with the screen dark (1.64 against 1.74 W) [M], see `patches/linux-6.18.29-ppp1`. The cost of each clock alone is not known [?]. It is part of the power without an owner, see [README.md](README.md).

## Driver

Everything Linux runs here is open. The code that switches cores off is BL31. Rockchip's own is closed, TF-A is open. This phone reports PSCI 1.1 and SMC Calling Convention 1.2 [M], and its flash holds Tow-Boot with TF-A 2.6 [M].

| Part | File | Differences between trees |
|---|---|---|
| cpufreq | `drivers/cpufreq/cpufreq-dt.c` | Rockchip has `rockchip-cpufreq.c`, `rockchip_opp_select.c`, `rockchip_pvtm.c` and `rockchip_system_monitor.c`: voltage by chip quality and temperature. **Rockchip's is the most complete.** megi 7.3 has the same CPU table as mainline |
| cpuidle | `cpuidle-psci.c`, governor `menu` | Same states and numbers in all trees |
| TF-A | `plat/rockchip/rk3399/drivers/pmu/pmu.c` | See gap 6 |
| Thermal | `rockchip_thermal.c` | RK3399 part equal. megi adds other chips. Rockchip adds trim and a panic dump. Rockchip's defaults are IPA, 70 C start, 85 C target, 1000 mW, poll every 20 ms |
| Trips on this phone | `rk3399-pinephone-pro.dts` | 65 and 68 C in mainline, megi and ALT; critical and hardware reset 95 C [M] |
| Crypto | `rk3288_crypto.c` | Works; AES, DES, SHA1, SHA256, MD5 |
| Random | - | Mainline `rockchip-rng.c` knows RK3568, RK3576 and RK3588 only. megi 7.3 carries `rockchip-rng-bsp.c` with `rockchip,cryptov1-rng`, the RK3399 type, but no RK3399 device tree node uses it |
| Watchdog | `dw_wdt.c` | **Mainline master is the most complete**: it stops the unit through its reset line in suspend, and the RK3399 node has that line. Stock 6.18 and the live device tree have neither [C][M]. megi 7.3 also silences a harmless message |
| eFuse | `rockchip-efuse.c` | Works. Leakage cells exist, no driver reads them |
| Power budget by zones | `drivers/soc/rockchip/dtpm.c` | Mainline has a ready RK3399 tree; `CONFIG_POWERCAP` is off here |

Android's user side: Rockchip's power HAL for RK3399 (`power_rk3399.c`) maps hints to whole governors. Performance sets `performance` for CPU and GPU, low power sets `powersave` for CPU and GPU. The memory part is there but switched off at build time, and the touch boost call is commented out [C]. Touch boost lives in the kernel: Rockchip's `rockchip_dmc.c` raises the memory clock for 500 ms after a touch [C].

## Gaps

1. **ondemand instead of schedutil; EAS off.** `sched_energy_aware` reads empty [M]. In 6.18 `sched_is_eas_possible()` refuses unless schedutil runs [C]. All inputs are ready: energy model, capacities 325 and 1024 [M]. postmarketOS ships schedutil for this phone [C, its config].
2. **Voltage floor of 875 mV.** All 20+ other RK3399 boards in the Rockchip and mainline trees that set these limits allow 600-750 mV; only the PinePhone Pro has 875 mV [C]. megi 7.3 has it too. The datasheet minimum is 800 mV and the table asks for 825 mV. The floor also stays while the cores sleep. The reason for it is not written anywhere I looked [?].
3. **No voltage by chip quality.** A good chip may run the A53 at 1008 MHz with 850 instead of 925 mV and the A72 at 1416 MHz with 975 instead of 1025 mV in Rockchip's table [C]. That table is for the ordinary RK3399; for the S part it is [?]. The choice there comes from the PVTM measurement. The eFuse leakage value is printed, but the RK3399 table has no rule that uses it [C].
4. **Thermal control in steps.** `step_wise`, 100 ms, two trips 3 C apart: 65 C caps only the A72, 68 C caps both clusters [M]. In hot use it caused 4.7 cap changes a second [M]. The GPU has its own trip at 75 C, so GPU heat slows the CPU first. `sustainable-power` is not set.
5. **Power profiles do nothing.** `powerprofilesctl` shows "PlatformDriver: placeholder" [M]. The "Power Saver" switch changes no CPU, GPU or memory setting.
6. **Cluster sleep is light.** In upstream TF-A `clst_pwr_domain_suspend()` only moves the cluster PLL to slow mode (24 MHz) when the last core goes off [C]. The PLL is not powered down, and the SCU and L2 stay powered. For the big cluster they are powered off only in system suspend [C]. A PLL uses 3 mW per GHz of its internal clock and relocks in at most 500 cycles of 24 MHz, 21 us [D]. The cost of the L2 and SCU is [?]. Checked in current upstream; the older build on the phone is assumed to be the same [I].
7. **No RCU batching.** `CONFIG_RCU_LAZY` is off [M]. Its purpose is to save idle power by delaying RCU work [C, Kconfig].
8. **No UI priority in the CPU policy.** `CONFIG_UCLAMP_TASK` is off [M]; postmarketOS has it on [C]. phoc and phosh may run on any core [M].
   The tick is 1000 Hz against 300 Hz in Rockchip's Android config [C]. It matters only while a core is busy, because idle cores stop it. It also sets the shortest ondemand sample, 2 ticks [C].
9. **Idle guesses on CPU0 are often wrong**, see the table. The `teo` governor is built in but not used [M].
10. **Hangs are covered only in part, and leave no trace.** The kernel already restarts at once after a panic, an oops, a 20 s soft lockup or a task blocked for 120 s (`panic=-1`, `softlockup_panic=1`, `hung_task_panic=1`) [M]. Not covered: a complete lockup, because the watchdog is "inactive" and there is no hard lockup detector [M]. The other side: a driver stuck for two minutes restarts the phone, and the reason is lost, because `ramoops` has no memory area [M].
11. **No skin temperature.** The thermal zones are CPU, GPU and a battery value fixed at 20 C [M]. Android limits by skin temperature.
12. **The fabric never slows down.** The CCI runs at 594 MHz with the screen off, twice its reset rate [M][D], see the table above. The cost is [?].
13. **Random generator and mailbox unused.** The kernel random pool was ready during boot anyway [M], so this has little practical weight.

## What it can be used for

- **Longer rest time**, together with memory scaling and Wi-Fi: fewer wake-ups and lower voltage.
- **Smooth UI**: a short minimum speed for phoc and phosh on touch, as on Android.
- **Steady speed in games and camera**: one budget for CPU and GPU instead of a saw-tooth.
- **A real battery saver**: cap the A72 at 1008 MHz. By the model it then costs 37 % less energy for the same work than at 1500 MHz.
- **Self-recovery** after a complete lockup (watchdog).
- **Disk encryption at CPU speed**: AES instructions are in all six cores. The separate crypto unit has no use here; it was suspended all the time [M].
- **M0 as a helper core** (sensors, wake-up logic). Possible by the manual, but TF-A uses the PMU core in suspend and for memory scaling, and the start registers are in the secure area [C], so Linux cannot start either core without changed firmware [I]. A research project, not a plan.

## Improvements

Items 1-5 need no new kernel.

### 1. schedutil, which turns on EAS

- To try: write `schedutil` to `scaling_governor` of `policy0` and `policy4`, then 2000 to `schedutil/rate_limit_us` of both.
- To keep: `cpufreq.default_governor=schedutil` on the kernel command line (the parameter exists in this kernel [M]) and `/etc/tmpfiles.d/cpufreq.conf`:
  ```
  w /sys/devices/system/cpu/cpufreq/policy0/schedutil/rate_limit_us - - - - 2000
  w /sys/devices/system/cpu/cpufreq/policy4/schedutil/rate_limit_us - - - - 2000
  ```
  The default limit is 1.5 x the transition time: 166 us for the A53 and 60 us for the A72 [C][M]. Each voltage change goes over I2C, so 2000 us, the same as ondemand now, is a safe start.
- Gain: a kernel worker only when the frequency must change, not at each sample [C], and light work on the A53, which is about half the energy per unit of work by the model. The effect in watts is unknown. In idle expect little, because the cores already sleep 87-100 %.
- Risk: low. The UI may start slower on an A53; item 7 fixes that.
- Test: experiment 1. No hands, no SD card.

### 2. Power allocator (IPA) with one CPU + GPU budget

- Change now: `echo power_allocator > /sys/class/thermal/thermal_zone0/policy` and a value in `sustainable_power`, start with 1500 mW. By the model all six cores at full speed are 1.9 W and the GPU at 600 MHz is 1.4 W, so 1500 mW already limits. Then in the device tree: `sustainable-power = <...>`, `polling-delay-passive = <20>` as Rockchip has, and the GPU added to the cooling maps of the CPU zone.
- Gain: even speed instead of jumps. It does not make the phone cooler by itself; the trips stay at 65 and 68 C.
- Risk: low; critical and hardware limits do not change. A wrong budget makes the phone slow or lets it stay longer near 68 C.
- Test: experiment 3. Hands: only to judge how warm the case feels.

### 3. Make the power profiles real

- Change: a small root service that listens to `ActiveProfile` of power-profiles-daemon. Power saver: `policy4/scaling_max_freq` 1008000 and GPU `max_freq` 400000000. Balanced: the old limits. The GPU file is `/sys/class/devfreq/ff9a0000.gpu/max_freq`; 400 MHz is its fastest step at the lowest voltage. Rockchip's power HAL uses the `powersave` governor instead, but its 408 MHz has the same voltage as 600 MHz and only makes work longer.
- Gain: up to 37 % less CPU energy for work on the A72, by the model. The rest of the phone stays awake longer for the same work, so the gain for the whole phone is smaller. No gain in idle.
- Risk: low; slower app start in the saver mode.
- Test: a fixed amount of work (hash the same large file ten times, or the same build) in both modes, compare the charge used and the time.

### 4. Try the teo idle governor

- Change: `echo teo > /sys/devices/system/cpu/cpuidle/current_governor`; to keep it, `cpuidle.governor=teo` on the kernel command line.
- Gain: unknown, probably small. Fewer wrong deep sleeps on CPU0.
- Risk: very low.
- Test: experiment 2.

### 5. Arm the watchdog

- Change: `/etc/systemd/system.conf.d/watchdog.conf` with `[Manager]` and `RuntimeWatchdogSec=60`.
- Gain: the phone restarts by itself after a complete lockup; other hangs already restart it. No energy gain; a few extra wake-ups a minute.
- Risk: medium. **Never combine it with `s2idle`.** The 6.18 driver only calls clock disable in suspend, and for this clock that does nothing (`SGRF_GATE` is a fixed factor) [C]. The counter runs on and resets the phone after about 21 s (2^31 ticks at 99 MHz) [I]. In `deep`, which is the setting now [M], open TF-A stops the clock itself (`secure_watchdog_gate()`) [C]. With Rockchip's BL31, as in the SD card test for memory scaling, this is not proven [?]: leave the watchdog off there. Without a reset line the unit also cannot be stopped once started [C].
- Better: take from mainline master the `resets = <&cru SRST_P_WDT0>;` line in `rk3399-base.dtsi` and the reset calls in `dw_wdt_suspend()` / `dw_wdt_resume()`. Then both sleep modes are safe. This needs a new kernel.
- Test: 20 cycles of deep sleep, some longer than a minute. A real lockup test needs a small test module that spins with interrupts off on all cores: a normal crash does not test the watchdog, because the kernel restarts by itself, and `/proc/sysrq-trigger` does not exist here [M]. Hands near the phone.

### 6. Remove the 875 mV floor

- Change in `rk3399-pinephone-pro.dts`: `regulator-min-microvolt = <825000>` for `vdd_cpu_l` and `vdd_cpu_b` (and `vdd_gpu`, tested apart). The operating table already asks for 825 mV and Rockchip uses it for these clocks.
- Gain: 11 % less dynamic power at the lowest steps (0.825^2 / 0.875^2), and less leakage all the time, also while idle. In watts [?]; the CPU share in idle is small.
- Risk: medium. Someone chose 875 mV for this board. If the S chip needs it, the result is random crashes or wrong results.
- Test: separate SD card. `stress-ng --verify` and `memtester` (both not installed now) for hours at 408-816 MHz, cold and warm, then suspend cycles, then idle power as A/B. One cluster at a time.

### 7. Kernel options: UCLAMP and RCU_LAZY

- Change: `CONFIG_UCLAMP_TASK=y`, `CONFIG_UCLAMP_TASK_GROUP=y`, `CONFIG_CPU_FREQ_DEFAULT_GOV_SCHEDUTIL=y`, `CONFIG_RCU_LAZY=y` with `rcu_nocbs=all` on the command line. As a separate step `CONFIG_HZ_300=y`, as in Rockchip's Android config. postmarketOS has the first four for this phone, but keeps 1000 Hz [C].
- Then set the minimum while the screen is on. phoc and phosh are not in one group: phoc is in the login session scope, phosh in `session.slice` of the user manager [M]. So use `uclampset -a -m VALUE -p PID` for each, or patch phoc to raise it on touch only.
- The value decides the core. The A53 has capacity 325 of 1024 [M]. Up to 325 keeps the task on an A53 at full speed; above that the scheduler prefers an A72 [C, `util_fits_cpu()`]. Start with 300. For background work `cpu.uclamp.max` = 30 (percent) in the user's `background.slice`.
- Gain: UI speed like the Android boost, background work kept on the A53, fewer RCU wake-ups. Sizes unknown.
- Risk: low to medium; a too high minimum wastes energy.
- Test: frame times of the swipe test and the idle counters. New kernel, best from a separate SD card first.

### 8. Voltage by chip quality

- Change: port `rockchip_pvtm.c` and the selection part of `rockchip_opp_select.c` from develop-4.19, with the L0-L3 and L0-L4 columns of `rk3399-opp.dtsi`. The choice needs the PVTM measurement; the leakage bytes alone do not select anything on the RK3399.
- Gain: on a good chip up to 16 % (A53 at 1008 MHz) and 10 % (A72 at 1416 MHz) less dynamic power. Zero on a poor chip.
- Risk: high: undervolting a part for which the table was not written.
- Test: as in item 6. Do it only after item 6 is stable.

### 9. Deeper cluster sleep in TF-A

- Change: in `clst_pwr_domain_suspend()` power the PLL down after slow mode, and wait for lock on the way up. Turning off SCU and L2 of the A72 (as `pmu_scu_b_pwrdn()` does in suspend) is a second, much harder step: the L2 must be flushed first, and TF-A's own comment says this takes about 4 ms [C]. The A72 cores stayed idle about 32 ms at a time in the quiet sample, so it could pay only for long idle periods [I].
- Gain: roughly 3 mW per GHz of PLL clock per cluster [D] for the first step. That is under 1 % of 2.3 W. The second step is [?].
- Risk: high; a fault means no boot. Needs new firmware, hands and a recovery card. Not worth it before memory scaling.

### 10. Keep the log of a crash

- Change: load the `ramoops` module with an address given as module options; the two files are in [memory-firmware-sleep.md](memory-firmware-sleep.md), item 7. The driver is already built as a module (`CONFIG_PSTORE_RAM=m`) [M]. No device tree change. A `ramoops` node under `reserved-memory` is the second choice, for a kernel with the driver built in.
- This keeps the log of a panic or an oops. For a silent hang the running copy of the console is needed, and that takes a new kernel with `CONFIG_PSTORE_CONSOLE=y` in both cases (off now [M]).
- Gain: the reason for a silent restart can be read from `/sys/fs/pstore` afterwards. This makes all risky tests above cheaper.
- Risk: low. Whether the memory survives a restart with this boot firmware is [?]; the address must not touch areas used by the boot firmware.
- Test: load a module that calls `panic()`, look in `/sys/fs/pstore` after the restart.

### 11. CCI at about 300 MHz

- Change: in `clk-rk3399.c` add `CLK_SET_RATE_PARENT` to the `ACLK_CCI` gate, and in the `&cru` node change its `assigned-clock-rates` entry from 600 to 300 MHz. Both are needed, see the trap above.
- Gain: unknown [?]. It would count all the time the phone is awake. Measure before keeping.
- Risk: medium. All CPU traffic to memory passes the CCI, so heavy work, camera and swipes may get slower.
- Test: `aclk_cci_pre` in `clk_summary` reads 297 MHz; idle current A-B-A; a memory benchmark; the swipe test; camera and film. New kernel and device tree in a second boot entry.

### Leave alone

- `scaling_min_freq` and caps at 408 MHz: no idle gain, slower.
- Trips 65 and 68 C: far under the 125 C limit of the chip [D], but they protect the hand and the battery.
- Random generator, crypto unit, mailbox: no user benefit.

## Experiments

Root is needed for 1-4. Restore the old value after each one. Stop other work on the phone, unplug it, screen off, let it settle 2 minutes. Read `current_now` every 5 s for 10 minutes for each setting, in the order A-B-A.

1. **Governor.** A = ondemand, B = schedutil with 2000 us. Record `/proc/interrupts` (IPI1, IPI5, arch_timer), context switches in `/proc/stat`, `/proc/sys/kernel/sched_energy_aware` (expected `1`), current.
2. **Idle governor.** A = menu, B = teo. Record `above` and `below` of every state in `/sys/devices/system/cpu/cpu*/cpuidle/`.
3. **Thermal governor.** 10 minutes of the same load on CPU and GPU. A = step_wise, B = power_allocator at 1000, 1500 and 2000 mW. Record temperature, both frequencies and `cooling_device*/stats/total_trans`.
4. **What the A72 pair costs in idle.** A = all cores, B = CPU4 and CPU5 offline. This gives the upper limit for any scheduler gain.
5. **Tick.** Two kernels that differ only in `CONFIG_HZ` (1000 and 300). Compare current during video playback and swipe frame times.

## Sources

- Kernel 6.18: [topology.c](https://raw.githubusercontent.com/gregkh/linux/v6.18/kernel/sched/topology.c), [energy_model.c](https://raw.githubusercontent.com/gregkh/linux/v6.18/kernel/power/energy_model.c), [cpufreq_governor.c](https://raw.githubusercontent.com/gregkh/linux/v6.18/drivers/cpufreq/cpufreq_governor.c), [cpufreq_ondemand.c](https://raw.githubusercontent.com/gregkh/linux/v6.18/drivers/cpufreq/cpufreq_ondemand.c), [cpufreq_schedutil.c](https://raw.githubusercontent.com/gregkh/linux/v6.18/kernel/sched/cpufreq_schedutil.c), [menu.c](https://raw.githubusercontent.com/gregkh/linux/v6.18/drivers/cpuidle/governors/menu.c), [RCU Kconfig](https://raw.githubusercontent.com/gregkh/linux/v6.18/kernel/rcu/Kconfig), [cpufreq.c](https://raw.githubusercontent.com/gregkh/linux/v6.18/drivers/cpufreq/cpufreq.c), [fair.c](https://raw.githubusercontent.com/gregkh/linux/v6.18/kernel/sched/fair.c), [gov_power_allocator.c](https://raw.githubusercontent.com/gregkh/linux/v6.18/drivers/thermal/gov_power_allocator.c), [dw_wdt.c](https://raw.githubusercontent.com/gregkh/linux/v6.18/drivers/watchdog/dw_wdt.c), [clk.c](https://raw.githubusercontent.com/torvalds/linux/v6.18/drivers/clk/clk.c)
- Mainline: [rk3399-s.dtsi](https://github.com/torvalds/linux/blob/master/arch/arm64/boot/dts/rockchip/rk3399-s.dtsi), [rk3399-base.dtsi](https://github.com/torvalds/linux/blob/master/arch/arm64/boot/dts/rockchip/rk3399-base.dtsi), [clk-rk3399.c](https://github.com/torvalds/linux/blob/master/drivers/clk/rockchip/clk-rk3399.c), [rk3399-pinephone-pro.dts](https://github.com/torvalds/linux/blob/master/arch/arm64/boot/dts/rockchip/rk3399-pinephone-pro.dts), [rockchip_thermal.c](https://github.com/torvalds/linux/blob/master/drivers/thermal/rockchip_thermal.c), [dtpm.c](https://github.com/torvalds/linux/blob/master/drivers/soc/rockchip/dtpm.c), [rockchip-rng.c](https://github.com/torvalds/linux/blob/master/drivers/char/hw_random/rockchip-rng.c), [dw_wdt.c](https://github.com/torvalds/linux/blob/master/drivers/watchdog/dw_wdt.c)
- Rockchip 4.19: [rk3399-opp.dtsi](https://github.com/rockchip-linux/kernel/blob/develop-4.19/arch/arm64/boot/dts/rockchip/rk3399-opp.dtsi), [rk3399-vop-clk-set.dtsi](https://github.com/rockchip-linux/kernel/blob/develop-4.19/arch/arm64/boot/dts/rockchip/rk3399-vop-clk-set.dtsi) ([the 4.4 one](https://github.com/rockchip-linux/kernel/blob/develop-4.4/arch/arm64/boot/dts/rockchip/rk3399-vop-clk-set.dtsi)), [rk3399.dtsi](https://github.com/rockchip-linux/kernel/blob/develop-4.19/arch/arm64/boot/dts/rockchip/rk3399.dtsi), [rockchip-cpufreq.c](https://github.com/rockchip-linux/kernel/blob/develop-4.19/drivers/cpufreq/rockchip-cpufreq.c), [rockchip_opp_select.c](https://github.com/rockchip-linux/kernel/blob/develop-4.19/drivers/soc/rockchip/rockchip_opp_select.c), [rockchip_pvtm.c](https://github.com/rockchip-linux/kernel/blob/develop-4.19/drivers/soc/rockchip/rockchip_pvtm.c), [rockchip_system_monitor.c](https://github.com/rockchip-linux/kernel/blob/develop-4.19/drivers/soc/rockchip/rockchip_system_monitor.c)
- Rockchip 4.4: [rockchip_dmc.c](https://github.com/rockchip-linux/kernel/blob/develop-4.4/drivers/devfreq/rockchip_dmc.c), [rockchip_defconfig](https://github.com/rockchip-linux/kernel/blob/develop-4.4/arch/arm64/configs/rockchip_defconfig)
- megi 7.3: [rockchip-rng-bsp.c](https://codeberg.org/megi/linux/src/branch/orange-pi-7.3/drivers/char/hw_random/rockchip-rng-bsp.c), [rk3399-pinephone-pro.dts](https://codeberg.org/megi/linux/src/branch/orange-pi-7.3/arch/arm64/boot/dts/rockchip/rk3399-pinephone-pro.dts)
- Android power HAL: [power_rk3399.c](https://raw.githubusercontent.com/TinkerBoard2-Android/hardware-rockchip-power/android10-rk3399/power_rk3399.c)
- TF-A: [pmu.c](https://github.com/ARM-software/arm-trusted-firmware/blob/master/plat/rockchip/rk3399/drivers/pmu/pmu.c); `m0_ctl.c` in the same directory, `../secure/secure.c`
- [RK3399 datasheet V1.8](https://www.rockchip.fr/RK3399%20datasheet%20V1.8.pdf), tables 3-1, 3-2, 3-5, 3-7, 4-1; RK3399 TRM V1.4 part 1, chapters 4-6, 8, 13, 15-17; PinePhone Pro schematic
- Power measurements by megi: [log 081](https://xnux.eu/log/081.html) (1.5 W idle, 1.25 W s2idle, 177 mW suspend, 6.7 W with all cores busy at full backlight)
- postmarketOS kernel configuration: `device/community/linux-pine64-pinephonepro` in [pmaports](https://gitlab.com/postmarketOS/pmaports)
