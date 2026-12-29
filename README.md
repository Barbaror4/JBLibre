# JBLibre

I built JBLibre to control DSP bypass on my **JBL Flip 7 RS** without flashing the speaker. I started with a USB-C plug from my scrap box, a modified CH341A and three wires. Now I can use the desktop app or press one button on a Blue Pill.

**One sketch covers all five known firmware builds.** The dongle reads the version each time I release the button. The Python app does the same on every action. Neither saves the last speaker's version. [Download the private preview](https://github.com/Barbaror4/JBLibre/releases/tag/v0.2.0) · [Read my forum post](https://usmi.mybb.ru/viewtopic.php?id=97#p4715)

I tested the **v5 dongle on my Flip 7 RS running 0.7.0.4**. I also got two-way UART and DSP commands working with the earlier PC tool. Python 0.2.0 and dongle v5.2 have passed offline tests. I still need to test these new builds on the speaker.

**0.7.1.2, 0.7.2.0, 0.7.6.0 and 0.7.8.1 are experimental.** I haven't tested them on hardware. Auto-detection checks the version only. It can't identify the board revision or prove the pinout. See [what I found in the firmware](docs/compatibility.md). JBLibre is independent of JBL and Harman.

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

1. Start the speaker normally. Leave the STM32 disconnected when using the PC adapter. Keep **Auto-detect firmware** selected. To require a specific build, select it or type a four-part version with one decimal digit per part. Unlisted builds require this explicit experimental override.
2. Select the port or type its name, including high-numbered ports such as `COM112`. **Refresh** lists ports without opening them. A single matching CH341A may be suggested. Check the selection yourself.
3. Leave **Auto ATS** checked for normal boot. **Check connection** verifies firmware and can enter ATS without sending a sound command. Clear Auto ATS to require an already active factory session.
4. Check the detected version in the result. Each action repeats detection and closes the port afterward. If the shell and ATS disagree, the tool stops before sending sound commands.

| Action | Request |
| --- | --- |
| Request bypass | Request normal, wait for acknowledgment, then toggle once. |
| Restore normal | Request normal processing. The speaker can remain in factory ATS. |
| Toggle once | Send one toggle without a preliminary restore. The resulting state depends on the previous setting. |

**An acknowledgment only confirms a request.** There is no DSP state readback. If a reply is lost, keep audio paused, check the connection and request **Restore normal**. Do not repeat a toggle to recover. Exiting JBLibre or unplugging the adapter sends no restore.

## CLI and Python API

```console
python -m jblibre ports
python -m jblibre check --port COM53
python -m jblibre check --port COM53 --firmware 0.7.2.0
python -m jblibre check --port COM53 --manual-ats
python -m jblibre normal --port COM53
```

Substitute your own port. The CLI also accepts `bypass` and `toggle`. Local Linux and macOS serial names are supported in the parser, with hardware testing pending. The adapter and driver must support the target baud rate.

```python
from jblibre import Action, FLIP7_RS, list_ports, run

for adapter in list_ports():
    print(adapter.device, adapter.description)

# After choosing a dedicated adapter, check ATS without changing audio.
result = run("COM53", Action.CHECK, profile=FLIP7_RS, auto_ats=True, progress=print)
print(result.firmware, result.entered_ats, result.replies)
```

## STM32 dongle v5.2

See the [button and LED schematic](dongle/JBLibre/Wiring.svg) and [Arduino guide](dongle/JBLibre/README.md). Upload to the Blue Pill with the speaker unplugged. No firmware selection or header edits are needed. The **Test** ZIP verifies ATS only. In **Control**, hold the button for two to three seconds and release to request bypass. Tap to request normal. Two flashes indicate an acknowledgment for normal processing. Three quick flashes followed by five slow ones indicate an unlisted or conflicting firmware version.

## Development

The [development notes](docs/development.md) cover offline tests and how to add a separately verified profile. Do not submit firmware, private captures, device identifiers or unredacted serial logs.
