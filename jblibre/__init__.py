"""JBLibre's Python API. Importing this module never opens a device."""
from contextlib import closing
from typing import Callable

from .ports import list_ports, open_port
from .profiles import BENCH_BUILDS, FLIP7_RS, PROFILES, Profile, flip7_profile
from .protocol import Action, ProtocolError, Result, Session, ShellError, ToggleUnconfirmed

from .diagnostics import Capture, Reception, listen

__version__ = "0.5.3"

RISK_TITLE = "Risk of permanent speaker damage"
RISK_WARNING = ("DSP bypass affects both the woofer and tweeter. Protection against excessive "
                "driver travel and overheating is unverified. Either can permanently damage your speaker.")
RISK_LIMIT = "No safe operating volume or frequency range has been established."
RISK_CONSENT = "I understand that I could permanently damage my speaker. I accept that risk."
FINAL_TITLE = "Are you absolutely sure?"
FINAL_WARNING = ("This toggle can turn bypass ON, even if you intend to restore normal sound. "
                 "JBLibre cannot read the current DSP mode.")
FINAL_LIMIT = "Closing JBLibre or unplugging the lead won’t undo the toggle."
FINAL_CONSENT = "I’ve paused playback and set the speaker volume to minimum."
FINAL_HINT = "If the result is unclear, keep playback paused. Don’t toggle again to check."

__all__ = ["BENCH_BUILDS", "Reception", "Action", "FLIP7_RS", "PROFILES", "Profile", "ProtocolError",
           "Result", "Session", "ShellError", "ToggleUnconfirmed", "list_ports", "flip7_profile", "run"]


def run(port: str, action: str | Action = Action.CHECK, *, profile: Profile | None = None,
        any_version: bool = False, capture_dir=None,
        progress: Callable[[str], None] = lambda _: None) -> Result | Reception:
    """Detect a known Flip 7 build per action, or require an explicit profile."""
    request = Action(action)
    if not isinstance(any_version, bool) or (any_version and profile is not None):
        raise ValueError("Any version requires a boolean and no pinned profile.")
    try:
        capture = Capture(capture_dir, port, request) if capture_dir else None
    except (OSError, ValueError) as exc:
        raise ShellError(f"Cannot create the log folder. {exc}") from exc
    result = error = None
    try:
        try:
            connection = open_port(port, (profile or FLIP7_RS).baud)
        except (ValueError, OSError) as exc:
            raise ShellError(f"Could not open the serial port. {exc}") from exc
        with closing(connection):
            link = capture.attach(connection) if capture else connection
            if request == Action.LISTEN:
                result = listen(link, profile or FLIP7_RS, progress)
            else:
                result = Session(link, profile, progress, any_version=any_version).execute(request)
        return result
    except Exception as exc:
        error = exc
        raise
    finally:
        if capture:
            try:
                capture.save(result, error)
            except OSError as exc:
                progress(f"Capture incomplete. {exc}")
            else:
                progress(f"Capture saved in {capture.folder}")
