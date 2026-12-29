# Flip 7 firmware compatibility

**Tested on one Flip 7 RS with stock 0.7.0.4. All other firmware versions are experimental and untested on hardware.** The owner reported success with the v5 dongle. The new v5.1 parser and Python 0.1.0 have offline test coverage only. Select the exact build already installed. There is no need to install an OTA to use this project.

| Speaker firmware | Saved catalog channel | Build suffix | Arduino selection | Evidence |
| --- | --- | --- | --- | --- |
| 0.7.0.4 | Portable release | 2605251814 | `0x0704` | Owner-tested v5 on RS, UART captured |
| 0.7.1.2 | One development | 2607031957 | `0x0712` | Package only |
| 0.7.2.0 | Portable staging | 2607311443 | `0x0720` | Static application comparison only |
| 0.7.6.0 | One release | 2611042032 | `0x0760` | Package only |
| 0.7.8.1 | One staging | 2612151143 | `0x0781` | Package only |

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
2. In the app, pick the exact version. The CLI accepts `--firmware 0.7.2.0`. The app can also take a typed version with four single decimal digits. Unlisted versions are experimental and assume the same version encoding. The dongle options are listed above.
3. Try **Check connection** or the Arduino **Test** edition first. Both can change factory mode and clear pending input. Neither sends a DSP command. Stop on a moisture or update warning.
4. Unknown or mismatched replies stop the exchange. If firmware suppresses the factory message, the automatic sequence cannot verify entry. If already in ATS, use the app's manual mode for a version-only check.

A successful check on a new build verifies that exchange alone. Report the revision, version, adapter, mode and which actions were acknowledged. Redact identifiers. No live audio protection measurements are available.
