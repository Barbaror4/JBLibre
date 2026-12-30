"""Command-line frontend. With no arguments, open the desktop app."""
import argparse
import sys
from .profiles import CHARGE6_NOTICE

from . import (FINAL_HINT, FINAL_LIMIT, FINAL_TITLE, FINAL_WARNING,
               RISK_CONSENT, RISK_LIMIT, RISK_TITLE, RISK_WARNING, Action, PROFILES,
               ProtocolError, Reception, ShellError, ToggleUnconfirmed, flip7_profile, list_ports, run)


def firmware_arg(value):
    return None if value.lower() == "auto" else flip7_profile(value)


def accept_toggle_risk(explicit, port):
    print(f"WARNING — {RISK_TITLE.upper()}\n{RISK_WARNING}\n{RISK_LIMIT}\n{RISK_CONSENT}",
          file=sys.stderr)
    if not explicit and (not sys.stdin or not sys.stdin.isatty()):
        print("Non-interactive toggles require --accept-risk.", file=sys.stderr)
        return False
    try:
        if not explicit:
            print("Type YES to accept the risk or press Enter to cancel. ", end="", flush=True, file=sys.stderr)
            if input().strip() != "YES":
                return False
        print(f"\n{FINAL_TITLE}  ·  {port}\n{FINAL_WARNING}\n{FINAL_LIMIT}\n{FINAL_HINT}\n"
              "Pause playback and set the speaker volume to minimum.", file=sys.stderr)
        if explicit:
            return True
        print("Type TOGGLE to confirm you’ve done this and request one toggle. "
              "Press Enter to cancel. ", end="", flush=True, file=sys.stderr)
        return input().strip() == "TOGGLE"
    except (EOFError, KeyboardInterrupt):
        return False


def main(argv=None):
    parser = argparse.ArgumentParser(prog="jblibre", description=__doc__, allow_abbrev=False)
    parser.add_argument("action", nargs="?", choices=["ports", *(a.value for a in Action)],
                        help="listen receives for 5 s. check reads firmware. toggle switches once. "
                             "ats-check explicitly sends one factory version query without Enter.")
    parser.add_argument("-p", "--port", help="Local serial port, for example COM53 or /dev/ttyUSB0")
    parser.add_argument("--capture-dir", metavar="FOLDER", help="Save private raw UART logs to a new local subfolder.")
    parser.add_argument("--accept-risk", action="store_true",
                        help="Confirm playback is paused at minimum volume and accept the risk of permanent damage for this toggle.")
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument("--profile", choices=["auto", *PROFILES, "charge6-gg"], default="auto",
                           help="Charge 6 GG is a locked placeholder.")
    selection.add_argument("--firmware", type=firmware_arg, metavar="auto|A.B.C.D",
                           help="Detect a listed Flip 7 RS build (default) or require one exact version.")
    selection.add_argument("--any-version", action="store_true",
                           help="Experimental. Allow unlisted versions with matching UART replies.")
    args = parser.parse_args(argv)
    if args.profile == "charge6-gg":
        parser.error(CHARGE6_NOTICE)
    if args.accept_risk and args.action != "toggle":
        parser.error("--accept-risk applies only to a single CLI toggle.")
    profile = args.firmware or PROFILES.get(args.profile)
    if not args.action:
        from .gui import main as gui
        return gui(port=args.port, profile=profile, any_version=args.any_version, capture_dir=args.capture_dir)
    if args.action != "ports" and not args.port:
        parser.error("Select one port with --port. Use 'jblibre ports' to list adapters.")
    try:
        if args.action == "ports":
            for port in list_ports():
                print(port.device, port.description, sep="\t")
        else:
            if args.action == "toggle" and not accept_toggle_risk(args.accept_risk, args.port):
                print("Cancelled. The serial port was not opened.", file=sys.stderr)
                return 1
            if args.action == "listen":
                print("Listening for 5 seconds. No serial output.", file=sys.stderr)
            elif args.action == "ats-check":
                print("Sending a single ATS version query. No mode change or Enter.", file=sys.stderr)
            elif args.any_version:
                print("Experimental Any version mode. Firmware list disabled.", file=sys.stderr)
            elif profile is None:
                print("Detecting Flip 7 RS firmware. UART tested on 0.7.0.4 and 0.7.6.0.", file=sys.stderr)
            elif profile.experimental:
                print(f"Experimental firmware {profile.firmware}. Not verified on hardware.", file=sys.stderr)
            result = run(args.port, args.action, profile=profile, any_version=args.any_version,
                         capture_dir=args.capture_dir, progress=lambda s: print(s, file=sys.stderr))
            if isinstance(result, Reception):
                print(result.title, result.summary, result.warning, sep="\n")
                return int(bool(result.warning or result.non_text or not result.recognized))
            if result.action == Action.ATS_CHECK:
                print(f"ATS confirmed on {result.firmware}. Restart normally and check firmware.", file=sys.stderr)
                return 0
            print(f"Verified firmware {result.firmware}", file=sys.stderr)
            print(*result.replies, sep="\n")
    except (ProtocolError, ValueError, OSError) as exc:
        title = "No toggle sent" if args.action == "toggle" and isinstance(exc, ShellError) else "JBLibre stopped"
        if isinstance(exc, ToggleUnconfirmed):
            title = "Toggle unconfirmed"
        print(f"{title}. {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
