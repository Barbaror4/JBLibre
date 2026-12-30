# Windows 0.5.3 compatibility

## Flip 7 RS

I tested one Flip 7 RS with a CH341A, first on 0.7.0.4 and then on 0.7.6.0. I heard additional bass and no voice prompt after the original bypass request. I used diagnostic builds to capture both requests after the update. I then tested the 0.5.3 Windows app on this speaker. The earlier v5.3 dongle uses the ATS protocol. Its [compatibility notes](https://github.com/Barbaror4/JBLibre/blob/v0.3.1/docs/compatibility.md) are separate.

| Speaker firmware | Saved catalog channel | Build suffix | Expected UART code | Evidence |
| --- | --- | --- | --- | --- |
| 0.7.0.4 | Portable release | 2605251814 | `00070004` | Direct key, event 63 and path 1 observed |
| 0.7.1.2 | One development | 2607031957 | `00070102` | Package only |
| 0.7.2.0 | Portable staging | 2607311443 | `00070200` | Static application comparison only |
| 0.7.6.0 | One release | 2611042032 | `00070600` | Version, bypass (63 → 1) and normal (62 → 0) logged |
| 0.7.8.1 | One staging | 2612151143 | `00070801` | Package only |

I captured the wire codes for 0.7.0.4 and 0.7.6.0 and inferred the other three from their encoding. The Windows app verifies the normal shell version on every check and toggle. A repeated version check within one action must agree with the first.

These are the five builds in the available collection. A saved channel label does not establish what a particular speaker can install. Each download matched the saved catalog digest and inventory size. Each embedded manifest identifies `ats2875h_flip7`. Both payloads in each package matched their manifest sizes and CRCs. That verifies container consistency. It cannot establish whether a particular UART is enabled.

## What changed on 0.7.6.0

A valid reply could arrive alongside Bluetooth audio status, LED, scan, RSSI or FAPS timing messages. My original 0.4.1 app sometimes stopped during these checks. The diagnostic parser recognized the added records. One return attempt stopped before sending the toggle. In the successful capture, the tool cleared interrupted input and verified the firmware again before submitting once.

| Request | Event and source line | Path | DSP communication OK after Enter |
| --- | --- | --- | --- |
| Bypass | 63 at `main_input_event_handle:740` | 1 | 17.023 ms |
| Normal | 62 at `main_input_event_handle:742` | 0 | 14.552 ms |

The timings include USB buffering and describe these two captures only. Each request had the same key log. The optional OK followed the path. Neither that message nor the path measures the live audio output.

## Where the two available applications agree

Offsets refer to the application image, in hexadecimal. These observations come from existing application copies. No vendor images are distributed here.

| Evidence | 0.7.0.4 | 0.7.2.0 |
| --- | --- | --- |
| GPIO2 and GPIO3 table, both entries `0x827` | `0x12BD10` | `0x134EC0` |
| UART_0 device registration, 3,000,000 baud | `0x111494` | `0x118FC4` |

My older comparison covered the factory protocol. It did not establish the normal-shell key route on 0.7.2.0. The current code expects `app input 0x400020` to select the same handler as it does on 0.7.0.4. A different firmware could ignore it or do something else. A matching version alone cannot prove the action is safe.

The GPIO values describe software configuration. They do not verify physical USB-C routing, supply voltage or whether an alternate board connects both directions. There is no verified Charge, Xtreme, Boombox or other Flip profile here.

## Unlisted builds and other models

The default setting recognizes the five Flip 7 RS versions above. To require one build, select it or type a four-part version with one digit per part. **Any version** accepts unlisted Flip 7 RS firmware but still requires a complete, consistent reply. A successful check verifies only that exchange.

**Charge 6 GG-AQ is a locked preview.** Selecting it disables serial actions. I have no confirmation of the retail UART command, pinout, voltage or baud rate on this model. The app excludes 3.0.7.1 and 5.0.3.1 in Flip 7 format as a precaution. Those exclusions cannot identify every other model.

For a compatibility report, include the exact model, hardware revision, firmware, adapter and displayed result. Keep private captures, Bluetooth addresses and serial numbers out of reports.
