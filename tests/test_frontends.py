"""Frontend tests use synthetic ports only."""
from contextlib import redirect_stdout, redirect_stderr
from io import StringIO
import time
import unittest
from unittest.mock import patch

from serial.tools.list_ports_common import ListPortInfo

from jblibre import Action, FLIP7_RS, ProtocolError, Result
from jblibre.protocol import ATSEntryError
from jblibre.__main__ import main
from jblibre.ports import Port, normalize_port, open_port, list_ports


class PortTests(unittest.TestCase):
    def test_manual_windows_ports(self):
        for name in ("com53", " COM53 ", r"\\.\COM53", "Com53"):
            self.assertEqual(normalize_port(name), "COM53")
        for bad in ("COM0", "COM", "", "COM-5", "COM1 file", "file.txt",
                    "http://localhost", "loop://", "/dev/null", "/dev/tty/../../file"):
            with self.assertRaises(ValueError):
                normalize_port(bad)

    def test_unique_ports_sorted_no_active_probe(self):
        devices = [ListPortInfo("COM53"), ListPortInfo("COM3")]
        devices[0].vid, devices[0].pid = 0x1a86, 0x5523
        with patch("jblibre.ports.comports", return_value=devices), patch("serial.Serial") as factory:
            ports = list_ports()
            self.assertEqual([p.device for p in ports], ["COM3","COM53"])
            self.assertTrue(ports[1].preferred)
            factory.assert_not_called()

    def test_selected_port_8n1_no_handshake(self):
        with patch("serial.Serial") as factory:
            port = open_port("com112", FLIP7_RS.baud)
            self.assertEqual(port.port, "COM112")
            self.assertFalse(port.dtr or port.rts)
            self.assertEqual(factory.call_args.kwargs["baudrate"], 3_000_000)
            port.open.assert_called_once_with()
            port.write.assert_not_called()

    def test_busy_port(self):
        with patch("serial.Serial") as factory:
            factory.return_value.open.side_effect = OSError("busy")
            with self.assertRaises(OSError):
                open_port("COM6", FLIP7_RS.baud)
            factory.return_value.close.assert_called_once()

    def test_cli(self):
        out = StringIO()
        with patch("jblibre.__main__.run") as run, redirect_stdout(out), redirect_stderr(out):
            with self.assertRaises(SystemExit):
                main(["bypass"])
            run.assert_not_called()
            run.return_value = Result(Action.CHECK, "0.7.0.4", False, ("reply",))
            self.assertEqual(main(["check", "-p", "COM101", "--manual-ats"]), 0)
            self.assertEqual(run.call_args.args, ("COM101", "check"))
            self.assertFalse(run.call_args.kwargs["auto_ats"])
            self.assertIsNone(run.call_args.kwargs["profile"])
            self.assertIn("Verified firmware 0.7.0.4", out.getvalue())
            for option in ("--firmware", "--profile"):
                self.assertEqual(main(["check", "-p", "COM101", option, "auto"]), 0)
                self.assertIsNone(run.call_args.kwargs["profile"])
            self.assertEqual(main(["check", "-p", "COM101", "--firmware", "0.7.2.0"]), 0)
            self.assertEqual(run.call_args.kwargs["profile"].firmware, "0.7.2.0")
            self.assertFalse(run.call_args.kwargs["any_version"])
            self.assertEqual(main(["check", "-p", "COM101", "--any-version"]), 0)
            self.assertTrue(run.call_args.kwargs["any_version"])
            self.assertIsNone(run.call_args.kwargs["profile"])
            with self.assertRaises(SystemExit):
                main(["check", "-p", "COM101", "--any-version", "--firmware", "0.7.0.4"])
            run.side_effect = OSError("disconnected")
            self.assertEqual(main(["normal", "-p", "COM101"]), 1)
            self.assertIn("disconnected", out.getvalue())

    def test_cli_offers_only_a_manual_check_and_keeps_the_selection(self):
        for flags, expected in [([], ""), (["--any-version"], " --any-version"),
                                (["--profile", "flip7-rs"], " --firmware 0.7.0.4"),
                                (["--firmware", "0.5.6.0"], " --firmware 0.5.6.0")]:
            err = StringIO()
            with patch("jblibre.__main__.run", side_effect=ATSEntryError("No marker")) as run, redirect_stderr(err):
                self.assertEqual(main(["bypass", "-p", "COM112", *flags]), 1)
            run.assert_called_once()
            self.assertIn("Bluetooth + Volume Up + Volume Down", err.getvalue())
            self.assertIn("10 seconds", err.getvalue())
            self.assertEqual(err.getvalue().splitlines()[-1],
                             "python -m jblibre check --port COM112 --manual-ats" + expected)
        err = StringIO()
        with patch("jblibre.__main__.run", side_effect=ProtocolError("Water warning")), redirect_stderr(err):
            self.assertEqual(main(["check", "-p", "COM112"]), 1)
        self.assertNotIn("Bluetooth", err.getvalue())


class DesktopTests(unittest.TestCase):
    def setUp(self):
        try:
            from jblibre import gui
        except ImportError:
            self.skipTest("Tk unavailable")
        try:
            self.root = gui.tk.Tk()
        except gui.tk.TclError:
            self.skipTest("Display unavailable")
        self.root.withdraw()
        self.addCleanup(self.root.destroy)
        self.devices = [Port("COM3", "USB UART"), Port("COM53", "CH341", True)]
        self.ports = patch.object(gui, "list_ports", return_value=self.devices)
        self.calls = patch.object(gui, "run")
        self.ports.start()
        self.addCleanup(self.ports.stop)
        self.run = self.calls.start()
        self.addCleanup(self.calls.stop)
        self.gui = gui
        self.app = gui.App(self.root)

    def test_selection_and_disconnect(self):
        self.assertEqual(self.app.selected(), "COM53")
        self.app.box.current(0)
        self.app.refresh()
        self.assertEqual(self.app.selected(), "COM3")
        self.devices.pop(0)
        self.app.refresh()
        self.assertEqual(self.app.selected(), "")
        self.app.device.set("COM144")
        self.app.refresh()
        self.assertEqual(self.app.selected(), "COM144")
        self.run.assert_not_called()

    def test_multiple_preferred_adapters(self):
        self.devices.append(Port("COM6", "CH341", True))
        self.app.device.set("")
        self.app.refresh()
        self.assertEqual(self.app.selected(), "")
        self.run.assert_not_called()

    def test_version_selection_never_transmits(self):
        self.assertIsNone(self.app.selected_profile())
        self.assertIn("Auto-detect", self.app.profile.get())
        self.app.profiles.current(1)
        self.assertEqual(self.app.selected_profile(), FLIP7_RS)
        self.app.profiles.current(4)
        self.assertIn("Experimental", self.app.status["text"])
        self.app.profile.set("0.8.0.0")
        self.assertIn("Experimental", self.app.status["text"])
        self.app.profile.set("*")
        self.app.buttons[Action.CHECK].invoke()
        self.run.assert_not_called()

    def test_auto_displays_experimental_result_without_locking_profile(self):
        self.run.return_value = Result(Action.CHECK, "0.7.8.1", True, ("ACK",))
        self.app.buttons[Action.CHECK].invoke()
        end = time.monotonic() + 4
        while self.app.busy and time.monotonic() < end:
            self.root.update()
            time.sleep(.01)
        self.assertFalse(self.app.busy)
        self.assertIsNone(self.run.call_args.kwargs["profile"])
        self.assertIsNone(self.app.selected_profile())
        self.assertIn("0.7.8.1", self.app.detail["text"])
        self.assertIn("Experimental", self.app.detail["text"])

    def test_any_version_is_optional(self):
        self.app.profile.set(self.gui.ANY)
        self.assertIn("Experimental", self.app.status["text"])
        self.run.assert_not_called()
        self.run.return_value = Result(Action.CHECK, "0.8.0.0", False, ("ACK",))
        self.app.buttons[Action.CHECK].invoke()
        end = time.monotonic() + 4
        while self.app.busy and time.monotonic() < end:
            self.root.update()
            time.sleep(.01)
        self.assertTrue(self.run.call_args.kwargs["any_version"])
        self.assertIn("0.8.0.0", self.app.detail["text"])
        self.app.profile.set(self.gui.AUTO)
        self.assertIsNone(self.app.selected_profile())
        self.assertIn("Ready",self.app.status["text"])

    def test_double_click_and_manual_override(self):
        self.app.device.set("COM207")
        self.app.auto.set(False)
        for action in Action:
            self.run.return_value = Result(action, "0.7.0.4", False, ("ACK",))
            self.app.buttons[action].invoke()
            self.app.buttons[action].invoke()
            end = time.monotonic() + 4
            while self.app.busy and time.monotonic() < end:
                self.root.update()
                time.sleep(.01)
            self.assertFalse(self.app.busy)
            self.assertIn("ACK", self.app.detail["text"])
            self.run.assert_called_once()
            self.assertEqual(self.run.call_args.args, ("COM207", action))
            self.assertFalse(self.run.call_args.kwargs["auto_ats"])
            self.run.reset_mock()

    def test_entry_failure_shows_manual_steps_without_resending(self):
        self.run.side_effect = ATSEntryError("No factory ATS marker.")
        self.app.buttons[Action.BYPASS].invoke()
        end = time.monotonic() + 4
        while self.app.busy and time.monotonic() < end:
            self.root.update()
            time.sleep(.01)
        self.assertFalse(self.app.busy)
        self.run.assert_called_once()
        self.assertTrue(self.app.auto.get())
        for text in ("No factory ATS marker", "Bluetooth + Volume Up + Volume Down",
                     "10 seconds", "release", "Uncheck Auto ATS", "Check connection"):
            self.assertIn(text, self.app.detail["text"])
        self.assertEqual(int(self.app.detail["height"]), 0)  # Allow wrapping at high DPI.
        self.app.auto_box.invoke()
        self.assertIn("Bluetooth + Volume Up + Volume Down", self.app.hint["text"])
        self.run.assert_called_once()


if __name__ == "__main__":
    unittest.main()
