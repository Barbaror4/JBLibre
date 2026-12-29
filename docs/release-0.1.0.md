## JBLibre 0.1.0 · Private preview

**Tested on Flip 7 RS running 0.7.0.4.** The owner reports success with v5. The new Python and v5.1 implementations have only been tested offline.

**Other versions are experimental and untested.** Select 0.7.1.2, 0.7.2.0, 0.7.6.0 or 0.7.8.1 explicitly in the desktop app or Firmware.h. The Python app also accepts an exact four-part version. Check the [compatibility notes](https://github.com/Barbaror4/JBLibre/blob/v0.1.0/docs/compatibility.md) first.

- **Python ZIP** includes the desktop app, Windows launcher, CLI and reusable package. Install Python 3.10+, Tk and pySerial first. The wheel is an alternative for pip users.
- **Dongle v5.1 Test** checks the ATS version without sending sound commands.
- **Dongle v5.1 Control** requests bypass on a hold and normal processing on a tap. Both Arduino packages include the wiring diagram.
- **SHA256SUMS.txt** covers the four packaged downloads.

Use only one transmitter on the dedicated lead. Keep playback paused and volume at minimum. Auto ATS can clear unfinished console text. A missing reply leaves the sound state unknown. Request normal processing before disconnecting. Neither thermal nor excursion protection has been validated in bypass.

No firmware, dumps or private UART logs are included.
