# JBLibre · DSP bypass for the JBL Flip 7 RS

I built JBLibre to switch my **JBL Flip 7 RS** between normal processing and DSP bypass (LFM) over USB-C UART. The speaker keeps its stock firmware.

**[Download JBLibre 0.5.3 for Windows x64](https://github.com/Barbaror4/JBLibre/releases/download/v0.5.3/JBLibre-0.5.3-Windows-x64.exe)** · [SHA-256](https://github.com/Barbaror4/JBLibre/releases/download/v0.5.3/SHA256SUMS.txt) · [Release notes](https://github.com/Barbaror4/JBLibre/releases/tag/v0.5.3)

The Windows app runs without a Python install. It needs a **custom 3.3 V UART lead** and a speaker started normally. Leave factory mode (ATS) off. The [v5.3 STM32 dongle](#stm32-dongle-v53) in the video uses the older ATS controls.

I tested one Flip 7 RS on 0.7.0.4 and later 0.7.6.0. [See exactly what I verified](#compatibility) before connecting.

[Watch the demo](https://www.youtube.com/watch?v=HwBTulDs94w) · [Downloads](#downloads) · [Wiring](#my-usb-c-lead) · [Desktop app](#desktop-app) · [STM32 dongle](#stm32-dongle-v53) · [Research notes](https://usmi.mybb.ru/viewtopic.php?id=97#p4715)

<p align="center">
  <img src="docs/lead/flip7-rs.png" width="32%" alt="My JBL Flip 7 RS">
  <img src="docs/lead/pad-side.png" width="28%" alt="Pad side of the salvaged USB-C plug">
  <img src="docs/desktop.png" width="36%" alt="JBLibre desktop controls">
</p>

[First bass test at 0:24](https://www.youtube.com/watch?v=HwBTulDs94w&t=24s) · [Second bass test at 0:58](https://www.youtube.com/watch?v=HwBTulDs94w&t=58s)

> [!WARNING]
> **Risk of permanent hardware damage — use at your own risk.**
>
> JBLibre is experimental software intended for independent research,
> education and controlled experimentation.
>
> DSP bypass may allow the speaker to operate beyond its intended
> mechanical, electrical and thermal limits. Certain manufacturer-defined
> protection mechanisms may be altered or rendered ineffective.
>
> Potential consequences include:
> - Excessive woofer excursion (Xmax)
> - Voice coil overheating or failure
> - Passive radiator or suspension damage
> - Amplifier overload and permanent hardware damage
>
> **The woofer is particularly vulnerable to excessive low-frequency
> excursion.** No safe operating volume or frequency range has been
> established.
>
> Always pause playback and reduce the volume to minimum before
> switching modes. Avoid high-volume playback, sustained test tones
> and low-frequency sweeps.
>
> **Software reversibility does not imply hardware reversibility.**
> Restoring normal DSP processing cannot undo physical damage.
>
> This project is provided AS IS, without warranty of any kind.
> To the extent permitted by applicable law, the author and contributors
> disclaim liability for damage, loss or other consequences arising
> from its use.
>
> **Important:** Disconnecting the adapter or closing the application
> does not automatically restore normal processing. After a restart
> or communication failure, treat the current mode as unknown.
> Keep playback paused until normal processing is restored and
> acknowledged.

## Project scope

JBLibre uses a function already present in the speaker's stock firmware. The STM32 sketch runs on the **external dongle**. The speaker keeps its original firmware and the project distributes no proprietary manufacturer software.

I developed and tested JBLibre on hardware I own. Use it only on devices you own or have permission to test.

## Does the JBL Flip 7 still have LFM?

Remember **Bluetooth + Volume Down**? 👀 On my RS, that shortcut just turned the volume down. Three wires later, I could switch the sound back and forth. :)

I use *LFM* (Low Frequency Mode) as community shorthand. I heard stronger bass on my unit, but I haven't measured how it compares with older JBL speakers. Entering factory test mode (ATS) alone doesn't change the audio path.

**What does “bypass” mean here?** In the S10 path I examined, the DSP still splits the signal at 2.5 kHz and limits each band. Processing changes for both the woofer and the tweeter. Those limiters don't establish a safe excursion limit.

The speaker caches the requested mode. A matching UART response tells me which path the controller requested. I can't read back the active DSP path or rely on the cached setting after a restart.

[Read the full investigation on USMI](https://usmi.mybb.ru/viewtopic.php?id=97#p4715)

## Compatibility

| Speaker and firmware | Evidence |
| --- | --- |
| Flip 7 RS · **0.7.0.4** | I confirmed a normal-shell bypass request and heard stronger bass. Direct return to normal is unverified on hardware. |
| Flip 7 RS · **0.7.6.0** | On the same speaker after updating, I captured version `00070600`, both request directions and a DSP communication OK after each. |
| Flip 7 RS · 0.7.1.2, 0.7.2.0, 0.7.8.1 | Experimental profiles. I inspected firmware packages and compared application code for 0.7.2.0. No hardware tests on these builds. |
| Other RS firmware | **Any version** is experimental. The Windows app still requires a complete, consistent version reply. |
| Charge 6 GG-AQ · 3.0.7.1 | **Locked preview.** Selecting Charge 6 disables all serial actions. I haven't verified the retail command, baud rate or logic levels on this speaker. |
| Other Flip 7 revisions, Charge, Xtreme and Boombox | Unverified. A shared ATS2875H processor doesn't establish the same pinout, voltage or commands. |

I tested the Windows app on 0.7.6.0. My earlier tests with Python 0.3.0 and STM32 Control v5.3 used ATS on 0.7.0.4. Those tests included automatic ATS entry, bypass and a separate restore request.

**Any version is for Flip 7 RS only.** Detecting a firmware version cannot identify the board or verify its pinout.

[Compare firmware evidence](docs/compatibility.md) · [Report compatibility](https://github.com/Barbaror4/JBLibre/issues/new?template=compatibility.yml)

Include the model, revision, firmware version, adapter, plug orientation, UART voltage and result. Omit serial numbers, Bluetooth addresses and private logs.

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

## Before connecting

* Keep the speaker on battery and the Blue Pill separately powered. Leave VCC, VBUS and charging disconnected. Stop and unplug if the speaker reports moisture. Wait for any firmware update to finish.
* Use one transmitter. For the PC, I used a modified 3.3 V CH341A at 3,000,000 baud, 8N1. A 1 kΩ series resistor doesn't convert 5 V logic.
* Pause playback and set volume to minimum. Close PuTTY and other serial clients. Use a dedicated port. A firmware check can clear pending console input. The Windows app stays in normal mode. The v5.3 dongle can enter ATS.

## My USB-C lead

I salvaged a USB-C plug and found two-way UART in one orientation. I measured about 3.11 V on both signal candidates. Readable logs identified speaker TX. A valid version reply confirmed the return path. The metal shell on my plug was isolated from ground.

With the plug pointing up and the four-pad face toward me, I counted the twelve thin tails from the left. **D2 and D11** are my labels for this plug. Compare the component side and check continuity and isolation on your unplugged lead. I haven't verified the opposite orientation or another RS board.

[Plug diagram](docs/lead/TypeC.svg) · [Pad side](docs/lead/pad-side.png) · [Component side](docs/lead/component-side.png) · [Offline guide](docs/lead/index.html)

Speaker  | USB-to-UART adapter  | STM32 Blue Pill
--- | --- | ---
TX · D2 on my plug  | RXD  | PA10
RX · D11 on my plug  | TXD through 1 kΩ  | PA9 through 1 kΩ
GND · large pad marked G  | GND  | GND

## Desktop app

Run **`JBLibre-0.5.3-Windows-x64.exe`**. Windows must recognize the adapter as a COM port. Opening the app leaves the port closed.

1. Start the speaker normally. Leave the STM32 disconnected. Select your adapter or type the port, such as `COM112`. **Refresh** lists ports without opening them. Confirm any suggested adapter.
2. Leave **Auto-detect firmware** selected for the five listed builds. To pin a build, select it or type a version such as `0.7.0.4`. For an unlisted build, choose **Any version · Experimental**.
3. Click **Listen 5 s**. This sends zero UART bytes. **Speaker logs received** means the speaker TX → adapter RXD direction works. If you see silence or noise, check the ground, lead and plug orientation with the plug removed.
4. Click **Check firmware**. This tests both wires and displays the version. If Listen worked but the check fails, inspect adapter TXD → resistor → speaker RX. A single echoed Backspace doesn't establish that the speaker accepted a command.
5. Click **Toggle DSP bypass once**. Read the damage warning. If you accept the risk, check the first box and select **Continue to final check**. The port stays closed.
6. At **Are you absolutely sure?**, verify the port, pause playback and set the speaker volume to minimum. Check the second box only after you have done that. **Yes, toggle DSP bypass once** verifies firmware and attempts one toggle. Wait for the result.

Both boxes start unchecked. **Cancel**, Escape or closing either screen stops the request without opening the port. The app cannot check playback or volume for you.

The app remembers confirmation for the current port and profile in this window. **Later clicks on Toggle can act immediately.** It asks again after a selection change, a detected firmware change or an unconfirmed toggle. Listen and Check firmware remain available without accepting the risk.

### Reading the result

**Toggle switches in either direction.** If the speaker was in bypass, the same button requests normal processing. There is no separate restore button in 0.5.3.

| App message | What it means |
| --- | --- |
| **Bypass requested** | The controller requested path 1. I saw event 63 on both tested builds. |
| **Normal processing requested** | The controller requested path 0. I saw event 62 on 0.7.6.0. |
| **No toggle sent** | The app stopped before submitting the audio command. Check the port, wiring and firmware selection. |
| **Toggle unconfirmed** | The command may have worked. Keep playback paused. **Don't toggle again to find out.** |

The app never repeats a submitted toggle. **Last toggle** shows request history. **DSP communication OK** is an additional acknowledgment. Neither verifies live audio or speaker protection.

### If the speaker is already in ATS

The Windows toggle needs the normal console. If you suspect the speaker was already in ATS when you connected, **Check ATS…** sends one version query after confirmation, even on a quiet link. It doesn't enter or exit ATS. Silence or an echo alone is inconclusive.

The query can leave text on a normal console. After the diagnostic, unplug the lead, restart the speaker normally without holding any buttons, reconnect and run **Check firmware**. A successful normal check unlocks Toggle if the app detected ATS on that port. A firmware check cannot tell you the current audio mode.

### Saving logs

**Save logs…** is optional and off by default. Choose a private folder to record each action. Select **Stop saving** when finished. Raw logs can contain Bluetooth addresses and other identifiers. Share the firmware version and displayed result in a report and keep the captures private.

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

## STM32 dongle v5.3

**This is the controller shown in the demo.** Its automatic ATS entry and button gestures are unchanged. Disconnect the PC adapter before using it.

I used a Blue Pill STM32F103CBT6 with an 8 MHz crystal, a button on PB0 and an LED on PB1. See the [Arduino IDE setup](dongle/JBLibre/README.md) and [button and LED schematic](dongle/JBLibre/Wiring.svg). Disconnect the speaker before uploading to the Blue Pill.

Edition  | Gesture  | LED after the action
--- | --- | ---
Test  | Tap once  | Four flashes confirm the ATS version.
Control  | Tap once  | Two flashes acknowledge normal processing.
Control  | Hold 2–3 seconds and release  | A steady light acknowledges the bypass request.

If you see three quick flashes, count the slower flashes that follow. Two or three slow flashes point to the console or ATS check. See [manual ATS entry](https://github.com/Barbaror4/JBLibre/blob/v0.3.1/README.md#if-auto-ats-fails). Five slow flashes indicate an unlisted, invalid or conflicting version. See the [fault guide](dongle/JBLibre/README.md#reading-a-fault).

For Any version, leave the JBL unplugged and hold PB0 as you power up or reset the Blue Pill. Release when the LED lights after two seconds, before five seconds. Five quick idle flashes confirm the selection. The gesture sends nothing. Reset without holding PB0 to restore the default list.

## Development

The [development notes](docs/development.md) cover offline tests and adding independently verified profiles. Keep test results from physical devices separate from offline observations.

## Independent research and legal notice

JBLibre is an independent project by [Barbaror4](https://github.com/Barbaror4) for education, interoperability research and embedded audio experimentation. JBL, Harman International Industries, Samsung Electronics and Actions Technology have no affiliation with the project and do not sponsor, endorse or support it.

I developed the published software independently. This repository contains no proprietary JBL or Harman firmware, manufacturer binaries, proprietary SDKs, boot ROMs, flash dumps or confidential documents. Product names and trademarks identify compatible hardware and belong to their respective owners.

This project is experimental. Use may affect warranty coverage. Restoring normal processing cannot undo physical damage.

### Responsible disclosure

For safety, security or intellectual property concerns, contact me privately on Telegram at [@barbaror4](https://t.me/barbaror4). Please describe the concern without sending confidential files.

Keep proprietary firmware, private captures, device credentials, keys and confidential manufacturer materials out of issues and pull requests.

## License

The code and documentation are available under the [MIT License](LICENSE), without warranty. Use JBLibre at your own risk. My bench photos and videos have [separate terms](MEDIA.md). Please ask before redistributing them.
