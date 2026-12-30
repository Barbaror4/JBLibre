# JBLibre · DSP bypass for the JBL Flip 7 RS

I built JBLibre to switch my **JBL Flip 7 RS** between normal audio and DSP bypass without flashing the speaker. Three wires on a salvaged USB-C plug carry UART to a Python desktop app, a command-line tool or a one-button STM32 Blue Pill dongle.



### Project Scope

JBLibre operates through functionality already present
in the original speaker firmware.

- No replacement speaker firmware is installed.
- No speaker firmware flashing is required.
- No proprietary manufacturer software is distributed.
- Development and testing were conducted on personally
  owned hardware.

JBLibre is intended for use only with devices you own
or have explicit permission to test.

**[Latest release](https://github.com/Barbaror4/JBLibre/releases/latest)** · [Choose a download](#downloads) · [Wiring](#my-usb-c-lead) · [Manual ATS entry](#if-auto-ats-fails) · [My research on USMI](https://usmi.mybb.ru/viewtopic.php?id=97#p4715)

<p align="center">
  <img src="docs/lead/flip7-rs.png" width="30%" alt="My purple JBL Flip 7 RS with the salvaged USB-C plug connected">
  <img src="docs/lead/pad-side.png" width="30%" alt="Four-pad face of the plug I used to break out UART">
  <img src="docs/desktop.png" width="28.6%" alt="JBLibre desktop app with firmware detection, serial port, Auto ATS and DSP controls">
</p>

<p align="center">
  <strong><a href="https://www.youtube.com/watch?v=HwBTulDs94w">Watch my one-button DSP bypass demo on YouTube</a></strong> ·
  <a href="https://www.youtube.com/watch?v=HwBTulDs94w&amp;t=24s">Bass test 1 (0:24)</a> ·
  <a href="https://www.youtube.com/watch?v=HwBTulDs94w&amp;t=58s">Bass test 2 (0:58)</a>
</p>

I tested **Python 0.3.0** and the **v5.3 Control dongle** on one **Flip 7 RS** running stock **0.7.0.4**. The [0.3.1 update](https://github.com/Barbaror4/JBLibre/releases/tag/v0.3.1) adds manual ATS guidance. I tested those prompts offline.

## Disclaimer

> [!WARNING]
> **Bypass can damage the drivers.** Pause playback and set volume to minimum before switching. I haven't established a safe playback level or verified that bypass protects against excessive woofer travel (Xmax) or overheating. Avoid high levels and bass sweeps.
>
> **After a restart or a lost reply, assume the sound mode is unknown.** Keep playback paused, reconnect and choose **Restore normal** or tap the Control dongle once. Wait for acknowledgment before unplugging. Closing the app or unplugging the lead sends no restore command.

## Downloads

You'll need a **custom USB-C UART lead**. A regular charging or data cable won't expose the speaker's serial console. Pick one controller and start with a version check.

| Download | What to do first |
| --- | --- |
| [USB-C photo guide](https://github.com/Barbaror4/JBLibre/releases/download/v0.3.1/JBLibre-USB-C-Guide-0.3.1.zip) | Extract the ZIP. Open `index.html` in the guide folder to identify TX, RX and ground. |
| [Python 0.3.1 ZIP](https://github.com/Barbaror4/JBLibre/releases/download/v0.3.1/JBLibre-Python-0.3.1.zip) | For PC control, follow [desktop setup](#desktop-app) and click **Check connection**. |
| [STM32 Test v5.3](https://github.com/Barbaror4/JBLibre/releases/download/v0.3.1/JBLibre-Dongle-v5.3-Flip7RS-Test.zip) | Verify the Blue Pill connection. Four flashes confirm the version reply. This sketch sends no audio commands. |
| [STM32 Control v5.3](https://github.com/Barbaror4/JBLibre/releases/download/v0.3.1/JBLibre-Dongle-v5.3-Flip7RS-Control.zip) | Tap to request normal processing. Hold for 2–3 seconds and release to request bypass. |

The [release page](https://github.com/Barbaror4/JBLibre/releases/latest) also has the Python wheel and SHA-256 checksums. The two Arduino ZIPs contain the same filenames. Extract them into separate folders.

## Does the JBL Flip 7 still have LFM?

**LFM** is community shorthand for *Low Frequency Mode*. On my stock RS, **Bluetooth + Volume Down** just lowered the volume. I found a separate bypass command in the speaker's factory test mode (ATS). JBLibre uses that command. Entering ATS alone doesn't switch the audio path.

I heard stronger bass in bypass. I haven't compared it acoustically with LFM on older Flips. In the S10 path I examined, the DSP still splits the signal at 2.5 kHz and applies a limiter to each band. **Both the woofer and tweeter paths change.** Those limiters don't establish a safe excursion limit.

The controller caches the requested mode. A success reply confirms the handler ran. It can't tell me which path the DSP applied, or whether the cached flag survives a restart. [Read the full investigation on USMI](https://usmi.mybb.ru/viewtopic.php?id=97#p4715).

<details>
<summary>Remember Bluetooth + Volume Down? 👀</summary>

JBL took away the shortcut. Three wires later, [we found a way](https://www.youtube.com/watch?v=HwBTulDs94w&t=24s) :)

</details>

## Compatibility

| Speaker and firmware | Evidence |
| --- | --- |
| Flip 7 RS · **0.7.0.4** | I verified two-way UART, automatic ATS entry, bypass and restore on my speaker. |
| Flip 7 RS · 0.7.1.2, 0.7.2.0, 0.7.6.0, 0.7.8.1 | Experimental profiles. I inspected firmware packages and compared application code for 0.7.2.0. No hardware tests on these builds. |
| Other RS firmware | **Any version** is experimental. Both controllers still require a complete, consistent version reply. |
| Other Flip 7 revisions, Charge, Xtreme and Boombox | Unverified. A shared ATS2875H processor doesn't establish the same pinout, voltage or commands. |

Automatic detection reads the firmware version on every action. It can't identify the board revision. See the [firmware comparison](docs/compatibility.md) for the evidence behind each profile.

**Tried another build?** [Report compatibility](https://github.com/Barbaror4/JBLibre/issues/new?template=compatibility.yml) with the model, firmware, adapter, plug orientation, UART voltage and result. Please omit serial numbers, Bluetooth addresses, private logs and firmware files.

## My USB-C lead

I salvaged a USB-C plug and found two-way UART in one orientation. I measured about **3.11 V** on both signal candidates. Readable logs identified speaker TX. A valid version reply confirmed the return path. The metal shell on my plug was isolated from ground.

![Flip 7 RS USB-C UART wiring for a 3.3 V serial adapter or STM32 Blue Pill](docs/lead/TypeC.svg)

With the plug pointing up and the [four-pad face](docs/lead/pad-side.png) toward me, I counted the twelve thin tails from the left. **D2 and D11 are my labels for this plug.** Compare the [component side](docs/lead/component-side.png) and check continuity and isolation on your unplugged lead. I haven't verified the opposite orientation or another RS board.

| Speaker | USB-to-UART adapter | STM32 Blue Pill |
| --- | --- | --- |
| TX · D2 on my plug | RXD | PA10 |
| RX · D11 on my plug | TXD through 1 kΩ | PA9 through 1 kΩ |
| GND · large pad marked G | GND | GND |

The [offline photo guide](#downloads) lets you highlight each wire. If you cloned this repository, open [the local guide](docs/lead/index.html) in your browser.

## Before connecting

- Keep the speaker on battery and the Blue Pill separately powered. Leave VCC, VBUS and charging disconnected. Stop and unplug if the speaker reports moisture. Wait for any firmware update to finish.
- Use **one transmitter**. For the PC, I used a modified 3.3 V CH341A at **3,000,000 baud, 8N1**. A 1 kΩ series resistor doesn't convert 5 V logic.
- Pause playback and set volume to minimum. Close PuTTY and other serial clients. Use a dedicated port. **Auto ATS** can clear pending console input and enter factory mode even during a connection check.

## Desktop app

Extract the Python ZIP or open the repository. On Windows, install Python 3.10 or newer with Tk, then run these commands in the folder containing `Start JBLibre.cmd`.

```powershell
py -3 -m pip install pyserial
py -3 -m jblibre
```

Next time, double-click **Start JBLibre.cmd**. To install the CLI and desktop launchers, install the release wheel with pip or run `python -m pip install .` from the repository. The installed commands are `jblibre` and `jblibre-gui`.

1. Start the speaker normally. Leave the STM32 disconnected. Select your adapter or type the port, such as `COM112`. **Refresh** lists ports without opening them. Confirm any suggested adapter.
2. Leave **Auto-detect firmware** selected for the five listed builds. To pin a build, select it or type a version such as `0.7.0.4`. For an unlisted build, choose **Any version · Experimental**.
3. Leave **Auto ATS** checked and click **Check connection**. This can enter ATS and verify the version without changing audio. If entry fails, use [manual ATS entry](#if-auto-ats-fails).
4. Check the reported version before choosing an action. Each action opens the port, verifies the firmware and closes the port afterward. Missing, inconsistent or placeholder version replies stop the request.

| Control | What it sends |
| --- | --- |
| **Request bypass** | Requests normal processing first, waits for acknowledgment, then toggles once. |
| **Restore normal** | Requests normal processing. The speaker can stay in ATS. |
| **Toggle once** | Flips the cached setting once. The result depends on the previous state. |

**Never repeat a toggle to recover from a missing reply.** With playback paused, reconnect and request **Restore normal**.

## If Auto ATS fails

On my **Flip 7 RS**, I can enter ATS with the speaker buttons. Keep playback paused at minimum volume. If you see a moisture warning, disconnect the lead. Let any firmware update finish before troubleshooting.

1. Wait for the current attempt to stop. If the speaker might already be in ATS, skip the buttons and try the manual check in step 3 first.
2. With the speaker **powered on in normal mode**, hold **Bluetooth + Volume Up (+) + Volume Down (−)** together for **about 10 seconds**, then release all three. Leave **Play** and **Power** alone.
3. In the app, uncheck **Auto ATS** and click **Check connection**. In the CLI, use `python -m jblibre check --port COM53 --manual-ats` with your own port and firmware selection. Both checks verify the ATS version without changing audio.
4. Wait for **ATS verified** and check the firmware version. If verification fails, check the port, plug orientation and UART wiring. If a sound command lost its reply, keep playback paused and request **Restore normal** after reconnecting. Never repeat a toggle to diagnose a missing reply.

**Blue Pill** — After three quick flashes followed by **two or three slow flashes**, check the wiring and use the same button combination if the speaker is still in normal mode. Once the speaker is in ATS, tap PB0 once. **Test** gives four flashes after a version check. **Control** requests normal DSP and gives two flashes on acknowledgment.

## CLI and Python API

```console
python -m jblibre ports
python -m jblibre check --port COM53
python -m jblibre check --port COM53 --firmware 0.7.2.0
python -m jblibre check --port COM53 --any-version
python -m jblibre check --port COM53 --manual-ats
python -m jblibre normal --port COM53
```

Substitute your own port. The CLI also accepts `bypass` and `toggle`. The optional `--any-version` applies to one invocation. In Python use `run("COM53", Action.CHECK, any_version=True)` without an exact profile. Local Linux and macOS serial names are supported in the parser, with hardware testing pending. The adapter and driver must support the target baud rate.

```python
from jblibre import Action, FLIP7_RS, list_ports, run

for adapter in list_ports():
    print(adapter.device, adapter.description)

# After choosing a dedicated adapter, check ATS without changing audio.
result = run("COM53", Action.CHECK, profile=FLIP7_RS, auto_ats=True, progress=print)
print(result.firmware, result.entered_ats, result.replies)
```

## STM32 dongle v5.3

I used a **Blue Pill STM32F103CBT6** with an 8 MHz crystal, a button on PB0 and an LED on PB1. See the [Arduino IDE setup](dongle/JBLibre/README.md) and [button and LED schematic](dongle/JBLibre/Wiring.svg). Disconnect the speaker before uploading to the Blue Pill.

| Edition | Gesture | LED after the action |
| --- | --- | --- |
| Test | Tap once | Four flashes confirm the ATS version. |
| Control | Tap once | Two flashes acknowledge normal processing. |
| Control | Hold 2–3 seconds and release | A steady light acknowledges the bypass request. |

If you see three quick flashes, count the slower flashes that follow. **Two or three slow flashes** point to the console or ATS check. See [manual ATS entry](#if-auto-ats-fails). **Five slow flashes** indicate an unlisted, invalid or conflicting version. See the [fault guide](dongle/JBLibre/README.md#reading-a-fault).

For **Any version**, leave the JBL unplugged and hold PB0 as you power up or reset the Blue Pill. Release when the LED lights after two seconds, before five seconds. Five quick idle flashes confirm the selection. The gesture sends nothing. Reset without holding PB0 to restore the default list.

## Development

The [development notes](docs/development.md) cover offline tests and how to add a separately verified profile. Do not submit firmware, private captures, device identifiers or unredacted serial logs.

## License

I released the code and documentation under the [MIT License](LICENSE), without warranty. Use JBLibre at your own risk. I retain separate rights to my [bench photos and video](MEDIA.md). Please ask before redistributing them.

JBLibre is an independent project by [Barbaror4](https://github.com/Barbaror4). I have no affiliation with JBL or Harman.


### Responsible Disclosure

Manufacturers and security researchers are welcome
to contact the maintainer privately regarding
security, safety or intellectual property concerns.

Please do not submit proprietary firmware, extracted
device credentials, private keys or confidential
manufacturer materials through issues or pull requests.

**Contact:** [@barbaror4](https://t.me/barbaror4) on Telegram, for security, safety and compatibility reports. This isn't a repair or support service — for general questions, please open an issue instead.

## Independent Research & Legal Notice

JBLibre is an independent, community-driven embedded
systems research project.

This project is not affiliated with, endorsed by,
sponsored by, or officially supported by JBL,
Harman International Industries, Samsung Electronics,
or Actions Technology.

### Intellectual Property

- No proprietary JBL or Harman firmware is distributed.
- No proprietary SDKs, manufacturer binaries, boot
  ROMs, firmware dumps or confidential documents are
  included in this repository.
- The published software is independently developed.
- All trademarks, product names and logos belong to
  their respective owners and are referenced solely
  for identification and compatibility purposes.

### Research Purpose

JBLibre was created for educational purposes,
interoperability research, embedded systems
experimentation and the study of digital audio
processing architectures.

The project does not require replacing the original
speaker firmware.

### Hardware Safety

This software is experimental. Certain operating
modes may affect manufacturer-defined audio processing
and speaker protection mechanisms.

Potential risks include excessive driver excursion,
thermal damage, permanent hardware failure and loss
of warranty coverage.

No universally safe operating volume has been
established. Reversibility of software settings does
not imply reversibility of physical damage.

### Compatibility

Only explicitly documented hardware and firmware
combinations have been tested. Compatibility with
other devices or future firmware releases is not
guaranteed.

### Responsible Disclosure

Manufacturers and security researchers are welcome
to contact the maintainer privately regarding
security, safety or intellectual property concerns.

Please do not submit proprietary firmware, extracted
device credentials, private keys or confidential
manufacturer materials through issues or pull requests.
