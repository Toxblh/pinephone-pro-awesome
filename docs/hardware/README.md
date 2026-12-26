# PinePhone Pro hardware

What is inside the PinePhone Pro, what of it works, and what the chips could do beyond that.
Read on one phone with ALT Linux, kernel 6.18.29, phosh and phoc 0.49; "here" and "ours" mean this phone and this software.
Compared with datasheets, the schematic, Rockchip's Android kernels, mainline Linux and megi's 7.3 kernel tree.

## Marks

| Mark | Meaning |
|---|---|
| [M] | measured or read on the phone |
| [C] | read in source code |
| [D] | datasheet, schematic, manual or other documentation |
| [I] | conclusion or calculation, not tested |
| [?] | not known |

"megi" is the developer whose kernel tree carries most of the support for this phone. BSP means Rockchip's own kernel.

## All modules

"Works here": yes, partly, no, unused (there, but nothing uses it), unknown (not tested). The cells are short; proof and marks are in the documents.

| Module | Chip | Works here | Driver (open?) | Maximum by datasheet or Android, against ours | What for | Main gap | Document |
|---|---|---|---|---|---|---|---|
| **Processor, idle, heat** | | | | | | | [cpu-idle-thermal.md](cpu-idle-thermal.md) |
| Small cores | 4x Cortex-A53 | yes | cpufreq-dt (open) | ordinary RK3399 1.4 GHz; ours 1.0, the S limit is not known | background and light work | EAS off; rail floor 875 mV, table says 825 | [cpu-idle-thermal](cpu-idle-thermal.md) |
| Big cores | 2x Cortex-A72 | yes | cpufreq-dt (open) | ordinary RK3399 1.8 GHz; ours 1.5 | interface, apps, camera | light work lands here at about twice the energy | [cpu-idle-thermal](cpu-idle-thermal.md) |
| Governor and EAS | software | partly | ondemand, energy model (open) | Android: EAS; ours: ondemand only | the right core at the right speed | schedutil is built in but not chosen | [cpu-idle-thermal](cpu-idle-thermal.md) |
| CPU idle states | PSCI, TF-A | yes | cpuidle-psci, menu (open) | chip can cut the cluster's L2; ours only slows its PLL | idle power | half of the cluster sleeps on CPU0 are too short | [cpu-idle-thermal](cpu-idle-thermal.md) |
| Voltage by chip quality | PVTM sensor | no | none; Rockchip kernel has it (open) | up to 75 mV lower; ours worst case for all | less heat | not in mainline or megi | [cpu-idle-thermal](cpu-idle-thermal.md) |
| Thermal control | TSADC, 2 sensors | yes | rockchip_thermal (open) | Android: one budget for CPU and GPU; ours: steps at 65, 68, 75 C | steady speed | IPA built in, unused; no skin temperature | [cpu-idle-thermal](cpu-idle-thermal.md) |
| Timers | ARM and Rockchip timers | yes | arch_timer, rk_timer (open) | full | wake-ups | RCU_LAZY off | [cpu-idle-thermal](cpu-idle-thermal.md) |
| Power profiles | software | no | placeholder (open) | Android sets CPU and GPU; ours does nothing | battery saver | no backend for this phone | [cpu-idle-thermal](cpu-idle-thermal.md) |
| eFuse | 2x 1024 bit | unused | rockchip-efuse (open) | open bank readable; same | chip ID, leakage | little use without PVTM | [cpu-idle-thermal](cpu-idle-thermal.md) |
| Crypto | 2 units + CPU instructions | yes | aes-ce, rk3288_crypto (open) | AES, SHA; CPU does the work | disk encryption | none | [cpu-idle-thermal](cpu-idle-thermal.md) |
| Random generator | in crypto unit 2 | no | none in mainline | driver in Rockchip 4.19 | random seed | low worth | [cpu-idle-thermal](cpu-idle-thermal.md) |
| Watchdog, restart after hang | 3x DesignWare | unused | dw_wdt (open) | automatic reset; ours not armed | restart after a lockup | unsafe with s2idle; unproven with Rockchip's BL31 | [cpu-idle-thermal](cpu-idle-thermal.md) |
| Cortex-M0, mailbox | 2x M0 | partly | TF-A firmware (open) | helper core; ours only around suspend | sensor helper (research) | start registers are secure | [cpu-idle-thermal](cpu-idle-thermal.md) |
| DMA | 2x PL330 | yes | pl330 (open) | full | sound, serial, SPI | none | [cpu-idle-thermal](cpu-idle-thermal.md) |
| **Memory, firmware, deep sleep** | | | | | | | [memory-firmware-sleep.md](memory-firmware-sleep.md) |
| Main memory | LPDDR4, 4 GB | partly | rk3399_dmc (open), off; scaling needs closed firmware | 328-928 MHz; ours fixed at 800 | low clock at rest | installed firmware cannot change the clock | [memory-firmware-sleep](memory-firmware-sleep.md) |
| Memory traffic monitor | DFI | unused | rockchip-dfi (open) | bytes per channel; same | input for scaling | needs root | [memory-firmware-sleep](memory-firmware-sleep.md) |
| Boot firmware | Tow-Boot 2022.07 + TF-A 2.6 | yes | open | Rockchip's adds memory scaling | base for sleep and scaling | TF-A 2.6: no memory scaling, GPIO3 cannot wake | [memory-firmware-sleep](memory-firmware-sleep.md) |
| Boot flash | 16 MB SPI NOR, maker not certain | yes | spi-nor (open) | room for two loaders | loader outside the eMMC | none | [memory-firmware-sleep](memory-firmware-sleep.md) |
| RE button | SW1 with analog switches | unknown | hardware only | starts from SD | safe firmware tests | under the cover; not tried | [memory-firmware-sleep](memory-firmware-sleep.md) |
| Deep sleep | RK3399S PMU | yes | PSCI, TF-A (open) | Android 150-160 mW; ours 0.15-0.27 W | long standby | two sleep signals not driven | [memory-firmware-sleep](memory-firmware-sleep.md) |
| PMIC sleep signal | RK818 SLEEP pin | unknown | rk8xx (open) | rails off in sleep; ours probably not | less draw asleep | pin setting unused | [memory-firmware-sleep](memory-firmware-sleep.md) |
| Big-core and GPU regulators asleep | SYR837, SYR838 | no | fan53555 (open) | off in Rockchip's tablet; ours on | less leakage | nobody raises the VSEL pins | [memory-firmware-sleep](memory-firmware-sleep.md) |
| Wake sources | GPIO0, GPIO1, clock chip | partly | gpio-rockchip, TF-A (open) | Rockchip firmware reports all banks; ours 0 and 1 | double tap from sleep | touch is on GPIO3 | [memory-firmware-sleep](memory-firmware-sleep.md) |
| Crash log | ramoops in RAM | unused | ramoops (open) | Android keeps a console copy; ours nothing | reason of a crash | no settings; console copy not built | [memory-firmware-sleep](memory-firmware-sleep.md) |
| Watchdog for experiments | DesignWare | unused | dw_wdt (open) | automatic reset; ours off | memory experiments | not with Rockchip's BL31 until proven | [memory-firmware-sleep](memory-firmware-sleep.md) |
| **Charging, battery, regulators** | | | | | | | [pmic-charging-battery.md](pmic-charging-battery.md) |
| Charger | RK818-3 | partly | rk818_charger (open) | input 3 A; ours about 1.5 A into the cell | charging | current shown at half; no temperature or 80 % limit | [pmic-charging-battery](pmic-charging-battery.md) |
| Fuel gauge | RK818-3, 10 mOhm | partly | rk818_battery (open) | coulomb counter and rest voltage; same | percentage, shutdown | the stored zero can go wrong | [pmic-charging-battery](pmic-charging-battery.md) |
| Battery temperature | thermistor on TS1 | no | driver without its table (open) | current by temperature; ours constant 20.0 C | safe charging | table missing | [pmic-charging-battery](pmic-charging-battery.md) |
| Battery | 3000 mAh, 11.4 Wh | yes | simple-battery (no driver) | 4.35 V; ours 4.30 V, right | power | real capacity not known | [pmic-charging-battery](pmic-charging-battery.md) |
| PMIC regulators | RK818 | yes | rk808-regulator (open) | sleep states; ours prepared | all rails | little to save | [pmic-charging-battery](pmic-charging-battery.md) |
| 5 V output | RK818 boost, OTG switch | unknown | rk808-regulator, tcpm (open) | 0.8 A; ours promises 0.9 | small USB devices | promise above rating | [pmic-charging-battery](pmic-charging-battery.md) |
| Clock chip | RK818 RTC | yes | rtc-rk808 (open) | drift correction; ours without | clock, alarm wake | no drift correction | [pmic-charging-battery](pmic-charging-battery.md) |
| Big-core and GPU converters | SYR837, SYR838 | yes | fan53555 (open) | 6 A; same | voltage scaling | none awake; see deep sleep | [pmic-charging-battery](pmic-charging-battery.md) |
| Fixed converters | SY8088, SY8089, TCS2185, SGM2038 | yes | regulator-fixed (open) | fixed; same | logic, 3.3 V, screen, cameras | logic rail 0.945 V by calculation, cannot scale | [pmic-charging-battery](pmic-charging-battery.md) |
| **USB-C and Power Delivery** | | | | | | | [usb-c-pd.md](usb-c-pd.md) |
| Type-C and PD controller | FUSB302B | partly | fusb302, tcpm (open) | I2C 1 MHz; ours 100 kHz | charging, dock | slow bus, debug reads; answers close to the 15 ms limit | [usb-c-pd](usb-c-pd.md) |
| Power input | RK818 | yes | rk818_charger (open) | 5 V 3 A; same | charging | 9 V would exceed the chip limit | [usb-c-pd](usb-c-pd.md) |
| Power output | RK818 OTG switch | unknown | rk8xx, tcpm (open) | 0.8 A; ours announces 0.9 | USB devices | above rating; not tested | [usb-c-pd](usb-c-pd.md) |
| DisplayPort start | glue to cdn-dp | partly | typec-extcon (open) | megi 7.3 uses HPD; ours ignores it | monitor | late monitor not noticed | [usb-c-pd](usb-c-pd.md) |
| USB3/DP PHY | RK3399 Type-C PHY | yes | phy-rockchip-typec (open) | megi 7.3 switches it off; ours stays on | USB3, DisplayPort | wastes power without a cable | [usb-c-pd](usb-c-pd.md) |
| USB controller | DWC3 | partly | dwc3 (open) | 5 Gbit/s both roles; same | network, disks, keyboards | never sleeps; host role not tested | [usb-c-pd](usb-c-pd.md) |
| USB2 PHY, old chargers | inno-usb2 | yes | phy-rockchip-inno-usb2 (open) | SDP, CDP, DCP; same | right current | blocks PD for up to 1 s | [usb-c-pd](usb-c-pd.md) |
| Cable chip, audio accessory, wet port | FUSB302B | unused | none | possible; ours none | cable limits, dirt warning | no code | [usb-c-pd](usb-c-pd.md) |
| **External monitor** | | | | | | | [displayport.md](displayport.md) |
| DisplayPort transmitter | Cadence DP TX | unused | cdn-dp (open) + closed dptx.bin | 4K60; ours at most 2560x1600 | desktop on a monitor | never tried; 5 s poll, no retry | [displayport](displayport.md) |
| DP over USB-C | FUSB302B, TCPM | unknown | tcpm, typec-extcon (open) | start on HPD; ours on pin setup | one cable for all | a late monitor stays dark | [displayport](displayport.md) |
| Type-C PHY | tcphy0 | partly | phy-rockchip-typec (open) | 4 lanes at 5.4 Gbit/s; same | DP lanes, USB3 | no DP while the phone is the USB device | [displayport](displayport.md) |
| Picture source | VOP little (or big) | unused | rockchip_drm_vop (open) | 4K60 on VOP big; ours VOP little | second screen | wrong refresh rate in many modes | [displayport](displayport.md) |
| Sound over DP | I2S2 or SPDIF | no | driver side only (open) | 8 channels; ours none | sound on a TV | no sound card described | [displayport](displayport.md) |
| HDCP | HDCP block | no | none | 2.2; ours none | protected video | needs keys; not worth it | [displayport](displayport.md) |
| Several monitors (MST) | DP TX | no | none | one stream | none | one monitor at most | [displayport](displayport.md) |
| **Screen and backlight** | | | | | | | [display-backlight.md](display-backlight.md) |
| Display controller, big | VOP big | partly | rockchip_drm_vop (open) | 4 layers, CABC, colour unit, write-back; ours one layer | night light, video layer | no CABC or colour unit in the driver | [display-backlight](display-backlight.md) |
| Display controller, little | VOP little | unused | rockchip_drm_vop (open) | 2560x1600; ours off | external monitor | never tried | [display-backlight](display-backlight.md) |
| Display link | DSI, 4 lanes | yes | dw-mipi-dsi (open) | 1500 Mbit/s a lane; ours 535 | panel | keeps its power domain on | [display-backlight](display-backlight.md) |
| Panel | HannStar HSD060BHW4 | yes | panel-himax-hx8394 (open) | 48 Hz looks possible; ours 60 only | lower rate for films | one fixed rate, no self refresh | [display-backlight](display-backlight.md) |
| Backlight | SY7203DBC | yes | pwm_bl, lth-brightness (open) | brightness by content; ours linear, 100 steps | largest variable load | few low steps; idle dimming undone | [display-backlight](display-backlight.md) |
| **GPU, video, 2D** | | | | | | | [gpu-video-2d.md](gpu-video-2d.md) |
| GPU | Mali-T860 MP4 | yes | panfrost + Mesa (open) | 800 MHz; ours 600 | interface, apps | rail always on; first clock rise 50 ms; no Vulkan | [gpu-video-2d](gpu-video-2d.md) |
| Big video decoder | rkvdec | unused | rockchip_vdec (open) | 4K60 HEVC and VP9; ours listed, not tested | long films, less heat | browsers cannot reach it | [gpu-video-2d](gpu-video-2d.md) |
| Small codec | Hantro VPU2 | partly | hantro_vpu (open) | also JPEG and MPEG-4 decode; ours fewer | film and photos | no JPEG decode | [gpu-video-2d](gpu-video-2d.md) |
| 2D engine | RGA2 | unused | rockchip_rga (open) | rotate, scale, 10 bit; ours without 10 bit | video in landscape | no program uses it | [gpu-video-2d](gpu-video-2d.md) |
| Picture enhancer | IEP | no | none | de-interlace; ours none | television video | not worth a driver | [gpu-video-2d](gpu-video-2d.md) |
| **Touch, sensors, keys, LEDs** | | | | | | | [touch-sensors-keys.md](touch-sensors-keys.md) |
| Touch | Goodix GT1158 | yes | goodix (open) + closed firmware | gestures, glove mode; ours plain touch | double tap, gloves | scans with a dark screen; cannot wake deep sleep | [touch-sensors-keys](touch-sensors-keys.md) |
| Motion sensor | MPU6500 | partly | inv_mpu6050 (open) | FIFO, motion wake; ours polls | rotation, lift to wake | wake threshold not tuned | [touch-sensors-keys](touch-sensors-keys.md) |
| Compass | AF8133J | unused | af8133j (open) | ours raw values only | direction in maps | no calibration, no user | [touch-sensors-keys](touch-sensors-keys.md) |
| Light and proximity | STK3311 | partly | stk3310 (open) | interrupts, 113 klux; ours polls, 1.77 klux | automatic brightness, calls | saturates outdoors; lux 3.7 times too high | [touch-sensors-keys](touch-sensors-keys.md) |
| Volume keys | resistors on ADC 1 | yes | adc-keys (open) | same as Android | volume, shutter | 9.6 interrupts a second in the dark | [touch-sensors-keys](touch-sensors-keys.md) |
| Power key | GPIO0_A5 | yes | gpio-keys (open) | same | wake, lock | double press not set up | [touch-sensors-keys](touch-sensors-keys.md) |
| Headset button | ADC 2 | no | none; Rockchip's is a model | play, answer; ours none | calls, music | pressed is about 0.6 V, not 0 V; needs a driver | [touch-sensors-keys](touch-sensors-keys.md) |
| Vibrator | motor on GPIO3_B1 | yes | gpio-vibra (open) | variable strength; ours on or off | key clicks, calls | no PWM on the pin | [touch-sensors-keys](touch-sensors-keys.md) |
| Status LED | RGB | yes | leds-gpio (open) | dimming; ours on or off | notifications | not kept in sleep | [touch-sensors-keys](touch-sensors-keys.md) |
| Flash LED | AW3641E | partly | leds-sgm3140 stand-in (open) | 860 mA in 8 levels; ours on or off | torch, flash | no driver for the levels | [touch-sensors-keys](touch-sensors-keys.md) |
| Privacy switches | 6 switches | yes | hardware only | same | privacy | software cannot see them | [touch-sensors-keys](touch-sensors-keys.md) |
| **Cameras** | | | | | | | [cameras.md](cameras.md) |
| Image processors | 2x rkisp1 | yes | rkisp1 (open) | 14 Mpixel, wide dynamic range; ours without it | film, photos | WDR unused; no memory priority | [cameras](cameras.md) |
| Rear camera | Sony IMX258, 13 MP | yes | imx258 (open) | 1080p60, 1000x750 at 120; ours 30 fps | photos, film | 60 fps mode never run | [cameras](cameras.md) |
| Front camera | OmniVision OV8858, 8 MP | yes | ov8858 (open) | 3264x2448; same | selfies, video calls | gain error up to 15 % | [cameras](cameras.md) |
| Focus motor | DW9714 | partly | dw9714 (open) | soft landing; ours plain | autofocus | stays powered while the phone is awake | [cameras](cameras.md) |
| Flash and torch | AW3641E | partly | leds-sgm3140 (open) | 860 mA flash; ours a lamp | flash, torch | no levels, not used for photos | [cameras](cameras.md) |
| Exposure, colour, focus | software | yes | camera-ppp, libcamera (open) | Android: closed, factory calibrated | picture quality | no autofocus in libcamera here | [cameras](cameras.md) |
| **Sound** | | | | | | | [audio.md](audio.md) |
| Main codec | ALC5640 | partly | rt5640, simple-card (open) | EQ, AGC, wind filter; ours routing and volume | all sound | no controls for the extras | [audio](audio.md) |
| Microphone | 1 digital microphone | partly | rt5640 (open) | 0 dB meant; ours +30 dB | calls, video | gain at the top; first call may be silent | [audio](audio.md) |
| Loudspeaker | AW8737S | partly | simple-amplifier (open) | 4 power limits; ours only 1.2 W | music, ringtone | no mode control; weak bass | [audio](audio.md) |
| Earpiece | ALC5640 output | unknown | rt5640 (open) | higher gain by datasheet; ours lowest step | calls | not listened to | [audio](audio.md) |
| Headset socket | GPIO4_D4 | partly | simple-card (open) | tells headset from headphones; ours does not | automatic switch | offers a microphone that is not there | [audio](audio.md) |
| Headset button | ADC 2 | no | none | button and type; ours none | play, answer | plain headphones look like a pressed button | [audio](audio.md) |
| Modem codec | ALC5616 | unknown | closed modem firmware | echo profiles; ours never set | calls | profile does not follow the speaker | [audio](audio.md) |
| Bluetooth voice wires | radio PCM to ALC5640 | unused | no link described | voice without the CPU; ours none | headset calls | link and routes missing | [audio](audio.md) |
| Sound over DP | I2S2 or SPDIF | no | driver side only (open) | 8 channels; ours none | sound on a TV | no sound card | [audio](audio.md) |
| Echo cancelling | software | unused | PipeWire, WebRTC (open) | Android: for every call; ours never | internet calls on speaker | nothing loads it | [audio](audio.md) |
| I2S controller | I2S0 | yes | rockchip_i2s (open) | 8 channels, 192 kHz; ours 2 | data to the codec | clock stops in deep sleep | [audio](audio.md) |
| **Wi-Fi and Bluetooth** | | | | | | | [wifi-bluetooth.md](wifi-bluetooth.md) |
| Wi-Fi | CYW43455 | partly | brcmfmac (open) + closed firmware | 2-5 mW listening; ours 100-250 mW | network at rest | awake 2 s after each packet, no filter | [wifi-bluetooth](wifi-bluetooth.md) |
| Wi-Fi bus | SDIO | partly | dw_mmc-rockchip (open) | clock stops at rest; ours never | data | never suspends | [wifi-bluetooth](wifi-bluetooth.md) |
| Wi-Fi wake line | GPIO4_D0 | unused | brcmfmac (open) | Rockchip uses it; ours not | lets the bus sleep | failed on some phones | [wifi-bluetooth](wifi-bluetooth.md) |
| Bluetooth | CYW43455, 5.0 | yes | hci_bcm (open) + closed firmware | 4 Mbit/s; ours 1.5 | headphones, watches | sound not tested | [wifi-bluetooth](wifi-bluetooth.md) |
| Bluetooth wake | GPIO0_A4 | unknown | hci_bcm (open) | wakes from deep sleep; ours armed | keyboard, watch | only a test is missing | [wifi-bluetooth](wifi-bluetooth.md) |
| Bluetooth voice | PCM | unused | none | voice without the CPU; ours none | headset calls | link missing | [wifi-bluetooth](wifi-bluetooth.md) |
| **Modem and GPS** | | | | | | | [modem-gnss.md](modem-gnss.md) |
| Modem | Quectel EG25-G | partly | option, qmi_wwan (open) + closed firmware | LTE Cat 4; ours not used yet | calls, SMS, data | lost at every deep sleep, back after 22 s | [modem-gnss](modem-gnss.md) |
| Airplane pin | GPIO0_B0 | no | eg25-manager (open) | switch; ours stuck in airplane mode | airplane mode | **radio off by mistake at every start** | [modem-gnss](modem-gnss.md) |
| Wake on call or SMS | RI to GPIO0_A1 | unknown | gpio-keys (open) | wakes the phone; ours armed | ringing in sleep | not tested | [modem-gnss](modem-gnss.md) |
| Power-off | PWRKEY, STATUS | no | eg25-manager (open) | 15 uA off; ours forced reset | saving without a SIM | the 30 s wait is too short | [modem-gnss](modem-gnss.md) |
| Call sound | ALC5616 to ALC5640 | unknown | rt5640 (open) | echo profiles; ours unused | calls | microphone gain; no call was made | [modem-gnss](modem-gnss.md) |
| VoLTE | EG25-G | unknown | closed firmware | by carrier profile; ours general | LTE-only networks | not tested | [modem-gnss](modem-gnss.md) |
| SMS and MMS alerts | software | no | ModemManager, Chatty (open) | at once; ours silent | messages | two user services are off | [modem-gnss](modem-gnss.md) |
| GPS | EG25-G | partly | ModemManager (open) + closed firmware | 4 systems, 2.5 m; ours GPS and GLONASS | maps | no fix yet; no outdoor test | [modem-gnss](modem-gnss.md) |
| **Storage** | | | | | | | [storage.md](storage.md) |
| eMMC | FORESEE, 115 GiB, eMMC 5.1 | yes | sdhci-of-arasan, cqhci (open) | HS400; ours HS200, 138 MB/s | system disk | 2 s awake after each access; no TRIM | [storage](storage.md) |
| microSD | DesignWare | partly | dw_mmc-rockchip (open) | about 75 MB/s; ours 25 | photos, test systems | no UHS; card power cannot be cut | [storage](storage.md) |
| SPI NOR | 16 MB, ID 25 70 18 | yes | spi-nor (open) | 133 MHz quad; ours 50 MHz single | boot loader | none that matters | [storage](storage.md) |
| Swap | zram 2 GB + 4 GB file | yes | zram (open) | Android: lz4 or zstd; ours lzo-rle | more apps in memory | swappiness left at 60 | [storage](storage.md) |
| File system | ext4 | partly | ext4 (open) | batched writes; ours defaults | fewer wakes | no TRIM; not encrypted | [storage](storage.md) |
| **Pogo pins and unused blocks** | | | | | | | [expansion-and-unused.md](expansion-and-unused.md) |
| Board thermistor | NTC on ADC 0 | unused | ntc_thermistor (open) | skin temperature; ours not read | limits by touch heat | not in the device tree | [expansion-and-unused](expansion-and-unused.md) |
| Pogo pins | I2C5, 5 V | unused | rk3x-i2c (open) | 1 MHz; ours default speed | covers | cannot wake deep sleep | [expansion-and-unused](expansion-and-unused.md) |
| Keyboard case | EM85F684A, IP5209 | unknown | pinephone-keyboard, ip5xxx (open) | with manager 1.5 A; ours without | keys, 3 times the battery | manager not built; not tested | [expansion-and-unused](expansion-and-unused.md) |
| LoRa cover | SX1262 | unknown | user space (open) | 0 dBm qualified | messages without a network | no kernel driver; not tested | [expansion-and-unused](expansion-and-unused.md) |
| Fingerprint cover | PixelAuth P2SD | unknown | draft only | unlock; ours none | unlock | no libfprint driver | [expansion-and-unused](expansion-and-unused.md) |
| Qi cover | HL6111 | unknown | none | 5 W | **do not use** | fire risk with a USB charger | [expansion-and-unused](expansion-and-unused.md) |
| USB host port 0 | EHCI/OHCI 0 | unused | ehci-platform (open) | 480 Mbit/s; not wired | nothing | a clock stays on | [expansion-and-unused](expansion-and-unused.md) |
| Debug port | UART2 on the socket | yes | 8250_dw (open) | 1.5 M baud; ours 115200 | finding hangs | login prompt keeps it awake | [expansion-and-unused](expansion-and-unused.md) |
| ADC | SARADC, 6 channels | partly | rockchip_saradc (open) | 3 wired; ours 1 used | temperature, headset | two channels not described | [expansion-and-unused](expansion-and-unused.md) |
| PWM | PWM0-3 | partly | pwm-rockchip (open) | motor and LED not on PWM pins | vibration strength | CONFIG_PWM_GPIO off | [expansion-and-unused](expansion-and-unused.md) |
| Crypto engines | 2 units | unused | rk3288-crypto (open) | the CPU does it itself | none | none | [expansion-and-unused](expansion-and-unused.md) |
| Cortex-M0 cores | 2x M0 | unused | TF-A (open) | always-on helper; ours idle | helper | program must come from TF-A | [expansion-and-unused](expansion-and-unused.md) |
| PCIe, HDMI, eDP, 2nd Type-C PHY, FM, NFC | RK3399, Wi-Fi module | no | off | not wired | nothing | none | [expansion-and-unused](expansion-and-unused.md) |
| GMAC, I2S1, SPDIF, parallel camera | RK3399 | no | off | not wired | nothing | none | [expansion-and-unused](expansion-and-unused.md) |
| Picture enhancer | IEP | no | Rockchip kernel only | television video | nothing here | none | [expansion-and-unused](expansion-and-unused.md) |
| **Touch interface** | | | | | | | [ux-interaction.md](ux-interaction.md) |
| Home and top panel gestures | phoc | partly | phoc (open) | Android: keeps the finger's speed; ours a fixed curve | home, panels | jump at the start, hard flick needed | [ux-interaction](ux-interaction.md) |
| Lock screen, PIN | phosh | partly | phosh (open) | unlocks at the last digit; ours needs OK | unlocking | message text always shown | [ux-interaction](ux-interaction.md) |
| Notifications, quick settings | phosh | partly | phosh (open) | reply in place; ours no | messages, toggles | useful tiles are off | [ux-interaction](ux-interaction.md) |
| Keyboard | stevia | partly | stevia (open) | always suggestions, glide; ours rarely | typing | the switch is not saved | [ux-interaction](ux-interaction.md) |
| Vibration | motor | partly | feedbackd (open) | short, variable; ours 45 ms | key clicks | no strength | [ux-interaction](ux-interaction.md) |
| Rotation | phosh, phoc | partly | phosh (open) | animated; ours a hard switch | video | slow relayout | [ux-interaction](ux-interaction.md) |
| Quick switch, back, one hand | software | no | drafts only | all three; ours overview only | one-handed use | drafts do not fit 0.49 | [ux-interaction](ux-interaction.md) |
| Screenshot | phosh | partly | phosh (open) | two buttons; ours power menu | screenshots | no key combination | [ux-interaction](ux-interaction.md) |
| GPU priority for the interface | Mali-T860 | no | panfrost (open) | kernel 6.19 has it; ours 6.18 | smooth panels | needs a whole new kernel | [ux-interaction](ux-interaction.md) |
| **System behaviour** | | | | | | | [ux-system.md](ux-system.md) |
| Sleep after screen off | software | partly | gsd-power, phosh, logind (open) | seconds; ours 10 minutes | battery life | no rule "sleep soon after dark" | [ux-system](ux-system.md) |
| Messages in sleep | RK818 clock | no | waked, phosh (open) | Android: push and windows; ours none | mail and chat at night | each wake lights the screen | [ux-system](ux-system.md) |
| Background apps | kernel freezer | unused | cgroup v2 (open) | frozen after 10 s; ours never | heavy apps at no cost | many apps share one group | [ux-system](ux-system.md) |
| Low memory | zram, MGLRU | partly | kernel, systemd-oomd (open) | ends apps early; ours waits | no long freezes | protection is off | [ux-system](ux-system.md) |
| Battery saver | software | no | power-profiles-daemon (open) | less light, speed, background; ours nothing | low battery | the switch does nothing | [ux-system](ux-system.md) |
| Background services | software | yes | systemd (open) | on demand; ours 28 + 38 services | fewer wake-ups | card reader service polls without a reader | [ux-system](ux-system.md) |
| Boot | software | yes | make-initrd, systemd (open) | not compared; ours 33.3 s | rare | unused parts in the initrd | [ux-system](ux-system.md) |
| Emergency calls | EG25-G | unknown | phosh, gnome-calls (open) + closed firmware | always there; ours off | safety | leave off until the modem works | [ux-system](ux-system.md) |
| Camera key, torch key, face down | software | unused | phosh, iio-sensor-proxy (open) | all three; ours none | quick access | not set up | [ux-system](ux-system.md) |
| Heat messages | SoC sensor | no | kernel thermal (open) | warns and dims; ours silent | understandable slowdowns | no user space part | [ux-system](ux-system.md) |

## Power: what is known

Whole phone from the battery, unless noted otherwise. megi's figures are from his [log 081](https://xnux.eu/log/081.html) and other notes, linked in the documents.

| State or part | Power | Source |
|---|---|---|
| Awake, screen off | 2.3 W | [M] |
| Awake, screen at the lowest light / at 30 % | 2.8 / 3.2 W | [M] |
| Deep sleep | 40-70 mA, about 0.15-0.27 W | [M], coarse |
| megi's phone: awake, screen off | 1.5 W at 800 MHz memory clock, 1.0 W with memory scaling | [D] |
| megi's phone: `s2idle` / deep sleep | 1.25 W / 177 mW | [D] |
| Factory Android: deep sleep | 150-160 mW | [D] |
| Backlight, lowest to full light | about 1.5 W | [D] |
| Memory at a fixed 800 MHz instead of scaled | about 0.5 W | [D] |
| Wi-Fi, screen off | 0.1-0.25 W, of which 0.05-0.14 W could be saved | [M], [I] |
| USB3 PHY and controller that stay on | up to 0.1 W | [M] |
| Modem at rest | about 7 mW | [D] |
| Regulators' own use | about 4 mW | [D] |
| Bus and fabric clocks (CCI 594 MHz and others) | not measured | [?] |

**About 0.5 W with the screen off has no known owner.** This phone takes 2.3 W, megi's takes 1.5 W with the same memory clock. Of the 0.8 W between them the parts above explain about 0.3 W [I]. Memory scaling would lower the total, but it does not explain this difference.

The next step is a series that was never done: cable out, screen off, switch off one block at a time in the order A-B-A, and write down the battery current each time.

## Documents

- [cpu-idle-thermal.md](cpu-idle-thermal.md): cores, idle states, heat, watchdog, bus clocks
- [memory-firmware-sleep.md](memory-firmware-sleep.md): memory clock, boot firmware, deep sleep, crash log
- [pmic-charging-battery.md](pmic-charging-battery.md): charging, gauge, all regulators, I/O voltages
- [usb-c-pd.md](usb-c-pd.md): cable detection, Power Delivery, roles
- [displayport.md](displayport.md): external monitor over USB-C
- [display-backlight.md](display-backlight.md): display controller, panel, light
- [gpu-video-2d.md](gpu-video-2d.md): Mali GPU, video decoders, 2D engine
- [touch-sensors-keys.md](touch-sensors-keys.md): touch, motion, compass, light, keys, LEDs
- [cameras.md](cameras.md): both cameras, image processor, focus, flash
- [audio.md](audio.md): codec, microphone, speaker, headset
- [wifi-bluetooth.md](wifi-bluetooth.md): radio, its bus and power
- [modem-gnss.md](modem-gnss.md): calls, SMS, data, GPS
- [storage.md](storage.md): eMMC, microSD, SPI flash, swap, hibernation
- [expansion-and-unused.md](expansion-and-unused.md): pogo pins, covers, debug port, blocks not in use
- [ux-interaction.md](ux-interaction.md): gestures, lock screen, keyboard, vibration
- [ux-system.md](ux-system.md): sleep rules, messages, background apps, encryption, updates
