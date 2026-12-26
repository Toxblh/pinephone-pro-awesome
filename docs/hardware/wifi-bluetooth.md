# Wi-Fi and Bluetooth (AW-CM256SM, CYW43455)

One chip does Wi-Fi 5 (1x1, 2.4 and 5 GHz) over SDIO and Bluetooth 5.0 over UART. Both work.
The main waste is a driver default: after traffic the radio stays awake for 2 s instead of 0.2 s. It can be corrected with one command, no new kernel needed.

Marks: [M] measured or read on the phone, [C] read in code, [D] datasheet or manual, [I] inference, [?] not established.

## What it is

- Module AzureWave AW-CM256SM with the Cypress/Infineon CYW43455 (Broadcom BCM43455), one antenna shared by Wi-Fi and Bluetooth, 37.4 MHz crystal. [D]
- Schematic: the sheet "WIFI/BT MODULE", U34. Main supply VCC_WL comes from VCC3V3_SYS, I/O is VCC_1V8. [D]
- 32.768 kHz sleep clock from the RK818 (CLK32KOUT2). It is on. [D] [M]

| Signal | SoC pin | Used by our kernel |
|---|---|---|
| Wi-Fi data | SDIO0 (GPIO2_C4..D1), `fe310000.mmc`, 4 bit, SDR104, 148.5 MHz, 1.8 V | yes [M] |
| WL_REG_ON (Wi-Fi power) | GPIO0_B2 | yes, `sdio-wifi-pwrseq` [C] |
| WL_HOST_WAKE (Wi-Fi wakes the host) | GPIO4_D0 | **no**, not in the device tree [C] |
| Bluetooth data | UART0 with RTS/CTS, `ff180000.serial` | yes, 1.5 Mbit/s [C] |
| BT_REG_ON | GPIO0_B1 | yes [C] |
| BT_WAKE (host wakes Bluetooth) | GPIO2_D2 | yes [C] |
| BT_HOST_WAKE | GPIO0_A4, on the part of the chip that can wake the SoC | yes, interrupt `host_wake`, marked as a wake source [M] |
| Bluetooth PCM (voice) | to the ALC5640 codec, second audio port | **no**, no audio link in the device tree [C] |

## What it can do

| Capability | By datasheet / Android | In our kernel | Used here now |
|---|---|---|---|
| 802.11ac 1x1, 80 MHz, 433 Mbit/s | yes [D] | yes | yes: 5 GHz, 80 MHz, 433 Mbit/s link [M] |
| Power save (sleep between beacons) | 1.1-1.25 mA at DTIM 1, 0.4-0.45 mA at DTIM 3, at 3.6 V [D] | yes, firmware mode PM_FAST [C] | on [M], but with a **2 s** tail [C] |
| Wake only for each third DTIM with the screen off | Rockchip driver: `bcn_li_dtim` = 3 [C] | not implemented [C] | no |
| Packet filter in the chip: drop multicast and broadcast with the screen off | Rockchip driver: `dhd_enable_packet_filter()` [C]; Android has APF for this [D] | no filter code. Only the list of joined multicast groups is sent [C] | no |
| Answer ARP in the chip | yes, firmware tag `aoe` | yes, `arp_ol`, `arpoe` [C] | requested; the result is only in debug output [?] |
| Answer IPv6 neighbour requests in the chip | Rockchip driver: `ndoe` [C] | requested [C] | firmware tags do not list `ndoe`; not shown to work [?] |
| Search for known networks in the chip (PNO) | firmware tag `pno` | yes, 16 networks [M] | not established if NetworkManager uses it [?] |
| Roaming in the chip | yes | on by default, trigger -75 dBm, step 20 dB [C] | yes, not tested |
| Fast roaming 802.11r/OKC offload | firmware has `okc` | mainline since September 2026 [C], not 6.18 | no |
| Wake on Wi-Fi (magic packet, pattern, disconnect) | firmware tag `wowlpf` | yes, but only if the host-wake line or SDIO wake is described [C] | no: `iw phy` lists no WoWLAN [M] |
| Access point, Wi-Fi Direct | yes | yes, AP + station on one channel [M] | not tested |
| Monitor mode | no | no | no |
| Bluetooth 5.0 BR/EDR + LE | mandatory features of 5.0 [D] | yes | adapter on, no paired device [M] |
| LE Audio | optional in later Bluetooth versions; the datasheet claims only "mandatory features" of 5.0 [D] | stack only | do not expect it [I] |
| UART speed | up to 4 Mbit/s [D]; the Khadas Edge and NanoPi 4 (same SoC) use 4 Mbit/s [C] | `max-speed` 1.5 Mbit/s in the device tree [C] | 1.5 Mbit/s, UART clock set to 24 MHz [M] |
| Bluetooth wakes the sleeping phone (keyboard, watch) | yes, by BT_HOST_WAKE [D] | yes: `bcm_suspend()` arms the line; it is on GPIO0, which the boot firmware accepts as a wake source [C] | armed [M], never tried [?] |
| Bluetooth sleep | 6 uA from VBAT asleep, 0.17 mA with page or inquiry scan [D] | yes | yes: host side asleep 99.9 % of the time [M] |
| Codecs | done by the CPU | SBC, AAC, aptX, LDAC, Opus, LC3 plug-ins installed [M] | none tried |

Active currents that matter, at 3.6 V [D]:

| State | mA | W |
|---|---|---|
| asleep between beacons | 0.02-0.025, plus 0.2 from the 1.8 V I/O supply | 0.0004 |
| awake and only listening, 2.4 GHz, 20 MHz | 50 | 0.18 |
| awake and only listening, 5 GHz, 20 MHz | 70 | 0.25 |
| awake and only listening, 5 GHz, 80 MHz | 100 | 0.36 |
| transmitting | 320-400 | 1.2-1.4 |

So a connected chip in power save costs about 2-5 mW (I/O supply included), while "awake for nothing" costs 180-360 mW. **All that matters is how long the radio stays awake.**

## Driver

- **Wi-Fi:** `brcmfmac` (open, in mainline). The network stack inside the chip is closed firmware: `cyfmac43455-sdio.bin` 7.45.234 (April 2021), regulatory data `.clm_blob`, and board data `brcmfmac43455-sdio.AW-CM256SM.txt`. [M]
- **Bluetooth:** `hci_uart` / `hci_bcm` + `btbcm` (open), closed patch `BCM4345C0.hcd`, build 0342. [M]
- **Bus:** `dw_mmc-rockchip` (open).

| Tree | Difference |
|---|---|
| ours, 6.18.29 | plain stable `brcmfmac`. megi's 6.18 tree does not change it [C] |
| 6.18.70, 6.18.71 | the power save fix below is **still missing** [C] |
| mainline, December 2026 | adds the 200 ms power save default, fast roaming offload, DPP, more debug output [C] |
| megi 7.3 | only makes three messages quieter. Describes `wifi@1` with the pin, but with the interrupt commented out [C] |
| Rockchip BSP 4.19 | a different driver, `bcmdhd` (open source, same kind of closed firmware). **Most complete for a phone**: separate screen-off mode, packet filters, DTIM skipping, IPv6 filter, keep-alive, host-wake interrupt on by default (`CONFIG_BCMDHD_OOB := y`) [C] |

Porting all of `bcmdhd` is not worth it. The useful part is the list of settings in `dhd_set_suspend()`; most are a single firmware variable that `brcmfmac` can also send. [I]

## Gaps

### 1. The radio stays awake 2 s after traffic
- `cfg80211` starts with `ps_timeout = -1`, "let the driver decide". `brcmf_cfg80211_set_power_mgmt()` in 6.18.29 computes `min_t(u32, timeout, 2000)`; -1 becomes a huge number, so the firmware gets `pm2_sleep_ret` = 2000 ms. [C]
- Mainline commit d87b05dc6c03 sets 200 ms. Its author measured an idle laptop with another Broadcom chip: 11.2 W before, 9.2 W after, 8.8 W with Wi-Fi off. So about 80 % of the cost of idle Wi-Fi disappeared on his network. He also saw macOS use 200 ms.
- Seen on this phone: pings 1 s apart always return in 3-14 ms, so the radio does not sleep between them. Pings 2.6 s apart often take 20-115 ms, so it had gone to sleep. [M] A tail of about 2 s fits. [I]
- How much it matters here: 75 s of packet times on the idle phone, screen state not recorded. [M] If every packet keeps the radio awake for the length of the tail, it is awake 91 % of the time with 2 s and 41 % with 0.2 s. Multicast alone gives 73 % and 29 %. [I] So the shorter tail removes about half of the waste, and fewer multicast packets (gap 2) most of the rest.
- Wi-Fi costs 0.1-0.25 W here with the screen off [M]. That is far above the few mW of power save in the datasheet and fits "awake much of the time". [I]

### 2. Two thirds of received packets are multicast
- In 16.8 h: 230,030 packets received, 155,673 of them multicast (68 %), about 2.6 a second, day and night. [M]
- The only joined groups are "all hosts", the IPv6 basics and mDNS (224.0.0.251, ff02::fb). [M] So almost all of it must be mDNS chatter of the local network. [I]
- The IPv6 half is proven: 70,892 IPv6 multicast packets came in, and 70,879 IPv6 UDP datagrams were delivered. [M] mDNS sends the same announcements by IPv4 and by IPv6, so **about 45 % of all multicast is a second copy**. Only `avahi-daemon` has joined the IPv6 group (`use-ipv6=yes` in its settings). [M]
- Two programs listen to mDNS: `avahi-daemon` and one more background service. `avahi-daemon` was first in CPU time of all programs since boot (2 min 16 s in 17 h, which is only 0.2 % of one core); the other listener was second. [M] The cost is the wake-ups and the radio, not the CPU work. [I]
- The driver does send the group list to the chip (`mcast_list`) and turns `allmulti` off. [C] So if nobody listens to mDNS, the chip should drop it without waking the CPU. [I]

### 3. The 34 interrupts a second of dw-mci
- They belong to Wi-Fi: interrupt 48 is `fe310000.mmc` (SDIO). The SD card is interrupt 72 and had 1,710 in total. [M]
- Average since boot about 56 a second, against 5.2 packets a second in both directions: **about 10 interrupts per packet**. A second count over 75 s gave 7,086 interrupts for 836 packets, 8.5 per packet. [M]
- Why so many: for each event the driver wakes the bus, reads the interrupt status, reads the header, reads the data and lets the bus sleep again. Every command and every end of data is an interrupt. [C]
- So 34 a second is about 3 packets a second. It is not polling: `bus->poll` is false, and the 10 ms watchdog timer stops when the bus is idle. [C] Fewer packets is the only cure.

### 4. The SDIO clock never stops
- `fe310000.mmc` is never suspended, by two separate locks: `brcmf_sdiod_host_fixup()` calls `pm_runtime_forbid()`, and `dw_mci_enable_sdio_irq()` holds a reference while the SDIO interrupt is on. [C] [M]
- Also, while the interrupt comes over the SDIO bus, `dw_mci_prepare_sdio_irq()` forbids the controller to stop the card clock. The clock line runs at 148.5 MHz all the time. [C]
- With the separate host-wake line the SDIO interrupt is not used, so the controller may stop the clock when idle. [C] Gain: probably several mW for the line, more if the controller could suspend. [I] Not measured. [?]

### 5. The host-wake line is not used
- History: mainline described it (096bd8c67918), users reported "complete networking failure", and it was reverted. The reason given: several chip and firmware variants. The Pinebook Pro had the same story.
- megi explained the likely cause: the board file must match. He guessed that `muxenab=0x10` is the missing line, because the Pinebook Pro uses it.
- The board file on this phone has `muxenab=0x10` [M], but this proves little: it is the standard file of linux-firmware, shared by the Pinebook Pro and the PinePhone Pro. The failing machines may have used the same file. [I] megi's list also names `sd_gpout`, `sd_oobonly` and `sd_gpval`; our file has none of them. [M] Whether the line works here is open. [?]
- It will not wake the phone from deep sleep: our boot firmware enables only the PMU GPIO wake source (`PMU_GPIO_WKUP_EN` in TF-A `pmu.c`) [C], and that covers GPIO0 and GPIO1 only [I]. GPIO3 was tested and does not wake the phone. [M] Rockchip's own tablet board puts this line on GPIO0_A3, inside the part that can wake the SoC; the PinePhone Pro uses that pin for the modem. [C] [D]

### 6. About 2 s lost at each reconnect
- `wpa_supplicant` asks for a channel survey after each scan. `brcmf_cfg80211_dump_survey()` then visits every channel for about 100 ms. The function was added for access points. [C] [M] Mainline still does this. [C]
- Going to sleep also has a fixed wait: `brcmf_cfg80211_suspend()` disconnects and then sleeps 500 ms for each active interface. [C] It matters only if the phone wakes and sleeps often.

### 7. No "screen off" mode
- Android changes the Wi-Fi settings when the screen goes off: filters on, longer DTIM interval, fewer events. [C] Nothing tells `brcmfmac` about the screen.

### 8. Bluetooth
- The adapter is on with no paired device. One test saw 0.08 W less with Bluetooth off. [M] The datasheet gives under 1 mW for this state. [D] The host side sleeps too. So 0.08 W is either measuring noise or a program; it should be measured again and not counted as a saving. [?]
- UART0 itself never suspends while the port is open (24 MHz clock on). [M] Cost unknown, probably small. [I]
- UART0 has no DMA ("failed to request DMA") [M]; mainline and Rockchip do not describe any for it either. [C] It matters only for CPU load during audio.
- Calls over a headset could go straight from chip to codec by PCM. The wires exist; the audio link is missing. [D] [C]

- Waking the phone from deep sleep by Bluetooth should already work (see the table above), and it needs far less power than Wi-Fi. Nobody has tested it. [?]

### Not a gap
- "Direct firmware load ... pinephone-pro.bin failed" is harmless: the general file is loaded next.
- "Unknown Frame: category 0x5 / 0xa" means that the supplicant wants to send a radio measurement (802.11k) or a "change access point" answer (802.11v), and the driver refuses. [C] It costs steering between access points, not power.
- "country 99" is only the name of the driver's own rule set. For this chip the driver passes the real country code to the firmware (`brmcf_use_iso3166_ccode_fallback()`). [C]

## What it can be used for

- Network with the screen off for a few tens of mW instead of 100-250 mW. About 5 mW is the limit of the chip on a silent network. [D] [I]
- Access point for the modem's connection, also while connected as a client on the same channel.
- Headphones with LDAC or AAC, watches, keyboards, LE sensors. Coexistence with 2.4 GHz Wi-Fi is inside the chip; 5 GHz avoids the problem.
- Voice headsets by PCM with the CPU asleep, after audio work.
- Waking the sleeping phone from a Bluetooth keyboard or watch: everything is in place, not tested.
- Waking for messages by Wi-Fi: possible in the chip, blocked by the boot firmware (gap 5).

## Improvements

### 1. Power save tail 200 ms
- **Now, without a new kernel.** The old wireless interface is compiled in [M]. It stores the timeout in `wdev->ps_timeout`, and later calls by NetworkManager keep it (`cfg80211_wext_siwpower()`, `nl80211_set_power_save()`). [C]
  The command is `power/libexec/wifi-tail wlan0 200` from this repository. `iwconfig wlan0 power timeout 200m` does not work: iwconfig 29 looks for the number in the wrong argument (`args[0]` in `set_power_info()`) and refuses every timeout with "invalid argument". [M]
  Permanent, `/etc/udev/rules.d/80-wifi-ps.rules`:
  `ACTION=="add", SUBSYSTEM=="net", KERNEL=="wlan0", RUN+="/usr/libexec/ppp-power/wifi-tail wlan0 200"`
- **Later:** take commit d87b05dc6c03 (4 lines) into the ALT kernel.
- Gain: about half of the 0.1-0.25 W that Wi-Fi costs with the screen off, so perhaps 0.05-0.14 W of 2.3 W; more together with improvement 2. [I] Power was measured only on another machine, not here.
- Risk: low. First packet after a pause up to 0.1 s later, as after 2 s today. Undo: `wifi-tail wlan0 2000`.
- Test: ping from another machine at 1 s intervals. Before: 3-14 ms. After: many answers of 20-110 ms, which proves that the radio sleeps. Then compare battery current, screen off, 10 min each.
- Needs: nothing.

### 2. Silence mDNS when it is not needed
- **First step, almost free:** in `/etc/avahi/avahi-daemon.conf` set `use-ipv6=no`, then `systemctl restart avahi-daemon`. Names and printers still work by IPv4. ff02::fb must be gone from `ip maddr show wlan0`, and the IPv6 half of the multicast with it.
- Full test: `systemctl stop avahi-daemon.socket avahi-daemon`, stop the second listener on UDP 5353 (`ss -ulpn`), check that 224.0.0.251 is gone from `ip maddr show wlan0`.
- If it helps: disable avahi (printers and `.local` names by avahi stop working; do not remove the package, another system package needs it), or keep it and stop both listeners when the screen goes off. Android does the same: no multicast unless an app asks for it.
- Gain: up to 2.6 packets and about 25 interrupts a second, of which the first step gives about 45 %. [I] Power not measured. It adds to improvement 1, since each packet can keep the radio awake.
- Risk: low. Needs: nothing.

### 3. No channel survey outside access point mode
- In `brcmf_cfg80211_dump_survey()`, before the loop over the channels, leave with `-EOPNOTSUPP` unless `brcmf_is_apmode()` is true for the interface that was asked. Take it from the `ndev` argument (`((struct brcmf_if *)netdev_priv(ndev))->vif`): the variable `ifp` in this function is always the main interface, so testing it would break channel selection for an extra access point interface. [C]
- Gain: about 2 s of the 5-9 s to get Wi-Fi back after waking. [I] Less awake time for each background wake too.
- Risk: low. Test: ten sleeps, time from resume to connected; the "set chanspec" messages must vanish.
- Needs: a rebuilt `brcmfmac` module. Put improvement 1 in the same build.

### 4. Try the host-wake line
- Device tree, below `&sdio0`: node `wifi@1` as in megi's tree with the three interrupt lines active (`<RK_PD0 IRQ_TYPE_LEVEL_HIGH>` on `&gpio4`, name `host-wake`). Keep the board file with `muxenab=0x10`. If no networks are found, try the other `sd_*` lines from megi's mail before giving up.
- Gain: SDIO clock can stop when idle; size unknown. [?] Then a second step: no `pm_runtime_forbid()` when the line is used, so the controller can suspend. The comment in the driver warns that some controllers cut the card's power in this state, so test it separately.
- Risk: **no Wi-Fi at all** if chip and board file do not agree. Use a second boot entry or a separate SD card, and have a cable at hand.
- Test: `brcmf_oob_intr` counts up in `/proc/interrupts`, networks are found, 24 h without -110 errors, then the current.
- Needs: new device tree, hands nearby.

### 5. A screen-off mode in brcmfmac
- Port from `dhd_set_suspend()`: `pkt_filter_add` / `pkt_filter_enable` with the rules `DISCARD_IPV4_MCAST` and `DISCARD_IPV6_MCAST` (`dhd.h`), and `bcn_li_dtim` = 3. Add a switch in sysfs, set by a user service when the screen goes off.
- Gain: DTIM 3 alone is only about 2.5 mW [D]. The filter gives the same as improvement 2 without stopping programs. Do it only if 2 is not acceptable.
- Risk: the IPv6 filter also drops neighbour requests, so IPv6 can fail unless the chip answers them. Start with IPv4.
- Needs: a kernel module.

### 6. Measure Bluetooth again
- Off and on, 10 min each, screen off, three rounds, after improvement 1. If 0.05 W or more is real, find the program with `btmon`; the chip is not the cause.
- Needs: nothing.

### 7. Newer Wi-Fi firmware
- Raspberry Pi OS has 7.45.265 (August 2023) for the same chip. No list of changes found. [?] It lacks the tags `idsup` and `idauth` (WPA handshake in the chip); brcmfmac can do without them. [I]
- Install under the names that are tried first, `/lib/firmware/brcm/brcmfmac43455-sdio.pine64,pinephone-pro.bin` and the same with `.clm_blob` (the regulatory file from the same package); delete both to go back.
- Try it only if the -110 errors or rejected connections return. Risk: no Wi-Fi until the file is deleted.

### 8. Wake on Wi-Fi from deep sleep
- The chip would need only about 5 mW while connected [D], against 177-270 mW for the sleeping phone.
- Needs improvement 4 and changed boot firmware: `sdio_en` or a cluster interrupt in `PMU_WAKEUP_CFG4`. The manual names these bits [D]; whether they work with the clocks and power domains off is unknown. [?]
- Large job with a risk of a phone that does not boot: separate SD card. Waking by the clock every 15 min is cheaper to build.

### 9. Try waking by Bluetooth
- No change to the system. Pair a keyboard, `bluetoothctl wake <address> on`, let the phone sleep, press a key.
- Gain: a phone in deep sleep that answers a keyboard or a watch. The chip needs under 1 mW. [D]
- Risk: unwanted wake-ups from a restless device; undo with `wake <address> off`.
- Needs: hands, a Bluetooth keyboard.

Not worth doing: a faster UART (1.5 Mbit/s is enough for LDAC at 990 kbit/s), leaving 5 GHz to save power (after improvement 1 the radio is mostly asleep), power save "off" for speed.

## Sources

- Module datasheet: https://files.pine64.org/doc/datasheet/rockpro64/AW-CM256SM_DS_DF_V1.9_STD.pdf
- Chip datasheet CYW43455 (002-15051), chapter 17 for currents: https://iarduino.ru/lib/758fb01dc51ea374f64ae591a2f2d5ba.pdf
- 200 ms power save fix: https://github.com/torvalds/linux/commit/d87b05dc6c03
- Survey function skipped while connecting: https://github.com/torvalds/linux/commit/62ccb2e6f208
- Our driver version: https://github.com/gregkh/linux/blob/v6.18.29/drivers/net/wireless/broadcom/brcm80211/brcmfmac/cfg80211.c
- Mainline: https://github.com/torvalds/linux/blob/master/drivers/net/wireless/broadcom/brcm80211/brcmfmac/sdio.c , https://github.com/torvalds/linux/blob/master/drivers/net/wireless/broadcom/brcm80211/brcmfmac/bcmsdh.c , https://github.com/torvalds/linux/blob/master/drivers/net/wireless/broadcom/brcm80211/brcmfmac/core.c , https://github.com/torvalds/linux/blob/master/drivers/mmc/host/dw_mmc.c , https://github.com/torvalds/linux/blob/master/drivers/bluetooth/hci_bcm.c
- Rockchip driver: https://github.com/rockchip-linux/kernel/blob/develop-4.19/drivers/net/wireless/rockchip_wlan/rkwifi/bcmdhd/dhd_linux.c , https://github.com/rockchip-linux/kernel/blob/develop-4.19/drivers/net/wireless/rockchip_wlan/rkwifi/bcmdhd/dhd.h
- megi's device tree: https://codeberg.org/megi/linux/src/branch/orange-pi-7.3/arch/arm64/boot/dts/rockchip/rk3399-pinephone-pro.dts
- Host-wake: report https://lists.infradead.org/pipermail/linux-rockchip/2026-June/071875.html , revert https://lists.infradead.org/pipermail/linux-rockchip/2026-July/072965.html , megi on `muxenab` https://lists.infradead.org/pipermail/linux-rockchip/2026-January/066691.html , Pinebook Pro https://lkml.iu.edu/2602.1/02769.html
- 4 Mbit/s Bluetooth UART on the same SoC: https://github.com/torvalds/linux/blob/master/arch/arm64/boot/dts/rockchip/rk3399-khadas-edge.dtsi
- Android packet filter: https://source.android.com/docs/core/connect/android-packet-filter
- Firmware 7.45.265: https://github.com/RPi-Distro/firmware-nonfree (branch bookworm)
- RK3399 TRM part 1, `PMU_WAKEUP_CFG4`; PinePhone Pro schematic V1.0, sheet "WIFI/BT MODULE".
