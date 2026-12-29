# JBLibre

I built JBLibre to control DSP bypass on my **JBL Flip 7 RS** without flashing the speaker. I started with a USB-C plug from my scrap box, a modified CH341A and three wires. Now I can use the desktop app or press one button on a Blue Pill.

**[Download JBLibre 0.3.1](https://github.com/Barbaror4/JBLibre/releases/tag/v0.3.1)** · [My full research write-up on USMI](https://usmi.mybb.ru/viewtopic.php?id=97#p4715) · [Report compatibility](https://github.com/Barbaror4/JBLibre/issues/new?template=compatibility.yml)

## Disclaimer

> **Use at your own risk. Bypass can damage the drivers.** I tested **Python 0.3.0 and the v5.3 Control dongle on one Flip 7 RS running stock 0.7.0.4**. I haven't established a safe playback level. I provide this software without warranty.
>
> **Woofer travel and heat.** I found per-band limiters in the shorter S10 path, but I couldn't verify that they keep the woofer within its excursion limit (Xmax). Both output bands change. I haven't verified thermal protection on the hardware. Pause playback and set volume to minimum before switching. Avoid high levels and bass sweeps in bypass.
>
> **After a restart or lost reply, treat the audio state as unknown.** The controller caches the requested path. A success reply can arrive without confirming what the DSP applied. I haven't confirmed that the flag gets stuck across a reboot. Keep playback paused, reconnect and request **Restore normal** or tap once. Wait for acknowledgment before unplugging. Closing the app or disconnecting the lead sends no restore.

## Compatibility

One sketch covers all five catalogued builds. I added **Any version** so I can try unlisted Flip 7 RS firmware without typing a version number or rebuilding. Both tools read a fresh reply on each action.

**0.7.1.2, 0.7.2.0, 0.7.6.0 and 0.7.8.1 are experimental.** I haven't tested them on hardware. Auto-detection checks the version only. It can't identify the board revision or prove the pinout. See [what I found in the firmware](docs/compatibility.md). JBLibre is independent of JBL and Harman.

For another model, please share existing observations through the [compatibility form](https://github.com/Barbaror4/JBLibre/issues/new?template=compatibility.yml). Don't assume a Charge, Xtreme, Boombox or another Flip revision uses my wiring. Leave out serial numbers, Bluetooth addresses and raw logs.

## License

I released the code and documentation under the [MIT License](LICENSE). My [bench photos and video](MEDIA.md) are separate. Please use your own photos or ask before redistributing mine.

## My USB-C lead

<p>
  <img src="docs/lead/flip7-rs.png" width="32%" alt="My purple Flip 7 RS with the exposed plug inserted">
  <img src="docs/lead/component-side.png" width="32%" alt="Close-up of the component side of my plug">
  <img src="docs/lead/pad-side.png" width="32%" alt="The opposite face, with four large pads and the speaker at the top">
</p>

The third photo matches the drawing. I counted the twelve thin tails from the left, with the plug pointing up. **D2 and D11 are my labels for the two candidate positions on this plug.** I got two-way communication in one orientation. I haven't traced the other orientation or verified the same layout on another RS. Check continuity and isolation on your own unplugged lead first.

![USB-C connector and the three UART wires to either controller](docs/lead/TypeC.svg)

I measured around 3.11 V on both candidates. Readable logs identified speaker TX. A valid answer to the version query confirmed the return path. The metal shell on my plug didn't connect to ground.

**Interactive photo guide** · Extract the ZIP and open [docs/lead/index.html](docs/lead/index.html) in a browser to highlight TX, RX or GND individually. The guide runs offline.

## Before connecting

- Use only the verified Flip 7 RS lead, with one active transmitter. Leave the speaker on battery. Do not attach VCC, VBUS or charging power. Stop and unplug if there is any moisture warning.
- The desktop app needs a **3.3 V UART** adapter that supports **3,000,000 baud, 8N1**. Connect common ground, speaker TX to adapter RX, and adapter TX through one 1 kΩ series resistor to speaker RX. A series resistor does not convert 5 V logic. This requires a purpose-wired plug. A standard USB cable does not expose a serial port.
- Pause playback and set the volume to minimum. Bypass can change driver loading. Excursion and thermal protection have not been verified in this mode. No safe playback level has been established.
- Close PuTTY and other serial clients. Auto ATS can erase unfinished console input and enter factory mode even during a connection check. Use only a dedicated port. The app cannot identify your speaker from the USB adapter.

## Desktop app

<img src="docs/desktop.png" width="395" alt="JBLibre desktop controls with an example adapter and Auto ATS enabled">

Extract the **Python** ZIP from the release, or use this repository. With Python 3.10 or newer and Tk installed, run these commands in the extracted folder on Windows.

```powershell
py -3 -m pip install pyserial
py -3 -m jblibre
```

After setup, double-click **Start JBLibre.cmd**. For the installable Python package, install the release wheel with pip or run `python -m pip install .` from the repository. The installed commands are `jblibre` and `jblibre-gui`.

1. Start the speaker normally. Leave the STM32 disconnected when using the PC adapter. **Auto-detect firmware** accepts five listed builds. To require one specific build, select it or type a version with four single decimal digits. For an unknown version, select **Any version · Experimental** at the bottom of the list.
2. Select the port or type its name, including high-numbered ports such as `COM112`. **Refresh** lists ports without opening them. A single matching CH341A may be suggested. Check the selection yourself.
3. Leave **Auto ATS** checked for normal boot. **Check connection** verifies firmware and can enter ATS without sending a sound command. Clear Auto ATS to require an already active factory session.
4. Check the detected version in the result. Each action repeats detection and closes the port afterward. Any version skips the build list and still requires a complete eight-digit hexadecimal code. Placeholder values, missing replies and inconsistent versions stop the exchange before any audio request.

| Action | Request |
| --- | --- |
| Request bypass | Request normal, wait for acknowledgment, then toggle once. |
| Restore normal | Request normal processing. The speaker can remain in factory ATS. |
| Toggle once | Send one toggle without a preliminary restore. The resulting state depends on the previous setting. |

**An acknowledgment only confirms a request.** There is no DSP state readback. If a reply is lost, keep audio paused, check the connection and request **Restore normal**. Do not repeat a toggle to recover. Exiting JBLibre or unplugging the adapter sends no restore.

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

For **Any version**, leave the JBL unplugged and hold PB0 as you power up or reset the Blue Pill. Release when the LED lights after two seconds, before five seconds. Five quick idle flashes confirm the selection. The gesture sends nothing. Reset without holding PB0 to restore the default list.

See the [button and LED schematic](dongle/JBLibre/Wiring.svg) and [Arduino guide](dongle/JBLibre/README.md). Upload to the Blue Pill with the speaker unplugged. No firmware selection or header edits are needed. The **Test** ZIP verifies ATS only. In **Control**, hold the button for two to three seconds and release to request bypass. Tap to request normal. Two flashes indicate an acknowledgment for normal processing. Three quick flashes followed by five slow ones indicate an unlisted or conflicting firmware version.

## Development

The [development notes](docs/development.md) cover offline tests and how to add a separately verified profile. Do not submit firmware, private captures, device identifiers or unredacted serial logs.
