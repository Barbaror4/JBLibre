"""Receive-only signal check and opt-in, local per-action captures."""
from dataclasses import asdict, dataclass
from datetime import datetime
import json
from pathlib import Path
import re
import tempfile
import time

from . import telemetry
from .protocol import Action, ATS_HELP, ProtocolError, Session


@dataclass(frozen=True)
class Reception:
    received: int
    lines: int
    recognized: int
    non_text: int
    warning: str
    action: Action = Action.LISTEN

    @property
    def title(self):
        if self.warning == ATS_HELP:
            return "ATS factory mode"
        if self.warning:
            return "Speaker warning"
        if not self.received:
            return "No incoming data"
        if self.non_text:
            return "Noisy UART"
        if not self.recognized:
            return "Unrecognized traffic"
        return "Speaker logs received"

    @property
    def summary(self):
        return (f"{self.received:,} bytes  ·  {self.recognized:,} speaker lines  ·  "
                f"{self.non_text:,} non-text bytes")


def listen(port, profile, progress, *, clock=time, duration=5):
    """Never transmit. Keep only one incomplete line and rolling counters."""
    session = Session(port, profile, clock=clock)
    start = clock.monotonic()
    updated = start
    pending = b""
    received = lines = known = noise = 0
    warning = ""
    while clock.monotonic() - start < duration:
        chunk = port.read(max(1, min(4096, port.in_waiting)))
        if chunk:
            received += len(chunk)
            noise += len(telemetry.NON_TEXT.findall(chunk))
            # Check warnings even across packet boundaries, while keeping a
            # separate count of non-text bytes on damaged connections.
            try:
                session._guard(telemetry.NON_TEXT.sub(b"?", chunk))
            except ProtocolError as exc:
                warning = str(exc)
                break
            complete = re.split(rb"[\r\n]+", pending + chunk)
            pending = complete.pop()
            if len(pending) > 4096:
                pending = b"?"  # Do not convert a truncated record into identification.
            for line in complete:
                if line:
                    lines += 1
                    known += int(telemetry.startup(line, profile.log_prefixes))
        now = clock.monotonic()
        if now - updated >= .25:
            progress(f"Listening  ·  {received:,} bytes  ·  {noise:,} non-text")
            updated = now
    return Reception(received, lines, known, noise, warning)


class Capture:
    """Observe the existing transport without extra reads, writes or on-wire waits."""
    def __init__(self, directory, port, action):
        now = datetime.now().astimezone()
        dest = Path(directory).expanduser()
        dest.mkdir(parents=True, exist_ok=True)
        self.folder = Path(tempfile.mkdtemp(prefix=now.strftime("%Y%m%d-%H%M%S-")+action.value+"-", dir=dest))
        self.info = dict(time=now.isoformat(), action=action.value, port=port)
        self.start = time.monotonic_ns()
        self.data = {"RX": bytearray(), "TX": bytearray()}
        self.records = []
        self.serial = None

    def attach(self, serial):
        self.serial = serial
        return self

    @property
    def in_waiting(self):
        return self.serial.in_waiting

    def _record(self, kind, data):
        if not data:
            return
        if len(self.records) >= 100000 or len(self.data[kind]) + len(data) > 8_000_000:
            self.info["truncated"] = True
            return
        self.records.append(((time.monotonic_ns()-self.start)//1000, kind, bytes(data)))
        self.data[kind].extend(data)

    def read(self, count):
        data = self.serial.read(count)
        self._record("RX", data)
        return data

    def write(self, data):
        # Track attempted writes, including a final CR that times out.
        self._record("TX", data)
        sent = self.serial.write(data)
        if sent != len(data):
            self.info["short_write"] = True
        return sent

    def save(self, result, error):
        self.info.update(elapsed_ms=round((time.monotonic_ns()-self.start)/1e6, 2),
                         closed=self.serial is None or not self.serial.is_open)
        if error is not None:
            self.info.update(error=type(error).__name__, message=str(error))
        if isinstance(result, Reception):
            self.info.update(asdict(result))
        elif result is not None:
            self.info.update(firmware=result.firmware, mode=result.requested_mode, dsp_ack=result.dsp_ack)
        for kind, data in self.data.items():
            (self.folder / (kind+".bin")).write_bytes(data)
            self.info[kind] = len(data)
        with (self.folder / "trace.jsonl").open("w", encoding="utf8") as out:
            for us, kind, data in self.records:
                out.write(json.dumps([us, kind, data.hex()]) + "\n")
        (self.folder / "result.json").write_text(json.dumps(self.info, indent=2), encoding="utf8")
