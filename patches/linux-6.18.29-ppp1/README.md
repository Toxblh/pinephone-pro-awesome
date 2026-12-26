# Kernel 6.18.29-ppp1

39 patches on ALT's `kernel-image-pine` 6.18.29-alt1 (touch, camera and Type-C drivers of megi's tree). `git am *.patch`, use `config`, build
`Image modules dtbs`. ALT also ships two modules outside the kernel tree (`hantro-vpu`, `ov8858`); rebuild those against this kernel.
[tools/kernel-ppp1/install.sh](../../tools/kernel-ppp1) adds it as a separate boot entry; `trial` boots it once and then goes back by itself.

## What it does, and what was measured on the phone

| Patches | What | Result |
|---|---|---|
| 0001-0006, 0008 | display controller, GPU clock, camera PHY and Wi-Fi go off when they are not needed | see the table below |
| 0007 | the lens driver has power only while the lens is out of its rest position | works; gain not measured |
| 0009, 0017 | shorter panel start; the backlight steps are even to the eye | the panel starts without errors |
| 0010-0015 | battery temperature is real, charging slows down in cold and heat, `charge_control_end_threshold` 70-100, 0 % when the cell is empty | readings are plausible; the limits themselves were not provoked |
| 0016, 0039 | double tap, found by the touch controller itself, in light sleep and while the phone is awake with a dark screen. Switched by `double_tap_wake` of the I2C device (off by default); it follows the panel, so touch comes back with the picture whatever user space does | works by hand while awake (gesture 0xCC). 20 screen cycles, 3 deep and 2 light sleeps without a fault. Not from deep sleep, see [double-tap-wake](../../docs/double-tap-wake.md) |
| 0020-0037 | USB-C, PD and DisplayPort start faster and do not give up | plain charger measured, the rest simulated, see below |
| 0038 | the I2C clock comes back before the power chip's interrupt after sleep | 23 deep sleeps, 0 errors. Before: about 2000 failed reads at a wake, once followed by "nobody cared", after which the power chip had no interrupts until the next boot |

Battery current with the screen dark, awake, on Wi-Fi, charging stopped, 4 minutes per boot, boots in turn, the same settings of
[ppp-power](../../power) on both kernels. The charger input was limited to 80 mA, so the phone's whole draw is a little higher than this:

| Boot | Kernel | mA | W | interrupts/s |
|---|---|---|---|---|
| 1 | ppp1 | 398 | 1.63 | 477 |
| 2 | stock | 429 | 1.74 | 944 |
| 3 | ppp1 | 404 | 1.64 | 464 |
| 4 | stock | 431 | 1.74 | 1096 |
| 5 | ppp1 | 408 | 1.65 | 503 |

About 0.1 W, 6 %. After a wake Wi-Fi answers in 1.3-1.5 s. The cache bus at 300 MHz (`clk_rk3399.cci_rate`) showed no gain (+7 +-6 mA), so it stays off.

USB-C on the phone, a plain 5 V 3 A charger in the port while it boots, one boot each: from the first look at the port to ready 3.63 s before (two
hard resets), 1.45 s after (one). That fits the model below (3.84 and 1.64).

The same in a model of the port under QEMU, seconds. **PD chargers, docks and monitors are not yet confirmed on the phone**:

| | before | after |
|---|---|---|
| plain charger: ready | 3.10 | 1.48 |
| the same, plugged in at boot | 3.84 | 1.64 |
| PD charger, default current | 0.90 | 0.28 |
| PD charger, 3 A | 0.45 | 0.29 |
| dock: DisplayPort set up | 1.15 | about 0.7 |
| dock that refuses the first question | never | 0.70 |

## Traps

- The saved brightness means another level: 30 before looks like about 70 now.
- Never read registers of a block whose clock is off (`/dev/mem` or a module): the SoC hangs. Arm the watchdog before such experiments:
  `RuntimeWatchdogSec=30` in `/etc/systemd/system.conf.d/`.
- If a dock with a broken plug signal gives no picture: `typec_extcon.ignore_hpd=1`. If charging stops at an odd temperature: `rk818_charger.temp_limits=0`.
