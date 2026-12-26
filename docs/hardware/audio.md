# Audio

One Realtek ALC5640 codec does everything: earpiece, headphones, microphones, the call path to the modem and, through an AW8737S amplifier, the loudspeaker. Our kernel has the routing, but none of the chip's sound processing, no headset button, no DisplayPort sound and no hardware Bluetooth audio.
The largest faults found are gain settings: the microphone runs at +30 dB, and the speaker volume goes 12 dB above full scale. The first is a setting; the second needs a rebuilt codec module, not a whole new kernel.

Marks: [M] read on the phone, [C] read in code, [D] datasheet or schematic, [I] inference, [?] not established. No sound was played or recorded for this document, so nothing here says how it sounds.

## What it is

| Part | Where and how it is wired | Rails |
|---|---|---|
| **ALC5640** (U43), sheet 22 | I2C1 address 0x1c. I2S0 (GPIO3_D0-D7) is AIF1. MCLK comes from GPIO4_A0. AIF2 goes to the Bluetooth PCM pins. The IRQ pin (40) is **not connected** [D] | AVDD/CPVDD 1.8 V from LDO U122 (fed by vcca3v0_codec), MICVDD 3.0 V, DBVDD vcca1v8_codec, SPKVDD 5 V (vcc5v0_sys), core 1.2 V from the internal LDO [D] |
| **ALC5616** (U41), sheet 20 | Sits on the modem's own I2C and PCM; the modem programs it (`AT+QDAI=3,...`). Analogue pairs to the ALC5640. Its MCLK link from the SoC (R194) is not fitted, so it needs no clock from us [D] | vcc1v8_codec, vcca3v0_codec, both always on [M] |
| **AW8737SCSR** (U5), sheet 22 | Class K amplifier. Both headphone outputs are summed into one input (15 nF + 3 kOhm each). SHDN is GPIO0_B3 [D] | vcc5v0_sys [D] |
| Earpiece | ALC5640 class-D output SPO_L [D] | |
| Main microphone | One digital (PDM) microphone on the USB board, sheet 23, to DMIC1; clock from pin 41 [D] | |
| Headset jack (J11) | HP_L/HP_R through an UM4717 switch: privacy switch 6 selects headphones or debug UART. Microphone to IN2P, bias 2.2 kOhm from MICBIAS1 [D] | |
| Plug detect | GPIO4_D4, low = plugged [D]. Reads high with nothing plugged [M] | |
| Headset button | HP_HOOK: microphone line through 10 k to ADC_IN2, with 10 k to ground and 10 k to 1.8 V [D] | |

There is only one built-in microphone, so two-microphone noise reduction as on an iPhone is impossible on this hardware [D].

## What it can do

| Capability | By datasheet / Android | In our kernel | Used here now |
|---|---|---|---|
| Playback, capture | 8-192 kHz, 24 bit, two I2S ports [D] | AIF1 only in the card [M] | HiFi profile [M] |
| 7-band equalizer (DAC or ADC path) | yes, registers B0h/B1h and PR-A0h up [D] | register names only, no controls [C] | no |
| DRC / AGC with noise gate | yes, B4h-B6h: pre-gain 0..28.5 dB, limiter 0..-46.5 dB, gate -36..-82.5 dB [D] | names only [C] | no |
| Wind filter | adjustable high-pass; the automatic detector needs two microphones [D] | default value only, no control [C] | fixed default |
| SounzReal (bass, treble, headphone 3D) | CFh-D2h [D] | 3D register name only [C] | no |
| Noise cancelling for headphones (SNC) | yes, but it needs a microphone at the headphone, which a normal headset does not have [D][I] | an "ANC" switch, but no code sets the block up [C] | off [M] |
| Soft volume, zero crossing | D9h [D] | no control [C] | default |
| Amplifier power limit | 1.2 / 1.0 / 0.8 / 0.6 W at 8 Ohm, chosen by 1-4 pulses on SHDN [D] | `simple-audio-amplifier` gives one edge = 1.2 W [C] | 1.2 W mode |
| Headset or headphones? Button? | Rockchip's Android driver does both with one GPIO and one ADC channel, the wiring we have [C]. The codec can also do it itself: its MICBIAS1 short-current detector (93h, BEh) sees plain headphones and a pressed button [D] | the codec driver has ready functions for that detector (`rt5640_detect_headset()`), but nothing calls them on this phone [C] | "Headphones Jack" only [M] |
| Bluetooth call audio in hardware | AIF2 wired to the radio [D] | no link in the device tree [M] | no |
| DisplayPort sound | I2S2 or SPDIF to the DP block [C] | codec side present, no card [M] | no |
| Echo cancelling in calls | in the modem, `AT+QAUDMOD` modes [D] | - | mode never set by our configuration [M] |
| Echo cancelling for internet calls | - | PipeWire echo-cancel module with WebRTC installed [M] | no such filter running [M] |
| Power, everything off | under 100 uW [D] | codec is kept in "Standby" [M] | |
| Power, headphone playback of silence | up to 5 mW [D] | | |
| Amplifier on, no signal | 10 mA typical, 15 mA maximum at 4.2 V [D] | off when unused [C] | |

## Driver

- `sound/soc/codecs/rt5640.c` (codec), `simple-amplifier.c`, `sound/soc/rockchip/rockchip_i2s.c`, `simple-card`. All open source, no firmware blobs. The modem's own audio processing is closed firmware.
- **Mainline**: a good codec driver, including headset and button detection. Its full version needs the codec's IRQ pin, which is not wired here, but `rt5640_detect_headset()` is exported for other drivers and only reads a register [C]. The mainline PinePhone Pro device tree has no sound card at all [C].
- **megi 7.3**: the most complete for this phone. It adds the card, supplies, a direct modem-to-output switch (`BST3`), input mixer gains, differential switches, safer bit-clock handling, and a way to describe jack pins. It also sets `idle_bias_on`, which keeps the codec's reference voltages up all the time [C].
- **Ours (6.18.29-pine-alt1)**: megi's controls are present (`OUT MIXL BST3 Switch`, `RECMIXL ... Gain`) and the state is "Standby", which matches `idle_bias_on` [M]. megi's 6.18 driver has the same additions as his 7.3 one, except in how it treats a 0 Hz clock request (gap 6) [C].
- **Rockchip BSP 4.4 / 4.19**: an older codec driver. 4.4 uses `idle_bias_off`. Neither has equalizer or DRC code for this chip [C]. What it has more: `drivers/headset_observe` (headset type and button by ADC) and ready cards for DP sound [C].
- Mainline also has `aw8738.c`, which sends the mode pulses our AW8737S expects (2 us steps; the datasheet allows 0.75-10 us) [C][D]. It is not enabled in our configuration [M].

## Gaps

**1. The microphone is at +30 dB.** `ADC Capture Volume` reads 127 of 127 = +30 dB [M]. The sound profile asks for 47 = 0 dB, but the source volume in WirePlumber is 1.0 (its default, and also the value saved for this microphone) [M], and 1.0 means the top of the hardware range. In the call profile the file itself writes 160, which is out of range although its comment says 0 dB [M].
What is the right level is not settled. In March 2023 a user found 47 much too quiet in calls and 160 good. In December 2023 postmarketOS lowered the call value from 160 to 0 (= -17.6 dB), because the microphone was "way too sensitive" since about kernel 6.5. So +30 dB is very probably too much for a 6.18 kernel [I], but the best value must be found by listening. This also affects video recording.

**2. The speaker volume goes 12 dB over full scale.** The headphone volume has a range up to +12 dB [M], and PipeWire's 100 % means that top. Two readings fit: 15 % on the slider gives step 7 = -36 dB [M]. So 0 dB is at about 63 %; above that the codec clips [I]. With 8 Ohm and full-scale music the amplifier reaches its 1.2 W limit already at about 36 % [I]; more only compresses the sound.

**3. The amplifier has only its default 1.2 W limit.** The speaker's rating is not known [?]. No other speaker protection exists: this amplifier does not measure the speaker [D].

**4. The amplifier cannot play deep bass.** With 15 nF and 3 kOhm the datasheet gives a 542 Hz corner for one input [D]; with both inputs driven it is about 290 Hz [I]. A bass boost for the speaker only wastes headroom.

**5. No headset type and no button.** Plain headphones and a headset both appear as "Headphones Jack", and both the `Headphones` and `Headset` entries follow it [M]. So plain headphones offer a microphone that does not exist, with higher priority than the built-in one.
The levels on ADC_IN2, by the drawing [D][I]: the pin has 10 k to 1.8 V (sheet 8), 10 k to ground and 10 k to the microphone line (sheet 22). With nothing plugged and the bias off this is a 1:1 divider, about 0.9 V; the phone reads a steady 504 = 886 mV [M]. When the button shorts the microphone line, the pin does not go to 0 V but to about **0.6 V, raw 340**. With a headset and the bias on it rises above 0.9 V.
A simple `adc-keys` node is not enough: plain headphones short the same line to ground all the time, give the same 0.6 V and would look like a key held down [D][I]. A threshold near 0 V would never see the button. Nothing was plugged in to check these levels [?].

**6. The microphone clock may be wrong in the first call after boot.** The call path runs with no stream open. The driver sets the microphone clock from the last stream's clock, which is 0 until some stream has been opened; then `set_dmic_clk()` fails and the divider stays at its reset value /2 [C], about 5.6 MHz [D], while the driver's own limit is 1.536 MHz [C]. A forum user shows this message at 44 s after boot ("Failed to set DMIC clock"). In megi's 6.18 driver the value survives after a stream closes, so the fault is limited to that first call, and the sound server may already have opened a stream at login [C][I]. **From 7.x on it gets worse**: that driver clears the clock each time the last stream closes, so every call without a stream would fail to set it [C]. Effect on a real call: not tested [?].
This is not the only suspect for a silent call. The other one is the codec's master clock, whose rate may be wrong after a **deep sleep** ([modem-gnss.md](modem-gnss.md), gap 7). They are two different mechanisms, divider and clock rate; neither was tested here, and a test must cover both: a first call after boot and a call straight after waking.

**7. Wrong labels for the earpiece amplifier.** The control `Class D SPK Ratio Control` lists 1.66x, 1.83x, 1.94x ... 2.77x, but the datasheet starts at 1.94x and ends at 3.30x [C][D]. The profile picks step 0 = 1.94x, which is meant for a 3.0 V supply. Our supply is 5 V, for which the datasheet asks 3.30x, also the chip's reset value [D]. Biktor's profile uses step 5 (2.44x) and says that steps 0-4 give a lot of background noise.

**8. Echo.** The modem has separate echo and noise settings for handset, headset and loudspeaker [D]. Our modem configuration sets only `QDAI` [M], so the loudspeaker uses the same setting as the ear. A forum user reports echo on the far side; for him it depended on the call profile too.

**9. The amplifier runs on after each sound.** WirePlumber closes the device after 5 s idle, then ASoC waits another 5000 ms [M]. With 10-15 mA that is up to about 0.6 J per notification [I]. Small, but simple to cut.

**10. Audio threads are not real-time.** `CONFIG_RT_GROUP_SCHED=y` makes the kernel refuse real-time priority [M]. Dropouts under load are the risk.

**11. The SoC must stay awake in a call only for a clock.** Voice does not pass through the SoC [C]. But the digital microphone and the converters need MCLK from it, and the codec driver switches the codec off in suspend [C]. So a call costs the full awake power.

**12. DisplayPort and Bluetooth PCM** have no card or link (see the table).

## What it can be used for

- Louder and cleaner loudspeaker without new hardware for music and other CPU audio: equalizer plus DRC. In a call the far voice reaches the loudspeaker by an analogue path that bypasses these blocks [M][C].
- Even microphone level in calls and videos: hardware AGC and noise gate, no CPU cost.
- Headset button for music and calls, and correct choice of microphone.
- Sound on a monitor or TV over USB-C.
- Calls on a Bluetooth headset without CPU work.
- Not possible: noise reduction with two microphones, stereo loudspeakers, a safe "smart amplifier".

## Improvements

Ordered by worth. "Hands" means someone must listen or plug something in.

1. **Lower the microphone from +30 dB; start at 0 dB.** At once, no root: `wpctl set-volume @DEFAULT_AUDIO_SOURCE@ 0.32` (cubic scale: 0.32 = -29.7 dB, so +30 becomes 0). WirePlumber saves this for the built-in microphone, so it lasts. For new installations: a file in `/etc/wireplumber/wireplumber.conf.d/` with `wireplumber.settings = { device.routes.default-source-volume = 0.32 }`; it works only where no volume was saved yet, and it applies to every new source, so USB and Bluetooth microphones would also start quieter. In `VoiceCall.conf` change both `160` to `47`, so that the file agrees with its own comment.
   Gain: no clipping [I]; the amount by ear is unknown. Risk: too quiet in calls, as one user saw with 47 in 2023; then try 0.45 (about +9 dB) or 0.6 (about +17 dB). Test: record speech at 30 cm at each setting and compare the peaks, then a real call, reading `amixer -c0 cget name='ADC Capture Volume'` during it. Hands: yes.
2. **Stop the volume at 0 dB.** In `rt5640.c` replace the `HP Playback Volume` line by `SOC_DOUBLE_RANGE_TLV("HP Playback Volume", RT5640_HP_VOL, RT5640_L_VOL_SFT, RT5640_R_VOL_SFT, 8, 39, 1, out_vol_tlv)`. Do **not** just change the maximum 39 to 31: the register counts downwards, so that would keep +12 dB and cut off the quiet end instead [C]. The profile's value 31 stays 0 dB. The slider then covers only useful steps. Gain: no clipping at the top [I]. Risk: saved slider positions become 12 dB quieter once, and quiet recordings lose up to 12 dB; DRC (item 4) gives it back properly. Test: 1 kHz tone at 60, 80, 100 %, recorded with another phone. Needs a module; hands.
3. **Modem echo modes.** Read `AT+QAUDMOD?` first. Send `AT+QAUDMOD=0` for the earpiece, `1` for a headset, `2` for the loudspeaker, when the call audio route changes. This needs a small addition to eg25-manager, which owns the port. Gain: less echo [D says the profiles exist; the effect is not established]. Risk: the modem saves the value, so note the old one. Test: a call on the loudspeaker to another phone. Hands and a SIM.
4. **Open the hardware equalizer, DRC/AGC and wind filter.** Add controls to `rt5640.c`: enable and direction (B4h[15:14]), pre-gain (B5h[4:0]), post-gain (B5h[13:8]), limiter (B6h[11:7]), noise gate (B6h[4:0], [15:12]), update bit (B4h[13]); wind filter (D3h, PR-6Eh); equalizer enables (B1h) with the coefficients (PR-A0h and up) as one byte control. The rate field (B4h[7:5]) must follow the sample rate. Then set per use in UCM: DRC and equalizer for the loudspeaker in the HiFi profile, AGC with noise gate for the microphone in calls. DRC and AGC share one block, so only one works at a time; the equalizer too is on either the playback or the record path [D].
   Gain: louder media, steady microphone level, no CPU use; the AGC works in calls, where PipeWire cannot. It does not change the far voice in a call, which is analogue. Risk: pumping or noise from bad values; do not boost below about 300 Hz. Test: first by hand, as root, with music playing at 48 kHz (`i2cset` sends the low byte first, so the bytes are swapped): `i2cset -f -y 1 0x1c 0xb5 0x041f w` (+6 dB), `... 0xb6 0x0001 w` (limiter -3 dB), `... 0xb4 0x2662 w` (DRC on); undo with `0xb4 0x0622`, `0xb5 0x001f`, `0xb6 0x0000`. Then port. Needs a module; hands.
   Quick alternative for media only: a PipeWire filter-chain equalizer; the module is installed.
5. **Headset type and button.** Two ways. (a) The codec's own detector: on plug-in call `rt5640_set_ovcd_params()`, `rt5640_enable_micbias1_for_ovcd()` and `rt5640_detect_headset()`, all exported by our driver version [C]. Set `realtek,over-current-threshold-microamp = <600>`: with 2.7 V and 2.2 kOhm a short gives only 1.2 mA, below the driver's default of 2000 uA [D][I]. (b) The idea of `rk_headset_irq_hook_adc.c`: switch MICBIAS1 on, wait 200 ms, read ADC_IN2; about 0.6 V (raw 340) = plain headphones (bias off again), clearly above 0.9 V (raw 510) = headset [I]. Rockchip's thresholds are for another voltage and must be measured again.
   For the button, poll the ADC every 100-200 ms only while a headset is in, and report KEY_PLAYPAUSE. Report `Headset Microphone Jack` separately and use it in UCM. Gain: works like any Android phone. Cost: about 0.4 mA of bias only while plugged [I]. Risk: wrong thresholds. Test: headset, plain headphones, button. Needs a module; hands.
6. **Fix the microphone clock.** In `set_dmic_clk()`, if `sysclk` is 0, use `clk_get_rate(rt5640->mclk)`. A few lines, worth sending upstream. Gain: a defined clock in the first call after boot, and in every call on 7.x kernels. Risk: low. Test: after a reboot, make a call before any sound and look for the message. Needs a module.
7. **Real-time audio.** Add `rt_group_sched=0` to the kernel command line. Gain: fewer dropouts [I]. Risk: low. Test: play music and compile; compare the ERR column of `pw-top`.
8. **Fewer wake-ups with music and the screen off.** Now the limit is 2048 samples and the default 1024, about 47 wake-ups a second [M][I]. Allow `default.clock.max-quantum = 8192` and ask for 8192 only for streams with `media.role = Music`: about 6 a second. Gain: unknown, must be measured. Risk: slower reaction to pause and volume. Test: 10 minutes of music with each setting, battery current.
9. **Echo cancelling for internet calls.** Load PipeWire's echo-cancel module with the WebRTC library only while a call application records. Always on would cost power. Gain: usable loudspeaker in such calls [I]. Risk: CPU load. Test: `pw-top` and a test call.
10. **Simpler call routing.** In `VoiceCall.conf` replace `RECMIXR BST3` + `OUT MIXR REC MIXR` with `OUT MIXR BST3 Switch` (present on the phone [M]). The modem signal then passes fewer stages. Biktor's profile does this. Do not copy its "ANC" switches: the block is never set up. Gain: less noise [I]. Needs a call.
11. **Correct earpiece gain.** Fix the label table in `rt5640.c` (1.94x ... 3.30x) and try steps 5 and 10 with a lower `Speaker Playback Volume`. Fixing the labels breaks profiles that name the old ones: ours sets `1.66x`, so change both together. Gain: less hiss or distortion [I]. Risk: too loud at the ear; start low. Hands.
12. **Amplifier mode.** Enable `CONFIG_SND_SOC_AW8738` and use `compatible = "awinic,aw8738"; mode-gpios = <&gpio0 RK_PB3 GPIO_ACTIVE_HIGH>; awinic,mode = <2>;`. The pins are named `IN`/`OUT`, so the card's routing must change too. Gain: a lower, safer limit (1.0, 0.8 or 0.6 W); less peak current. Risk: slightly quieter. The datasheet text says that mode 4 turns the limiter off, while its table gives 0.6 W, so avoid mode 4.
13. **DisplayPort sound.** Enable `i2s2`, add a second `simple-audio-card` with cpu `<&i2s2>` and codec `<&cdn_dp 0>`, plus a small UCM file. Rockchip's own tree feeds HDMI and DP from I2S2, through its own card driver [C]. Risk: low when no monitor is connected. Depends on working DP video. Needs a new device tree and a monitor.
14. **Shorter amplifier tail.** `echo 500 > /sys/devices/platform/rt5640-sound/ff880000.i2s-rt5640-aif1/pmdown_time` at boot (root). Gain: about half of the tail in gap 9. Risk: a click between sounds.
15. **Bluetooth calls in hardware.** `brcm,bt-pcm-int-params` for the radio, a codec-to-codec link to AIF2, and new UCM routes. A large job; do it only after ordinary calls are good.
16. **Codec fully off when idle.** Remove `idle_bias_on`. The gain is below 5 mW of about 2300 mW [D][I], and megi enabled it on purpose or for a reason not known to us [?]. Low priority.

A larger idea, not proven: let the SoC sleep during a call. The way from the modem to the ear is analogue, and a wired headset microphone could also go to the modem without converters [D]. The built-in microphone is digital and needs a clock, which stops in sleep. So at best this works for wired headsets, and the driver must leave the codec running in suspend. The codec driver also knows an internal RC clock (`RT5640_SCLK_S_RCCLK`) [C]; whether it can run the digital microphone path well enough is not established [?].

## Sources

- Phone schematic, sheets 8, 20, 22, 23: https://files.pine64.org/doc/PinePhonePro/PinephonePro-Schematic-V1.0-20211127.pdf
- ALC5640-VB datasheet 0.91 (copy attached to a forum post): https://forums.developer.nvidia.com/t/the-audio-alc5640-cant-work-on-i2s0-and-i2c2-for-xaiver-nx/179617
- AW8737S datasheet V1.2: https://doc.awinic.com/doc/DS_AW8737SCSR_EN_V1.2.pdf
- Quectel AT commands manual V2.0, chapter 12: https://wiki.pine64.org/wiki/File:Quectel_EC2x%26EG9x%26EG2x-G%26EM05_Series_AT_Commands_Manual_V2.0.pdf
- Mainline codec driver: https://github.com/torvalds/linux/blob/master/sound/soc/codecs/rt5640.c
- Mainline amplifier driver: https://github.com/torvalds/linux/blob/master/sound/soc/codecs/aw8738.c
- DMIC divider: https://github.com/torvalds/linux/blob/master/sound/soc/codecs/rl6231.c
- megi's codec driver: https://codeberg.org/megi/linux/src/branch/orange-pi-7.3/sound/soc/codecs/rt5640.c
- megi's 6.18 codec driver: https://codeberg.org/megi/linux/src/branch/orange-pi-6.18/sound/soc/codecs/rt5640.c
- megi's simple-card changes: https://codeberg.org/megi/linux/src/branch/orange-pi-7.3/sound/soc/generic/simple-card-utils.c
- Rockchip headset driver: https://github.com/rockchip-linux/kernel/blob/develop-4.19/drivers/headset_observe/rk_headset_irq_hook_adc.c
- Rockchip HDMI/DP card: https://github.com/rockchip-linux/kernel/blob/develop-4.19/arch/arm64/boot/dts/rockchip/rk3399-android.dtsi
- Microphone level reports: https://gitlab.com/pine64-org/pine64-alsa-ucm/-/issues/5 and https://gitlab.com/postmarketOS/pmaports/-/merge_requests/4630
- Biktor's call profile: https://github.com/Biktorgj/pine64-alsa-ucm/tree/master/ucm2/PinePhonePro
- DMIC clock message: https://forum.pine64.org/printthread.php?tid=17093 ; echo reports: https://forum.pine64.org/showthread.php?tid=19428
