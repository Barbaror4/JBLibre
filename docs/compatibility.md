# Flip 7 firmware compatibility

**I tested the v5.3 Control dongle and Python 0.3.0 on my Flip 7 RS running stock 0.7.0.4.** That's one unit and one firmware. I haven't tested any other build on hardware. Both tools recognize the five versions below by default. You can leave the speaker on its existing firmware.

| Speaker firmware | Saved catalog channel | Build suffix | Expected UART code | Evidence |
| --- | --- | --- | --- | --- |
| 0.7.0.4 | Portable release | 2605251814 | `00070004` | I tested Python 0.3.0 and v5.3 Control |
| 0.7.1.2 | One development | 2607031957 | `00070102` | Package only |
| 0.7.2.0 | Portable staging | 2607311443 | `00070200` | Static application comparison only |
| 0.7.6.0 | One release | 2611042032 | `00070600` | Package only |
| 0.7.8.1 | One staging | 2612151143 | `00070801` | Package only |

I captured the wire code for 0.7.0.4 and inferred the other four from its encoding. In normal mode I check the shell reply before entering ATS. Every retry and the fresh ATS version must agree. In an existing ATS session I use the complete ATS reply alone. Each button action starts detection over, even if the previous one succeeded.

These are the five builds in the available collection. A saved channel label does not establish what a particular speaker can install. Each download matched the saved catalog digest and inventory size. Each embedded manifest identifies `ats2875h_flip7`. Both payloads in each package matched their manifest sizes and CRCs. That verifies container consistency. It cannot establish whether a particular UART is enabled.

## Where the two available applications agree

Offsets refer to the application image, in hexadecimal. These observations come from existing application copies. No vendor images are distributed here.

| Evidence | 0.7.0.4 | 0.7.2.0 |
| --- | --- | --- |
| GPIO2 and GPIO3 table, both entries `0x827` | `0x12BD10` | `0x134EC0` |
| UART_0 device registration, 3,000,000 baud | `0x111494` | `0x118FC4` |
| Version handler | `0x505F8` | `0x5777C` |
| Toggle handler | `0x50A94` | `0x57C18` |
| Restore handler | `0x50AAC` | `0x57C30` |
| Main-view key row, key 31 with hold mask, message 37 | `0x1156B4` | `0x11D684` |
| Factory entry diagnostic line | 455 | 464 |

The two command tables have the same three relevant command names. The toggle and restore handlers have matching instruction sequences around their respective calls. In the second build the logging routine receives 232 shifted left once, giving 464. The older dongle looked for a literal 455. Even on matching firmware, logs can be disabled or interleaved with other output.

The GPIO values describe software configuration. They do not verify physical USB-C routing, supply voltage or whether an alternate board connects both directions. There is no verified Charge, Xtreme, Boombox or other Flip profile here.

## Trying an experimental build

1. Check your exact model, board revision, lead and installed version. Use just one UART transmitter. Keep playback paused at minimum volume.
2. Leave **Auto-detect firmware** selected for the five listed builds. For another build, choose **Any version** in the app or pass `--any-version` on the CLI. On the Blue Pill, hold PB0 at power-up and release while lit between two and five seconds. Five quick idle flashes confirm Any version. The app also offers a manual override for an exact four-part build, with one decimal digit per part.
3. Try **Check connection** or the Arduino **Test** edition first. Both can change factory mode and clear pending input. Neither sends a DSP command. Stop on a moisture or update warning.
4. Any version accepts unlisted codes using the same eight-hex-digit format. Three quick flashes followed by five slow flashes indicate an unlisted build in default mode, an invalid placeholder or conflicting versions. If firmware suppresses the factory message, the automatic sequence cannot verify entry. If already in ATS, use the app's manual ATS mode for a version-only check. Version detection still works in that mode.

A successful check on a new build verifies that exchange alone. Report the revision, version, adapter, mode and which actions were acknowledged. Redact identifiers. No live audio protection measurements are available.
