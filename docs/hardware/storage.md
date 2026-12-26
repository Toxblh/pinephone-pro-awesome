# Storage: eMMC, microSD, SPI NOR, swap

The eMMC works well and its controller really does go to sleep when idle: the 200 mW runtime-suspend patch is in our kernel and is active [C][M].
What is left: the controller stays awake 2 s after every access, HS400 is not enabled although it is wired, TRIM is off, and writes are not batched.

Marks: [M] measured or read on the phone, [C] read in code, [D] datasheet, manual or schematic, [I] inference, [?] not established.

## What it is

| Part | Chip | Wiring | Rails | Schematic |
|---|---|---|---|---|
| eMMC, 115 GiB | manufacturer ID 0xd6, OEM 0x03, name `A3A562`, eMMC 5.1 (`rev` 0x8) [M]. This is Longsys FORESEE FEMDNN128G-A3A56 [I, see below] | SDHCI 5.1 (Arasan) at `fe330000`, 8 bit, own PHY in the GRF; clock 200 MHz [M] | VCC from VCC3V3_S3 (RK818 LDO8), VCCQ from VCC1V8_S3 [D] | sheet 14; SoC side on sheet 6 |
| microSD slot | tested with an SDXC card [M] | DesignWare MMC at `fe320000`, 4 bit, card detect GPIO0_A7 [D][M] | card VDD from VCC3V3_SYS through a 0 ohm resistor (R6122); I/O from VCCIO_SD (RK818 LDO9, 1.8-3.3 V) [D] | sheet 15; power on sheet 13 |
| SPI NOR, 16 MB | ID 25 70 18; the kernel names it `gd25lq128e` [M], but this is not a GigaDevice ID, see below | SPI1 at `ff1d0000`, chip select 0 [D][M] | VCC_1V8 [D] | sheet 11 |

How the eMMC part was identified: a datasheet of the sister series C9A61 gives manufacturer ID D6h, OEM ID 03h, and builds the product name from the part suffix plus a digit; the 128 GB part is `C9A612` [D]. By the same rule `A3A562` is suffix A3A56, 128 GB [I].

The SPI NOR's maker is not certain. The schematic names GD25LQ128E [D], and megi's kernel table gives that name to ID 25 70 18 [C]. But the GigaDevice datasheet says the chip answers C8 60 18 [D], and U-Boot lists 25 70 18 as `sk25lp128` from Silicon Kaiser [C]. So the fitted chip is probably a compatible part from another maker [I]. It works the same way for us.

Things to know from the schematic (sheet 14) [D]:

- The data strobe pin is wired: `EMMC_STRB` goes to eMMC ball R5 (RCLK). HS400 is electrically possible.
- The eMMC clock passes through an analog switch, U8905 (SGM3157). The hidden button SW1 opens it to disable the eMMC. A bypass resistor (R23062) is not fitted. Its datasheet gives 6 ohm typical at 4.5 V and a -3 dB bandwidth of 300 MHz [D]. A 200 MHz clock passes, but its edges get slower [I].
- The SPI NOR clock has the same kind of switch, on the same button line.
- The factory schematic names another eMMC (KLM8G1GEAC); the fitted chip depends on the batch.

## What it can do

### eMMC

| Capability | By datasheet / Android | In our kernel | Used here now |
|---|---|---|---|
| Bus mode | SoC: HS400, HS200, DDR50 [D, RK3399Pro datasheet]. Sister eMMC: HS400 at 1.8 V, up to 320 MB/s read and 300 MB/s write [D]. Rockchip's Android boards: HS400 [C] | driver supports HS400 [C] | HS200, 200 MHz, 8 bit [M]; ceiling 200 MB/s |
| Enhanced strobe (HS400 without tuning) | sister eMMC: `STROBE_SUPPORT` = 1 [D]; on in Rockchip's boards [C] | supported, `sdhci_arasan_hs400_enhanced_strobe()` [C] | no, not in the device tree [C] |
| Command queue (CQE) | sister eMMC: depth 32 [D]; host CQHCI 5.10 [M]. **Rockchip switches it off on every RK3399** (`disable-cqe` in 4.19, no support in 4.4) [C] | supported | on [M]. Direct commands in the queue are off (`disable-cqe-dcmd`), as on all RK3399 [C] |
| Write cache | supported [D] | supported | on, with FUA [M] |
| Controller runtime suspend | not in Rockchip 4.4 or 4.19, not in mainline [C] | present (megi's tree) [C] | on: 91.6 % of 16.5 h suspended [M] |
| Power domain `pd_emmc` | can be switched off [D, TRM] | supported [C] | expected off while suspended [I]; both readings caught it on, because taking them wrote to the eMMC |
| Card automatic standby | 50 uA + 500 uA, about 1 mW [D, sister part] | done by the card itself | yes [I] |
| Card sleep (CMD5) | 0 + 500 uA [D, sister part] | in system suspend [C] | in deep sleep [C]. The device tree asks for VCC (`vcc3v3_s3`) to be off in suspend [M], but the RK818 is probably never told to sleep, so this is probably not applied [I]; see [memory-firmware-sleep.md](memory-firmware-sleep.md), gap 2 |
| Power-off notification | supported [D] | at shutdown only [C] | yes, correct for this board |
| TRIM / discard | supported [D] | supported | **never**: `fstrim.timer` is disabled, no `discard` mount option, 0 discards since boot [M] |
| Health report | life time 0x01 (0-10 % used), pre-EOL 0x01 (normal) [M] | shown in sysfs | - |

### microSD

| Capability | By datasheet / Android | In our kernel | Used here now |
|---|---|---|---|
| Bus mode | SoC: SD 3.0 [D]. Rockchip's tablet board has SDR104 present but commented out [C] | driver supports SDR104 (the Wi-Fi chip uses it on the other port) [M] | high speed, 50 MHz, 3.3 V [M]; ceiling 25 MB/s |
| Switch I/O to 1.8 V | LDO9 can do 1.8-3.3 V [D] | regulator range 1.8-3.3 V [C] | not used |
| Cut the card's power | not possible: VDD hangs on VCC3V3_SYS [D] | - | - |
| Runtime suspend | - | yes, 50 ms delay [C] | suspended 99.99 % of the time, domain `sd` off [M] |

### SPI NOR

| Capability | By datasheet | In our kernel | Used here now |
|---|---|---|---|
| Read speed | dual and quad I/O, 133 MHz [D, GD25LQ128E] | single line, `fast-read`, 50 MHz [C] | detected as `mtd0` [M]; nothing reads it at run time |
| Standby / deep power-down | 35 uA / 1 uA typical [D, GD25LQ128E] | standby | about 0.06 mW; nothing to gain |

### Swap

| Capability | Android | In our kernel | Used here now |
|---|---|---|---|
| Compressed swap in RAM | zram is standard | module, **only lzo-rle and lzo**; lz4 and zstd are switched off [M] | 2 GB zram, priority 100, from `zram-swap.service`; a 4 GB file on the eMMC behind it [M] |
| Swap read-ahead | 0 with zram | adjustable | `page-cluster` = 3 [M]. Ordinary zram page-ins skip read-ahead anyway (`do_swap_page()`, `SWP_SYNCHRONOUS_IO`) [C], so this acts mainly on the eMMC swap file |
| Write idle zram pages to flash | possible | built in (`CONFIG_ZRAM_WRITEBACK`) [M] | not set up; it needs a free partition and adds eMMC writes |
| Multi-generation LRU | on | built in | on, `min_ttl_ms` = 0 [M] |

## Driver

All parts are open. No firmware file is loaded by the host. The eMMC has its own closed internal firmware.

| Tree | eMMC host `sdhci-of-arasan.c` | HS400 | CQE | Runtime suspend |
|---|---|---|---|---|
| ours (ALT 6.18.29, based on megi 6.18) | mainline + megi's patch | in the driver, not in the device tree | yes | **yes, 2 s delay** |
| megi 7.3 | the same patch | not in the device tree | yes | yes, 2 s |
| mainline | base | on many RK3399 boards, not on this one | yes | no |
| Rockchip 4.19 | older | on its boards, with enhanced strobe | in the driver, but switched off for RK3399 in `rk3399.dtsi` | no |
| Rockchip 4.4 | older | on its boards, with enhanced strobe | no | no |

Conclusion [C]: megi's tree, and so ours, is the most complete for power. Rockchip's trees are ahead only in the device tree (HS400 with enhanced strobe). They also avoid the queue engine; the reason is not given in the tree [?].

Differences worth knowing:

- **The runtime suspend in megi's tree** (`sdhci_arasan_runtime_suspend()`; by his log, another developer used it on a Pinebook Pro first): stops the queue engine, masks interrupts, asks for re-tuning, gates both clocks. The bus clock `aclk_emmc` still runs at 198 MHz, because its branch `aclk_emmc_noc` is on the "critical" list, in Rockchip's kernels too (`clk-rk3399.c`) [C]; the cost is not known [?]. The function does **not** power off the eMMC PHY, while system suspend in the same file (`sdhci_arasan_suspend()`) does [C].
- **megi's `mmc.c`** adds two 20 ms pauses during card setup [C]. They cost 40 ms at boot and at every resume from deep sleep [I].
- **Strobe pull-down.** Rockchip 4.4 always enables the internal pull-down on the strobe line. Mainline disables it unless the device tree has `rockchip,enable-strobe-pulldown` (`phy-rockchip-emmc.c`) [C]. Without it several RK3399 boards had I/O errors in HS400 (mailing list, see Sources).
- **SPI NOR**: megi adds the ID 25 70 18 (`gigadevice.c`) [C], and the phone recognises it by name [M].
- **microSD**: megi adds a shutdown hook that turns the card's I/O supply on (`dw_mci_rockchip_shutdown()`) [C]. The likely purpose is to let the boot ROM read the card after a reboot [I].

### Is the eMMC really asleep? Yes

- The runtime-suspend functions are in megi's 6.18 source [C], and the phone shows `autosuspend_delay_ms` = 2000 for `fe330000.mmc`, the value set only by this patch [M].
- Over 16.5 h the controller was active 4,984 s and suspended 54,545 s: 91.6 % asleep [M].
- "Domain emmc on, mmc2 at 200 MHz" in a reading is not a contradiction. The clock in debugfs `ios` is the last setting, not the present state. The domain and clock tables were read within 2 s of the reading's own disk writes [I].
- megi's log 048 gives about 200 mW for this patch on this phone (his measurement). **This gain is already in our 2.3 W; it cannot be won again.**

### The "running CQE recovery" line

It appeared twice in the whole journal (about 20 boots), on two different days, with no I/O error and no `cqhci: timeout` line [M]. The code prints it when the queue engine reports a failed task; the queue is cleared and the request is sent again [C, `mmc_cqe_recovery()`]. With no timeout message, a transfer (CRC) error on the bus is the likely cause [I]. The exact cause is not established [?]. It is harmless at this rate. If the cause is the bus, the signal margin at 200 MHz is not unlimited, which matters for HS400 [I].

If the line becomes frequent, or data errors appear, the known fallback is Rockchip's own setting: `disable-cqe;` in `&sdhci`. Our driver has no code for that property (it reads only `disable-cqe-dcmd`) [C], so it needs a small kernel change as well. Not needed today.

## Gaps

1. **The controller idles awake for 2 s after each access.** From boot to the reading, the disk was busy 51 s, but the controller was awake 5,069 s: 99 % of the awake time is the waiting tail [M]. A later reading, after more use, gave 98 s and 5,418 s: 98 % [M]. In a 45 s window with light use it was awake 28 s for 3.5 s of work [M].
2. **HS400 is off.** The strobe is wired [D], and Rockchip lists FEMDNN128G-A3A56 as "fully tested, ready for mass production" on RK3399 [D]. That list does not name the bus mode. No source explains why this phone's tree stops at HS200 [?]. The RockPro64 stops there because its strobe pin is miswired (patch in Sources); that reason does not apply here.
3. **Every wake costs a re-tuning.** Runtime suspend sets "re-tune needed", so HS200 tunes again at the next access [C]. HS400 with enhanced strobe skips tuning [C, `mmc_init_card()`].
4. **TRIM never runs** [M]. The eMMC does not learn which blocks are free, so its internal cleaning works harder and writes can slow down with time [I].
5. **Writes are not batched.** ext4 commits every 5 s (default), the kernel looks for dirty pages every 5 s, the journal is on the eMMC (298 MB), `relatime` is on [M]. Each small write wakes the controller for 2 s [I]. 2,166 flushes in 16.8 h [M].
6. **The PHY stays powered in runtime suspend** [C]. Cost not known [?].
7. **zram lacks the settings Android uses**: `swappiness` 60, only lzo [M].
8. **microSD at 25 MB/s** [M]. Low value: the system is not on the card.

Not gaps:

- `MMC_CAP_AGGRESSIVE_PM` (sending the card to sleep at run time): standby and sleep draw almost the same (0.55 against 0.50 mA) [D], and waking needs a full card setup, including megi's 40 ms. Do not do it.
- Scheduler `none` instead of `mq-deadline`: no measured need.
- Deep power-down for the SPI NOR: 0.06 mW.

### Hibernation: built in, does not work as installed

- The kernel has it (`CONFIG_HIBERNATION=y`), and there is a 4 GB swap file, larger than the 3.86 GB of memory [M].
- It is not set up: the kernel command line has no `resume=` and no `resume_offset=` [M]. Without them, on a machine that does not start through EFI, systemd 257 refuses to hibernate ("Hibernation is not safe") [C]. It was not tried here [?].
- Known trap: on another RK3399 board, waking from hibernation hung in the GPU's power domain when the kernel that loads the image had no panfrost bound; the fix is the GPU clock patch in [gpu-video-2d.md](gpu-video-2d.md), item 3 [C]. Other drivers of this phone are untested [?].
- Is it worth it? Hardly. Deep sleep takes 0.15-0.27 W, so hibernation could save at most 1.3-2.4 % of the battery an hour [I]. The price is a full boot (the kernel and initrd alone take 22 s [M]) plus reading the image, up to some gigabytes written to the eMMC each time, and no calls, alarms or messages meanwhile, unless the clock chip can switch the phone on [?]. The image also puts all of memory, keys included, on an unencrypted disk ([ux-system.md](ux-system.md), data at rest).
- The one sensible use is the last few percent of the battery: save the session instead of a plain power-off. Do that only after the gauge is reliable ([pmic-charging-battery.md](pmic-charging-battery.md)), and with the GPU patch in the kernel.

## What it can be used for

- eMMC: the system. Measured earlier: 138 MB/s sequential read, 2,100 random 4 KB reads/s [M]. Its queue lets background writes and app starts overlap.
- eMMC boot partitions (2 x 4 MB) and RPMB (16 MB) exist [M]. RPMB can hold keys, but needs a trusted OS, which this phone does not run.
- microSD: photos, backups, and **a safe second system for testing kernels**.
- SPI NOR: room for a boot loader, so the phone can start with an empty or broken eMMC. Whether ours is there was not checked [?].
- Hidden button SW1: turns off both eMMC and SPI NOR clocks, so the phone starts from the microSD even with a broken boot loader [D].

## Improvements

### 1. Shorten the eMMC tail: 2000 ms to 200 ms

- **Change:** new file `/etc/udev/rules.d/60-emmc-autosuspend.rules`:
  `ACTION=="add|bind|change", SUBSYSTEM=="platform", KERNEL=="fe330000.mmc", ATTR{power/autosuspend_delay_ms}="200"`
  Later, in the kernel: `SDHCI_ARASAN_AUTOSUSPEND_DELAY` in `sdhci-of-arasan.c`.
- **Gain:** at most 17 mW on the 16.5 h average (8.4 % awake x 200 mW). In light use, awake 63 % of the time, up to about 0.1 W [I]. The 200 mW is megi's figure, not measured here.
- **Risk:** low. More re-tunings, so a small delay on the first access after a pause. More tunings also mean more chances for a rare bus error: watch for "CQE recovery".
- **Test:** compare growth of `runtime_active_time` with the busy time in `/sys/block/mmcblk2/stat` over 10 minutes, before and after. Undo: write 2000 back.
- **Needs:** root. No hands, no SD card.

### 2. Batch the writes

- **Change:** in `/etc/fstab` for `/`: `noatime,commit=30` instead of `defaults`. In `/etc/sysctl.d/60-storage.conf`: `vm.dirty_writeback_centisecs=1500`. In a journald drop-in: `SystemMaxUse=100M`, `SyncIntervalSec=15m`.
- **Gain:** fewer eMMC and CPU wakes with the screen off; size not known. Little wear is saved, since wear is already low.
- **Risk:** after a hard hang up to about 30 s of file changes can be lost, more for low-priority log lines. Programs that call `fsync` (databases, chats) are not affected. While hangs are being debugged, leave the journal setting alone.
- **Test:** number of writes and flushes in `/sys/block/mmcblk2/stat` over 30 idle minutes, before and after.
- **Needs:** root, a reboot.

### 3. Turn on weekly TRIM

- **Change:** `systemctl enable --now fstrim.timer`. Do not use the `discard` mount option: it adds work to every delete.
- **Gain:** steadier write speed over the years [I].
- **Risk:** very low. The first run may take a while; do it on the charger.
- **Test:** `fstrim -v /`, then the discard counters in `/sys/block/mmcblk2/stat` are not zero.
- **Needs:** root.

### 4. Tune zram

- **Change:** `vm.swappiness=100` in `/etc/sysctl.d`. Leave `vm.page-cluster` alone: zram page-ins skip read-ahead already, and 0 would only slow the swap file behind it. With the next kernel build: `CONFIG_ZRAM_BACKEND_LZO=y` (set it by hand, it is no longer forced on once another one is chosen), `CONFIG_ZRAM_BACKEND_LZ4=y`, `CONFIG_ZRAM_BACKEND_ZSTD=y`, `CONFIG_ZRAM_MULTI_COMP=y`. Keep zswap off: two compressing layers make no sense.
- **Gain:** idle app memory moves to zram earlier, so more file cache stays in RAM and fewer reads go to the eMMC [I]. zstd should pack tighter and lz4 unpack faster than lzo-rle [I]. Not measured; swap was empty at the reading, so expect little until memory is short.
- **Risk:** low. More pages are compressed, which costs some CPU time.
- **Test:** open heavy apps until zram fills, go back to the shell, compare the pause and `pswpin`; `mm_stat` shows the compression.
- **Needs:** root; new kernel for lz4 and zstd.

### 5. Power off the PHY in runtime suspend

- **Change:** in `sdhci_arasan_runtime_suspend()`, before gating the clocks, copy the block from `sdhci_arasan_suspend()`: if `is_phy_on`, call `phy_power_off()` and clear the flag. On resume no new code should be needed: `sdhci_runtime_resume_host()` sets the clock again, and `sdhci_arasan_set_clock()` powers the PHY on [C].
- **Gain:** not known. The PHY contains a delay-locked loop and output calibration that now stay enabled [C]. Could be zero.
- **Risk:** medium: an error here hangs the root disk.
- **Test:** current from the battery with the screen off, 20 minutes each; then 1,000 cycles of "read, wait 3 s" with a checksum.
- **Needs:** new kernel. Try first with the system on a separate SD card.

### 6. HS400 with enhanced strobe

- **Change:** in the device tree, `&sdhci`: add `mmc-hs400-1_8v;` and `mmc-hs400-enhanced-strobe;`, keep `mmc-hs200-1_8v;`. In `&emmc_phy`: add `rockchip,enable-strobe-pulldown;`.
- **Gain:** ceiling 400 instead of 200 MB/s. The sister part reads up to 320 MB/s against 138 measured here. Random reads, which decide app start, will gain little [I]. No tuning after each sleep, which fits well with item 1. Energy: shorter transfers, amount unknown.
- **Risk:** **high for data.** The clock passes through the analog switch (300 MHz bandwidth), other RK3399 boards had errors in this mode, and rare recoveries already occur at HS200.
- **Test:** back up first. Boot a system from a separate SD card with the new device tree and leave the eMMC unmounted. Check `EXT_CSD` byte 184 (strobe) and 196 (bus modes). Read the whole eMMC twice, compare checksums, cold and hot; look for "CQE recovery" and I/O errors. Only then test writing. Any single error: go back. A middle step is a 150 MHz clock: `assigned-clock-rates = <150000000>;` in `&sdhci`, ceiling about 300 MB/s with more margin [I]. `max-frequency` alone is not enough: the host divides its 200 MHz input by whole steps, so a 150 MHz limit gives 100 MHz (`sdhci_calc_clk()`) [C].
- **Needs:** new device tree, separate SD card, hands.

### 7. microSD at SDR104: not now

- **Change:** `sd-uhs-sdr104;` in `&sdmmc`.
- **Gain:** ceiling about 75 MB/s at the 150 MHz limit instead of 25.
- **Risk:** the card's power cannot be cut, so after a warm reboot it may still talk at 1.8 V. Linux handles this (`mmc_sd_card_using_v18()`) [C], but the boot ROM may not read the card [I]. That would break the SD card as a rescue system.
- **Needs:** new device tree and hands.

### Leave as is

Hibernation (see above), ext4 for the system (f2fs gives no proven gain here and means reinstalling), `mq-deadline`, CQE on, the SPI NOR.

## Sources

- Mainline: [sdhci-of-arasan.c](https://github.com/torvalds/linux/blob/master/drivers/mmc/host/sdhci-of-arasan.c), [mmc.c](https://github.com/torvalds/linux/blob/master/drivers/mmc/core/mmc.c), [core.c](https://github.com/torvalds/linux/blob/master/drivers/mmc/core/core.c), [cqhci-core.c](https://github.com/torvalds/linux/blob/master/drivers/mmc/host/cqhci-core.c), [sd.c](https://github.com/torvalds/linux/blob/master/drivers/mmc/core/sd.c), [phy-rockchip-emmc.c](https://github.com/torvalds/linux/blob/master/drivers/phy/rockchip/phy-rockchip-emmc.c), [clk-rk3399.c](https://github.com/torvalds/linux/blob/master/drivers/clk/rockchip/clk-rk3399.c), [swap page-in, memory.c 6.18](https://github.com/torvalds/linux/blob/v6.18/mm/memory.c), [sdhci.c](https://github.com/torvalds/linux/blob/master/drivers/mmc/host/sdhci.c), [rk3399-pinephone-pro.dts](https://github.com/torvalds/linux/blob/master/arch/arm64/boot/dts/rockchip/rk3399-pinephone-pro.dts)
- megi: [sdhci-of-arasan.c with runtime suspend](https://codeberg.org/megi/linux/src/branch/orange-pi-7.3/drivers/mmc/host/sdhci-of-arasan.c), [gigadevice.c](https://codeberg.org/megi/linux/src/branch/orange-pi-7.3/drivers/mtd/spi-nor/gigadevice.c), [log 048, the 200 mW figure](https://web.archive.org/web/20241214200745/https://xnux.eu/log/048.html)
- Rockchip: [rk3399.dtsi with `disable-cqe`, 4.19](https://github.com/rockchip-linux/kernel/blob/develop-4.19/arch/arm64/boot/dts/rockchip/rk3399.dtsi), [sdhci-of-arasan.c, 4.19](https://github.com/rockchip-linux/kernel/blob/develop-4.19/drivers/mmc/host/sdhci-of-arasan.c), [tablet board with HS400, 4.4](https://github.com/rockchip-linux/kernel/blob/develop-4.4/arch/arm64/boot/dts/rockchip/rk3399-mid-818-android.dts), [eMMC support list 1.84](https://dl.radxa.com/rock5/hw/RKeMMCSupportList%20Ver1.84_20240815.pdf), [RK3399Pro datasheet](https://www.mt-system.ru/upload/iblock/928/sg74vrf6hmhsuvdlloudk47cmypagcko.pdf) (the storage interfaces of the RK3399 family)
- Longsys FORESEE [FEMDNNxxxG-C9A61 datasheet](https://atta.szlcsc.com/upload/public/pdf/source/20250815/5D5EEDD7071DAB7881BDD5A5AC84F2A0.pdf): a sister part, not the fitted one
- SPI NOR ID 25 70 18 in [U-Boot's table](https://github.com/u-boot/u-boot/blob/master/drivers/mtd/spi/spi-nor-ids.c)
- [SGM3157 switch datasheet](https://dfsimg1.hqewimg.com/group5/M00/0C/8C/wKhk3mRdnfOAJBiuAAo1O1ZhQSY980.pdf)
- GigaDevice [GD25LQ128E datasheet 1.3](https://download.gigadevice.com/Datasheet/DS-00533-GD25LQ128E-Rev1.3.pdf)
- HS400 on other RK3399 boards: [strobe pull-down discussion](https://lists.infradead.org/pipermail/linux-rockchip/2024-February/045048.html), [miswired strobe on RockPro64](https://lists.openwall.net/linux-kernel/2019/10/30/670)
- Hibernation: [swap files](https://docs.kernel.org/power/swsusp-and-swap-files.html), [sleep states](https://docs.kernel.org/admin-guide/pm/sleep-states.html), [systemd 257, hibernate-util.c](https://github.com/systemd/systemd/blob/v257/src/shared/hibernate-util.c), [hang on another RK3399 board](https://github.com/torvalds/linux/commit/63dd839b2e84)
- PinePhone Pro schematic, 2021-11-27, sheets 6, 11, 13, 14, 15; RK3399 TRM part 1 (power domains, eMMC clocks)
