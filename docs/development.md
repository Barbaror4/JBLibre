# Developing JBLibre

The Python controller opens a single port per explicit action. `jblibre.ports` handles local devices. `jblibre.profiles` holds board-specific identifiers. `jblibre.protocol.Session` owns a single transaction. The GUI and CLI share the public `run` function. The STM32 sketch is independent of Python.

## Extending the controller

1. Establish connector routing, I/O voltage, direction and baud rate for the exact board revision. The device name that appears in an operating system identifies the adapter.
2. Compare the startup logs, version framing, shell editor, factory entry marker and response semantics against the RS implementation. Add **synthetic** test fixtures for the differences, including mismatched versions and missing replies.
3. For a board that actually uses this protocol, add an immutable `Profile` in `jblibre/profiles.py` and register its unique key in `PROFILES`. The GUI and CLI consume the same registry. Keep separate entries for incompatible firmware.
4. If another board uses different framing or a different entry procedure, implement a separate controller instead of weakening the current checks. Start live validation with a check only. Publish evidence and limits before claiming support.

Only known console output permits the line editor path. The app checks for two silent backspaces, types and verifies the version query, verifies the exact selected version, then checks the factory key echo before submitting it. A truncated or split echo can trigger one cleanup per unsubmitted line type. Recovery starts over with a new version check. No submitted factory key or sound command is repeated automatically.

For another matching Flip 7 firmware, call `flip7_profile("0.7.2.0")` and pass the result to `run`. Add known releases to `FLIP7_LINES` and the corresponding Arduino selection to `Firmware.h`. Known log line numbers document the analysis only. Both parsers accept one to five decimal digits in that field. Test other dongle selections with `-DJBLIBRE_FW=0x0720` or the desired build code in the C++ compilation command.

An already quiet port receives a version query. A bare echo alone cannot authorize Enter. The speaker must acknowledge the expected ATS version with exact framing before any sound request. Host, USB bridge and STM32 timing differ. The Python serial driver may group writes, and host delays do not imply precise wire spacing.

## Offline checks

Run these from the repository root after installing pySerial. The desktop tests use a hidden Tk window and mock adapters. Without a display, those tests skip. The protocol tests have a simulated clock and separate input and echo buffers.

```sh
python -B -W error -m unittest discover -s tests -v
g++ -std=c++17 -O2 -Wall -Wextra -Werror -pedantic tests/native/test_dongle.cpp -o test_dongle
./test_dongle
g++ -std=c++17 -O2 -Wall -Wextra -Werror -pedantic -I tests/native/mock -I dongle/JBLibre tests/native/test_dongle_dma.cpp -o test_dongle_dma
./test_dongle_dma
```

Each firmware selection runs 18,732 simulated gestures, 1,685 startup timings and 1,128 mixed-log exchanges. Tests also vary the log line number, spacing, case and prompt. They cannot predict first-try success on a physical speaker.

## Packaging

Run `python tools/package.py` for the desktop source ZIP and both Arduino editions. The two sketches differ only in `versionOnly`. Build the optional wheel with `python -m pip wheel --no-deps --wheel-dir dist .`. Release artifacts belong in `dist` and stay out of the source commit. Use the GitHub release hashes to verify downloads.
