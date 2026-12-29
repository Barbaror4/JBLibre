## JBLibre 0.3.0

I tested **Python 0.3.0 and the STM32 v5.3 Control dongle** on my **Flip 7 RS with stock 0.7.0.4**. This is my first stable release. My other firmware profiles and Any version mode remain experimental. I haven't verified any other speaker revision.

**Use at your own risk.** I haven't verified woofer excursion limits or thermal protection in bypass. Pause playback and set volume to minimum before switching. If the connection drops or the speaker restarts, treat the DSP state as unknown and request normal processing again. [Read the disclaimer](https://github.com/Barbaror4/JBLibre/blob/v0.3.0/README.md#disclaimer).

### Which file do I need?

| File | Use |
| --- | --- |
| Python ZIP | Desktop app, Windows launcher and CLI. Install Python 3.10+, Tk and pySerial. |
| Python wheel | Install the Python package with pip. |
| Dongle Test | Check the ATS connection without sending audio commands. |
| Dongle Control | Hold and release to request bypass. Tap to request normal processing. |
| USB-C Guide | Extract and open `JBLibre-Guide/index.html` for my photos and wiring diagram. |
| SHA256SUMS.txt | Check the five packaged downloads. |

I added recovery for interrupted shell exchanges. Both tools still require a matching ATS reply and never automatically repeat a submitted key or DSP toggle. The default list covers five builds. **Any version** lets me test unlisted builds without recompiling. Select it in the app, use `--any-version`, or hold PB0 at Blue Pill power-up and release while lit between two and five seconds with the JBL disconnected. Five quick idle flashes confirm the selection.

[Full research on USMI](https://usmi.mybb.ru/viewtopic.php?id=97#p4715) · [Compatibility report](https://github.com/Barbaror4/JBLibre/issues/new?template=compatibility.yml) · [MIT license](https://github.com/Barbaror4/JBLibre/blob/v0.3.0/LICENSE) · [Media rights](https://github.com/Barbaror4/JBLibre/blob/v0.3.0/MEDIA.md)
