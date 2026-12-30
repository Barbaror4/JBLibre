"""Frontend tests use synthetic ports only."""
from contextlib import redirect_stdout, redirect_stderr
from io import StringIO
import time
import unittest
from unittest.mock import patch

from serial.tools.list_ports_common import ListPortInfo

from jblibre import Action, FLIP7_RS, ProtocolError, Reception, Result, ShellError, ToggleUnconfirmed
from jblibre.__main__ import main
from jblibre.ports import Port, normalize_port, open_port, list_ports


class PortTests(unittest.TestCase):
    def test_reserved_profile_cli_never_opens_port(self):
        with patch("jblibre.open_port") as opened, redirect_stderr(StringIO()):
            for action in ("listen", "check", "toggle", "ats-check"):
                with self.assertRaises(SystemExit):
                    main([action, "-p", "COM53", "--profile", "charge6-gg"])
            opened.assert_not_called()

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
                main(["toggle"])
            run.assert_not_called()
            run.return_value = Result(Action.CHECK, "0.7.0.4", None, ("reply",))
            self.assertEqual(main(["check", "-p", "COM101"]), 0)
            self.assertEqual(run.call_args.args, ("COM101", "check"))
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
            self.assertEqual(main(["toggle", "-p", "COM101", "--accept-risk"]), 1)
            self.assertIn("disconnected", out.getvalue())

    def test_cli_toggle_requires_explicit_acceptance_before_open(self):
        argv = ["toggle", "-p", "COM53"]
        out = StringIO()
        with patch("jblibre.__main__.run") as run, redirect_stdout(out), redirect_stderr(out):
            run.return_value = Result(Action.TOGGLE, "0.7.6.0", "normal", ("reply",))
            with patch("sys.stdin", StringIO("YES\n")):
                self.assertEqual(main(argv), 1)
            with patch("sys.stdin.isatty", return_value=True):
                for reply in ("", "no", "yes", "Y", EOFError(), KeyboardInterrupt()):
                    with patch("builtins.input", side_effect=[reply]):
                        self.assertEqual(main(argv), 1)
                for reply in ("", "YES", "toggle", "No", EOFError(), KeyboardInterrupt()):
                    with patch("builtins.input", side_effect=["YES", reply]):
                        self.assertEqual(main(argv), 1)
                with self.assertRaises(SystemExit):
                    main(argv + ["--accept"])
            for args in ([], ["check", "-p", "COM53"], ["listen", "-p", "COM53"]):
                with self.assertRaises(SystemExit):
                    main(args + ["--accept-risk"])
            run.assert_not_called()
            self.assertIn("PERMANENT SPEAKER DAMAGE", out.getvalue())
            self.assertIn("No safe operating volume", out.getvalue())
            with patch("sys.stdin.isatty", return_value=True), patch("builtins.input", side_effect=["YES", "TOGGLE"]):
                self.assertEqual(main(argv), 0)
            run.assert_called_once()
            run.reset_mock()
            self.assertEqual(main(argv + ["--accept-risk"]), 0)
            run.assert_called_once()

    def test_listen_cli_counts_and_capture_opt_in(self):
        out = StringIO()
        with patch("jblibre.__main__.run") as run, redirect_stdout(out), redirect_stderr(out):
            for rx, status in ((Reception(106, 3, 1, 0, ""), 0), (Reception(0, 0, 0, 0, ""), 1),
                               (Reception(82, 1, 1, 0, "Water warning"), 1),
                               (Reception(105, 2, 1, 3, ""), 1)):
                run.return_value = rx
                self.assertEqual(main(["listen", "-p", "COM187", "--capture-dir", "private"]), status)
                self.assertEqual(run.call_args.args, ("COM187", "listen"))
                self.assertEqual(run.call_args.kwargs["capture_dir"], "private")
                self.assertIn(rx.title, out.getvalue())
            self.assertNotIn("Verified firmware", out.getvalue())

    def test_legacy_actions_are_not_reinterpreted_as_toggles(self):
        for args in (["normal"], ["bypass"], ["check", "--manual-ats"]):
            with patch("jblibre.__main__.run") as run, redirect_stderr(StringIO()), self.assertRaises(SystemExit):
                main([*args, "-p", "COM112"])
            run.assert_not_called()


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

    def test_locked_charge6_has_no_serial_actions(self):
        for selection in (self.gui.CHARGE6_PREVIEW, "3.0.7.1", "5.0.3.1"):
            self.app.profile.set(selection)
            self.assertIn("Locked", self.app.status["text"])
            self.assertIn("CHARGE 6", self.app.model_label["text"])
            for action, button in self.app.buttons.items():
                self.assertEqual(str(button["state"]), "disabled")
                button.invoke()
                self.app.start(action)
            self.assertIsNone(self.app.warning)
        self.run.assert_not_called()
        self.app.profile.set(self.gui.AUTO)
        self.assertEqual(str(self.app.buttons[Action.CHECK]["state"]), "normal")
        self.assertIn("FLIP 7", self.app.model_label["text"])

    def test_explicit_ats_check_cancellation_and_confirmed_reply(self):
        with patch.object(self.gui.messagebox, "askokcancel", return_value=False) as consent:
            self.click(Action.ATS_CHECK)
            self.run.assert_not_called()
            self.assertEqual(consent.call_args.kwargs["default"], "cancel")
            consent.return_value = True
            self.run.return_value = Result(Action.ATS_CHECK, "0.7.6.0", None, ())
            self.click(Action.ATS_CHECK)
            self.assertEqual(self.run.call_args.args, ("COM53", Action.ATS_CHECK))
            self.assertIn("ATS confirmed", self.app.status["text"])
            self.assertIn("0.7.6.0", self.app.status["text"])
            self.assertEqual(str(self.app.buttons[Action.TOGGLE]["state"]), "disabled")

    def test_ats_locks_current_port_until_successful_check(self):
        from jblibre.protocol import ATS_HELP, FactoryMode
        self.app.risk_accepted = True
        def show(action, event, result):
            self.app.lock(True)
            self.app.work.put((event, result))
            self.app.finish(action, self.app.selected(), False)
            end = time.monotonic() + 2
            while self.app.busy and time.monotonic() < end:
                self.root.update()
                time.sleep(.01)
            self.assertFalse(self.app.busy)
        show(Action.LISTEN, "done", Reception(42, 1, 0, 0, ATS_HELP))
        self.assertIn("ATS", self.app.status["text"])
        self.assertFalse(self.app.risk_accepted)
        self.app.profile.set(self.gui.ANY)
        self.app.device.set("com53")
        self.assertEqual(str(self.app.buttons[Action.TOGGLE]["state"]), "disabled")
        self.app.refresh()
        self.app.start(Action.TOGGLE)
        self.assertIsNone(self.app.warning)
        self.run.assert_not_called()
        show(Action.CHECK, "error", FactoryMode(ATS_HELP))
        self.assertEqual(str(self.app.buttons[Action.TOGGLE]["state"]), "disabled")
        show(Action.CHECK, "done", Result(Action.CHECK, "0.7.6.0", None, ()))
        self.assertEqual(str(self.app.buttons[Action.TOGGLE]["state"]), "normal")
        self.assertFalse(self.app.risk_accepted)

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
        self.assertEqual(self.app.selected_profile().firmware, "0.7.6.0")
        self.assertNotIn("Experimental", self.app.status["text"])
        self.app.profiles.current(5)
        self.assertIn("Experimental", self.app.status["text"])
        self.app.profile.set("0.8.0.0")
        self.assertIn("Experimental", self.app.status["text"])
        self.app.profile.set("*")
        self.app.buttons[Action.CHECK].invoke()
        self.run.assert_not_called()

    def test_auto_displays_experimental_result_without_locking_profile(self):
        self.run.return_value = Result(Action.CHECK, "0.7.8.1", None, ("ACK",))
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
        self.run.return_value = Result(Action.CHECK, "0.8.0.0", None, ("ACK",))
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
        for action, mode, title in [(Action.CHECK, None, "Firmware verified"),
                                    (Action.TOGGLE, "bypass", "Bypass requested"),
                                    (Action.TOGGLE, "normal", "Normal processing requested")]:
            self.run.return_value = Result(action, "0.7.0.4", mode, ("reply",))
            self.app.buttons[action].invoke()
            self.app.buttons[action].invoke()
            if self.app.warning:
                self.assertEqual(action, Action.TOGGLE)
                self.run.assert_not_called()
                self.accept_warning()
            end = time.monotonic() + 4
            while self.app.busy and time.monotonic() < end:
                self.root.update()
                time.sleep(.01)
            self.assertFalse(self.app.busy)
            self.assertEqual(title, self.app.status["text"])
            self.run.assert_called_once()
            self.assertEqual(self.run.call_args.args, ("COM207", action))
            self.run.reset_mock()

    def accept_warning(self):
        dialog = self.app.warning
        calls = self.run.call_count
        dialog.checkbox.invoke()
        dialog.confirm.invoke()
        self.assertTrue(dialog.final_step)
        self.assertFalse(dialog.ready.get())
        self.assertEqual(dialog.confirm["state"], "disabled")
        self.assertIn(self.app.selected(), dialog.step["text"])
        self.assertEqual(self.run.call_count, calls)
        dialog.checkbox.invoke()
        dialog.confirm.invoke()

    def click(self, action):
        self.app.buttons[action].invoke()
        if self.app.warning:
            self.assertEqual(action, Action.TOGGLE)
            self.accept_warning()
        end = time.monotonic()+4
        while self.app.busy and time.monotonic() < end:
            self.root.update()
            time.sleep(.01)
        self.assertFalse(self.app.busy)

    def test_last_request_survives_check_and_preflight_failure_only(self):
        self.run.return_value = Result(Action.TOGGLE, "0.7.0.4", "bypass", ())
        self.click(Action.TOGGLE)
        last = self.app.history["text"]
        self.assertIn("Bypass", last)
        self.assertIn("Event 63", self.app.detail["text"])
        self.run.return_value = Result(Action.CHECK, "0.7.0.4", None, ())
        self.click(Action.CHECK)
        self.assertEqual(last, self.app.history["text"])
        self.run.side_effect = ShellError("Unexpected line editor reply. Enter was withheld.")
        self.click(Action.TOGGLE)
        self.assertEqual("No toggle sent", self.app.status["text"])
        self.assertEqual(last, self.app.history["text"])
        self.click(Action.CHECK)
        self.assertEqual("Connection check stopped", self.app.status["text"])
        self.assertEqual(last, self.app.history["text"])
        self.app.device.set("COM7")
        self.assertNotIn("Bypass", self.app.history["text"])

    def test_listen_and_capture_are_separate_from_requests(self):
        self.assertIsNone(self.app.capture_dir)
        with patch("jblibre.gui.filedialog.askdirectory", return_value="private"):
            self.app.capture_button.invoke()
        self.run.assert_not_called()
        self.run.return_value = Result(Action.TOGGLE, "0.7.6.0", "normal", (), True)
        self.click(Action.TOGGLE)
        self.assertIn("DSP communication OK", self.app.detail["text"])
        last = self.app.history["text"]
        self.run.return_value = Reception(170, 4, 3, 0, "")
        self.click(Action.LISTEN)
        self.assertEqual(self.run.call_args.args[1], Action.LISTEN)
        self.assertEqual(self.run.call_args.kwargs["capture_dir"], "private")
        self.assertEqual(self.app.status["text"], "Speaker logs received")
        self.assertEqual(self.app.history["text"], last)
        self.app.capture_button.invoke()
        self.assertIsNone(self.app.capture_dir)
        self.assertEqual(self.run.call_count, 2)

    def test_warning_is_unchecked_and_cancel_sends_nothing(self):
        for how in ("button", "escape", "close"):
            self.app.buttons[Action.TOGGLE].invoke()
            dialog = self.app.warning
            self.assertFalse(dialog.consent.get())
            self.assertEqual(dialog.confirm["state"], "disabled")
            dialog.confirm.invoke()
            dialog.accept()
            dialog.checkbox.invoke()
            self.assertEqual(dialog.confirm["state"], "normal")
            dialog.checkbox.invoke()
            self.assertEqual(dialog.confirm["state"], "disabled")
            dialog.checkbox.invoke()
            self.app.start(Action.TOGGLE)
            self.assertIs(self.app.warning, dialog)
            if how == "button":
                dialog.cancel.invoke()
            elif how == "escape":
                self.assertTrue(dialog.bind("<Escape>"))
                dialog.dismiss()
            else:
                self.root.tk.call(dialog.protocol("WM_DELETE_WINDOW"))
            self.assertIsNone(self.app.warning)
            self.assertFalse(self.app.risk_accepted)
            self.assertFalse(self.app.busy)
        self.run.assert_not_called()

    def test_final_check_cannot_be_skipped_or_double_clicked(self):
        for how in ("button", "escape", "close"):
            self.app.buttons[Action.TOGGLE].invoke()
            dialog = self.app.warning
            dialog.checkbox.invoke()
            dialog.confirm.invoke()
            self.assertTrue(dialog.final_step)
            self.assertIn("absolutely sure", dialog.heading["text"])
            self.assertIn("COM53", dialog.step["text"])
            self.assertFalse(dialog.ready.get())
            self.assertEqual(dialog.confirm["state"], "disabled")
            dialog.confirm.invoke()
            dialog.accept()
            self.app.buttons[Action.TOGGLE].invoke()
            self.assertIs(self.app.warning, dialog)
            dialog.checkbox.invoke()
            self.assertTrue(dialog.ready.get())
            self.assertEqual(dialog.confirm["state"], "normal")
            dialog.checkbox.invoke()
            self.assertEqual(dialog.confirm["state"], "disabled")
            dialog.checkbox.invoke()
            if how == "button":
                dialog.cancel.invoke()
            elif how == "escape":
                dialog.dismiss()
            else:
                self.root.tk.call(dialog.protocol("WM_DELETE_WINDOW"))
            self.assertIsNone(self.app.warning)
            self.assertFalse(self.app.risk_accepted)
            self.assertFalse(self.app.busy)
            self.run.assert_not_called()

    def test_acceptance_is_local_to_the_current_port_and_profile(self):
        self.run.return_value = Result(Action.TOGGLE, "0.7.6.0", "bypass", ())
        self.click(Action.TOGGLE)
        self.run.assert_called_once()
        self.assertTrue(self.app.risk_accepted)
        self.app.refresh()
        with patch.object(self.gui, "RiskDialog", side_effect=AssertionError("unexpected repeat")):
            self.click(Action.TOGGLE)
        self.assertEqual(self.run.call_count, 2)
        self.app.device.set("COM6")
        self.assertFalse(self.app.risk_accepted)
        self.click(Action.TOGGLE)
        self.assertTrue(self.app.risk_accepted)
        self.app.profile.set(self.gui.ANY)
        self.assertFalse(self.app.risk_accepted)
        self.app.buttons[Action.TOGGLE].invoke()
        self.assertFalse(self.app.warning.consent.get())
        dialog = self.app.warning
        dialog.checkbox.invoke()
        dialog.confirm.invoke()
        self.app.device.set("COM7")
        dialog.checkbox.invoke()
        dialog.confirm.invoke()
        self.assertIsNone(self.app.warning)
        self.assertEqual(self.run.call_count, 3)
        self.assertFalse(self.app.risk_accepted)

    def test_unknown_state_does_not_retry(self):
        self.run.side_effect = ToggleUnconfirmed("Audio state unknown. Do not repeat.")
        self.click(Action.TOGGLE)
        self.run.assert_called_once()
        self.assertIn("unconfirmed", self.app.status["text"])
        self.assertIn("Do not repeat", self.app.detail["text"])
        self.assertIn("Unconfirmed", self.app.history["text"])
        self.assertFalse(self.app.risk_accepted)


if __name__ == "__main__":
    unittest.main()
