"""One user request on an already-open serial transport. No persistent DSP state."""
from dataclasses import dataclass, replace
from enum import Enum
import re
import time
from typing import Callable

from . import telemetry
from .profiles import CHARGE6_CODES, CHARGE6_NOTICE, FLIP7_BY_CODE, FLIP7_RS, Profile, display_version

PROMPT = re.compile(rb"^(?:shell>|uart:~\$)[ \t]*", re.I)
VERSION_LINE = re.compile(rb"ver[ \t]*=[ \t]*([0-9a-f]{8})", re.I)
CONSOLE_TEXT = re.compile(rb"ver\s*=|shell>|uart:~\$|user get_ver|app input|tl_|factory ats|fail|error|warning|drop key")


class Action(str, Enum):
    CHECK = "check"
    TOGGLE = "toggle"
    LISTEN = "listen"
    ATS_CHECK = "ats-check"


class ProtocolError(RuntimeError):
    """The exchange stopped. Never automatically retry a sound command."""


class ShellError(ProtocolError):
    """The console exchange stopped before submitting a sound command."""


class FactoryMode(ShellError):
    """The normal shell is unavailable. No ATS commands are sent."""


ATS_HELP = ("ATS factory traffic detected. Unplug the lead, restart the speaker normally "
            "without holding buttons, then reconnect and check firmware.")
ATS_QUERY = b"TL_DUT_SW_VER"
ATS_REPLY = re.compile(rb"TL_DUT_SW_VER=BT:([0-9A-Fa-f]{8})\r\n")
SHELL_HELP = ("Check TX/RX wiring. If the speaker entered ATS mode, restart it "
              "normally before checking firmware.")


class ToggleUnconfirmed(ProtocolError):
    """The final Enter was attempted. It is unsafe to retry the toggle."""


# The key, UI event and controller request are separate records. Use the
# function names, never hard-code source line numbers from one build.
KEY = re.compile(rb"(?:\[main_input\s*:\s*\d{1,5}\s*\]\s*)?key\s+0x0*400020", re.I)
EVENT = re.compile(rb"sys_event_notify\s+event\s*=\s*(62|63)\s*@\s*main_input_event_handle\s*:\s*\d{1,5}", re.I)
PATH = re.compile(rb"\[comm_interface\s*:\s*\d{1,5}\s*\]\s*([01])", re.I)
DISPATCH = re.compile(rb"\[main_app\s*:\s*\d{1,5}\s*\]\s*type\s+7,\s*cmd\s+0,\s*value\s+0x0*400020", re.I)
SYSTEM_EVENT = re.compile(rb"\[system_app\s*:\s*\d{1,5}\s*\]\s*type\s+31,\s*cmd\s+(62|63),\s*value\s+0", re.I)
UI_EVENT = re.compile(rb"\[sys_event\s*:\s*\d{1,5}\s*\]\s*ui_event\s+(62|63)", re.I)
ACK = re.compile(rb"\[dolphin_comm_send_wait_finish\s*:\s*\d{1,5}\]\s*OK", re.I)
SECONDARY = re.compile(rb"\[main_app\s*:.*\btype\s+7\b|\[system_app\s*:.*\btype\s+31,\s*cmd\s+6[23]\b|\bui_event\s+6[23]\b", re.I)
REJECT = re.compile(rb"drop[ _]*key|fail|error|not ready|timeout|unknown command|not found|warning", re.I)


CLEAR = re.compile(
    rb"(?:\[[a-z0-9_]+\s*:\s*\d{1,5}\]\s*:?\s*)?"
    rb"(?:(?:usb\s+(?:water|hot)\s+status\s+is|wa(?:rn|nr)ing\s+active\s+is)\s*:?\s*0|water\s+not\s+leak)", re.I)
OTHER_COMM = re.compile(
    rb"\[comm_interface\s*:\s*\d{1,5}\s*\]\s*"
    rb"(?:volume\s+\d+|voltage\s+\d+\s*mv|vol\s+\d+,\s*gain\s+-?\d+\.\d+db)", re.I)
RELATED = re.compile(rb"key\s+0x|sys_event_notify.*event\s*=\s*6[23]\b|\[comm_interface\s*:|app input", re.I)


class _ToggleLog:
    """Only fresh post-Enter evidence counts. The path is always mandatory."""
    def __init__(self):
        self.dispatch = False
        self.key = False
        self.event = None
        self.path = None
        self.system_event = self.ui_event = False
        self.pending = b""
        self.ack = False

    @property
    def mode(self):
        if self.path is None:
            return None
        if not (self.key and self.event):
            # Recover one missing primary line only with both downstream
            # confirmations, a DSP acknowledgment and a matching key source.
            if not (self.system_event and self.ui_event and self.ack and
                    (self.key or (self.dispatch and self.event))):
                return None
        return "bypass" if self.path == b"1" else "normal"

    def feed(self, chunk):
        if telemetry.NON_TEXT.search(chunk):
            raise ProtocolError("Non-text byte in the toggle reply.")
        lines = re.split(rb"[\r\n]+", self.pending + chunk)
        self.pending = lines.pop()
        if len(self.pending) > 4096:
            raise ProtocolError("Oversized console record.")
        for raw in lines:
            line = PROMPT.sub(b"", raw.strip(b" \t"))
            if not line or CLEAR.fullmatch(line):
                continue
            if REJECT.search(line):
                raise ProtocolError("Speaker reported a rejection or warning.")
            if self.path and ACK.fullmatch(line):
                self.ack = True
            elif DISPATCH.fullmatch(line) and not (self.dispatch or self.key):
                self.dispatch = True
            elif KEY.fullmatch(line) and not (self.key or self.event or self.path):
                self.key = True
            elif (match := EVENT.fullmatch(line)) and (self.key or self.dispatch) and not (self.event or self.path):
                self.event = match[1]
            elif (match := PATH.fullmatch(line)) and (self.key or self.event) and not self.path:
                self.path = match[1]
                if self.event and self.event != (b"63" if self.path == b"1" else b"62"):
                    raise ProtocolError("Conflicting event and path.")
            elif (match := SYSTEM_EVENT.fullmatch(line) or UI_EVENT.fullmatch(line)):
                if not self.path or match[1] != (b"63" if self.path == b"1" else b"62"):
                    raise ProtocolError("Unexpected UI event or conflicting path.")
                if match.re is SYSTEM_EVENT and not self.system_event:
                    self.system_event = True
                elif match.re is UI_EVENT and not self.ui_event:
                    self.ui_event = True
                else:
                    raise ProtocolError("Duplicate UI confirmation.")
            elif (RELATED.search(line) or SECONDARY.search(line)) and not OTHER_COMM.fullmatch(line):
                raise ProtocolError("Unexpected or duplicate controller log.")

    def settled(self):
        # A shell prompt is commonly the last text and has no trailing LF.
        return self.mode and not PROMPT.sub(b"", self.pending.strip(b" \t"))

    def missing(self):
        if self.path and not self.mode:
            return "Path logged, but the supporting key, UI or DSP acknowledgment was incomplete."
        if not self.key:
            return "No matching key log."
        if not self.event:
            return "Key logged, but the event was missing."
        if not self.path:
            return f"Event {self.event.decode()} logged, but the path was missing."
        return "Incomplete trailing console record."


class _BackgroundBurst(Exception):
    """Discard the pending line, or recheck the completed read-only query."""


@dataclass(frozen=True)
class Result:
    action: Action
    firmware: str
    requested_mode: str | None
    replies: tuple[str, ...]
    dsp_ack: bool = False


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

    def _guard(self, chunk, *, ats_reply=False):
        text = self.warning_tail + re.sub(rb"[\s:]+", b"", chunk.lower())
        self.warning_tail = text[-40:]
        if any(s in text for s in (b"waterleak", b"usbwaterstatusis1", b"usbhotstatusis1",
                                   b"warningactiveis1", b"wanringactiveis1")):
            raise ProtocolError("Water or port warning. Disconnect the lead and check the port.")
        if any(s in text for s in (b"dfumode", b"otarunning", b"keydisableinota")):
            raise ProtocolError("Update mode detected. Wait for a normal startup.")
        if not ats_reply and any(marker in text for marker in telemetry.FACTORY_MARKERS):
            raise FactoryMode(ATS_HELP)
        if re.search(rb"[^\x08\x09\x0a\x0d\x20-\x7e]", chunk):
            raise ProtocolError("Corrupted UART data. Check the ground, plug orientation and signal wiring.")

    def _read(self, first, gap, limit, *, erase=False, echo=None, version=False, startup=False):
        """Bound both time and memory even if the speaker never stops logging."""
        start = last = self.clock.monotonic()
        end = min(start + limit, self.deadline)
        data = bytearray()
        first_byte = None
        while self.clock.monotonic() < end:
            chunk = self.port.read(max(1, min(4096, self.port.in_waiting)))
            now = self.clock.monotonic()
            if chunk:
                self._guard(chunk)
                if first_byte is None:
                    first_byte = now
                data.extend(chunk)
                if len(data) > 32768:
                    raise ProtocolError("Too much UART traffic. No further requests sent.")
                last = now
            else:
                quiet = gap if data else first
                if erase and data == b"\b \b":
                    quiet = .006
                if echo and data == echo:
                    quiet = .022
                if version and not re.search(rb"(?i)ver[ \t]*=[^\r\n]*[\r\n]", data):
                    continue
                # Repeated, complete records can keep restarting the quiet timer.
                # Bound the wait without ever finishing on a partial line.
                if (first_byte is not None and now - first_byte >= .120 and data.endswith((b"\n", b"\r"))
                        and (version or echo or startup) and now - last >= .010):
                    return bytes(data)
                if now - last >= quiet:
                    return bytes(data)
        if version:
            raise ShellError("Missing or incomplete version reply. " + SHELL_HELP)
        raise ProtocolError("UART did not go quiet before the timeout.")

    def _ready(self):
        # A fresh line can land in the gap between read() and write(). Drain
        # only known complete diagnostics, never pending input or a second reply.
        if self.port.in_waiting:
            late = self._read(.020, .012, .24)
            if not late or not self._logs_only(late):
                raise ShellError("Unexpected data before transmission. Enter was withheld.")
        if self.port.in_waiting or self.clock.monotonic() >= self.deadline:
            raise ProtocolError("Unexpected traffic or timeout before transmission.")

    def _write(self, command, *, paced=False):
        self._ready()
        if not paced:
            if self.port.write(command) != len(command):
                raise ProtocolError("Short UART write. The request was not repeated.")
            return
        # Fall back to character pacing for an interrupted, unsubmitted line.
        for i, char in enumerate(command):
            if i:
                self.clock.sleep(.00008)
            if self.clock.monotonic() >= self.deadline or self.port.write(bytes([char])) != 1:
                raise ProtocolError("Incomplete shell write. Enter was withheld.")

    def _log(self, line):
        return telemetry.recognized(line, self.p.log_prefixes)

    def _possible_log(self, line):
        # Unfamiliar telemetry can trigger a discard, never permission for CR.
        line = line.strip(b" \t").replace(b"\t", b" ").lower()
        return (6 <= len(line) <= 191 and all(32 <= b <= 126 for b in line)
                and not CONSOLE_TEXT.search(line) and re.search(rb"[0-9]", line)
                and re.search(rb"[ :=]", line))

    def _has_log(self, data):
        return any(telemetry.startup(line, self.p.log_prefixes)
                   for line in re.split(rb"[\r\n]+", data)[:-1])

    def _logs_only(self, data):
        if not data:
            return True
        data = telemetry.normalize(data)
        lines = [line for line in re.split(rb"[\r\n]+", data) if line.strip(b" \t")]
        return data.endswith((b"\n", b"\r")) and all(
            self._log(line) or CLEAR.fullmatch(line.strip()) or OTHER_COMM.fullmatch(line.strip()) for line in lines
        )

    def _editor_noise(self, data):
        # Discard these records only before rechecking the editor. An
        # unfamiliar line can never authorize an echo, version or Enter.
        lines = re.split(rb"[\r\n]+", telemetry.normalize(data))
        if PROMPT.sub(b"", lines[-1].strip(b" \t")):
            return False
        for raw in lines[:-1]:
            line = PROMPT.sub(b"", raw.strip(b" \t"))
            if CLEAR.fullmatch(line) or OTHER_COMM.fullmatch(line):
                continue
            if line and not (self._log(line) or self._possible_log(line)):
                return False
            if RELATED.search(line) or REJECT.search(line):
                return False
        return True

    def _blank(self, budget, *, exact=False):
        # Erase only on the dedicated, recognized console. Never use CR to clear a line.
        silent = obscured = 0
        while silent < 2:
            self._write(b"\b")
            reply = self._read(.020, .012, .32, erase=True)
            if not reply:
                silent += 1
                continue
            silent = 0
            if reply.startswith(b"\b") and not reply.startswith(b"\b \b"):
                raise ShellError("Incomplete Backspace reply. Use Listen to check reception. Enter was withheld.")
            before, erased, after = reply.partition(b"\b \b")
            if not self._editor_noise(before) or not self._editor_noise(after):
                raise ShellError("Unexpected input while clearing the console. Enter was withheld.")
            if erased:
                budget -= 1
                if budget < 0:
                    raise ShellError("Pending text exceeds the supported line length.")
            if before or after:
                obscured += 1
                if obscured == 1:
                    self.progress("Waiting for a clear line")
                if obscured > 6:
                    raise ShellError("Background logs obscured the empty-line check.")
        if exact and budget:
            raise ShellError("The pending command was not fully erased. Enter was withheld.")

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

    def _echo(self, command, *, paced):
        # Match the successful CH341A exchange. CR is always a separate write.
        self._write(command, paced=paced)
        data = self._read(.100, .045, .5, echo=command)
        before, found, after = data.partition(command)
        if found and self._logs_only(before) and self._logs_only(after):
            return True
        if found and self._editor_noise(before) and self._editor_noise(after):
            raise _BackgroundBurst
        if not self._interrupted(data, command):
            raise ShellError("Unrecognized console echo. Enter was withheld.")
        return False

    def _identify(self, code: bytes):
        # Retry only before submission and require the original firmware.
        if code in CHARGE6_CODES:
            raise ShellError(f"Version {display_version(code)} overlaps a Charge 6 release. " + CHARGE6_NOTICE)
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
        data = self._read(1.5, .040, 1.7, version=True)
        lines = re.split(rb"[\r\n]+", telemetry.normalize(data))
        codes = []
        collision = False
        for i, raw in enumerate(lines):
            line = PROMPT.sub(b"", raw.strip(b" \t"))
            if not line:
                continue
            if i == len(lines) - 1:
                raise ShellError("Incomplete shell reply. No toggle sent.")
            version = VERSION_LINE.fullmatch(line)
            if i and version:
                codes.append(version[1])
            elif not self._log(line) and not CLEAR.fullmatch(line) and not OTHER_COMM.fullmatch(line):
                if self._possible_log(line):
                    collision = True
                    continue
                raise ShellError("Unexpected shell response. No toggle sent.")
        if len(codes) != 1:
            raise ShellError("No unique, complete firmware version. No toggle sent.")
        self._identify(codes[0])
        if collision:
            raise _BackgroundBurst

    def _submit_toggle(self):
        # A preflight failure leaves the key uncommitted. From the instant
        # write(CR) starts, even a local timeout is an uncertain submission.
        self._ready()
        report = _ToggleLog()
        try:
            if self.port.write(b"\r") != 1:
                raise ProtocolError("Short write on Enter.")
            self.progress("Toggle sent · listening")
            stop = min(self.deadline, self.clock.monotonic() + 2.7)
            confirmed = None
            while self.clock.monotonic() < stop:
                chunk = self.port.read(max(1, min(4096, self.port.in_waiting)))
                now = self.clock.monotonic()
                if chunk:
                    self._guard(chunk)
                    report.feed(chunk)
                if report.mode and confirmed is None:
                    confirmed = now
                # Give a duplicate or conflicting response time to arrive.
                # Ordinary background traffic must not reset the timer.
                if (confirmed is not None and now - confirmed >= .090
                        and report.settled() and not self.port.in_waiting):
                    self.dsp_ack = report.ack
                    return report.mode
            raise ProtocolError(report.missing())
        except (ProtocolError, OSError) as exc:
            raise ToggleUnconfirmed(f"{exc} Audio state unknown. Keep playback paused. "
                                    "Do not repeat the toggle blindly.") from exc

    def _transaction(self, action):
        budget = max(len(self.p.toggle), len(self.p.query))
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
                if self._echo(self.p.query, paced=bool(retried)):
                    budget = 0
                    self._shell_version()
                    if action == Action.CHECK:
                        return None
                    self.progress("Preparing one toggle")
                    failed = self.p.toggle
                    budget = len(failed)
                    if self._echo(self.p.toggle, paced=bool(retried)):
                        return self._submit_toggle()
            except _BackgroundBurst:
                exact = True
            if failed in retried:
                raise ShellError("Repeated interruption. No toggle submitted. " + SHELL_HELP)
            retried.add(failed)
            self.progress("Clearing unfinished input")
            late = self._read(.080, .080, 1)
            if not self._editor_noise(late):
                raise ShellError("Unexpected text during line recovery.")

    def execute(self, action: Action) -> Result:
        action = Action(action)
        if action == Action.LISTEN:
            raise ValueError("Use run(port, 'listen') for receive-only monitoring.")
        try:
            return self._execute(action)
        except (ToggleUnconfirmed, ShellError):
            raise
        except (ProtocolError, OSError) as exc:
            raise ShellError(str(exc)) from exc

    def _execute(self, action):
        self.pinned = self.requested
        self.dsp_ack = False
        self.deadline = self.clock.monotonic() + 18
        self.warning_tail = b""
        if action == Action.ATS_CHECK:
            return self._probe_ats()
        self.progress("Listening for the speaker")
        until = self.clock.monotonic() + 3.0
        data = b""
        while self.clock.monotonic() < until:
            data = (data + self._read(.900, .032, 1.2, startup=True))[-32768:]
            if data.endswith((b"\r", b"\n")) and self._has_log(data):
                break
        else:
            raise ShellError("No normal speaker logs. Check power and wiring. If already in factory mode, use Check ATS.")
        mode = self._transaction(action)
        replies = ("ver=" + self.p.version_code.decode("ascii"),)
        if mode:
            replies += (f"Controller requested {mode}",)
        if self.dsp_ack:
            replies += ("DSP communication OK",)
        return Result(action, self.p.firmware, mode, replies, self.dsp_ack)

    def _probe_ats(self):
        """User-selected diagnostic only. ATS can be silent after the entry banner."""
        self.progress("Checking for prior traffic")
        prior = self._read(.35, .045, .9)
        if prior and not self._logs_only(prior):
            raise ShellError("Unrecognized traffic. No ATS query sent.")
        self._ready()
        self.progress("Checking ATS once")
        # Unlike shell commands this query has no Enter, erase, or automatic retry.
        if self.port.write(ATS_QUERY) != len(ATS_QUERY):
            raise ShellError("Incomplete ATS query. Restart normally before checking firmware.")
        response = bytearray()
        end = self.clock.monotonic() + 2
        while self.clock.monotonic() < end:
            chunk = self.port.read(max(1, min(4096, self.port.in_waiting)))
            if not chunk:
                continue
            self._guard(chunk, ats_reply=True)
            response.extend(chunk)
            if len(response) > 65536:
                raise ShellError("Too much traffic to verify ATS. Restart normally.")
        data = bytes(response)
        match = ATS_REPLY.search(data)
        if (match and match[1].lower() not in (b"00000000", b"ffffffff")
                and data.upper().count(b"TL_") == 1
                and self._logs_only(data[:match.start()]) and self._logs_only(data[match.end():])):
            return Result(Action.ATS_CHECK, display_version(match[1].lower()), None, (match[0].strip().decode(),))
        if data == b"Not in ATSTL_ATS_IN=FAIL\r\n":
            raise ShellError("Speaker reported that ATS is inactive. Use Check firmware.")
        hint = "Echo only." if data.strip() == ATS_QUERY else "No unique ATS version reply."
        raise ShellError(hint + " ATS is unconfirmed. The shell may contain unfinished text. "
                         "Restart normally before checking firmware.")
