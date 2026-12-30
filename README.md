# JBLibre · DSP bypass for the JBL Flip 7 RS

I built JBLibre to switch my Flip 7 RS between normal processing and DSP bypass without flashing the speaker. You can use the Python desktop app, the command line or a standalone STM32 dongle with one button.

**Tested on one Flip 7 RS running stock firmware 0.7.0.4.** Other builds and hardware revisions have different levels of evidence. See [compatibility](#compatibility).

[Watch the demo](https://www.youtube.com/watch?v=HwBTulDs94w) · [Latest release](https://github.com/Barbaror4/JBLibre/releases/latest) · [Downloads](#downloads) · [Wiring](#my-usb-c-lead) · [Desktop app](#desktop-app) · [STM32 dongle](#stm32-dongle-v53) · [Research notes](https://usmi.mybb.ru/viewtopic.php?id=97#p4715)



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
>
> 
## Project scope

JBLibre uses a function already present in the speaker's stock firmware. The STM32 sketch runs on the **external dongle**. The speaker keeps its original firmware and the project distributes no proprietary manufacturer software.

I developed and tested JBLibre on hardware I own. Use it only on devices you own or have permission to test.

## Does the JBL Flip 7 still have LFM?

Remember **Bluetooth + Volume Down**? 👀 On my RS, that shortcut just turned the volume down. Three wires later, I could switch the sound back and forth. :)

I use *LFM* (Low Frequency Mode) as community shorthand. I heard stronger bass on my unit, but I haven't measured how it compares with older JBL speakers. Entering factory test mode (ATS) alone doesn't change the audio path.

**What does “bypass” mean here?** In the S10 path I examined, the DSP still splits the signal at 2.5 kHz and limits each band. Processing changes for both the woofer and the tweeter. Those limiters don't establish a safe excursion limit.

The controller remembers the requested mode. An acknowledgment confirms that the handler ran. It doesn't verify the active DSP path or tell us whether the setting survives a restart.

[Read the full investigation on USMI](https://usmi.mybb.ru/viewtopic.php?id=97#p4715)

## Compatibility

| Speaker and firmware | Evidence |
| --- | --- |
| **Flip 7 RS · 0.7.0.4** | Tested on my unit with Python 0.3.0 and the v5.3 Control dongle. I verified two-way communication, automatic ATS entry, bypass and restore. |
| Flip 7 RS · 0.7.1.2, 0.7.2.0, 0.7.6.0, 0.7.8.1 | Experimental profiles. I inspected the packages and compared application code for 0.7.2.0. No hardware tests on these builds. |
| Other RS firmware | Experimental. Both controllers require a complete, consistent version reply. |
| Other Flip 7 revisions, Charge, Xtreme and Boombox | Unverified. Even a shared processor doesn't establish matching wiring, voltages or commands. |

[Python 0.3.1](https://github.com/Barbaror4/JBLibre/releases/tag/v0.3.1) adds manual ATS guidance. I tested those prompts offline. Automatic detection checks firmware on each action but cannot identify your board revision.

[Compare firmware evidence](docs/compatibility.md) · [Report compatibility](https://github.com/Barbaror4/JBLibre/issues/new?template=compatibility.yml)

Include the model, revision, firmware version, adapter, plug orientation, UART voltage and result. Omit serial numbers, Bluetooth addresses and private logs.

## Downloads

Both options require a custom USB-C UART lead. A standard charging or data cable alone won't work. Choose either the PC app or the standalone dongle.

| Download | Purpose |
| --- | --- |
| [USB-C photo guide](https://github.com/Barbaror4/JBLibre/releases/download/v0.3.1/JBLibre-USB-C-Guide-0.3.1.zip) | Extract the archive and open `index.html` locally to view the annotated photos. |
| [Python 0.3.1](https://github.com/Barbaror4/JBLibre/releases/download/v0.3.1/JBLibre-Python-0.3.1.zip) | Desktop app, CLI and Python API. See [Windows setup](#desktop-app). |
| [STM32 Test v5.3](https://github.com/Barbaror4/JBLibre/releases/download/v0.3.1/JBLibre-Dongle-v5.3-Flip7RS-Test.zip) | Checks communication without sending audio commands. |
| [STM32 Control v5.3](https://github.com/Barbaror4/JBLibre/releases/download/v0.3.1/JBLibre-Dongle-v5.3-Flip7RS-Control.zip) | Standalone [one-button controller](#stm32-dongle-v53). |

Extract the two STM32 archives into separate folders because they use the same filenames. The [release page](https://github.com/Barbaror4/JBLibre/releases/tag/v0.3.1) also includes the Python wheel and SHA-256 checksums.

## Before connecting

* Keep the speaker on battery and the Blue Pill separately powered. Leave VCC, VBUS and charging disconnected. Stop and unplug if the speaker reports moisture. Wait for any firmware update to finish.
* Use one transmitter. For the PC, I used a modified 3.3 V CH341A at 3,000,000 baud, 8N1. A 1 kΩ series resistor doesn't convert 5 V logic.
* Pause playback and set volume to minimum. Close PuTTY and other serial clients. Use a dedicated port. Auto ATS can clear pending console input and enter factory mode even during a connection check.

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

Extract the Python ZIP or open the repository. On Windows, install Python 3.10 or newer with Tk, then run these commands in the folder containing `Start JBLibre.cmd`.

```powershell
py -3 -m pip install pyserial
py -3 -m jblibre
```

Next time, double-click `Start JBLibre.cmd`. To install the CLI and desktop launchers, install the release wheel with pip or run `python -m pip install .` from the repository. The installed commands are `jblibre` and `jblibre-gui`.

1. Start the speaker normally. Leave the STM32 disconnected. Select your adapter or type the port, such as `COM112`. Refresh lists ports without opening them. Confirm any suggested adapter.
2. Leave Auto-detect firmware selected for the five listed builds. To pin a build, select it or type a version such as `0.7.0.4`. For an unlisted build, choose Any version · Experimental.
3. Leave Auto ATS checked and click Check connection. This can enter ATS and verify the version without changing audio. If entry fails, see [manual ATS entry](#if-auto-ats-fails).
4. Check the reported version before choosing an action. Each action opens the port, verifies the firmware and closes the port afterward. Missing, inconsistent or placeholder version replies stop the request.

Control  | What it sends
--- | ---
Request bypass  | Requests normal processing first, waits for acknowledgment, then toggles once.
Restore normal  | Requests normal processing. The speaker can stay in ATS.
Toggle once  | Flips the cached setting once. The result depends on the previous state.

## If Auto ATS fails

On my Flip 7 RS, I can enter ATS with the speaker buttons. Keep playback paused at minimum volume. If you see a moisture warning, disconnect the lead. Let any firmware update finish before troubleshooting.

1. Wait for the current attempt to stop. If the speaker might already be in ATS, skip the buttons and try the manual check in step 3 first.
2. With the speaker powered on in normal mode, hold Bluetooth + Volume Up (+) + Volume Down (−) together for about 10 seconds, then release all three. Leave Play and Power alone.
3. In the app, uncheck Auto ATS and click Check connection. In the CLI, use `python -m jblibre check --port COM53 --manual-ats` with your own port and firmware selection. Both checks verify the ATS version without changing audio.
4. Wait for ATS verified and check the firmware version. If verification fails, check the port, plug orientation and UART wiring. If a sound command lost its reply, keep playback paused and request Restore normal after reconnecting. Never repeat a toggle to diagnose a missing reply.

**Blue Pill** After three quick flashes followed by two or three slow flashes, check the wiring and use the same button combination if the speaker is still in normal mode. Once the speaker is in ATS, tap PB0 once. Test gives four flashes after a version check. Control requests normal DSP and gives two flashes on acknowledgment.

## CLI and Python API

Replace `COM53` with your own dedicated port. The examples show separate invocations.

```shell
python -m jblibre ports
python -m jblibre check --port COM53
python -m jblibre check --port COM53 --firmware 0.7.2.0
python -m jblibre check --port COM53 --any-version
python -m jblibre check --port COM53 --manual-ats
python -m jblibre normal --port COM53
```

The CLI also accepts `bypass` and `toggle`. The optional `--any-version` applies to one invocation. In Python use `run("COM53", Action.CHECK, any_version=True)` without an exact profile. Local Linux and macOS serial names are supported in the parser, with hardware testing pending. The adapter and driver must support the target baud rate.

```python
from jblibre import Action, FLIP7_RS, list_ports, run

for adapter in list_ports():
    print(adapter.device, adapter.description)

# After choosing a dedicated adapter, check ATS without changing audio.
result = run("COM53", Action.CHECK, profile=FLIP7_RS, auto_ats=True, progress=print)
print(result.firmware, result.entered_ats, result.replies)
```

## STM32 dongle v5.3

I used a Blue Pill STM32F103CBT6 with an 8 MHz crystal, a button on PB0 and an LED on PB1. See the [Arduino IDE setup](dongle/JBLibre/README.md) and [button and LED schematic](dongle/JBLibre/Wiring.svg). Disconnect the speaker before uploading to the Blue Pill.

Edition  | Gesture  | LED after the action
--- | --- | ---
Test  | Tap once  | Four flashes confirm the ATS version.
Control  | Tap once  | Two flashes acknowledge normal processing.
Control  | Hold 2–3 seconds and release  | A steady light acknowledges the bypass request.

If you see three quick flashes, count the slower flashes that follow. Two or three slow flashes point to the console or ATS check. See [manual ATS entry](#if-auto-ats-fails). Five slow flashes indicate an unlisted, invalid or conflicting version. See the [fault guide](dongle/JBLibre/README.md#reading-a-fault).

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

