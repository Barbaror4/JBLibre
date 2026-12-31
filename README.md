# JBLibre • DSP bypass on my JBL Flip 7 RS

I tried the old **Bluetooth + Volume Down** trick. My Flip 7 just got quieter. :)

I ended up cutting open a USB-C plug and soldering on three wires. On my RS, I can now switch between normal processing and what people call **LFM** from a Windows PC. The speaker still runs stock firmware. I also built a one-button STM32 dongle.

**You need a custom UART lead.** An ordinary USB cable and the app alone won't do it. I've tested one speaker, first on **0.7.0.4** and then on **0.7.6.0**.

[USB board](#where-i-found-the-uart) · [My lead](#my-usb-c-lead) · [UART logs](#what-the-speaker-sent-back) · [Key board](#the-key-board) · [Windows](#desktop-app) · [STM32 v5.3](#stm32-dongle-v53) · [Compatibility](#compatibility) · [USMI thread](https://usmi.mybb.ru/viewtopic.php?id=97#p4715)

> [!WARNING]
> **Bypass can permanently damage the speaker.** I haven't established a safe volume or frequency range. I don't know how much protection remains against excessive woofer travel (Xmax), overheating or amplifier overload. The voice coil, suspension and passive radiators can all be damaged.
>
> Pause playback and turn the volume all the way down before switching. Avoid loud playback, sustained tones and bass sweeps. Switching back can't undo physical damage.
>
> **Closing the app or unplugging the lead leaves the last request in place.** A cached flag or LED can be stale after a restart or a lost reply. If the result is unclear, keep playback paused. A second click could turn bypass **on**.

**[Download JBLibre 0.5.3 for Windows x64](https://github.com/Barbaror4/JBLibre/releases/download/v0.5.3/JBLibre-0.5.3-Windows-x64.exe)** · [SHA-256](https://github.com/Barbaror4/JBLibre/releases/download/v0.5.3/SHA256SUMS.txt) · [Release notes](https://github.com/Barbaror4/JBLibre/releases/tag/v0.5.3) · [Other downloads](#downloads)

## Where I found the UART

The clue was in the *JBL Flip 7 service manual*, version 1.0, December 2024. Check the cover before following the pin numbers. It says **S/N starting from GG**. Mine is an **RS**. I used the GG drawing to decide where to look, then checked both directions on my own speaker.

[![USB Board SCH, a redraw of the GG connector J1. A2 and B2 carry BT_UART1_TX. A11 and B11 carry BT_UART1_RX.](docs/bench/gg-usb.svg)](docs/bench/gg-usb.svg)

On page 20, follow the names at the ends of the wires. **BT_UART1_TX** goes to A2 and B2. **BT_UART1_RX** goes to A11 and B11. The nearby `USB_WATER_RX` lines belong to moisture detection. I left those alone.

I redrew the signal connections to make the labels readable. J1 is the socket on the GG board. The next diagram shows the cable I actually used.

## My USB-C lead

Both signal pads read about **3.11 V** on my multimeter. That left me with two identical readings and no idea which wire was TX. The metal shell on my salvaged plug was isolated from ground, too. I used the large pad marked **G**.

<p>
  <a href="docs/lead/flip7-rs.png"><img src="docs/lead/flip7-rs.png" width="32%" alt="My purple Flip 7 RS with the salvaged plug in its USB-C socket"></a>
  <a href="docs/lead/pad-side.png"><img src="docs/lead/pad-side.png" width="32%" alt="Four large pads on the plug with the speaker above it"></a>
  <a href="docs/lead/component-side.png"><img src="docs/lead/component-side.png" width="32%" alt="The opposite face with components and a row of narrow solder tails"></a>
</p>

In the middle photo the plug points up into the speaker. With **the four large pads facing me**, I counted the twelve narrow solder tails from left to right, skipping the wide metal tabs. I called the second one **D2** and the second from the other end **D11**. These are my labels for this particular plug. The third photo shows the **opposite side**.

[![My wiring schematic. Speaker TX on D2 goes to CH341A RXD. CH341A TXD goes through 1 kΩ to speaker RX on D11. G goes to GND. Both power pins stay open.](docs/bench/uart.svg)](docs/bench/uart.svg)

I drew this from my own setup. I only got two-way UART in one plug orientation. [See how I counted the pads](docs/lead/TypeC.svg) or open the [photo guide](docs/lead/index.html) locally. Don't assume a different cable, PCB or speaker revision follows my labels.

### Before connecting

* Check continuity and isolation with the plug **completely disconnected**. Keep the port dry. If the speaker reports moisture, unplug the lead. Wait for any firmware update to finish.
* I used a **3.3 V modified CH341A** in UART mode at **3,000,000 baud, 8N1**, with flow control off. Verify your adapter's signal voltage. The 1 kΩ resistor won't convert a 5 V output.
* Run the JBL on battery. Power the adapter or Blue Pill separately. Leave VBUS, VCC, D+, D− and all other contacts unwired. Use one transmitter at a time.
* Start the speaker normally for Windows. No button hold, ATS entry or flashing. The [older dongle](#stm32-dongle-v53) uses a different route.

## What the speaker sent back

I first connected only **GND and speaker TX → adapter RXD**. One [five-second recording](docs/bench/listen.txt) on COM53 contained 14,007 incoming bytes. The adapter sent zero. Here are the two lines I like best from that recording, with the chatter in between left out.

```text
[comm_interface:152] vol 14, gain -21.0dB
[comm_interface:152] vol 13, gain -23.0dB
```

I could see the volume go down in the terminal. That settled which wire was TX. To check the other direction, I connected **adapter TXD → 1 kΩ → speaker RX**. On 0.7.6.0, the normal console answered `user get_ver` with `shell> ver=00070600`.

### The key board

[![KEY Board SCH, simplified from the GG manual, page 18. J3 connects S3 Play, S4 Volume Up and S5 Volume Down.](docs/bench/gg-keys.svg)](docs/bench/gg-keys.svg)

Page 18 of the same GG manual shows the physical switches. S3 is Play, S4 is Volume Up and S5 is Volume Down. I didn't solder anything to the key board. The 3.3 V label here belongs to the GG key circuit. I measured the UART pads on my RS separately.

On my RS, the Windows app sends **`app input 0x400020`** over UART. The firmware logs it as a key event. I got the key value from the firmware investigation and checked it on the speaker. The circuit drawing alone can't tell you that number.

There’s no separate “off” argument. Look at the two `[comm_interface:178]` lines below. The same key produced **63 → 1** going into bypass and **62 → 0** coming back.

[![Selected COM53 receive lines for bypass and normal processing, including Bluetooth output attached to the command echoes](docs/bench/uart.png)](docs/bench/uart.txt)

[Read the selected lines as text](docs/bench/uart.txt) · [See how the parser handles them](jblibre/protocol.py)

**Why I don't trust the echo alone.** At 18:25:16, between those two captures, I tried to switch back. The app reported `Unexpected text during line recovery.` I was still in bypass. The entire transmission was two Backspaces, `user get_ver` and Enter. The toggle never left the PC. At 18:26:10 the app cleared interrupted input, checked the firmware again and submitted the toggle once.

The `[bt_manager_audio:8159]` text jammed against the command is exactly how it arrived. I kept it in. I removed unrelated lines, including device identifiers. Times are the local start times of separate captures.

### How those replies look in the app

<p>
  <a href="docs/bench/app-bypass.png"><img src="docs/bench/app-bypass.png" width="48%" alt="JBLibre 0.5.3 replay of the recorded bypass request, event 63 and path 1"></a>
  <a href="docs/bench/app-normal.png"><img src="docs/bench/app-normal.png" width="48%" alt="JBLibre 0.5.3 replay of the recorded normal request, event 62 and path 0"></a>
</p>

I recorded the original UART sessions on 30 December 2026 using diagnostic builds of 0.4.1. For these screenshots I replayed the saved replies through the **0.5.3** parser and displayed the results in the app with the original capture times. **DSP communication OK** means the DSP link answered. I still can't query the live audio path, excursion or voice-coil temperature.

## Does the JBL Flip 7 still have LFM?

I heard more bass on my RS. I use *LFM* as shorthand for what I heard. I haven't measured it against the old button combination on earlier models.

In the S10 path I examined, the DSP still splits the audio at 2.5 kHz and limits each band. Processing changes for **both the woofer and the tweeter**. Those limiters don't tell me how far the woofer can travel safely.

My speaker also switched itself off once during testing. I didn't capture the shutdown. It worked again after a restart, and I don't know what caused it. I wouldn't count on a thermal shutdown to save a driver.

## Compatibility

| Speaker | What I could verify |
| --- | --- |
| Flip 7 RS · **0.7.0.4** | I heard more bass after the normal-shell bypass request. No voice prompt. Rebooting restored normal processing. I haven't confirmed the return direction with a second normal-shell toggle on this build. |
| Flip 7 RS · **0.7.6.0** | I captured both directions above and tested the Windows app. Rebooting from bypass also restored normal processing on my unit. |
| Flip 7 RS · 0.7.1.2, 0.7.2.0, 0.7.8.1 | Package inspection only. I also compared application code for 0.7.2.0. No speaker tests on these builds. |
| Other RS firmware | **Any version** is experimental. The Windows app still needs a complete, consistent version reply. |
| Charge 6 GG-AQ · 3.0.7.1 | **Locked preview.** All serial actions are disabled. I haven't confirmed the retail key, pinout, voltage or baud rate. |
| Other Flip 7 revisions, Charge, Xtreme and Boombox | Unverified. Even with the same processor, wiring and commands can differ. |

My earlier tests with Python 0.3.0 and STM32 Control v5.3 used ATS on 0.7.0.4. I tested automatic entry, bypass and a separate restore request there. A firmware version alone can't identify the hardware.

[Detailed firmware notes](docs/compatibility.md) · [Report your results](https://github.com/Barbaror4/JBLibre/issues/new?template=compatibility.yml)

Please include your model, revision, firmware, adapter, plug orientation, UART voltage and result. Keep serial numbers, Bluetooth addresses and private logs out of the report.

## Desktop app

The Windows EXE runs without Python. Start with a dedicated UART port and close PuTTY and any other serial clients. Opening JBLibre leaves the port closed.

1. **Select your port.** Mine was COM53. Choose yours from the list or type it. **Refresh** lists ports without opening them. Leave the Blue Pill disconnected.
2. **Pick the firmware profile.** Auto-detect covers the five listed builds. You can pin a version by typing it, or choose **Any version · Experimental** for an unlisted Flip 7 RS build only.
3. **Listen 5 s** sends zero bytes. I use it to find the right plug orientation. If there's silence or noise, unplug the lead before checking the wires.
4. **Check firmware** tests both directions and can clear a partly typed console line. If Listen works but the version check fails, check the wire from TXD through the resistor to speaker RX. An echoed character alone proves very little.
5. **Toggle DSP bypass once** opens the [damage warning](docs/warning.png). Read it before deciding whether to continue. The [final check](docs/final-check.png) shows the port. Both boxes start unchecked. Pause playback and set the volume to minimum yourself. Confirming the final screen verifies the firmware and attempts one toggle. Wait for the result.

Cancel, Escape or closing a confirmation screen stops that request. The app remembers acceptance for the current port and profile in that window. **Later clicks can act immediately.** It asks again after a selection change, a detected firmware change or an unconfirmed toggle.

### Reading the result

| Message | What I do with it |
| --- | --- |
| **Bypass requested** | The speaker requested path 1. I saw event 63 on both builds I tested. |
| **Normal processing requested** | The speaker requested path 0. I saw event 62 on 0.7.6.0. |
| **No toggle sent** | The app stopped before submitting. I check the port, wires and firmware profile. |
| **Toggle unconfirmed** | It may already have switched. I keep playback paused and don't send a second toggle to find out. |

**Last toggle** is history. The app never repeats a submitted toggle. If I'm unsure, I disconnect the lead and start the speaker normally again. A reboot restored normal sound on my two tested builds. I can't guarantee that on another unit.

### If the speaker is already in ATS

The Windows toggle needs the normal console. **Check ATS…** asks for confirmation and sends a single version query, even on a quiet link. It doesn't enter or exit factory mode. Silence or an echo is inconclusive. The query can leave text on a normal console.

After the diagnostic, unplug the lead, restart the speaker normally without holding any buttons, reconnect and run **Check firmware**. A successful normal check unlocks Toggle if the app detected ATS on that port.

### Saving logs

**Save logs…** is optional and off by default. Choose a private folder. **Stop saving** ends recording. Check for Bluetooth addresses and other identifiers before sharing even a short excerpt.

## STM32 dongle v5.3

I filmed the breadboard demo with **Control v5.3** on a Blue Pill STM32F103CBT6 with an 8 MHz crystal. It uses the factory protocol on 0.7.0.4. Its tap and hold instructions below apply to the **v5.3 downloads**. Other sketch versions can assign the button differently.

I unplug the PC adapter first and power the Blue Pill separately. Only three wires go to the speaker.

| Connection | Blue Pill |
| --- | --- |
| D2 · speaker TX | PA10 / USART1 RX |
| D11 · speaker RX | PA9 / USART1 TX through one 1 kΩ series resistor |
| G · ground | GND |
| External button | Normally open, PB0 to GND |
| External LED | PB1 through 1 kΩ to anode, cathode to GND |

[![My v5.3 dongle schematic with the PA10 and PA9 UART connection, PB0 button and PB1 LED](docs/bench/blue-pill-v5.3.svg)](docs/bench/blue-pill-v5.3.svg)

[Original v5.3 diagram](https://github.com/Barbaror4/JBLibre/blob/v0.3.1/dongle/JBLibre/Wiring.svg) · [Arduino IDE setup](https://github.com/Barbaror4/JBLibre/blob/v0.3.1/dongle/JBLibre/README.md#program-the-blue-pill-in-arduino-ide)

Disconnect the speaker before uploading to the Blue Pill. The sketch runs entirely on that external board. In v5.3, automatic ATS entry uses `app input 0x40001f`. Entering ATS alone doesn't change the audio. The Windows app uses `0x400020` on the normal console instead.

| Edition | Button | LED after acknowledgment |
| --- | --- | --- |
| Test | Tap once | Four flashes for the ATS version. No audio request. |
| Control | Tap once | Two flashes for normal processing. |
| Control | Hold 2–3 seconds and release | Steady for bypass. |

If automatic entry fails, pause playback at minimum volume. On my running RS I held **Bluetooth + Volume Up + Volume Down** together for about ten seconds, then released. That's for **v5.3 only**. [Manual entry and fault codes](https://github.com/Barbaror4/JBLibre/blob/v0.3.1/dongle/JBLibre/README.md#if-auto-ats-fails)

After three quick flashes, count the slow ones. Two or three point to the console or ATS check. Five indicate an unlisted, invalid or conflicting version. For **Any version**, with the speaker unplugged, hold PB0 while powering up or resetting the Blue Pill. Release when the LED lights after two seconds, before five seconds. Five quick idle flashes confirm it. Reset without holding PB0 to return to the default list. [Full v5.3 instructions](https://github.com/Barbaror4/JBLibre/blob/v0.3.1/dongle/JBLibre/README.md)

## Downloads

A standard USB cable alone won't work. Choose one controller and follow the [three-wire setup](#my-usb-c-lead).

| Download | What to use it for |
| --- | --- |
| **[Windows x64 · 0.5.3](https://github.com/Barbaror4/JBLibre/releases/download/v0.5.3/JBLibre-0.5.3-Windows-x64.exe)** | Standalone desktop app. Start in normal mode and follow the [Windows steps](#desktop-app). |
| [Windows checksum](https://github.com/Barbaror4/JBLibre/releases/download/v0.5.3/SHA256SUMS.txt) | Compare the published SHA-256 with `Get-FileHash .\JBLibre-0.5.3-Windows-x64.exe` in PowerShell. |
| [USB-C photo guide](https://github.com/Barbaror4/JBLibre/releases/download/v0.3.1/JBLibre-USB-C-Guide-0.3.1.zip) | Open `index.html` for the wiring photos. Its ATS instructions apply to the older release. |
| [STM32 Test v5.3](https://github.com/Barbaror4/JBLibre/releases/download/v0.3.1/JBLibre-Dongle-v5.3-Flip7RS-Test.zip) | Checks ATS communication without sending audio commands. |
| [STM32 Control v5.3](https://github.com/Barbaror4/JBLibre/releases/download/v0.3.1/JBLibre-Dongle-v5.3-Flip7RS-Control.zip) | Standalone [one-button controller](#stm32-dongle-v53). |

The [older v0.3.1 release](https://github.com/Barbaror4/JBLibre/releases/tag/v0.3.1) includes the ATS-based Python app with a separate **Restore normal** action. Use [its own instructions](https://github.com/Barbaror4/JBLibre/blob/v0.3.1/README.md#desktop-app). Extract each STM32 ZIP into its own folder.

## Running from source

For the desktop app and CLI, use Python 3.10 or newer with Tk. Run these commands from the repository root. Replace `COM53` with your own port.

```powershell
py -3 -m pip install pyserial
py -3 -m jblibre
```

Close the desktop app before using the CLI.

```powershell
py -3 -m jblibre ports
py -3 -m jblibre listen --port COM53
py -3 -m jblibre check --port COM53
```

The `toggle` action asks for two confirmations. The `ats-check` diagnostic sends one version query. Use `--firmware 0.7.6.0` to require an exact build or `--any-version` for an unlisted RS build. See the [development notes](docs/development.md) for API details and the Windows build instructions.

## Development

I used AI tools to help with code and documentation. I soldered the lead and ran the speaker tests on my own Flip 7 RS. If you want to check my interpretation, start with the [received lines](docs/bench/uart.txt), the [parser](jblibre/protocol.py) and the [offline tests](https://github.com/Barbaror4/JBLibre/blob/main/tests/test_protocol.py).

See the [development notes](docs/development.md) for build instructions and profile support. Only use hardware you own or have permission to test.

## Independent research and legal notice

JBLibre is an independent project by [Barbaror4](https://github.com/Barbaror4) for education, interoperability research and embedded audio experimentation. JBL, Harman International Industries, Samsung Electronics and Actions Technology have no affiliation with the project and do not sponsor, endorse or support it.

I developed the published software independently. This repository contains no proprietary JBL or Harman firmware, manufacturer binaries, proprietary SDKs, boot ROMs, flash dumps or confidential documents. Product names and trademarks identify compatible hardware and belong to their respective owners.

This project is experimental and provided as is, without warranty. Use may affect warranty coverage. Restoring normal processing cannot undo physical damage. To the extent permitted by applicable law, the author and contributors disclaim liability for damage, loss or other consequences arising from use.

### Responsible disclosure

For safety, security or intellectual property concerns, contact me privately on Telegram at [@barbaror4](https://t.me/barbaror4). Please describe the concern without sending confidential files.

Keep proprietary firmware, private captures, device credentials, keys and confidential manufacturer materials out of issues and pull requests.

## License

The code and documentation are available under the [MIT License](LICENSE), without warranty. Use JBLibre at your own risk. My bench photos and videos have [separate terms](MEDIA.md). Please ask before redistributing them.
