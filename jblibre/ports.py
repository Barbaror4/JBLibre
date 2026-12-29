"""Serial enumeration is passive. Only explicit actions open a port."""
import os
import re
import stat
from dataclasses import dataclass

import serial
from serial.tools.list_ports import comports


@dataclass(frozen=True)
class Port:
    device: str
    description: str
    preferred: bool = False

    @property
    def label(self):
        return f"{self.device}  ·  {self.description}"


def list_ports() -> list[Port]:
    devices = {}
    for p in sorted(comports()):
        if p.device:
            devices[p.device] = Port(p.device, p.description or "Serial adapter",
                                     (p.vid, p.pid) == (0x1A86, 0x5523))
    return list(devices.values())


def normalize_port(name: str) -> str:
    value = name.strip()
    if re.fullmatch(r"(?:\\\\\.\\)?COM[1-9][0-9]{0,4}", value, re.I):
        return value.rsplit("\\", 1)[-1].upper()
    if os.name == "posix" and re.fullmatch(
        r"/dev/(?:(?:tty|cu\.)[\w.-]+|serial/by-(?:id|path)/[\w.:+-]+)", value
    ):
        real = os.path.realpath(value)
        if (re.fullmatch(r"/dev/(?:tty|cu\.)[\w.-]+", real)
                and stat.S_ISCHR(os.stat(real).st_mode)):
            return value
    raise ValueError("Choose a local serial port or type its name, such as COM53.")


def open_port(name: str, baud: int):
    device = normalize_port(name)
    port = serial.Serial(port=None, baudrate=baud, timeout=.008, write_timeout=.5,
                         bytesize=8, parity="N", stopbits=1,
                         xonxoff=False, rtscts=False, dsrdtr=False)
    port.dtr = port.rts = False
    if os.name == "posix":
        port.exclusive = True
    port.port = device
    try:
        port.open()
    except Exception:
        port.close()
        raise
    return port
