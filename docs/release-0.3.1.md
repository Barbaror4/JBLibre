## JBLibre 0.3.1

I added manual ATS instructions to the desktop app, CLI, dongle guide and USB-C photo guide. If automatic entry fails, the PC tools show the button combination and how to verify ATS without sending a sound command. The prompt leaves the next action up to you.

### If Auto ATS fails

1. Pause playback and set volume to minimum. If the Flip 7 RS is **on in normal mode**, hold **Bluetooth + Volume Up (+) + Volume Down (−)** together for **about 10 seconds**, then release all three. Leave Play and Power alone. Skip the buttons if already in ATS.
2. On PC, uncheck **Auto ATS** and click **Check connection**. In the CLI, run `python -m jblibre check --port COM53 --manual-ats` with your own port and firmware selection.
3. On the Blue Pill, tap PB0 once. **Test** verifies ATS only and flashes four times. **Control** requests normal processing and flashes twice on acknowledgment.

### Downloads

Choose the Python 0.3.1 desktop ZIP or wheel, the standalone USB-C guide, or one of the two STM32 v5.3 ZIPs. Both dongle packages include updated instructions. The sketches are unchanged, so an existing v5.3 dongle needs no upload.

I tested Python 0.3.0 and v5.3 Control on my Flip 7 RS running 0.7.0.4. The new prompts were tested offline. Other builds and models remain unverified. Use at your own risk. I haven't verified driver protection in bypass. A lost DSP reply leaves the state unknown. Keep playback paused and request normal processing after reconnecting.

[Manual entry guide](https://github.com/Barbaror4/JBLibre/blob/v0.3.1/README.md#if-auto-ats-fails) · [Disclaimer](https://github.com/Barbaror4/JBLibre/blob/v0.3.1/README.md#disclaimer) · [Research on USMI](https://usmi.mybb.ru/viewtopic.php?id=97#p4715)
