"""Deterministic serial simulation. Never opens a device."""
from dataclasses import replace
import unittest
from unittest.mock import patch

from jblibre import Action, FLIP7_RS as P, PROFILES, ProtocolError, Session, flip7_profile, run
from jblibre.protocol import ATSEntryError


LOG = b"[battery:360] APP:1\r\nTX:01 03 14 02 00 0\r\n"
VER = b"\r\nshell> ver=00070004\n"
NORMAL = b"TL_EXIT_SPK_BYPASS=SUCCESS\r\n"
TOGGLE = b"TL_SPK_BYPASS=SUCCESS\r\n"


class Speaker:
    def __init__(self, console=True):
        self.ats = not console
        self.now = 0
        self.rx = LOG if console else b""
        self.line = b""
        self.chunk = 3
        self.commands = []
        self.writes = []
        self.frames = {P.normal: NORMAL, P.toggle: TOGGLE, P.check: P.version_reply,
                       P.query: VER, P.entry: b"x"*220 + P.marker + b"\n"}
        self.erase = b"\b \b"
        self.skip = None
        self.short = None
        self.closed = False

    def monotonic(self):
        return self.now

    def sleep(self, n):
        self.now += n

    @property
    def in_waiting(self):
        return len(self.rx)

    def read(self, count):
        self.sleep(.00002 if self.rx else .008)
        n = min(self.chunk, count)
        data, self.rx = self.rx[:n], self.rx[n:]
        return data

    def write(self, data):
        self.writes.append((self.now, data))
        if data == self.short:
            return len(data)-1
        if self.ats:
            self.commands.append(data)
            self.rx += self.frames[data]
        elif data == b"\b":
            if self.line:
                self.rx += self.erase
                self.line = self.line[:-1]
        elif data == b"\r":
            self.commands.append(self.line)
            if self.line not in (P.query, P.entry):
                raise AssertionError(f"Submitted unexpected console input {self.line!r}")
            self.rx += self.frames[self.line]
            self.ats = self.line == P.entry
            self.line = b""
        elif data == P.check:
            self.line += data
            self.rx += data + LOG
        else:
            assert len(data) == 1
            self.line += data
            if self.skip and self.line == self.skip[0]:
                kind = self.skip[1]
                self.skip = None
                if kind == "lost":
                    self.line = self.line[:-1]
                if kind == "split":
                    self.rx += LOG + data
            else:
                self.rx += data
        return len(data)

    def close(self):
        self.closed = True

    def execute(self, action=Action.CHECK, *, auto=True, profile=P, any_version=False):
        return Session(self, profile, clock=self, any_version=any_version).execute(action, auto_ats=auto)


class ProtocolTests(unittest.TestCase):
    def test_any_version_is_explicit_and_still_requires_one_framed_reply(self):
        for console in (False, True):
            # Synthetic examples, including an older-looking, unlisted build.
            for code, display in ((b"00050600", "0.5.6.0"), (b"00080000","0.8.0.0"),
                                  (b"0005090A","0005090a"), (b"12345678","12345678")):
                strict = Speaker(console)
                strict.frames[P.query] = b"\nver=" + code + b"\n"
                strict.frames[P.check] = b"TL_DUT_SW_VER=BT:" + code + b"\r\n"
                with self.assertRaisesRegex(ProtocolError, "Unlisted"):
                    strict.execute(profile=None)
                d = Speaker(console)
                d.frames[P.query] = b"\r\nver=" + code.lower() + b"\n"
                d.frames[P.check] = b"TL_DUT_SW_VER=BT:" + code + b"\r\n"
                result = d.execute("bypass", profile=None, any_version=True)
                self.assertEqual(result.firmware.lower(), display)
                self.assertEqual(d.commands[-3:], [P.check, P.normal, P.toggle])
            for bad in (b"00000000", b"FFFFFFFF", b"0005090", b"########", b"000800000",
                        b"0005090Z", b"00080000\r\nTL_DUT_SW_VER=BT:00080000"):
                d = Speaker(console)
                d.frames[P.query] = b"\nver=" + bad + b"\n"
                d.frames[P.check] = b"TL_DUT_SW_VER=BT:" + bad + b"\r\n"
                with self.assertRaises(ProtocolError):
                    d.execute("bypass", profile=None, any_version=True)
                self.assertEqual(d.commands, [P.query] if console else [P.check])
        d = Speaker()
        d.frames[P.query] = b"\nver=00080000\n"
        with self.assertRaisesRegex(ProtocolError, "mismatch"):
            d.execute("toggle", profile=None, any_version=True)
        self.assertEqual(d.commands, [P.query, P.entry, P.check])

    def test_invalid_override_never_opens_port(self):
        with patch("jblibre.open_port") as factory:
            for kwargs in (dict(profile=P, any_version=True), dict(any_version="false")):
                with self.assertRaises(ValueError):
                    run("COM53", **kwargs)
            factory.assert_not_called()

    def test_log_collision_at_echo_or_after_version(self):
        for point in (P.query, P.entry, b"version"):
            for prefix in (b"<CT-I> CRC ", b"<md>pcm:", b"NTC_ADC=", b"le_afh_map: ", b"other "):
                d = Speaker()
                n = 84 if point == P.query else 24
                line = prefix + b"1"*(n-1-len(prefix)) + b"\n"
                sent = []
                write = d.write
                def inject(data):
                    before = d.line
                    status = write(data)
                    if not sent and (d.line == point or (point == b"version" and data==b"\r" and before==P.query)):
                        d.rx += line
                        sent.append(point)
                    return status
                d.write = inject
                d.execute("bypass", profile=None)
                self.assertEqual(sent, [point])
                self.assertEqual(d.commands.count(P.entry), 1)
                self.assertEqual(d.commands.count(P.query), 1 + int(prefix==b"other " and point!=P.query))
                self.assertEqual(d.commands[-3:], [P.check, P.normal, P.toggle])

    def test_no_retyping_after_incomplete_erase_or_warning(self):
        for line in (b"other 123\n", b"other 123 water leak\n", b"other 123 ver=00070004\n",
                     b"other 123 app input 0x40001f\n", b"other 123 ERROR\n"):
            d = Speaker()
            write = d.write
            def inject(data):
                status = write(data)
                if d.line == P.entry:
                    d.rx += line
                    d.erase = b""
                return status
            d.write = inject
            with self.assertRaises(ProtocolError):
                d.execute("bypass", profile=None)
            self.assertEqual(d.commands, [P.query])

    def test_auto_detect_every_build_on_the_same_session(self):
        for console in (False, True):
            d = Speaker(console)
            d.chunk = 1
            session = Session(d, clock=d)
            for build in PROFILES.values():
                for action in Action:
                    with self.subTest(firmware=build.firmware, action=action, shell=console):
                        d.ats, d.rx = not console, LOG if console else b""
                        d.frames[P.query] = b"\nuart:~$ VER = " + build.version_code + b"\n"
                        d.frames[P.entry] = b"[main_input_event_handle:464] Factory ATS mode\r\n"
                        d.frames[P.check] = build.version_reply
                        d.commands.clear()
                        result = session.execute(action, auto_ats=console)
                        self.assertEqual(result.firmware, build.firmware)
                        self.assertEqual(result.entered_ats, console)
                        tail = {Action.CHECK: [], Action.NORMAL: [P.normal], Action.TOGGLE: [P.toggle],
                                Action.BYPASS: [P.normal, P.toggle]}[action]
                        self.assertEqual(d.commands, ([P.query, P.entry] if console else []) + [P.check] + tail)

    def test_auto_rejects_all_cross_build_handoffs(self):
        for first in PROFILES.values():
            for second in PROFILES.values():
                if first == second:
                    continue
                d = Speaker()
                d.frames[P.query] = b"\nver=" + first.version_code + b"\n"
                d.frames[P.check] = second.version_reply
                with self.assertRaisesRegex(ProtocolError, "mismatch"):
                    d.execute("bypass", profile=None)
                self.assertEqual(d.commands, [P.query, P.entry, P.check])

    def test_auto_rejects_changed_build_during_recovery(self):
        d = Speaker()
        d.skip = (P.entry[:4], "lost")
        original = d.write
        def change(data):
            if d.commands:
                d.frames[P.query] = b"\nver=00070200\n"
            return original(data)
        d.write = change
        with self.assertRaisesRegex(ProtocolError, "mismatch"):
            d.execute("bypass", profile=None)
        self.assertEqual(d.commands, [P.query, P.query])

    def test_auto_rejects_unlisted_malformed_and_duplicate_versions(self):
        for console in (False, True):
            for code in (b"00080000", b"0007000", b"000700040", b"0007000a", b"########", b"00070004 " + VER):
                d = Speaker(console)
                d.frames[P.query] = b"\nver=" + code + b"\n"
                d.frames[P.check] = b"TL_DUT_SW_VER=BT:" + code + b"\r\n"
                with self.assertRaises(ProtocolError) as err:
                    d.execute("bypass", profile=None)
                if code == b"00080000":
                    self.assertIn("0.8.0.0", str(err.exception))
                self.assertEqual(d.commands, [P.query if console else P.check])

    def test_auto_delayed_console_and_known_build_override(self):
        d = Speaker()
        d.rx = b""
        p = flip7_profile("0.7.6.0")
        d.frames[P.query], d.frames[P.check] = b"\nver=00070600\n", p.version_reply
        self.assertEqual(d.execute(profile=None).firmware, "0.7.6.0")
        with self.assertRaisesRegex(ProtocolError, "mismatch"):
            d.execute("toggle", profile=P)
        self.assertEqual(d.commands, [P.query, P.entry, P.check, P.check])

    def test_all_actions_both_modes(self):
        for console in (False, True):
            for action, tail in [(Action.CHECK, []), (Action.BYPASS, [P.normal, P.toggle]),
                                 (Action.NORMAL, [P.normal]), (Action.TOGGLE, [P.toggle])]:
                for n in (1, 3, 4096):
                    with self.subTest(console=console, action=action, n=n):
                        d = Speaker(console)
                        d.chunk = n
                        result = d.execute(action)
                        self.assertEqual(result.entered_ats, console)
                        self.assertEqual(d.commands, ([P.query, P.entry] if console else []) + [P.check] + tail)
                        self.assertEqual(len(result.replies), 1 + len(tail))
                        times = [t for t, msg in d.writes if msg in (P.check, P.normal, P.toggle)]
                        self.assertTrue(all(b-a >= .070 for a,b in zip(times, times[1:])))

    def test_each_interrupted_character(self):
        for string in (P.query, P.entry):
            for i in range(1, len(string)+1):
                for kind in ("lost", "echo", "split"):
                    with self.subTest(line=string, i=i, loss=kind):
                        d = Speaker()
                        d.skip = (string[:i], kind)
                        d.execute("bypass")
                        self.assertEqual(d.commands.count(P.entry), 1)
                        self.assertEqual(d.commands[-3:], [P.check, P.normal, P.toggle])

    def test_delayed_normal_console(self):
        d = Speaker()
        d.rx = b""
        d.execute()
        self.assertEqual(d.commands, [P.query, P.entry, P.check])
        self.assertEqual(sum(b==b"\b" for _,b in d.writes), len(P.check)+2)

    def test_stale_lines_and_overlong_input(self):
        for n in range(1, 19):
            d = Speaker()
            d.line = P.entry[:n]
            d.execute()
            self.assertEqual(d.commands, [P.query, P.entry, P.check])
        d = Speaker()
        d.line = b"x"*20
        with self.assertRaises(ProtocolError):
            d.execute("bypass")
        self.assertEqual(d.commands, [])

    def test_erase_error(self):
        for bad in (b"\b", b"\b \b?", b"\b"+LOG+b" \b", b"\b \bwater leak"):
            d = Speaker()
            d.line, d.erase = b"x", bad
            with self.assertRaises(ProtocolError):
                d.execute()
            self.assertEqual(d.commands, [])

    def test_untrusted_startup(self):
        for warn in (b"water   leak", b"usb water status is: 1", b"wanring active is 1",
                     b"DFU mode, wait", b"OTA running", b"key disable in OTA", b"\x00"):
            d = Speaker()
            d.chunk = 1
            d.rx += warn
            with self.assertRaises(ProtocolError):
                d.execute("bypass")
            self.assertFalse(d.writes)
        d = Speaker()
        d.rx = b"unrelated device\r\n"
        with self.assertRaises(ProtocolError):
            d.execute()
        self.assertFalse(d.writes)

    def test_manual_mode_never_types(self):
        d = Speaker()
        with self.assertRaises(ATSEntryError):
            d.execute(auto=False)
        self.assertFalse(d.writes)
        a = Speaker(False)
        a.execute(auto=False)
        self.assertEqual(a.commands, [P.check])

    def test_manual_hint_only_before_audio_and_no_automatic_retry(self):
        for stage in (P.query, P.entry, P.check):
            with self.subTest(stage=stage):
                d = Speaker()
                d.frames[stage] = b""
                with self.assertRaises(ATSEntryError):
                    d.execute("bypass")
                sequence = [P.query, P.entry, P.check]
                self.assertEqual(d.commands, sequence[:sequence.index(stage)+1])
                # The user supplies the missing manual entry and requests a check.
                d.ats = True
                d.frames[P.check] = P.version_reply
                d.execute("check", auto=False)
                self.assertEqual(d.commands[-1], P.check)
                self.assertNotIn(P.toggle, d.commands)
                self.assertNotIn(P.normal, d.commands)

    def test_no_manual_hint_for_warnings_mismatches_or_audio_faults(self):
        for stage, response in ((P.entry, b"water leak"), (P.entry, b"DFU mode"),
                                (P.query, VER.replace(b"04", b"05")),
                                (P.check, P.version_reply.replace(b"04", b"05")),
                                (P.normal, b""), (P.toggle, b"")):
            with self.subTest(stage=stage, response=response):
                d = Speaker()
                d.frames[stage] = response
                with self.assertRaises(ProtocolError) as failure:
                    d.execute("bypass")
                self.assertNotIsInstance(failure.exception, ATSEntryError)
                self.assertEqual(d.commands.count(stage), 1)

    def test_malformed_shell_version(self):
        for bad in (b"", VER.replace(b"04", b"05"), VER+VER, VER[:-1],
                    VER+b"water leak", b"ver=00070004\n", b"\nver=000700040\n",
                    b"\nFAILED\n"+VER, b"\nTX:01 ver=00070004\n"):
            d = Speaker()
            d.frames[P.query] = bad
            with self.assertRaises(ProtocolError):
                d.execute("bypass")
            self.assertEqual(d.commands, [P.query])

    def test_factory_entry_is_never_replayed(self):
        for bad in (b"", b"factory ats mode", P.marker+b"DFU mode", P.marker+b"water leak"):
            d = Speaker()
            d.frames[P.entry] = bad
            with self.assertRaises(ProtocolError):
                d.execute("bypass")
            self.assertEqual(d.commands, [P.query, P.entry])

    def test_incomplete_or_extra_ats_data(self):
        for stage, msg in enumerate((P.check, P.normal, P.toggle)):
            for bad in (b"", msg, msg+b"=FAIL\r\n", P.version_reply.replace(b"04", b"05"),
                        b"extra", b"warning active is 1", None):
                d = Speaker(False)
                d.frames[msg] = bad if bad is not None else d.frames[msg]+b"!"
                with self.assertRaises(ProtocolError):
                    d.execute("bypass")
                self.assertEqual(d.commands, [P.check,P.normal,P.toggle][:stage+1])

    def test_short_writes_stop(self):
        for msg in (b"\b", b"u", b"\r", b"a", P.check, P.normal, P.toggle):
            d = Speaker()
            d.short = msg
            with self.assertRaises(ProtocolError):
                d.execute("bypass")
            self.assertEqual(d.writes[-1][1], msg)
            self.assertEqual(sum(b==msg for _,b in d.writes), 1)

    def test_profile_is_used_for_both_versions(self):
        profile = replace(P, version_code=b"01020304", firmware="1.2.3.4")
        d = Speaker()
        d.frames[P.query] = b"\nver=01020304\n"
        d.frames[P.check] = profile.version_reply
        self.assertEqual(d.execute(profile=profile).firmware, profile.firmware)

    def test_selected_builds_and_custom_version(self):
        self.assertEqual(len(PROFILES), 5)
        for fw, code, line in (("0.7.0.4", b"00070004", 455), ("0.7.1.2", b"00070102", 492),
                                ("0.7.2.0", b"00070200", 464), ("0.7.6.0", b"00070600", 523),
                                ("0.7.8.1", b"00070801", 529), ("0.8.0.0", b"00080000", 1103)):
            profile = flip7_profile(fw)
            self.assertEqual(profile.experimental, fw != "0.7.0.4")
            self.assertEqual(profile.version_code, code)
            for console in (True, False):
                d = Speaker(console)
                d.chunk = 1
                d.frames[P.query] = b"\r\nshell> ver=" + code + b"\n"
                d.frames[P.entry] = f"[main_input_event_handle:{line}] factory ats mode\n".encode()
                d.frames[P.check] = b"TL_DUT_SW_VER=BT:" + code + b"\r\n"
                self.assertEqual(d.execute("bypass", profile=profile).firmware, fw)
                self.assertEqual(d.commands[-3:], [P.check, P.normal, P.toggle])
            for bad in (b"", b"4X5", b"-1", b"123456"):
                self.assertFalse(profile.has_marker(b"[main_input_event_handle:"+bad+b"] factory ats mode"))
        self.assertTrue(flip7_profile("0.7.2.0").has_marker(P.marker))

    def test_cosmetic_console_changes(self):
        for line in ("1","455","464","99999"):
            for prompt in (b"", b"SHELL>", b"shell>   ", b"uart:~$ "):
                d = Speaker()
                d.chunk = 1
                d.frames[P.query] = LOG + b"\n" + prompt + b" VER\t= 00070004  \r\n"
                d.frames[P.entry] = f"[main_input_event_handle : {line} ]\tFactory  ATS mode \r\n".encode()
                d.execute("bypass")
                self.assertEqual(d.commands, [P.query, P.entry, P.check, P.normal, P.toggle])
        for marker in (P.marker+b" disabled", b"[wrong:455] factory ats mode",
                       b"[main_input_event_handle:123456] factory ats mode", b"factory ats mode"):
            self.assertFalse(P.has_marker(marker))

    def test_experimental_is_not_a_wildcard(self):
        for profile in PROFILES.values():
            if profile.experimental:
                for console in (True, False):
                    d = Speaker(console)
                    with self.assertRaises(ProtocolError):
                        d.execute(Action.BYPASS, profile=profile)
                    self.assertEqual(d.commands, [P.query] if console else [P.check])
        for v in ("*", "auto", "0.7.12.0", "0704", "0.7.8.1\n", ""):
            with self.assertRaises(ValueError):
                flip7_profile(v)

    def test_unsafe_profile_rejected(self):
        for fields in (dict(entry=P.entry+b"\r"), dict(normal=P.toggle), dict(marker=b""),
                       dict(log_prefixes=(b"",)), dict(version_code=b"")):
            with self.assertRaises(ValueError):
                replace(P, **fields)

    def test_log_during_each_erase_boundary(self):
        for erase in (LOG+b"\b \b", b"\b \b"+LOG):
            d = Speaker()
            d.line, d.erase = b"x", erase
            d.execute()
            self.assertEqual(d.commands, [P.query, P.entry, P.check])

    def test_post_toggle_disconnect_is_not_retried(self):
        d = Speaker(False)
        original = d.read
        def broken(count):
            if d.commands and d.commands[-1] == P.toggle:
                raise OSError("disconnected")
            return original(count)
        d.read = broken
        with self.assertRaisesRegex(ProtocolError, "unknown"):
            d.execute("bypass")
        self.assertEqual(d.commands, [P.check, P.normal, P.toggle])

    def test_public_api_closes_port_on_success_and_failure(self):
        for success in (False, True):
            d = Speaker()
            if not success:
                d.rx = b"water leak"
            with patch("jblibre.open_port", return_value=d) as factory:
                if success:
                    self.assertEqual(run("COM53").action, Action.CHECK)
                else:
                    with self.assertRaises(ProtocolError):
                        run("COM53")
                factory.assert_called_once_with("COM53", P.baud)
            self.assertTrue(d.closed)

    def test_unknown_action_is_rejected_before_open(self):
        with patch("jblibre.open_port") as factory, self.assertRaises(ValueError):
            run("COM1", "flash")
        factory.assert_not_called()


if __name__ == "__main__":
    unittest.main()
