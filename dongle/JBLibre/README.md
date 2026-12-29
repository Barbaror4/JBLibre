# JBLibre v5.3 · Flip 7 RS

I tested v5.3 Control on my Flip 7 RS with stock 0.7.0.4. After seeing background traffic during failed v5.2 attempts, I added recovery for more interruptions during one button action. I haven't measured a first-try success rate.

> **Use at your own risk.** I haven't verified excursion or thermal protection in bypass. Keep playback paused at minimum volume while switching. A reply confirms a request. After a lost reply or restart, treat the DSP state as unknown and tap once to request normal processing before disconnecting.

**Upload once per edition.** The same sketch recognizes 0.7.0.4 plus four experimental builds, 0.7.1.2, 0.7.2.0, 0.7.6.0 and 0.7.8.1. I haven't tried those four on hardware. No header changes or per-speaker builds are needed.

I read the version on every button action. In normal mode the dongle checks the shell version before entering ATS and requires the same build again in ATS. When the speaker is already in ATS, the dongle uses its fresh ATS reply directly.

## Trying an unlisted version

I leave the five-build list enabled by default. Both editions include **Any version** for testing an older or newer Flip 7 RS without knowing its version number. No recompilation is needed.

1. Leave the JBL lead unplugged. Hold **PB0** as you power up or reset the Blue Pill.
2. Keep holding until the LED lights after about two seconds. **Release while lit, before five seconds.** Five quick flashes repeating every two seconds indicate Any version at idle. A single idle blink means the default list is active.
3. Connect the three-wire lead. Use the Test edition first. A fresh tap checks the version and may enter ATS. The power-up gesture itself sends nothing.
4. To return to the default, unplug the lead and restart the Blue Pill with PB0 released. The mode lasts only until reset.

Any version skips the list. It still requires a complete eight-digit hexadecimal version reply, excludes all-zero and all-F placeholders, and rejects mismatches. A valid reply tells me the UART exchange worked. I still need to establish whether the audio commands behave the same on that build.

The factory message moved from line 455 to 464 between two builds I compared. The parser accepts one to five digits, case and spacing changes, known console prompts and bare version lines. Try the Test edition first.

**Compatibility** — The wiring and commands below apply to this RS unit. Charge, Xtreme, Boombox and other Flip variants remain unverified. Check the connector routing, UART voltage and firmware commands separately for each model before connecting a dongle. A shared processor alone cannot establish compatibility.

Use a Blue Pill STM32F103CBT6 with an 8 MHz crystal. The dongle stays silent until you release the button.

**From normal mode, hold PB0 for two to three seconds and release once.** In the control edition, the same gesture handles ATS entry, verification and the request for bypass. No preliminary tap or speaker restart is part of the procedure. Wait for a steady light. Tap once to request normal processing and look for two short flashes. The test edition stops at four flashes after ATS verification.

V5 paces the shell text and can clear a previous attempt's unfinished line, including after the dongle has restarted. Use a dedicated UART lead. It can erase pending terminal input. Keep playback paused at minimum while testing.

**Physical v4 check on one RS.** Two taps stopped at the normal console. A tap after a fresh JBL boot entered ATS and received the normal-processing acknowledgment. With ATS active, a hold received the bypass acknowledgment and a separate tap received the normal-processing acknowledgment. Entry remains intermittent. Playback stayed paused. No DSP state or audio measurement was made.

**Upgrading an older dongle.** Disconnect the JBL while programming the STM32. Check the v5.3 label on the first line of the new sketch. The wiring and ordinary tap and hold gestures are unchanged. If a fault repeats, keep the speaker paused and record the LED for eight seconds so both groups of flashes are visible.

## My plug and controller

I used a salvaged plug with twelve exposed thin solder tails on the four-pad face. My [interactive photo guide](../../docs/lead/index.html) shows the candidate positions on my plug. Open it locally after extracting the ZIP. Verify your own plug and orientation before wiring.

![My USB-C plug and the two alternative controllers](../../docs/lead/TypeC.svg)

![Three-wire UART schematic](Wiring.svg)

## Build the three-wire lead

Use the same plug orientation and leads that worked with the modified CH341A. Solder with everything unplugged. Keep leads short, insulate adjacent pads and secure the fine wires against strain. Check for shorts before connecting.

| Connection | Wiring |
|---|---|
| JBL GND | Blue Pill GND |
| JBL TX, previously connected to CH341A RXD | Blue Pill PA10 (A10, USART1 RX) |
| JBL RX, previously connected to CH341A TXD | Blue Pill PA9 (A9, USART1 TX) through **one 1 kΩ series resistor**. Reuse the one in the lead if fitted. |
| Button | PB0 (B0) to GND through a normally open momentary switch. The sketch enables the internal pull-up. |
| Indicator | PB1 (B1) through a **second 1 kΩ resistor** to the anode of a low-current red LED. Cathode (flat side) to GND. |
| Power | Blue Pill USB socket from a separate supply. JBL on its own battery. |

Only **GND, TX and RX** go between devices. Leave VBUS, 5 V, 3V3, USB data and all other pins unwired. Use 3.3 V logic. The series resistor limits current and does not convert 5 V signals. Keep the CH341A off the bus during use. Run both devices before mating the plug. Disconnect the plug before programming or removing power from either device. Stop and unplug if the speaker indicates moisture.

## Program the Blue Pill in Arduino IDE

1. Disconnect the speaker. Extract the ZIP and open `JBLibre/JBLibre.ino`. In the repository open `dongle/JBLibre/JBLibre.ino`. Leave all four headers in the same directory. Extract the test and control ZIPs into separate folders. Uploading replaces the Blue Pill's current application.
2. Select **STM32 MCU based boards** by STMicroelectronics (compiled with 3.0.0), **Generic STM32F1 series**, then **BluePill F103CB (or C8 with 128k)**. Use USB support **None**, U(S)ART support **Enabled (generic 'Serial')** and optimization **Smallest (-Os default)**. No additional libraries are needed.
3. Check the two options near the top of the sketch. Leave `autoEnterATS = true` for automatic entry. Use **`versionOnly = true`** for the first test (already set in the test ZIP). This can enter ATS and check the version with either gesture. It sends no sound commands. The control ZIP uses `versionOnly = false`. Click Verify.
4. Choose one programming method below. The Blue Pill USB connector supplies power in this setup. Use STM32CubeProgrammer for the upload.

| Programmer | Procedure with JBL disconnected |
|---|---|
| Modified 3.3 V CH341A in UART mode | Connect common GND, adapter TXD → PA10 and adapter RXD ← PA9. Leave adapter power pins disconnected. Set BOOT0 = 1 and BOOT1 = 0. Reset the board. Close PuTTY and the PC DSP tool. Select the adapter's COM port and **STM32CubeProgrammer (Serial)**, then Upload. After upload remove the adapter, set BOOT0 = 0 and reset. |
| ST-LINK | Set BOOT0 = 0. Connect SWDIO to PA13, SWCLK to PA14 and GND to GND. Follow the probe's instructions for target voltage sense. Use a single board power source. Choose **STM32CubeProgrammer (SWD)** and Upload. Remove the programmer before use. |

See the [STM32duino upload guide](https://github.com/stm32duino/Arduino_Core_STM32/wiki/Upload-methods) and [ST bootloader application note, STM32F10xxx](https://www.st.com/resource/en/application_note/an2606-introduction-to-system-memory-boot-mode-stmicroelectronics.pdf).

## First test and everyday use

1. Power the Blue Pill over USB with the button released. The external PB1 LED and the active-low PC13 LED blink once every two seconds. Wait until the first brief blink ends. The loop runs immediately and needs a released button before accepting a press. Start the JBL normally on battery. Pause playback and set volume to minimum.
2. If the speaker is running normally, leave it on. Wait for startup to finish. Use the dongle as the only transmitter. Close any other UART client and finish any firmware update before connecting the three-wire plug. Leave the JBL buttons alone.
3. To test automatic entry, start outside ATS. **Hold PB0 for two to three seconds**, then release. Wait for the rapid activity blinks to finish. A hold of six seconds or more cancels the action. Use PB1 as the reference on boards with a different built-in LED.
4. The test edition stops after a complete ATS version reply for a recognized build. If the JBL was already in ATS, this checks connectivity only. Disconnect the JBL before uploading a different edition. In the control edition a steady LED means the bypass toggle was acknowledged. **Tap and release** for normal processing. This does not exit ATS.

| LED after the transaction | Meaning |
|---|---|
| One flash every two seconds | Idle with the default firmware list |
| Five quick flashes every two seconds | Idle in Any version mode |
| Two flashes | Normal processing request acknowledged |
| Steady on | Bypass toggle acknowledged after a normal request |
| Three quick flashes, pause, then slower flashes | Error or cancelled hold. Count the slower flashes below. Treat the sound mode as unknown. |
| Four flashes | Test build received the exact ATS version reply |

### Reading a fault

Each group starts with three quick flashes. Count only the **slower** flashes after the pause. These locate the stage that stopped. A warning or a broken wire can affect multiple stages.

| Slow flashes | Where the request stopped | What to check |
|---|---|---|
| 1 | Startup, initial listening or cancelled hold | Check for warnings, power, plug orientation and the button. If the error appears at power-up, check the board and clock selection. |
| 2 | Normal shell, line clearing, version or key echo | Check the plug and UART wiring. If the speaker is still in normal mode, try manual entry below. |
| 3 | ATS entry marker or ATS version | Check TX/RX, speaker startup and firmware. Try the manual entry below if needed. |
| 4 | Restore or bypass acknowledgment | The request might already have taken effect. Keep playback paused and tap once to restore. |
| 5 | Unlisted build in default mode, placeholder code or conflicting replies | The dongle stopped before any sound request. Check the actual version with the Python app. |

### If Auto ATS fails

After **three quick flashes followed by two or three slow flashes**, check the wiring and wait for the dongle to finish. Keep playback paused at minimum volume. Stop and unplug if you see a moisture warning. Wait for any firmware update to finish.

1. If the Flip 7 RS is already in ATS, skip to step 3. Otherwise disconnect the speaker lead and leave the speaker **on in normal mode**.
2. Hold **Bluetooth + Volume Up (+) + Volume Down (−)** on the speaker together for **about 10 seconds**, then release all three. Leave **Play** and **Power** alone.
3. Reconnect the lead if needed. **Tap PB0 once**. In **Test**, four flashes confirm a version reply with no audio request. In **Control**, the tap requests normal DSP and two flashes confirm acknowledgment. A long press in Control requests bypass.

The standard sketch checks an existing ATS session without recompiling. To always skip shell entry, set `autoEnterATS = false` before uploading. With `versionOnly = true` and automatic entry disabled, the only outgoing request is the version query.

**A lost reply can leave bypass active.** Keep playback paused. Check the plug, ATS mode and power, then tap to request normal in the control build. Never use a second hold to recover. Before unplugging, request normal and wait for two flashes. Removing power or the dongle sends no restore command. A silent disconnect can leave a stale LED indication.

The LED reports UART acknowledgments. The stock handlers can return success without verifying the DSP change. Excursion and thermal protection during bypass remain unconfirmed. The dongle cannot monitor the drivers, enforce a safe volume or detect every moisture warning. Keep volume at minimum while switching.

## Protocol and verification

The [STM32F103CB pin table](https://www.st.com/resource/en/datasheet/stm32f103cb.pdf) and [RM0008](https://www.st.com/resource/en/reference_manual/cd00171190.pdf) cover USART1 and DMA1 channel 5. The sketch checks for a 72 MHz peripheral clock from the external oscillator and PLL. It uses 3,000,000 baud, 8N1, no flow control, circular DMA reception and high-impedance PA9 between transmissions. Keep Serial, Serial1 and DMA1 channel 5 free.

1. After release, listen for fresh JBL console messages. Normally 900 ms of silence selects the direct ATS version check. An acknowledgment less than 15 seconds old with no intervening traffic shortens this to 250 ms. Manual entry always uses 250 ms. If the normal shell only echoes the ATS probe, wait for recognizable logs before switching to the shell. An echo alone cannot enable DSP commands.
2. After a recognized normal log and a 45 ms gap, check the line using backspace. The RS ignores it on an empty line. Require two consecutive silent probes of 20 ms each. Each edit must return exactly `08 20 08`. Wait at least 6 ms between acknowledged erasures. A complete background log can precede or follow that reply. Recheck after quiet up to twice if logs obscure the check. The limit is the unfinished line's length when known, otherwise 18 acknowledged erasures. The next probe can erase one additional character and stop the transaction on an overlong line. Keep the UART dedicated to the dongle.
3. Type `user get_ver` with an 80 µs gap between characters. Require its exact uninterrupted echo and 18 ms of quiet before sending CR. If recognized logs surround the echo, require complete lines and 45 ms of quiet. Check one version line, then type `app input 0x40001f` with the same pacing and echo rule. A partial echo or a complete but unfamiliar diagnostic after the echo or version can trigger one recovery per line type. Wait for 80 ms of quiet. For a fully echoed, unsubmitted command require an erase acknowledgment for every character. Check for a blank line and obtain a matching version before retyping the key. A malformed erasure, conflicting version or repeated interruption stops the request.
4. Wait for the full factory entry message, 250 ms of quiet and a new complete ATS version exchange. Missing logs, a busy console or a blocked key event can prevent entry. Neither the echo nor the log authorizes an audio request.
5. In the control build, a tap requests `TL_EXIT_SPK_BYPASS`. Because `TL_SPK_BYPASS` toggles the setting, a hold first requests normal, waits for its exact success reply and then sends the toggle once. ATS commands remain contiguous with no terminator. ATS replies must end with CRLF followed by 70 ms of quiet. The sketch never retries a submitted key or an audio request. It sends no flash commands.
