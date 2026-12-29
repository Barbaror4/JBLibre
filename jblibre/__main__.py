"""Command-line frontend. With no arguments, open the desktop app."""
import argparse
import sys

from . import Action, PROFILES, ProtocolError, flip7_profile, list_ports, run
from .profiles import FLIP7_MANUAL_ATS
from .protocol import ATSEntryError


def firmware_arg(value):
    return None if value.lower() == "auto" else flip7_profile(value)


def main(argv=None):
    parser = argparse.ArgumentParser(prog="jblibre", description=__doc__)
    parser.add_argument("action", nargs="?", choices=["ports", *(a.value for a in Action)],
                        help="check may enter ATS. bypass restores first. toggle switches once.")
    parser.add_argument("-p", "--port", help="Local serial port, for example COM53 or /dev/ttyUSB0")
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument("--profile", choices=["auto", *PROFILES], default="auto")
    selection.add_argument("--firmware", type=firmware_arg, metavar="auto|A.B.C.D",
                           help="Detect a listed Flip 7 RS build (default) or require one exact version.")
    selection.add_argument("--any-version", action="store_true",
                           help="Experimental. Allow unlisted versions with matching UART replies.")
    parser.add_argument("--manual-ats", action="store_true",
                        help="Require an active ATS session. " + FLIP7_MANUAL_ATS)
    args = parser.parse_args(argv)
    profile = args.firmware or PROFILES.get(args.profile)
    if not args.action:
        from .gui import main as gui
        return gui(port=args.port, profile=profile, auto_ats=not args.manual_ats, any_version=args.any_version)
    if args.action != "ports" and not args.port:
        parser.error("Select one port with --port. Use 'jblibre ports' to list adapters.")
    try:
        if args.action == "ports":
            for port in list_ports():
                print(port.device, port.description, sep="\t")
        else:
            if args.any_version:
                print("Experimental Any version mode. Firmware list disabled.", file=sys.stderr)
            elif profile is None:
                print("Detecting Flip 7 RS firmware. Builds other than 0.7.0.4 are experimental.", file=sys.stderr)
            elif profile.experimental:
                print(f"Experimental firmware {profile.firmware}. Not verified on hardware.", file=sys.stderr)
            result = run(args.port, args.action, profile=profile, any_version=args.any_version,
                         auto_ats=not args.manual_ats, progress=lambda s: print(s, file=sys.stderr))
            print(f"Verified firmware {result.firmware}", file=sys.stderr)
            print(*result.replies, sep="\n")
    except (ProtocolError, ValueError, OSError) as exc:
        print(f"JBLibre stopped. {exc}", file=sys.stderr)
        if isinstance(exc, ATSEntryError):
            selection_flag = f" --firmware {profile.firmware}" if profile else " --any-version" if args.any_version else ""
            print("Pause playback and set volume to minimum. Skip the buttons if ATS is already active.",
                  FLIP7_MANUAL_ATS, "Verify ATS without changing audio.",
                  f"python -m jblibre check --port {args.port} --manual-ats{selection_flag}",
                  sep="\n", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
