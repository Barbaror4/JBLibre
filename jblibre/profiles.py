"""Board-specific messages and timings. Never infer a model from the adapter."""
from dataclasses import dataclass, replace
import re


@dataclass(frozen=True)
class Profile:
    key: str
    model: str
    firmware: str
    baud: int
    version_code: bytes
    query: bytes
    toggle: bytes
    log_prefixes: tuple[bytes, ...]
    experimental: bool = False

    def __post_init__(self):
        if self.query == self.toggle or any(
            not msg or len(msg) > 64 or not all(32 <= b <= 126 for b in msg)
            for msg in (self.query, self.toggle)
        ):
            raise ValueError("Use distinct printable commands without terminators.")
        if not self.log_prefixes or not all(self.log_prefixes):
            raise ValueError("Missing console log prefixes.")
        if (not re.fullmatch(rb"[0-9a-fA-F]{8}", self.version_code)
                or self.version_code.lower() in (b"00000000", b"ffffffff") or self.baud <= 0):
            raise ValueError("Invalid version code or baud rate.")

    @property
    def name(self) -> str:
        suffix = "  ·  Experimental" if self.experimental else ""
        return f"{self.model}  /  {self.firmware}{suffix}"


FLIP7_RS = Profile(
    key="flip7-rs", model="Flip 7 RS", firmware="0.7.0.4", baud=3_000_000,
    version_code=b"00070004",
    query=b"user get_ver", toggle=b"app input 0x400020",
    log_prefixes=(b"TX:01 ", b"RX:04 ", b"[battery:", b"[logic_mcu",
                  b"[_logic_mcu", b"[ls8a10049t:", b"[hm_flip7",
                  b"sgm41513 ", b"[sgm41513", b"<ct-i>", b"<md>pcm:", b"<md>playback:",
                  b"ntc_adc=", b"=>  v_ntc2=", b"le_afh_map: "),
)
FLIP7_BUILDS = ("0.7.0.4", "0.7.1.2", "0.7.2.0", "0.7.6.0", "0.7.8.1")


BENCH_BUILDS = frozenset(("0.7.0.4", "0.7.6.0"))

# No query or audio command is defined for Charge 6. These are the two
# catalog versions encoded like Flip 7, not verified Charge 6 wire replies.
CHARGE6_PREVIEW = "Charge 6 GG-AQ  /  Coming later  ·  Locked"
CHARGE6_NOTICE = ("Charge 6 support is pending. The retail DSP command and UART "
                  "levels are unverified. Do not use a Flip 7 profile.")
CHARGE6_CODES = frozenset((b"03000701", b"05000301"))


class ReservedModel(ValueError):
    """This model has a preview but no active controller."""


def flip7_profile(firmware: str) -> Profile:
    """Explicit opt-in to one exact four-digit build. No catch-all version."""
    if firmware == FLIP7_RS.firmware:
        return FLIP7_RS
    if not re.fullmatch(r"[0-9](?:\.[0-9]){3}", firmware):
        raise ValueError("Enter a Flip 7 version with four single digits, such as 0.7.6.0.")
    digits = firmware.replace(".", "")
    code = bytes(map(int, digits)).hex().encode()
    if code in CHARGE6_CODES:
        raise ReservedModel(CHARGE6_NOTICE)
    return replace(FLIP7_RS, key="flip7-rs-" + digits, firmware=firmware,
                   version_code=code,
                   experimental=firmware not in BENCH_BUILDS)


FLIP7_BY_CODE = {p.version_code: p for p in map(flip7_profile, FLIP7_BUILDS)}
PROFILES = {p.key: p for p in FLIP7_BY_CODE.values()}


def display_version(code: bytes) -> str:
    """Format a parsed version without treating a new code as supported."""
    if re.fullmatch(rb"(?:0[0-9]){4}", code):
        return ".".join(code[1::2].decode("ascii"))
    return code.decode("ascii")
