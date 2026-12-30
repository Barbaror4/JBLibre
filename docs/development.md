# Developing JBLibre

The Python controller opens a single port per explicit action. `jblibre.ports` handles local devices. `jblibre.profiles` holds board-specific identifiers. `jblibre.protocol.Session` owns a single transaction. The GUI and CLI share the public `run` function. The STM32 sketch is independent of Python.

## Extending the controller

1. Establish connector routing, I/O voltage, direction and baud rate for the exact board revision. The device name that appears in an operating system identifies the adapter.
2. Compare the startup logs, version framing, shell editor, key event, UI notification and requested path against the RS implementation. Add **synthetic** test fixtures for the differences, including mismatched versions and missing replies.
3. For a board that actually uses this protocol, add an immutable `Profile` in `jblibre/profiles.py` and register its unique key in `PROFILES`. The GUI and CLI consume the same registry. Keep separate entries for incompatible firmware.
4. If another board uses different framing or a different toggle procedure, implement a separate controller instead of weakening the current checks. Start live validation with a check only. Publish evidence and limits before claiming support.

## User acknowledgment

The first desktop toggle on a port and profile requires two independent confirmations. The first checkbox accepts the risk of permanent damage. The second confirms paused playback at minimum volume. Both start unchecked. Advancing, double-clicking Continue or cancelling at either step must never start a worker. No acknowledgment is saved to disk. A CLI toggle requires `YES` followed by `TOGGLE` in an interactive session or explicit `--accept-risk` for one invocation. The low-level Python API and the physical button have no dialog.

## Normal-shell transaction

The Windows app uses the normal Flip 7 RS console at 3,000,000 baud, 8N1. Only the Flip 7 RS has active profiles. The Charge 6 preview disables serial actions. The [v5.3 dongle](https://github.com/Barbaror4/JBLibre/blob/v0.3.1/docs/development.md) retains its separate ATS protocol.

`Action.LISTEN` reads for five seconds without writing. `Action.CHECK` and `Action.TOGGLE` wait for normal speaker logs. They can clear an interrupted line and require two silent Backspaces. The exact `user get_ver` echo must arrive before Enter. The app checks for a complete `ver=XXXXXXXX` reply and rejects placeholders and inconsistent versions.

The desktop ATS diagnostic is a separate action. It can send one version request to a quiet port after confirmation. No ATS reply authorizes a toggle. When ATS traffic is detected, the window locks Toggle on that port until a successful normal firmware check.

A check stops here. A toggle uses the same editor and echo checks for `app input 0x400020`. Once the key's CR is attempted, there is no path back to a send. The parser waits for the key, then one event from `main_input_event_handle`, then a matching `comm_interface` path. The 0.7.0.4 map at application offset `0x115650` assigns key 32 with hold mask `0x400000` to message 36. The handler at `0x2ABAE` toggles a cached flag and calls the path setter at `0x49464`. The physical scanner doesn't produce key 32 for Bluetooth + Volume Down.

| UI event | Controller path | Interpretation |
| --- | --- | --- |
| 63 | 1 | Bypass requested. I captured this on 0.7.0.4 and 0.7.6.0. |
| 62 | 0 | Normal requested. I captured this on 0.7.6.0. |

The result parser can recover exactly one missing primary key or event line. If the key line is missing, the original `main_app` type 7, command 0 dispatch must carry the exact key. If the event line is missing, the primary key must still precede the path. Both cases require the matching `system_app` type 31 and `sys_event` UI records after the path plus a DSP communication OK. An acknowledgment alone can never produce a mode. Missing paths and conflicting replies fail closed.

The desktop app writes each normal command as a burst and sends Enter separately after an exact echo. If a line is interrupted before submission, the app can clear it, recheck the console and retry with paced characters. An idle prompt or routine telemetry during an empty-line check triggers another bounded check. The app still requires two silent probes. Active moisture and USB heat warnings stop the exchange.

The parser accepts changes in source line numbers and spacing. A contradictory response after the path invalidates the result. Never infer a new mode from the last request.

## Python API

`run` takes a local port name and an action. A caller using the API directly must implement its own confirmation for audio changes.

```python
from jblibre import Action, run

info = run("COM53", Action.CHECK)
print(info.firmware)
```

With `profile=None` the app recognizes the five listed builds. Use `flip7_profile("0.7.2.0")` for an exact build or `any_version=True` without a profile to allow unlisted builds. A confirmed toggle returns `requested_mode` and a separate `dsp_ack` flag. Catch `ToggleUnconfirmed` when submission is uncertain. Retrying could reverse a successful change.

Pass `capture_dir` for private per-action diagnostics. The trace stores elapsed microseconds, direction and hex bytes. TX records are attempted writes. Check `result.json` for errors or truncation. Each capture is capped at 100,000 records and 8 MB per direction.

## Offline checks

Run these from the repository root after installing pySerial. The desktop tests use a hidden Tk window and mock adapters. Without a display, those tests skip. The protocol tests have a simulated clock and separate input and echo buffers.

```sh
python -B -W error -m unittest discover -s tests -v
g++ -std=c++17 -O2 -Wall -Wextra -Werror -pedantic tests/native/test_dongle.cpp -o test_dongle
./test_dongle
g++ -std=c++17 -O2 -Wall -Wextra -Werror -pedantic -I tests/native/mock -I dongle/JBLibre tests/native/test_dongle_dma.cpp -o test_dongle_dma
./test_dongle_dma
```

One native executable runs 18,732 simulated gestures, 1,685 startup timings and 1,128 mixed-log exchanges per build. It reuses a controller across all five builds and checks every pair of conflicting versions. Tests also vary the log line number, spacing, case and prompt. They cannot predict first-try success on a physical speaker.

## Packaging

Run `python tools/package.py` for the desktop source ZIP, both Arduino editions and the standalone photo guide. The two sketches differ only in `versionOnly`. Build the optional wheel with `python -m pip wheel --no-deps --wheel-dir dist .`. Release artifacts belong in `dist` and stay out of the source commit. Use the GitHub release hashes to verify downloads.

## Windows executable

With 64-bit Python and Tk on Windows x64, run the following from the repository root.

```powershell
py -3 -m pip install pyserial PyInstaller Pillow
py -3 tools/build_windows.py
```

The builder creates the EXE and a SHA-256 manifest in `dist/v<version>/`. Pillow renders the icon at build time. The launcher accepts `--port COM53` to select an adapter without opening it. Use the Python CLI for command-line actions. The bundled pySerial license comes from the [3.5 source distribution](https://github.com/pyserial/pyserial/blob/v3.5/LICENSE.txt).
