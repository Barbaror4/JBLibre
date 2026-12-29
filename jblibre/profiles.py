"""Board-specific messages and timings. Never infer a model from the adapter."""
from dataclasses import dataclass, replace
import re


FACTORY = re.compile(
    rb"\[main_input_event_handle[ \t]*:[ \t]*[0-9]{1,5}[ \t]*\]"
    rb"[ \t]+factory[ \t]+ats[ \t]+mode[ \t]*(?=[\r\n]|\Z)", re.I
)


@dataclass(frozen=True)
class Profile:
    key: str
    model: str
    firmware: str
    baud: int
    version_code: bytes
    query: bytes
    entry: bytes
    marker: bytes
    log_prefixes: tuple[bytes, ...]
    check: bytes
    normal: bytes
    toggle: bytes
    experimental: bool = False
    marker_format: re.Pattern[bytes] | None = None

    def __post_init__(self):
        messages = (self.query, self.entry, self.check, self.normal, self.toggle)
        if len(set(messages)) != len(messages) or any(
            not msg or len(msg) > 64 or not all(32 <= b <= 126 for b in msg)
            for msg in messages
        ):
            raise ValueError("Use distinct printable commands without terminators.")
        if not self.marker or not self.log_prefixes or not all(self.log_prefixes):
            raise ValueError("An entry marker and nonempty log prefixes are required.")
        if not self.version_code or not self.version_code.isalnum() or self.baud <= 0:
            raise ValueError("Missing version code or invalid baud rate.")

    @property
    def version_reply(self) -> bytes:
        return self.check + b"=BT:" + self.version_code + b"\r\n"

    @property
    def name(self) -> str:
        suffix = "  ·  Experimental" if self.experimental else ""
        return f"{self.model}  /  {self.firmware}{suffix}"

    def has_marker(self, data: bytes) -> bool:
        if self.marker_format is not None:
            return bool(self.marker_format.search(data))
        return self.marker in data


FLIP7_MANUAL_ATS = ("With the speaker on in normal mode, hold Bluetooth + Volume Up + Volume Down "
                    "together for 10 seconds, then release.")

FLIP7_RS = Profile(
    key="flip7-rs", model="Flip 7 RS", firmware="0.7.0.4", baud=3_000_000,
    version_code=b"00070004",
    query=b"user get_ver", entry=b"app input 0x40001f",
    marker=b"[main_input_event_handle:455] factory ats mode",
    marker_format=FACTORY,
    log_prefixes=(b"TX:01 ", b"RX:04 ", b"[battery:", b"[logic_mcu",
                  b"[_logic_mcu", b"[ls8a10049t:", b"[hm_flip7",
                  b"sgm41513 ", b"[sgm41513", b"<ct-i>", b"<md>pcm:", b"<md>playback:",
                  b"ntc_adc=", b"=>  v_ntc2=", b"le_afh_map: "),
    check=b"TL_DUT_SW_VER", normal=b"TL_EXIT_SPK_BYPASS", toggle=b"TL_SPK_BYPASS",
)

# Values are source-line numbers in the log, not firmware identifiers.
# None means the diagnostic line is unknown.
FLIP7_LINES = {"0.7.0.4": 455, "0.7.1.2": None, "0.7.2.0": 464,
               "0.7.6.0": None, "0.7.8.1": None}


def flip7_profile(firmware: str) -> Profile:
    """Explicit opt-in to one exact four-digit build. No catch-all version."""
    if firmware == FLIP7_RS.firmware:
        return FLIP7_RS
    if not re.fullmatch(r"[0-9](?:\.[0-9]){3}", firmware):
        raise ValueError("Enter a Flip 7 version with four single digits, such as 0.7.6.0.")
    digits = firmware.replace(".", "")
    return replace(FLIP7_RS, key="flip7-rs-" + digits, firmware=firmware,
                   version_code=bytes(map(int, digits)).hex().encode(),
                   experimental=True)


FLIP7_BY_CODE = {p.version_code: p for p in map(flip7_profile, FLIP7_LINES)}
PROFILES = {p.key: p for p in FLIP7_BY_CODE.values()}


def display_version(code: bytes) -> str:
    """Format a parsed version without treating a new code as supported."""
    if re.fullmatch(rb"(?:0[0-9]){4}", code):
        return ".".join(code[1::2].decode("ascii"))
    return code.decode("ascii")
