# Memory, boot firmware and deep sleep

The memory runs at a fixed 800 MHz, and the boot firmware on the phone cannot change that. With Rockchip's memory blobs the clock can fall to 328 MHz: about 0.5 W less when awake and idle, the largest single saving known for this phone.
Deep sleep already works at 40-70 mA, close to the 150-160 mW of the factory Android. Two sleep signals that the board has wired are not driven by any code we have, so some rails probably stay on for nothing.

Marks: [M] measured or read on the phone, [C] read in code, [D] datasheet, manual or schematic, [I] inference, [?] not established. "megi" is the author of the phone's kernel branch; his numbers come from a laboratory power supply on his own phone.

## What it is

| Part | Chip | Where | Rails |
|---|---|---|---|
| Memory | LPDDR4, 4 GB, one 366-ball package. Maker and part number [?] | RK3399S memory controller, two channels. Schematic sheets 5 and 12 [D] | `vcc_ddr` = RK818 BUCK3; `vcc_1v8` = BUCK4; the controller sits on `vdd_center` = BUCK2 [D][M]. `vdd_log` comes from a separate converter, always on, not adjustable: 0.945 V by its resistors (115k / 200k, 0.6 V reference), although the drawing says "0.9 V" [D][I]; not measured |
| Memory traffic monitor (DFI) | in the SoC, `ff630000.dfi` | driver is bound, clock on [M] | |
| Power controller (PMU) | in the SoC | runs the sleep sequence; clocked by 32 kHz from the RK818 in sleep [D] | PMU domain, always on |
| Boot flash | 16 MB SPI NOR. The schematic and the kernel say GigaDevice GD25LQ128E, but the ID 25 70 18 is not a GigaDevice ID, so the maker is not certain; see [storage.md](storage.md) | SPI1, GPIO1_A7, B0, B1, B2; sheet 11 [D][M] | `vcc_1v8` |
| Power chip | RK818-3 | I2C0 0x1c, interrupt GPIO1_C5, sleep input from GPIO1_A5; sheet 13 [D] | |
| Regulators for the big cores and GPU | SYR837, SYR838 | I2C0 0x40, 0x41; standby inputs (`VSEL`) on GPIO1_C1 and GPIO1_B6 [D] | on whenever `RK818_PWR_ON_H` is high |
| RE button (`SW1`, under the cover) | two analog switches, U4301 and U8905 | while it is pressed the clock of the SPI flash **and** of the eMMC is cut, so the boot ROM can only find the SD card. Sheets 11 and 14 [D] | |

**Boot order.** The boot ROM tries SPI flash, then eMMC, then SD card [D]. It loads TPL (memory setup), then SPL, then BL31 (secure firmware, stays resident) and U-Boot, then Linux.

**What this phone has.** U-Boot says 2022.07 [M]. The kernel log says PSCI 1.1 and SMC Calling Convention 1.2 [M]. This identifies the family of BL31:

| BL31 | PSCI | SMCCC |
|---|---|---|
| Rockchip blob v1.36, built on TF-A 1.3 [C, version string in the blob] | 1.0 | has no version call |
| open TF-A 2.3 to 2.9 | 1.1 | 1.2 |
| open TF-A 2.10 | 1.1 | 1.4 |
| open TF-A 2.11 and newer | 1.1 | 1.5 |

So the phone runs the **open** TF-A. A copy of its SPI flash shows Tow-Boot 2022.07 006 [variant: spi] with TF-A `v2.6(release)`; the eMMC and the card hold no loader [M].

The flash also holds the rest of an older install at 0x2d0000-0x3e0000: megi's U-Boot 2023.07 with Rockchip's BL31, byte for byte the public `rk3399_bl31_v1.36.elf` [M]. Its first stage was overwritten by Tow-Boot, so it never runs. A search of the flash for version strings therefore finds both: go by the PSCI and SMCCC versions the kernel prints.

Registers of the RK818 while awake: 0x25 = 03, 0x26 = c0, 0x4b = 00, 0x50 = 00, 0x53 = 00, and nothing in Linux owns GPIO1_A5 [M]. So `DEV_SLP` is not set, and the rails that Linux marks as off in sleep are most likely never switched off [I].

## What it can do

| Capability | By datasheet / Android | In our kernel | Used here now |
|---|---|---|---|
| Memory clock | up to 933 MHz with Rockchip's setup code; Android switches 400 / 800 MHz [C] | driver built in, five steps: 328, 416, 666, 856, 928 MHz [M] | fixed 800 MHz [M] |
| Center voltage follows the clock | 0.9 V up to 856 MHz, 0.925 V at 928 MHz [M, device tree] | yes, in the same driver | fixed 0.9 V [M] |
| Memory naps while idle (power-down, self-refresh, clock gating) | the controller can do it. Google's Chromebooks use it; Rockchip's own default timing file has all thresholds at 0, so off [C] | thresholds are in the device tree, set only by the same driver [M][C] | never switched on: open TF-A starts with them off and nobody asks [C] |
| Touch boost and video or camera floors for the memory clock | Rockchip 4.4 and 4.19 `rockchip_dmc.c`; on their LPDDR4 board: 400 MHz with the screen off or in 1080p video, 800 MHz for touch and camera [C] | no | no |
| Clock change inside the display's blanking time | Rockchip [C] | no | no |
| Counting memory traffic | yes | `perf` device `rockchip_ddr` [M] | never read |
| Deep sleep, memory in self-refresh | 150-160 mW on the factory Android (megi) | yes | yes, 40-70 mA, about 0.15-0.27 W [M][I] |
| Oscillator and PLLs off, center and peripheral domains off in sleep | yes [D] | open TF-A does all of it [C] | yes [I] |
| Power chip put to sleep by the SoC | `AP_PWROFF` on GPIO1_A5 [D]; Rockchip's config asks for it [C] | the pin setting exists, nobody uses it [M] | probably not, see gap 2 |
| Big-core and GPU regulators off in sleep | GPIO1_C1 and GPIO1_B6 high [C, Rockchip] | registers are prepared, the pins are never raised [C] | no [I, strong] |
| Wake from GPIO0 and GPIO1 | yes [D] | yes | power key, modem ring, RK818 with clock alarm, Type-C |
| Wake from GPIO2, 3, 4 | the datasheet promises only GPIO0 and 1. Rockchip's firmware prints the state of all five banks on waking [D] | | does not work from GPIO3 [M] |
| Crash log that survives a reset (ramoops) | on Android, 960 KB at 0x110000, half of it a running copy of the console [C] | module is built, no memory given; the running console copy (`CONFIG_PSTORE_CONSOLE`) is not built [M] | no |
| Hardware watchdog | yes | driver bound | inactive, systemd's timer is 0 [M] |

At 328 MHz the memory still moves about 5.2 GB/s in theory (two 32-bit channels). The panel needs 0.25 GB/s for one full layer at 60 Hz [I]. So the lowest step is enough for a still picture.

## Driver

**Memory scaling.** `rk3399_dmc.c` with `rockchip-dfi.c`, both open, both built into our kernel (`CONFIG_ARM_RK3399_DMC_DEVFREQ=y`, `CONFIG_DEVFREQ_EVENT_ROCKCHIP_DFI=y`) [M]. The kernel only decides. The change itself is made by BL31, asked through SMC 0x82000008.

| | Ours (megi 6.18 + ALT) | Mainline | megi 7.3 | Rockchip 4.4 / 4.19 |
|---|---|---|---|---|
| Driver | as mainline | reference | as mainline | `rockchip_dmc.c`, by far the fullest |
| Node in the device tree | ready, `disabled` | none for this phone | same as ours, same warning | enabled in the Android files |
| Policy | load, checked every 200 ms, up at 25 % | same | same | load, display bandwidth, touch, video, camera, reboot, suspend |

The BL31 side matters more:

- **Open TF-A** has clock-change code (`plat/rockchip/rk3399/drivers/dram/dfs.c`) with LPDDR4 branches, but its frequency table is 200, 300, 400, 528, 600, 666, 732, 800, 928 MHz [C]. megi found that it does not work on this phone: the system locks up at the first change. Do not enable the node with it.
- **Rockchip BL31 v1.36 and DDR setup v1.30** are closed, free to redistribute. Rockchip's licence forbids taking them apart. They work as a pair: the setup code trains the memory for several clocks and passes the result on (megi, log 083).

**Sleep.** The kernel calls PSCI, BL31 does the rest.

- Open TF-A: `sys_slp_config()` in `pmu.c` [C]. It can raise "suspend GPIOs" and switch off I/O banks, but only if the loader passes a list. U-Boot is built with `CONFIG_SPL_ATF_NO_PLATFORM_PARAM=y`, so it passes nothing [C].
- Rockchip BL31: takes its settings from the kernel driver `rockchip_pm_config.c` through SMC 0x82000003 [C]. Mainline, megi and ALT have no such driver, so the blob uses its own default. The default is not known [?].

Most complete: Rockchip's kernel together with Rockchip's BL31. Best deepest-sleep bits: open TF-A. The two are compared in gap 4.

**SPI flash.** `spi-nor`, open. No partitions are described. The block device `/dev/mtdblock0` is writable for the group `disk` [M].

## Gaps

1. **Memory clock fixed at 800 MHz.** [M] `sclk_ddrc` is 800 MHz with the screen off; only the GPU is in `/sys/class/devfreq`. Cause: the firmware, not the kernel. megi measured 1.5 W to 1.0 W awake with the screen off, and 1250 to 860 mW in light sleep. Deep sleep did not change.

2. **The power chip is probably never told to sleep.** Its sleep input is GPIO1_A5, which must be switched to the function `ap_pwroff` [D]; after reset it is a plain GPIO [D, TRM `PMUGRF_GPIO1A_IOMUX`].
   - Our live device tree defines the pin setting `ap-pwroff`, but no device refers to it [M]. megi 7.3 and mainline do not refer to it for this phone either [C].
   - Open TF-A turns on the request in the PMU (`PMU_POWER_OFF_REQ_CFG`) but never switches this pin [C]. Mainline U-Boot's `rk3399.c` does not either [C].
   - Google's RK3399 Chromebooks do it: "AP will auto-assert this when in S3" [C].
   - The RK818 side is not clear. The datasheet lists three "sleep enable conditions": pin high with register 0x50 bit 1 = 1, pin low with that bit = 0, and register 0x4b bit 1 (`DEV_SLP`) = 1. It does not say whether the third is required or is a way of its own, and its register table calls 0x50 bit 1 "reserved" [D]. Rockchip's RK818 guide says: configure over I2C, then raise the pin [D]. Neither Linux nor Rockchip's 4.4 driver touches these two bits on the RK818 [C].
   - If this is right, everything marked "off in suspend" on the RK818 stays on: small-core rail, center rail, touch, `vcc3v3_s3`. The same signal drives transistors Q4 and Q5, which cut `VCC0V9_S3` and `VCC1V8_S3` (used by the eMMC) [D, sheet 13].
   - Not proven. One root reading settles it, see Improvement 1.

3. **Big-core and GPU regulators stay on in sleep.** The kernel prepares them well: standby register "off" and `fcs,suspend-voltage-selector = <1>` [C][M]. But this takes effect only when `VSEL` goes high, and both pins are plain GPIOs with pull-down [M]. Rockchip's RK3399 + RK818 tablet tree gives exactly these two pins to its firmware (`rockchip,power-ctrl`, GPIO1 pins 17 and 14) [C]. TF-A gets no list, so nobody raises them [C]. The domains inside the SoC are off, so the loss is leakage. Size [?].

4. **GPIO3 cannot wake the phone.** One difference between the firmwares, by the PMU mode register:

   | Bit | Open TF-A [C] | Example in Rockchip's guide, 0x1466bf51 [D] |
   |---|---|---|
   | clamp VDD_LOGIC (2) | on | **off** |
   | oscillator off (3) | on | off, but the example did not ask for it (mode 0xde) |
   | PMU on 32 kHz (5) | on | off, same reason |
   | peripheral domain off (14) | on | off |
   | hardware self-refresh entry (16, 20) | on | off |

   The clamp may be what blocks GPIO2-4 [I]. Rockchip's default mode (0xfe) does ask for "oscillator off", so this example does not show which firmware sleeps deeper. megi saw no difference in sleep between the two.

5. **A few rails stay on that Rockchip's tablet switches off:** `vcca3v0_codec` and `vcca1v8_codec` [C]. The RK818's own cost is tiny: 28-52 uA per LDO, 250 uA for the 5 V boost [D]. Only what hangs on the rail counts.

6. **No trace after a hang.** No ramoops area, no console copy in the kernel config, no armed watchdog as shipped (one file arms it: `RuntimeWatchdogSec=30`, see `patches/linux-6.18.29-ppp1`), `pm_wakeup_irq` empty [M]. This makes every sleep or memory experiment harder to judge.

7. **Small.** U-Boot gives no random seed, so the kernel starts without address randomisation ("KASLR disabled due to lack of seed") [M].

8. **Nobody looks after priorities on the memory bus.** Every block of the SoC has a priority setting (QoS) in the memory network. The kernel and TF-A only save these values and restore them after a power domain or the whole chip has slept [C]; neither chooses them for the display or the GPU [C]. megi 7.3 raises only the camera's ISP ([cameras.md](cameras.md), item 6). At a fixed 800 MHz this does no visible harm. With memory scaling it can: a display that waits too long for data shows lines or flashes. Rockchip's `rockchip_dmc.c` therefore also changes the "read latency" of the memory scheduler by the number of active display layers, through the same firmware call as the clock [C]. In the trees read only RK3399Pro boards give it a table [C].

**Why 40-70 mA, then?** At 3.8 V this is 0.15-0.27 W. megi: 177 mW with this chip, 260 mW with a plain RK3399, 400 mW on the early sample in 2021 (after he cut off the touch panel in sleep), Android 150-160 mW. So we are at megi's level, and the distance to Android is 20-30 mW at best guess [I]. The measurement here is too coarse to say more. Without an exact split: memory in self-refresh, the always-on logic rail, converters, leakage of the rails in gaps 2 and 3. The modem was off in our numbers. megi: a healthy sleeping modem adds little, with ADB left on 50 mW.

## What it can be used for

- **Cooler and longer life awake.** 0.5 W is about a fifth of the 2.3 W taken with the screen off, and about 16 % of 3.2 W with the screen on, if the saving is the same there [I].
- **A phone that answers fast.** Memory at 328 MHz in rest, at 856-928 MHz the moment something moves. 928 is above today's 800.
- **Seeing what really loads the phone.** `rockchip_ddr` shows MB/s of memory traffic: compare compositor versions, wallpaper layers, zram, camera.
- **Trying firmware without risk.** SD card plus the RE button. Nothing on the phone changes.
- **Double tap to wake,** if the Rockchip firmware proves to wake from GPIO3.
- **SPI flash with two boot loaders** and a menu on the power key (megi's rk2aw).

## Improvements

Ordered by worth.

### 1. Find out what we have (root, read only, 2 minutes)

```
# which loader, and where
for d in /dev/mtd0ro /dev/mmcblk2; do echo "== $d"; dd if=$d bs=1M count=16 2>/dev/null |
  strings -n 6 | grep -aE 'U-Boot (SPL|TPL|20)|Tow-Boot|rk2aw|DDR Version|v[0-9.]+\((release|debug)\)' | sort -u | head -20; done
# pin mux: register 0x10, bits 11:10. 01 = ap_pwroff, 00 = plain GPIO (gap 2 is real)
ls /sys/kernel/debug/regmap | grep -i ff320000
grep -E '^0*10:' /sys/kernel/debug/regmap/*ff320000*/registers
# RK818: 25,26,53 = off in sleep; 4b bit1 = DEV_SLP; 50 bit1 = pin polarity
grep -E '^(25|26|4b|50|53):' /sys/kernel/debug/regmap/0-001c/registers
# GPU and big-core regulators: 00 active, 01 standby; bit 7 = on
grep -E '^0*(0|1):' /sys/kernel/debug/regmap/0-004[01]/registers
```
Registers 25 and 26 and the regulators' register 01 are written at the first sleep, so read them after one. If the first command prints `DDR Version`, Rockchip's setup is already there. Risk: none. Needs: nothing.

### 2. Memory scaling, tried from an SD card

**Nothing has to be built.** megi publishes the pair ready made: [ppp.tar.gz](https://xff.cz/kernels/bootloaders-2024.04/ppp.tar.gz), folder `ppp/rkbin`. Checked here [C]:

- its config has `CONFIG_ROCKCHIP_EXTERNAL_TPL=y`, the only difference from the open variant. It reads `extlinux.conf` and EFI loaders, and keeps no settings in the SPI flash;
- it contains BL31 v1.36 and the 933 MHz DDR setup v1.30;
- its U-Boot contains the path `/memory-controller` and the text "Unable to enable DMC err=", which the open variant lacks. So it enables the node by itself [I, strong]. Our tree has the node at exactly this path [M]. **So neither the kernel nor the DTB on the phone should need a change**, and the node stays off with the old loader. Step 5 proves it.

Steps:

1. Back up the phone. Take a **separate** SD card, 1 GB is enough. Everything on it is lost.
2. On a computer (`sdX` is the test card, check twice):
   ```
   dd if=ppp/rkbin/idbloader.img of=/dev/sdX seek=64    conv=fsync
   dd if=ppp/rkbin/u-boot.itb    of=/dev/sdX seek=16384 conv=fsync
   ```
   No partitions are needed when the system stays on the eMMC.
3. Phone off, card in, hold RE, press power. **Release RE as soon as the LED or the screen reacts**: while it is held the eMMC is cut off too. Memory setup takes about 3 s longer than usual.
4. In U-Boot's menu choose the system on the eMMC. How the phone's system is started now (`extlinux.conf` or another way) was not readable without root [?]; check `/boot` first.
5. Check:
   ```
   journalctl -kb | grep -E 'psci|SMC Calling'   # PSCI 1.0 now
   ls /sys/class/devfreq                         # a second device beside the GPU
   cat /sys/class/devfreq/memory-controller/{available_frequencies,cur_freq,trans_stat}
   ```
6. Way back: power off, remove the card.

Test: ten boots; a night with changes between all steps; 20 deep sleeps by `rtcwake`; camera, video, USB; watch for a flicker at a change, because our driver does not wait for the display's blanking. Then power, screen off and on, against the old loader, one directly after the other.

- Expected gain: 0.5 W awake [megi, measured on his phone; not on ours].
- Risk: a lock-up, with loss of unsaved data. The phone's own loader is untouched. Slower boot. Two closed blobs in the boot path.
- Needs: hands, separate SD card.

**To build it instead** (newer U-Boot):
```
git clone --depth 1 https://github.com/rockchip-linux/rkbin
git clone https://source.denx.de/u-boot/u-boot.git && cd u-boot
export BL31=../rkbin/bin/rk33/rk3399_bl31_v1.36.elf
export ROCKCHIP_TPL=../rkbin/bin/rk33/rk3399_ddr_933MHz_v1.30.bin
make pinephone-pro-rk3399_defconfig
./scripts/config -e ROCKCHIP_EXTERNAL_TPL -d ENV_IS_IN_SPI_FLASH -e ENV_IS_NOWHERE && make olddefconfig
grep -E 'ROCKCHIP_EXTERNAL_TPL|ENV_IS_IN_SPI' .config   # =y, and not set
make CROSS_COMPILE=aarch64-linux-gnu- -j8
dd if=u-boot-rockchip.bin of=/dev/sdX seek=64 conv=fsync
```
The second change matters: the stock config keeps U-Boot's settings in the phone's SPI flash at 0x3F8000, so a `saveenv` would write into the installed loader's chip [C]. Mainline U-Boot does not enable the memory node. Then a **second** DTB with `&dmc { status = "okay"; }` and its own boot entry is needed, never the default one. This build was not run here.

### 3. Policy for the memory clock (after 2)

The load is checked only every 200 ms, too slow for a finger. All needed policies are built in [M]. Start with them, in `/sys/class/devfreq/memory-controller/` (`governor`, `min_freq` in Hz):

- screen off: `powersave` (328 MHz);
- screen on: `simple_ondemand` with `min_freq` 416 or 666 MHz, chosen by counting late frames;
- camera and external display: `min_freq` 856 MHz.

If the picture flickers at low clocks, first raise `min_freq`; only then try a higher bus priority for the display controller (gap 8), because every priority given to one block is taken from the others. Later port Rockchip's touch boost, display floor and read latency setting from `rockchip_dmc.c`. Gain: keeps most of the 0.5 W without slow frames [I]. Risk: low. Needs: nothing more.

### 4. Tell the regulators to sleep

Do it only if step 1 shows gaps 2 and 3 to be real. Two ways:

**a. With Rockchip's BL31 (step 2): a small kernel module.** Port `rockchip_pm_config.c`. It only makes SMC calls to 0x82000003 [C]:

| Call | Value | Meaning |
|---|---|---|
| 1 | 0xfe | all sleep options including `AP_PWROFF`, as in Rockchip's default |
| 2 | 0x04 | wake by GPIO |
| 4, index 0 | 49 | GPIO1_C1, big-core regulator |
| 4, index 1 | 46 | GPIO1_B6, GPU regulator |
| 4, index 2 | 0xffff | end of list |

Do not make call 3 (PWM regulators): this phone has none, unlike the tablet [M]. The module must first check `SIP_ATF_VERSION` (0x82000001) and do nothing on the open TF-A, which answers -1 to unknown calls [C].

**b. With the open TF-A: a patched build on the SD card.** In `plat/rockchip/common/params_setup.c` fill `suspend_gpio[]` with 49 and 46, polarity high, and set `suspend_gpio_cnt = 2`. In the kernel's tree add `<&ap_pwroff>` to the `pinctrl-0` of the RK818, as the NanoPi 4 does. Build:
`make CROSS_COMPILE=aarch64-linux-gnu- M0_CROSS_COMPILE=arm-none-eabi- PLAT=rk3399 bl31`, then U-Boot with `BL31=build/rk3399/release/bl31/bl31.elf`.

Order: first the two regulators, measure, then `AP_PWROFF`. The second cuts the center rail and the eMMC's supply, so a mistake means no waking. Look at registers 25, 26 and 53 first: memory (BUCK3), `vcc_1v8` (BUCK4) and `rk818_pwr_on` (LDO4) must not be marked off.

**Do not write `DEV_SLP` (0x4b bit 1) on a running phone to try it.** With the pin low and 0x50 bit 1 = 0 the datasheet's conditions may be met at once, and the chip would cut the center rail under the running system [I].

- Expected gain: unknown; not more than some 10-30 mW [I]. On the 11.4 Wh battery, 177 to 150 mW would be about 76 h of standby instead of 64 h [I].
- Risk: the phone does not wake; hold the power key for more than 6 s.
- Test: `rtcwake` 60 s twenty times, then 8 h asleep before and after, with the gauge offset noted.
- Needs: separate SD card and hands; for (a) also a kernel module.

### 5. Does Rockchip's firmware wake from the touch panel?

During step 2, repeat the wake test: touch controller in gesture mode, `rtcwake` alarm 40 s ahead, deep sleep, tap twice before the alarm. Its example mode has the VDD_LOGIC clamp off, and it reports GPIO3 on waking. If it works, double tap from deep sleep needs no wire. If not, try step 4b with `PMU_INPUT_CLAMP_EN` removed from `sys_slp_config()`. Gain: comfort. Risk: as in 4. Needs: SD card, hands.

### 6. Measure memory traffic (now, root)

`perf stat -a -e rockchip_ddr/read-bytes/,rockchip_ddr/write-bytes/ -- sleep 10` for: screen off, still home screen, scrolling, video, camera. `perf` is installed [M]. It shows which work forces a high clock. Risk: none.

### 7. Keep a trace of crashes

- `/etc/modules-load.d/ramoops.conf`: `ramoops`
- `/etc/modprobe.d/ramoops.conf`: `options ramoops mem_address=0x110000 mem_size=0xf0000 record_size=0x20000 console_size=0x40000`

Try this way first: no device tree change is needed. This is Android's place. It lies below the 2 MB where Linux memory begins [M] and above the first 1 MB that TF-A keeps for itself [C, `bl31_param.h` v2.6], so it costs no memory.

**With today's kernel this records only a panic or an oops.** A silent hang, the likely fault in memory experiments, leaves nothing. For that the kernel needs `CONFIG_PSTORE_CONSOLE=y`, a rebuild; `console_size` above has an effect only then [C].

The boot loader may use this area too [?]. Whether the content survives depends on the loader, which sets up the memory again [?]. Test: load a small module that calls `panic()`, then look in `/sys/fs/pstore` after the restart. (`echo c > /proc/sysrq-trigger` is not possible: `CONFIG_MAGIC_SYSRQ` is off and the file does not exist here [M].) The test crashes the phone, so back up first.

**Watchdog.** `RuntimeWatchdogSec=60` in systemd catches a complete lockup, but only with the open TF-A and only with `deep` sleep: the 6.18 driver's suspend function does no more than call clock disable, which does not stop this counter [C]; open TF-A stops it itself. Whether Rockchip's BL31 does so is not known [?]. **So keep the watchdog off in the SD card test of item 2**, and never combine it with `s2idle`. Details: [cpu-idle-thermal.md](cpu-idle-thermal.md), item 5.

### 8. Fallback without blobs: a lower fixed clock

U-Boot's own memory setup trains at 400 MHz and then switches to 800 as its last step: `set_rate_index(dram, params, 1)` in `sdram_rk3399.c` [C]. Without this step the memory would stay at 400 MHz with fully open firmware. Expected: a good part of the 0.5 W [I]. The price is half the bandwidth all the time, so a slower interface under load. Untested: deep sleep in TF-A assumes the boot clock is the highest one. Needs: SD card. Worth trying only if the blobs are not wanted.

### 9. Fallback without blobs: memory naps at 800 MHz

The open TF-A also has the call "set idle power-down" (SMC 0x82000008, function 8), separate from changing the clock [C]. A module could set it. By the code the setting takes effect only after the next deep sleep, because this path does not restart automatic low power itself [C]. Gain unknown, lock-up possible. Our own tree and the Chromebooks turn power-down and self-refresh off at 800 MHz and above; Rockchip's default has them off at every clock [C]. A research item for the SD card.

### 10. Small and safe

- A udev rule: `KERNEL=="mtdblock0", MODE="0400"`, so that no tool of the group `disk` can write over the boot loader.
- Codec rails off in sleep, as on Rockchip's tablet. Not before headset and call behaviour is known. Gain likely under 1 mA [I].

**Do not:** enable the memory node in the installed device tree; erase or write the SPI flash before the SD card has run well for days; use megi's `spinor-flash-initial-setup.sh` for a test, because it erases the whole flash.

## Sources

Measurements and builds by megi: [047 first power figures](https://xnux.eu/log/047.html), [048 open TF-A](https://xnux.eu/log/048.html), [081 laboratory measurements](https://xnux.eu/log/081.html), [083 memory scaling](https://xnux.eu/log/083.html), [091 U-Boot builds](https://xnux.eu/log/091.html), [098 build 2024.04](https://xnux.eu/log/098.html), [rk2aw](https://xnux.eu/rk2aw/).

Firmware: [TF-A pmu.c](https://github.com/ARM-software/arm-trusted-firmware/blob/master/plat/rockchip/rk3399/drivers/pmu/pmu.c), [params_setup.c](https://github.com/ARM-software/arm-trusted-firmware/blob/master/plat/rockchip/common/params_setup.c), [dfs.c](https://github.com/ARM-software/arm-trusted-firmware/blob/master/plat/rockchip/rk3399/drivers/dram/dfs.c), [rkbin](https://github.com/rockchip-linux/rkbin/tree/master/bin/rk33), [U-Boot for Rockchip](https://github.com/u-boot/u-boot/blob/master/doc/board/rockchip/rockchip.rst), [phone defconfig](https://github.com/u-boot/u-boot/blob/master/configs/pinephone-pro-rk3399_defconfig), [sdram_rk3399.c](https://github.com/u-boot/u-boot/blob/master/drivers/ram/rockchip/sdram_rk3399.c), [Tow-Boot for the phone](https://github.com/Tow-Boot/Tow-Boot/blob/development/boards/pine64-pinephonePro/INSTALLING.md).

Kernel: [rk3399_dmc.c](https://github.com/torvalds/linux/blob/master/drivers/devfreq/rk3399_dmc.c), [rockchip-dfi.c](https://github.com/torvalds/linux/blob/master/drivers/devfreq/event/rockchip-dfi.c), [fan53555.c](https://github.com/torvalds/linux/blob/master/drivers/regulator/fan53555.c), [rk3399-gru.dtsi](https://github.com/torvalds/linux/blob/master/arch/arm64/boot/dts/rockchip/rk3399-gru.dtsi), [Rockchip's LPDDR4 board](https://github.com/rockchip-linux/kernel/blob/develop-4.4/arch/arm64/boot/dts/rockchip/rk3399-evb-rev3-android-lp4.dts), [Rockchip's default memory timing](https://github.com/rockchip-linux/kernel/blob/develop-4.4/arch/arm64/boot/dts/rockchip/rk3399-dram-default-timing.dtsi), [Rockchip rockchip_dmc.c](https://github.com/rockchip-linux/kernel/blob/develop-4.19/drivers/devfreq/rockchip_dmc.c), [rockchip_pm_config.c](https://github.com/rockchip-linux/kernel/blob/develop-4.4/drivers/soc/rockchip/rockchip_pm_config.c), [tablet with RK3399 and RK818](https://github.com/rockchip-linux/kernel/blob/develop-4.4/arch/arm64/boot/dts/rockchip/rk3399-mid-818-android.dts), [megi's tree for the phone](https://codeberg.org/megi/linux/src/branch/orange-pi-7.3/arch/arm64/boot/dts/rockchip/rk3399-pinephone-pro.dts).

Datasheets and guides: [phone schematic](https://files.pine64.org/doc/PinePhonePro/PinephonePro-Schematic-V1.0-20211127.pdf), [RK3399 datasheet](https://rockchips.net/wp-content/uploads/2025/03/Rockchip-RK3399-Datasheet-V2.1-20200323.pdf), [RK818 datasheet 1.1](https://atta.szlcsc.com/upload/public/pdf/source/20240425/B8BA9A15B62B7A1B1C63517F25B83C7E.pdf), [RK818 guide](https://yvcherl.github.io/newpdf/Common/PMIC/Rockchip_RK818_Developer_Guide_CN.pdf), [RK3399 sleep guide](https://github.com/mfkiwl/rk-open-docs/blob/master/TRUST/Rockchip_RK3399_Developer_Guide_System_Suspend_CN.md), RK3399 TRM part 1 V1.4 (registers `PMU_PWRMODE_CON`, `PMUGRF_GPIO1A_IOMUX`).
