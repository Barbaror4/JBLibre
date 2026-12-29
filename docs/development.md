# Developing JBLibre

The Python controller opens a single port per explicit action. `jblibre.ports` handles local devices. `jblibre.profiles` holds board-specific identifiers. `jblibre.protocol.Session` owns a single transaction. The GUI and CLI share the public `run` function. The STM32 sketch is independent of Python.

## Extending the controller

1. Establish connector routing, I/O voltage, direction and baud rate for the exact board revision. The device name that appears in an operating system identifies the adapter.
2. Compare the startup logs, version framing, shell editor, factory entry marker and response semantics against the RS implementation. Add **synthetic** test fixtures for the differences, including mismatched versions and missing replies.
3. For a board that actually uses this protocol, add an immutable `Profile` in `jblibre/profiles.py` and register its unique key in `PROFILES`. The GUI and CLI consume the same registry. Keep separate entries for incompatible firmware.
4. If another board uses different framing or a different entry procedure, implement a separate controller instead of weakening the current checks. Start live validation with a check only. Publish evidence and limits before claiming support.

Only known console output permits the line editor path. The app checks for two silent backspaces, types and verifies the version query, verifies the exact selected version, then checks the factory key echo before submitting it. A truncated or split echo can trigger one cleanup per unsubmitted line type. Recovery starts over with a new version check. No submitted factory key or sound command is repeated automatically.

For automatic detection, omit the profile or pass `profile=None`. To require one exact version, pass `flip7_profile("0.7.2.0")` to `run`. Each transaction binds the first valid response to one build. Retries and the shell-to-ATS transition must keep that version. The STM32 keeps this selection in RAM for one gesture. A recent successful action only changes the initial wait.

I keep the automatic list narrow. For another compatible Flip 7 firmware, add its version to `FLIP7_LINES`, its eight-byte code to `Flip7Firmware::accept` in `Firmware.h`, and its cases to both test suites. All listed versions ship together. Known log line numbers document my analysis only. Both parsers accept one to five decimal digits in that field.

An already quiet port receives a version query. A bare echo alone cannot authorize Enter. The speaker must acknowledge the expected ATS version with exact framing before any sound request. Host, USB bridge and STM32 timing differ. The Python serial driver may group writes, and host delays do not imply precise wire spacing.

## Offline checks

I use `any_version=True` without a profile to try an unlisted build. The dongle has the same opt-in through PB0 at power-up. Both expect eight hexadecimal digits, reject all-zero or all-F placeholders and still check for matching replies. Unlisted examples in tests are synthetic. They do not establish that the builds exist.

I replayed the 84-byte and 24-byte bursts at the 4, 14 and 22 ms gaps observed in my v5.2 test. The live capture kept sizes and timing only, so I used simulated payloads. Recognized diagnostics can surround a complete echo. A complete but unfamiliar telemetry line can only trigger a restart of the shell check. After a full unsubmitted echo, recovery requires the exact number of erase replies and two silent probes. A submitted key or DSP request is never retried automatically.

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
