## One dongle build for five Flip 7 firmware versions

I wanted one dongle I could move between speakers without recompiling. Both tools now read the version from the speaker. The Python app defaults to **Auto-detect firmware**. The Blue Pill checks on every button action. If the speaker is already in ATS, both tools can read its version there.

**I tested v5 on my Flip 7 RS running 0.7.0.4.** I've tested Python 0.2.0 and dongle v5.2 offline so far. I haven't tried 0.7.1.2, 0.7.2.0, 0.7.6.0 or 0.7.8.1 on a speaker. All four are experimental. [See my compatibility notes](https://github.com/Barbaror4/JBLibre/blob/v0.2.0/docs/compatibility.md).

I also put together a [guide to my USB-C lead](https://github.com/Barbaror4/JBLibre/blob/v0.2.0/README.md#my-usb-c-lead) with three photos, a wiring diagram and a closer look at the pads. Open the included HTML file locally and select a wire to highlight its position.

| Download | What to use it for |
| --- | --- |
| Python ZIP | Desktop controls, Windows launcher and CLI. Requires Python 3.10+, Tk and pySerial. |
| Python wheel | Install the Python package with pip. |
| Dongle v5.2 Test | Verify the ATS connection without sending audio commands. |
| Dongle v5.2 Control | Hold and release to request bypass. Tap to request normal processing. |
| USB-C Guide | Extract and open `JBLibre-Guide/index.html`. I included the same guide in the program ZIPs under `JBLibre/docs/lead/`. |
| SHA256SUMS.txt | Checksums for the five downloads. |

**Before trying it** — Check your plug and board revision. Use one transmitter, leave speaker power disconnected from the lead, pause music and set volume to minimum. Auto ATS can clear pending input and enter factory mode. A new or conflicting version stops automatic control. On the dongle, look for three quick flashes and five slow ones.

I can't confirm excursion or thermal protection in bypass. Acknowledgments only tell me the speaker accepted a request. If a reply is lost, keep playback paused and request normal processing before disconnecting.
