"""JBLibre's Python API. Importing this module never opens a device."""
from contextlib import closing
from typing import Callable

from .ports import list_ports, open_port
from .profiles import FLIP7_RS, PROFILES, Profile, flip7_profile
from .protocol import Action, ProtocolError, Result, Session

__all__ = ["Action", "FLIP7_RS", "PROFILES", "Profile", "ProtocolError",
           "Result", "Session", "list_ports", "flip7_profile", "run"]


def run(port: str, action: str | Action = Action.CHECK, *, profile: Profile | None = None,
        auto_ats: bool = True, progress: Callable[[str], None] = lambda _: None) -> Result:
    """Detect a known Flip 7 build per action, or require an explicit profile."""
    request = Action(action)
    if not isinstance(auto_ats, bool):
        raise ValueError("auto_ats must be True or False")
    with closing(open_port(port, (profile or FLIP7_RS).baud)) as connection:
        return Session(connection, profile, progress).execute(request, auto_ats=auto_ats)
