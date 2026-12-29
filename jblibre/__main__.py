"""Command-line frontend. With no arguments, open the desktop app."""
import argparse
import sys

from . import Action, FLIP7_RS, PROFILES, ProtocolError, flip7_profile, list_ports, run


def main(argv=None):
    parser = argparse.ArgumentParser(prog="jblibre", description=__doc__)
    parser.add_argument("action", nargs="?", choices=["ports", *(a.value for a in Action)],
                        help="check may enter ATS. bypass restores first. toggle switches once.")
    parser.add_argument("-p", "--port", help="Local serial port, for example COM53 or /dev/ttyUSB0")
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument("--profile", default=FLIP7_RS.key, choices=PROFILES)
    selection.add_argument("--firmware", type=flip7_profile, metavar="A.B.C.D",
                           help="Exact Flip 7 RS firmware. Versions other than 0.7.0.4 are experimental.")
    parser.add_argument("--manual-ats", action="store_true", help="Skip shell entry, require ATS")
    args = parser.parse_args(argv)
    profile = args.firmware or PROFILES[args.profile]
    if not args.action:
        from .gui import main as gui
        return gui(port=args.port, profile=profile, auto_ats=not args.manual_ats)
    if args.action != "ports" and not args.port:
        parser.error("Select one port with --port. Use 'jblibre ports' to list adapters.")
    try:
        if args.action == "ports":
            for port in list_ports():
                print(port.device, port.description, sep="\t")
        else:
            if profile.experimental:
                print(f"Experimental firmware {profile.firmware}. Not verified on hardware.", file=sys.stderr)
            result = run(args.port, args.action, profile=profile,
                         auto_ats=not args.manual_ats, progress=lambda s: print(s, file=sys.stderr))
            print(*result.replies, sep="\n")
    except (ProtocolError, ValueError, OSError) as exc:
        print(f"JBLibre stopped. {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
