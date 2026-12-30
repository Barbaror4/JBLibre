"""Complete background records from the RS console, shared by all firmware profiles.

Keep the grammar here in sync with dongle/JBLibre/Diagnostics.h. Status words
are never a substitute for a version, echo or controller result.
"""
import re

# Match only affirmative mode markers. A log such as "ats_mode=0" is
# insufficient. Session._guard normalizes whitespace, case and colons.
FACTORY_MARKERS = (b"factoryatsmode", b"enteratsmode", b"atsmode=1", b"ats_mode=1",
                   b"atsmodeon", b"ats_modeon", b"atsmode1", b"ats_mode1", b"tl_")

# Match the module and payload, not the source line number of a particular build.
_SOURCE = rb"[ \t]*:[ \t]*[0-9]{1,5}[ \t]*\][ \t]*"
_STATUS = re.compile(
    rb"\[(?:bt_manager_audio|flip7_main)" + _SOURCE + rb"0"
    rb"|\[display_led_off" + _SOURCE +
    rb"|\[letws_scan_run_work_callback" + _SOURCE + rb"letws_scan_run_work_callback"
    rb"|\[faps\]time/in/out\s*:\s*\d{1,12}\s+\d{1,12}\s+\d{1,12}"
    rb"|br_afh_map\s*:(?:\s+[a-f0-9]{2}){10}"
    rb"|brdev\d RSSI:\s*-\d{1,3},\s*\d{1,3},\s*5s-ok-\d{1,4},?\s+\d{1,3},\s*\d{1,3},"
    rb"\s*3s-ok-\d{1,4},\s*\d{1,3},\s*\d{1,3}"
    rb"|<ct-i>|<ct-e>\s+adv_(?:loc|crc)"
    rb"|adc val\s*=\s*\d{1,5},\s*adc v1\s*=\s*\d{1,5},\s*bat v2\s*=\s*\d{1,5},\s*cap\s*=\s*\d{1,3}%",
    re.I,
)
# A header and its entire 12-byte advertisement dump are one unit. Never
# accept arbitrary hex, an orphan header, or a command mixed into a dump.
_AD = re.compile(rb"(?:manudata|phapp advdata1_12):[ \t]*\r?\n"
                 rb"[0-9a-f]{8}:(?: [0-9a-f]{2}){12} {2,32}[!-~ ]{12}\r?\n", re.I)
_RESERVED = re.compile(rb"ver\s*=|shell>|uart:~\$|user get_ver|app input|tl_|factory ats|"
                       rb"fail|error|warn(?:ing)?|drop[ _]*key|not ready|timeout|not found|"
                       rb"unknown command|key\s+0x|sys_event_notify|\[comm_interface", re.I)
NON_TEXT = re.compile(rb"[^\x09\x0a\x0d\x20-\x7e]")


def normalize(data: bytes) -> bytes:
    """Remove complete advertisement pairs, keeping the record boundary."""
    def replace(match):
        if match.start() and data[match.start()-1] not in (10, 13):
            return match[0]
        if _RESERVED.search(match[0]):
            return match[0]
        return b"\n"
    return _AD.sub(replace, data)


def recognized(line: bytes, prefixes: tuple[bytes, ...]) -> bool:
    line = line.strip(b" \t").replace(b"\t", b" ").lower()
    if not line or len(line) > 191 or NON_TEXT.search(line) or _RESERVED.search(line):
        return False
    return bool(_STATUS.fullmatch(line) or
                any(line.startswith(p.lower()) and len(line) > len(p) for p in prefixes))


def startup(line: bytes, prefixes: tuple[bytes, ...]) -> bool:
    """A bare tag or a hex dump alone doesn't identify a running speaker."""
    s = line.strip().lower()
    return recognized(line, prefixes) and not s.startswith((b"<ct-e>", b"[display_led_off", b"br_afh_map")) and s != b"<ct-i>"
