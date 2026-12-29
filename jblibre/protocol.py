"""One user request on an already-open serial transport. No persistent DSP state."""
from dataclasses import dataclass, replace
from enum import Enum
import re
import time
from typing import Callable

from .profiles import FLIP7_BY_CODE, FLIP7_RS, Profile, display_version

PROMPT = re.compile(rb"^(?:shell>|uart:~\$)[ \t]*", re.I)
VERSION_LINE = re.compile(rb"ver[ \t]*=[ \t]*([0-9a-f]{8})", re.I)
CONSOLE_TEXT = re.compile(rb"ver\s*=|shell>|uart:~\$|user get_ver|app input|tl_|factory ats|fail|error|warning|drop key")


class Action(str, Enum):
    CHECK = "check"
    BYPASS = "bypass"
    NORMAL = "normal"
    TOGGLE = "toggle"


class ProtocolError(RuntimeError):
    """The exchange stopped. Never automatically retry a sound command."""


class ATSEntryError(ProtocolError):
    """Console entry or ATS verification failed before any audio command."""


class _BackgroundBurst(Exception):
    """Discard the pending line, or recheck the completed read-only query."""


@dataclass(frozen=True)
class Result:
    action: Action
    firmware: str
    entered_ats: bool
    replies: tuple[str, ...]


class Session:
    """Synchronous transport adapter. The caller owns the port and closes it."""

    def __init__(self, port, profile: Profile | None = None, progress: Callable[[str], None] = lambda _: None,
                 *, clock=time, any_version=False):
        if not isinstance(any_version, bool) or (any_version and profile is not None):
            raise ValueError("Any version requires a boolean and no pinned profile.")
        self.any_version = any_version
        self.port = port
        self.requested = profile
        self.pinned = profile
        self.progress = progress
        self.clock = clock
        self.warning_tail = b""
        self.deadline = 0.0

    @property
    def p(self) -> Profile:
        # All supported RS builds share the discovery commands and baud rate.
        return self.pinned or FLIP7_RS

    def _guard(self, chunk):
        text = self.warning_tail + re.sub(rb"[\s:]+", b"", chunk.lower())
        self.warning_tail = text[-40:]
        if any(s in text for s in (b"waterleak", b"usbwaterstatusis1",
                                   b"warningactiveis1", b"wanringactiveis1")):
            raise ProtocolError("Water or port warning. Disconnect the lead and check the port.")
        if any(s in text for s in (b"dfumode", b"otarunning", b"keydisableinota")):
            raise ProtocolError("Update mode detected. Wait for a normal startup.")
        if b"\0" in chunk:
            raise ProtocolError("Invalid UART data. Check the profile and wiring.")

    def _read(self, first, gap, limit, *, until=None, erase=False):
        """Bound both time and memory even if the speaker never stops logging."""
        start = last = self.clock.monotonic()
        end = min(start + limit, self.deadline)
        data = bytearray()
        while self.clock.monotonic() < end:
            chunk = self.port.read(max(1, min(4096, self.port.in_waiting)))
            now = self.clock.monotonic()
            if now >= end:
                break
            if chunk:
                self._guard(chunk)
                data.extend(chunk)
                if len(data) > 32768:
                    raise ProtocolError("Too much UART traffic. No further requests sent.")
                last = now
            elif until is not None and not until(data):
                continue
            else:
                quiet = gap if data else first
                if erase and data == b"\b \b":
                    quiet = .006
                if now - last >= quiet:
                    return bytes(data)
        if until is not None and not until(data):
            raise ATSEntryError("No factory ATS marker. The key will not be repeated.")
        raise ProtocolError("UART did not go quiet before the timeout.")

    def _write(self, command, *, paced=False):
        if self.port.in_waiting or self.clock.monotonic() >= self.deadline:
            raise ProtocolError("Unexpected traffic or timeout before transmission.")
        if not paced:
            if self.port.write(command) != len(command):
                raise ProtocolError("Short UART write. The request was not repeated.")
            return
        # Only the two shell strings are paced. CR is a separate checked write.
        for i, char in enumerate(command):
            if i:
                self.clock.sleep(.00008)
            if self.clock.monotonic() >= self.deadline or self.port.write(bytes([char])) != 1:
                raise ProtocolError("Incomplete shell write. Enter was withheld.")

    def _log(self, line):
        line = line.strip(b" \t").replace(b"\t", b" ").lower()
        return (len(line) <= 191 and all(32 <= b <= 126 for b in line)
                and not CONSOLE_TEXT.search(line)
                and any(line.startswith(p.lower()) and len(line) > len(p) for p in self.p.log_prefixes))

    def _possible_log(self, line):
        # Unfamiliar telemetry can trigger a discard, never permission for CR.
        line = line.strip(b" \t").replace(b"\t", b" ").lower()
        return (6 <= len(line) <= 191 and all(32 <= b <= 126 for b in line)
                and not CONSOLE_TEXT.search(line) and re.search(rb"[0-9]", line)
                and re.search(rb"[ :=]", line))

    def _has_log(self, data):
        return any(self._log(line) for line in re.split(rb"[\r\n]+", data)[:-1])

    def _logs_only(self, data):
        if not data:
            return True
        lines = [line for line in re.split(rb"[\r\n]+", data) if line]
        return data.endswith((b"\n", b"\r")) and bool(lines) and all(map(self._log, lines))

    def _blank(self, budget, *, exact=False):
        # Erase only on the dedicated, recognized console. Never use CR to clear a line.
        silent = obscured = 0
        while silent < 2:
            self._write(b"\b")
            reply = self._read(.020, .045, .32, erase=True)
            if not reply:
                silent += 1
                continue
            silent = 0
            before, erased, after = reply.partition(b"\b \b")
            if not self._logs_only(before) or not self._logs_only(after):
                raise ATSEntryError("Unexpected line editor reply. Enter was withheld.")
            if erased:
                budget -= 1
                if budget < 0:
                    raise ATSEntryError("Pending text exceeds the supported line length.")
            if before or after:
                obscured += 1
                if obscured > 2:
                    raise ATSEntryError("Background logs obscured the empty-line check.")
        if exact and budget:
            raise ATSEntryError("The pending command was not fully erased. Enter was withheld.")

    def _interrupted(self, data, command):
        # A partial echo can only be discarded. Never join text across a log.
        pos = 0
        while data:
            if data.startswith((b"\r", b"\n")):
                data = data[1:]
                continue
            line = re.match(rb"([^\r\n]+)[\r\n]+", data)
            if line and self._log(line[1]):
                data = data[line.end():]
                continue
            match = command.find(data[:1], pos)
            if match < 0:
                return False
            pos, data = match + 1, data[1:]
        return True

    def _echo(self, command):
        self._write(command, paced=True)
        data = self._read(.080, .045, .5)
        before, found, after = data.partition(command)
        if found and self._logs_only(before) and self._logs_only(after):
            return True
        if found and self._logs_only(before) and after.endswith((b"\r", b"\n")):
            lines = [line for line in re.split(rb"[\r\n]+", after) if line]
            if lines and all(self._log(line) or self._possible_log(line) for line in lines):
                raise _BackgroundBurst
        if not self._interrupted(data, command):
            raise ATSEntryError("Unrecognized console echo. Enter was withheld.")
        return False

    def _identify(self, code: bytes):
        # Use the first complete reply for this action. Retries and the ATS
        # handoff must agree, even if the second version is also supported.
        if self.pinned is not None:
            if code.lower() != self.pinned.version_code.lower():
                raise ProtocolError(f"Firmware mismatch. Expected {self.pinned.firmware}, "
                                    f"received {display_version(code)}. No audio request sent.")
            return
        build = FLIP7_BY_CODE.get(code)
        if build is None and self.any_version and code.lower() not in (b"00000000", b"ffffffff"):
            build = replace(FLIP7_RS, key="flip7-rs-unlisted", firmware=display_version(code),
                            version_code=code, experimental=True)
        if build is None:
            raise ProtocolError(f"Unlisted firmware {display_version(code)}. "
                                "Automatic detection stopped before any audio request.")
        self.pinned = build
        suffix = " (experimental)" if build.experimental else ""
        self.progress(f"Detected {build.firmware}{suffix}")

    def _shell_version(self):
        self._write(b"\r")
        data = self._read(1.5, .060, 1.7)
        lines = re.split(rb"[\r\n]+", data)
        codes = []
        collision = False
        for i, raw in enumerate(lines):
            line = PROMPT.sub(b"", raw.strip(b" \t"))
            if not line:
                continue
            if i == len(lines) - 1:
                raise ATSEntryError("Incomplete shell reply. No factory key sent.")
            version = VERSION_LINE.fullmatch(line)
            if i and version:
                codes.append(version[1])
            elif not self._log(line):
                if codes and self._possible_log(line):
                    collision = True
                    continue
                raise ATSEntryError("Unexpected shell response. No factory key sent.")
        if len(codes) != 1:
            raise ATSEntryError("No unique, complete firmware version. No factory key sent.")
        self._identify(codes[0])
        if collision:
            raise _BackgroundBurst

    def _enter(self, budget):
        retried = set()
        exact = False
        while True:
            self.progress("Checking the console line")
            self._blank(budget, exact=exact)
            exact = False
            self.progress("Checking stock firmware")
            failed = self.p.query
            budget = len(failed)
            try:
                if self._echo(self.p.query):
                    budget = 0  # The version query is submitted, the editor is empty.
                    self._shell_version()
                    self.progress("Entering factory ATS")
                    failed = self.p.entry
                    budget = len(failed)
                    if self._echo(self.p.entry):
                        self._write(b"\r")
                        self._read(4, .250, 4, until=self.p.has_marker)
                        return
            except _BackgroundBurst:
                exact = True
            if failed in retried:
                raise ATSEntryError("Repeated interruption. No further requests sent.")
            retried.add(failed)
            self.progress("Clearing unfinished input")
            late = self._read(.080, .080, 1)
            if not self._logs_only(late):
                raise ATSEntryError("Unexpected text during line recovery.")

    def _version(self):
        self.progress("Verifying ATS version")
        self._write(self.p.check)
        return self._read(1.5, .070, 1.7)

    def _connect(self, auto):
        self.progress("Listening for the speaker")
        data = self._read(.900 if auto else .250, .060, 4)
        entered = False
        if data and not auto:
            raise ATSEntryError("Serial traffic detected. Wait for ATS to go quiet.")
        if data and not self.p.has_marker(data) and not self._has_log(data):
            # Opening a port mid-line can leave just the tail of a log.
            data += self._read(.900, .060, 1.5)
        if self.p.has_marker(data):
            self._read(.250, .250, 2)
        elif data:
            if not self._has_log(data):
                raise ProtocolError("Unrecognized serial traffic. No request sent.")
            self._enter(max(len(self.p.entry), len(self.p.query)))
            entered = True
        answer = self._version()
        # A quiet shell can echo the ATS request. Require fresh console evidence
        # before clearing that exact line. A bare echo never authorizes Enter.
        if auto and not entered and not data and answer.startswith(self.p.check):
            rest = answer[len(self.p.check):]
            if not rest.startswith(b"="):
                if not rest:
                    rest = self._read(1.2, .060, 1.5)
                if self._logs_only(rest) and self._has_log(rest):
                    self._enter(len(self.p.check))
                    entered = True
                    answer = self._version()
        frame = re.fullmatch(re.escape(self.p.check) + rb"=BT:([0-9a-fA-F]{8})\r\n", answer)
        if frame:
            self._identify(frame[1])
        if not frame or self.pinned is None:
            raise ATSEntryError("No exact ATS version reply. Check the selected port and mode.")
        return entered, answer

    def execute(self, action: Action, *, auto_ats=True) -> Result:
        action = Action(action)
        self.pinned = self.requested
        self.deadline = self.clock.monotonic() + 18
        entered, version = self._connect(auto_ats)
        replies = [version]
        sequence = {
            Action.CHECK: (), Action.NORMAL: (self.p.normal,),
            Action.TOGGLE: (self.p.toggle,), Action.BYPASS: (self.p.normal, self.p.toggle),
        }[action]
        for cmd in sequence:
            self.progress("Requesting normal processing" if cmd == self.p.normal
                          else "Requesting one bypass toggle")
            try:
                self._write(cmd)
                answer = self._read(2.5, .070, 2.7)
                if answer != cmd + b"=SUCCESS\r\n":
                    raise ProtocolError("Missing or unexpected acknowledgment.")
            except (ProtocolError, OSError) as exc:
                raise ProtocolError(f"{exc} Audio state unknown. Do not repeat the toggle.") from exc
            replies.append(answer)
        return Result(action, self.p.firmware, entered,
                      tuple(s.decode("ascii").rstrip("\r\n") for s in replies))
