# JBLibre

**One button or a Python app for the JBL Flip 7 RS.** JBLibre talks to the stock firmware over a three-wire UART lead. You can check factory ATS, request the shorter DSP path, and request normal processing again. No speaker firmware installation is involved.

This is an independent experiment by [barbaror4](https://usmi.mybb.ru/viewtopic.php?id=97#p4715). JBLibre has no affiliation with JBL or Harman.

| Tool | What has been tested |
| --- | --- |
| STM32 dongle v5 | The owner reports success on one Flip 7 RS running 0.7.0.4. The repository includes offline tests for the line editor, gestures, DMA and replies. |
| Python 0.1.0 | Earlier PC exchanges worked on the RS. The new Auto ATS implementation, GUI and CLI have been tested with simulated serial traffic. A live check of this version is pending. |
| Other models and firmware | Unverified. The same SoC or firmware version alone cannot establish a compatible connector, voltage or command set. |

**Tested on 0.7.0.4.** Experimental selections cover 0.7.1.2, 0.7.2.0, 0.7.6.0 and 0.7.8.1. See the [compatibility table](docs/compatibility.md) before testing. The new v5.1 parser tolerates changes to the source line in the ATS marker, capitalization, spacing and known shell prompts. Both firmware checks still require the selected version.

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

1. Start the speaker normally. Leave the STM32 disconnected when using the PC adapter. Choose the exact speaker firmware in **Speaker profile**. You can also type a four-part Flip 7 version with one decimal digit per part. The default is 0.7.0.4.
2. Select the port or type its name, including high-numbered ports such as `COM112`. **Refresh** lists ports without opening them. A single matching CH341A may be suggested. Check the selection yourself.
3. Leave **Auto ATS** checked for normal boot. **Check connection** verifies firmware and can enter ATS without sending a sound command. Clear Auto ATS to require an already active factory session.
4. Pick a sound action. Every action checks the exact ATS version again and closes the port afterward.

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

## STM32 dongle v5.1

See the [wiring diagram](dongle/JBLibre/Wiring.svg) and [Arduino guide](dongle/JBLibre/README.md). Upload to the Blue Pill with the speaker unplugged. The **Test** ZIP verifies ATS only. In the **Control** build, hold the button for two to three seconds and release to request bypass. Tap to request normal. Two flashes indicate an acknowledgment for normal processing.

## Development

The [development notes](docs/development.md) cover offline tests and how to add a separately verified profile. Do not submit firmware, private captures, device identifiers or unredacted serial logs.
