"""Deterministic serial simulation. Never opens a device."""
from dataclasses import replace
import unittest
from unittest.mock import patch

from jblibre import Action, FLIP7_RS as P, PROFILES, ProtocolError, Session, ShellError, ToggleUnconfirmed, flip7_profile, run


LOG = b"[battery:360] APP:1\r\nTX:01 03 14 02 00 0\r\n"
VER = b"\r\nshell> ver=00070004\n"
KEY = b"\r\nshell> [main_input:70] key 0x400020\n\n"
EVENT = b"sys_event_notify event=63 @ main_input_event_handle:731\n"
PATH = b"[comm_interface:178] 1\n"
TOGGLE = KEY + EVENT + PATH
NORMAL = KEY + EVENT.replace(b"63", b"62").replace(b"731", b"733") + PATH.replace(b"] 1", b"] 0")


class Speaker:
    def __init__(self):
        self.now = 0
        self.rx = LOG
        self.line = b""
        self.chunk = 3
        self.commands = []
        self.writes = []
        self.frames = {P.query: VER, P.toggle: TOGGLE}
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
        for byte in data:
            self._type(bytes([byte]))
        return len(data)

    def _type(self, data):
        if data == b"\b":
            if self.line:
                self.rx += self.erase
                self.line = self.line[:-1]
        elif data == b"\r":
            self.commands.append(self.line)
            if self.line not in (P.query, P.toggle):
                raise AssertionError(f"Submitted unexpected console input {self.line!r}")
            self.rx += self.frames[self.line]
            self.line = b""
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

    def close(self):
        self.closed = True

    def execute(self, action=Action.CHECK, *, profile=P, any_version=False):
        return Session(self, profile, clock=self, any_version=any_version).execute(action)


class ProtocolTests(unittest.TestCase):
    def test_explicit_ats_version_check_is_isolated(self):
        from jblibre.protocol import ATS_QUERY
        reply = b"TL_DUT_SW_VER=BT:00070600\r\n"
        for before in (b"", LOG):
            for incoming in (reply, LOG + reply + LOG, b"", ATS_QUERY, reply*2, b"prefix"+reply,
                             reply[:-1], reply + b"water leak\n", reply + b"FAIL\n", ATS_QUERY+reply,
                             reply.replace(b"00070600", b"00000000"), b"Not in ATSTL_ATS_IN=FAIL\r\n"):
                d = Speaker()
                d.chunk = 1
                d.rx = before
                def answer(data):
                    d.writes.append(data)
                    d.rx += incoming
                    return len(data)
                d.write = answer
                if incoming in (reply, LOG + reply + LOG):
                    result = d.execute(Action.ATS_CHECK, profile=None)
                    self.assertEqual(result.firmware, "0.7.6.0")
                    self.assertIsNone(result.requested_mode)
                    self.assertEqual(result.action, Action.ATS_CHECK)
                else:
                    with self.subTest(incoming=incoming), self.assertRaises(ShellError):
                        d.execute(Action.ATS_CHECK, profile=None)
                self.assertEqual(d.writes, [ATS_QUERY])
        for prior in (reply, b"usb hot status is: 1\n", b"water leak\n", b"ota running\n",
                      b"junk\n", b"unknown partial", b"\x80"):
            d = Speaker()
            d.rx = prior
            with self.assertRaises(ShellError):
                d.execute(Action.ATS_CHECK, profile=None)
            self.assertFalse(d.writes)

    def test_redundant_logs_can_replace_exactly_one_lost_record(self):
        dispatch = b"[main_app:245] type 7, cmd 0, value 0x400020\n"
        ack = b"[dolphin_comm_send_wait_finish:264] OK\n"
        for mode, event, path, number in (("bypass", EVENT, PATH, b"63"),
                ("normal", EVENT.replace(b"63", b"62"), PATH.replace(b"] 1", b"] 0"), b"62")):
            system = b"[system_app:373] type 31, cmd "+number+b", value 0\n"
            ui = b"[sys_event:162] ui_event "+number+b"\n"
            end = system + ui + ack
            for first in (dispatch + KEY + event, dispatch + event, KEY, dispatch + KEY):
                for size in (1, 3, 64, 4096):
                    d = Speaker()
                    d.chunk = size
                    d.frames[P.toggle] = first + path + end
                    result = d.execute("toggle")
                    self.assertEqual(result.requested_mode, mode)
                    self.assertTrue(result.dsp_ack)
                    self.assertEqual(d.commands, [P.query, P.toggle])
            for bad in (dispatch+path+end, KEY+event+end, KEY+path+ui+ack,
                        KEY+path+system+ack, KEY+path+system+ui, event+path+end,
                        KEY+path+event+end, KEY+event+path+end+ui,
                        KEY+event+path+system+ui.replace(number,b"62" if number==b"63" else b"63")+ack,
                        dispatch+event+path+end+path, dispatch+event+path+end+b"ERROR\n"):
                d = Speaker()
                d.frames[P.toggle] = bad
                with self.subTest(bad=bad), self.assertRaises(ToggleUnconfirmed):
                    d.execute("toggle")
                self.assertEqual(d.commands, [P.query, P.toggle])

    def test_factory_traffic_at_each_stage(self):
        from jblibre.protocol import FactoryMode
        for marker in (b"[main_input_event_handle:455] factory ATS mode\r\n",
                       b"enter ats mode", b"ATS_MODE=1", b"ats mode: on", b"TL_DUT_SW_VER="):
            with self.subTest(marker=marker):
                d = Speaker()
                d.chunk = 1
                d.rx += marker
                with self.assertRaisesRegex(FactoryMode, "restart"):
                    d.execute("toggle")
                self.assertEqual(d.writes, [])
                d = Speaker()
                d.frames[P.query] += marker
                with self.assertRaises(FactoryMode):
                    d.execute("toggle")
                self.assertEqual(d.commands, [P.query])
                self.assertNotIn(P.toggle, [s for _, s in d.writes])
                d = Speaker()
                d.frames[P.toggle] += marker
                with self.assertRaises(ToggleUnconfirmed) as caught:
                    d.execute("toggle")
                self.assertIsInstance(caught.exception.__cause__, FactoryMode)
                self.assertEqual(d.commands, [P.query, P.toggle])
        d = Speaker()
        d.rx += b"ats_mode=0\nATS mode: off\n"
        self.assertEqual(d.execute("toggle").requested_mode, "bypass")

    def test_charge6_collisions_stop_even_with_any_version(self):
        for version, code in (("3.0.7.1", b"03000701"), ("5.0.3.1", b"05000301")):
            with self.assertRaisesRegex(ValueError, "Charge 6"):
                flip7_profile(version)
            for profile, any_version in ((None, False), (None, True), (replace(P, version_code=code), False)):
                d = Speaker()
                d.frames[P.query] = VER.replace(P.version_code, code)
                with self.assertRaisesRegex(ShellError, "Charge 6"):
                    d.execute("toggle", profile=profile, any_version=any_version)
                self.assertEqual(d.commands, [P.query])
                self.assertNotIn(P.toggle, [s for _, s in d.writes])

    def test_noisy_backspace_is_discarded_and_two_fresh_probes_follow(self):
        for noise in (b"usb water status is:  0\n", b"shell> ", b"\n", b"[meter:314] v=12\n",
                      b"[battery:30] : wanring active is 0\n", b"warning active is: 0\n",
                      b"[comm_interface:12] voltage 3700 mV\n", b"[comm_interface:22] vol 1, gain -3.0dB\n"):
            with self.subTest(noise=noise):
                d = Speaker()
                write = d.write
                def inject(data):
                    n = write(data)
                    if len(d.writes) <= 3:
                        d.rx += noise
                    return n
                d.write = inject
                self.assertEqual(d.execute("toggle").requested_mode, "bypass")
                self.assertEqual([data for _, data in d.writes], [b"\b"]*5+[P.query,b"\r",P.toggle,b"\r"])

    def test_unsafe_editor_response_is_distinguished_from_a_sent_toggle(self):
        for invalid in (b"shell> app input 0x400020\n", b"\b \b\b", b"\b \n\b", b"usb hot status is: 1\n",
                        b"[battery:3] usb water status is: 1\n", b"key 0x400020\n", b"ver=00070004\n",
                        b"sys_event_notify event=63\n", b"unknown command 123\n", b"?"):
            d = Speaker()
            d.line = b"z"
            d.erase = invalid
            with self.assertRaises(ShellError):
                d.execute("toggle")
            self.assertEqual(d.commands, [])
            self.assertEqual([w for _,w in d.writes], [b"\b"])

    def test_bounded_noise_and_warning_after_token(self):
        d = Speaker()
        def noisy(data):
            self.assertEqual(data, b"\b")
            d.writes.append((d.now, data))
            d.rx += b"[battery:360] APP:1\n"
            return 1
        d.write = noisy
        with self.assertRaisesRegex(ShellError, "obscured"):
            d.execute("toggle")
        self.assertEqual(len(d.writes), 7)
        for warning in (b"usb hot status is: 1\n", b"WARNING active is: 1\n"):
            d = Speaker()
            d.chunk = 1
            d.frames[P.toggle] += warning
            with self.assertRaises(ToggleUnconfirmed):
                d.execute("toggle")
            self.assertEqual(d.commands, [P.query,P.toggle])

    def test_post_toggle_prompt_and_distinct_comm_logs(self):
        for mode, frame in (("normal",NORMAL), ("bypass",TOGGLE)):
            for n in (1,3,4096):
                d = Speaker()
                d.chunk = n
                d.frames[P.toggle] = (frame + b"[comm_interface:22] voltage 3810 mV\n"
                    b"[comm_interface:28] vol 0, gain -22.3dB\n"
                    b"[battery:42] warning active is: 0\nshell> ")
                self.assertEqual(d.execute("toggle").requested_mode, mode)
                self.assertEqual(d.commands, [P.query, P.toggle])
        for bad in (b"[comm_interface:12] 0\n", b"[comm_interface:12] voltage 1 mV 0\n",
                    b"[comm_interface:12] volume 1 ERROR\n", b"[comm_interface:12]"):
            d = Speaker()
            d.frames[P.toggle] += bad
            with self.assertRaises(ToggleUnconfirmed):
                d.execute("toggle")
            self.assertEqual(d.commands, [P.query, P.toggle])

    def test_response_under_continuous_traffic_and_late_conflict(self):
        for suffix in (LOG,PATH):
            d = Speaker()
            read = d.read
            def delayed(n):
                if d.commands[-1:] == [P.toggle] and d.now >= delayed.next:
                    delayed.next = d.now + .035
                    d.rx += suffix
                return read(n)
            delayed.next = 0
            d.read = delayed
            if suffix == LOG:
                self.assertEqual(d.execute("toggle").requested_mode, "bypass")
            else:
                with self.assertRaises(ToggleUnconfirmed):
                    d.execute("toggle")
            self.assertEqual(d.commands, [P.query,P.toggle])

    def test_interrupted_burst_falls_back_before_commit_only(self):
        d = Speaker()
        d.skip = (P.toggle[:5], "lost")
        self.assertEqual(d.execute("toggle").requested_mode, "bypass")
        writes = [data for _,data in d.writes]
        self.assertEqual(writes.count(P.toggle),1)
        self.assertEqual(writes[-19:-1], [bytes([c]) for c in P.toggle])
        self.assertEqual(d.commands, [P.query,P.query,P.toggle])

    def test_log_cadences(self):
        for period in (60,80,110,150,200,273,437,508):
            for phase in range(0, period, max(1,period//50)):
                d = Speaker()
                d.rx = b""
                read = d.read
                def poll(n):
                    if d.now >= poll.due:
                        d.rx += LOG
                        poll.due += period / 1000
                    return read(n)
                poll.due = phase/1000
                d.read = poll
                with self.subTest(ms=period,phase=phase):
                    self.assertEqual(d.execute("toggle").requested_mode, "bypass")
                    self.assertEqual(d.commands, [P.query, P.toggle])

    def test_any_version_requires_a_complete_reply(self):
        for code, display in ((b"00050600", "0.5.6.0"), (b"00080000","0.8.0.0"),
                              (b"0005090A","0005090a"), (b"12345678","12345678")):
            d = Speaker()
            d.frames[P.query] = b"\r\nver=" + code + b"\n"
            with self.assertRaisesRegex(ProtocolError, "Unlisted"):
                d.execute(profile=None)
            d.rx = LOG
            result = d.execute("toggle", profile=None, any_version=True)
            self.assertEqual(result.firmware.lower(), display)
            self.assertEqual(d.commands, [P.query, P.query, P.toggle])
        for bad in (b"00000000", b"FFFFFFFF", b"0005090", b"########", b"000800000",
                    b"0005090Z", b"00080000\r\nver=00080000"):
            d = Speaker()
            d.frames[P.query] = b"\nver=" + bad + b"\n"
            with self.assertRaises(ProtocolError):
                d.execute("toggle", profile=None, any_version=True)
            self.assertEqual(d.commands, [P.query])

    def test_invalid_override_never_opens_port(self):
        with patch("jblibre.open_port") as factory:
            for kwargs in (dict(profile=P, any_version=True), dict(any_version="false")):
                with self.assertRaises(ValueError):
                    run("COM53", **kwargs)
            factory.assert_not_called()

    def test_log_collision_at_echo_or_after_version(self):
        for point in (P.query, P.toggle, b"version"):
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
                d.execute("toggle", profile=None)
                self.assertEqual(sent, [point])
                self.assertEqual(d.commands.count(P.toggle), 1)
                self.assertEqual(d.commands.count(P.query), 1 + int(prefix==b"other " and point!=P.query))
                self.assertEqual(d.commands[-1], P.toggle)

    def test_no_retyping_after_incomplete_erase_or_warning(self):
        for line in (b"other 123\n", b"other 123 water leak\n", b"other 123 ver=00070004\n",
                     b"other 123 app input 0x400020\n", b"other 123 ERROR\n"):
            d = Speaker()
            write = d.write
            def inject(data):
                status = write(data)
                if d.line == P.toggle:
                    d.rx += line
                    d.erase = b""
                return status
            d.write = inject
            with self.assertRaises(ProtocolError):
                d.execute("toggle", profile=None)
            self.assertEqual(d.commands, [P.query])

    def test_firmware_and_directions_on_same_session(self):
        for n in (1, 2, 3, 64, 4096):
            d = Speaker()
            d.chunk = n
            session = Session(d, clock=d)
            for build in PROFILES.values():
                for action, response, mode in (("check", b"", None), ("toggle", TOGGLE, "bypass"),
                                               ("toggle", NORMAL, "normal")):
                    d.rx = LOG
                    d.frames[P.query] = b"\nuart:~$ VER = " + build.version_code + b"\n"
                    d.frames[P.toggle] = response
                    d.commands.clear()
                    result = session.execute(action)
                    self.assertEqual(result.firmware, build.firmware)
                    self.assertEqual(result.requested_mode, mode)
                    self.assertEqual(d.commands, [b"user get_ver"] + ([b"app input 0x400020"] if mode else []))

    def test_ambiguous_audio_logs_never_trigger_a_retry(self):
        for bad in (b"", KEY, KEY+EVENT, TOGGLE[:-1], PATH, KEY+PATH+EVENT,
                    KEY+EVENT+EVENT+PATH, TOGGLE+PATH, TOGGLE+NORMAL, TOGGLE+b"water leak",
                    KEY+EVENT+PATH.replace(b"] 1",b"] 0"), TOGGLE+b"DSP not ready\n",
                    TOGGLE.replace(b"731", b"731abc"), TOGGLE.replace(b"178",b"123456"),
                    TOGGLE.replace(b"key",b"drop key"), TOGGLE.replace(b"63", b"66"),
                    TOGGLE.replace(b"178",b"x"), TOGGLE+b"factory ats mode\n",
                    TOGGLE.replace(b"400020",b"40001f"), TOGGLE+b"ERROR\n",
                    TOGGLE.replace(b"main_input_event_handle",b"fake")):
            d = Speaker()
            d.frames[P.toggle] = bad
            with self.subTest(bad=bad), self.assertRaisesRegex(ProtocolError, "unknown"):
                d.execute("toggle")
            self.assertEqual(d.commands, [P.query, P.toggle])
            self.assertEqual(d.writes[-1][1], b"\r")

    def test_delayed_fragmented_result_with_logs(self):
        d = Speaker()
        d.frames[P.toggle] = KEY
        read = d.read
        start = None
        remaining = [(.24, EVENT), (.65, LOG), (.98, PATH+LOG)]
        def inject(n):
            nonlocal start
            if d.commands[-1:] == [P.toggle]:
                if start is None:
                    start = d.now
                if remaining and d.now-start >= remaining[0][0]:
                    d.rx += remaining.pop(0)[1]
            return read(n)
        d.read = inject
        self.assertEqual(d.execute("toggle").requested_mode, "bypass")
        self.assertEqual(d.commands, [P.query, P.toggle])

    def test_log_variations_and_echo_only(self):
        for line in (b"1", b"464", b"99999"):
            d = Speaker()
            d.frames[P.toggle] = (KEY.upper() + LOG +
                b"SYS_EVENT_NOTIFY  event = 63 @ main_input_event_handle : "+line+b"\r\n" +
                b"[COMM_INTERFACE : " + line + b" ]\t1  \r\n")
            self.assertEqual(d.execute("toggle").requested_mode, "bypass")
        d = Speaker()
        d.frames[P.toggle] = P.toggle
        with self.assertRaises(ProtocolError):
            d.execute("toggle")
        self.assertEqual(d.commands, [P.query,P.toggle])

    def test_auto_rejects_changed_build_during_recovery(self):
        d = Speaker()
        d.skip = (P.toggle[:4], "lost")
        original = d.write
        def change(data):
            if d.commands:
                d.frames[P.query] = b"\nver=00070200\n"
            return original(data)
        d.write = change
        with self.assertRaisesRegex(ProtocolError, "mismatch"):
            d.execute("toggle", profile=None)
        self.assertEqual(d.commands, [P.query, P.query])

    def test_silent_or_factory_port_never_gets_a_probe(self):
        for stream in (b"", b"shell> ", LOG+b"factory ats mode\r\n", LOG+b"TL_DUT_SW_VER=BT:00070004\r\n"):
            d = Speaker()
            d.rx = stream
            with self.assertRaises(ProtocolError):
                d.execute("toggle")
            self.assertFalse(d.writes)

    def test_each_interrupted_character(self):
        for string in (P.query, P.toggle):
            for i in range(1, len(string)+1):
                for kind in ("lost", "echo", "split"):
                    with self.subTest(line=string, i=i, loss=kind):
                        d = Speaker()
                        d.skip = (string[:i], kind)
                        d.execute("toggle")
                        self.assertEqual(d.commands.count(P.toggle), 1)
                        self.assertEqual(d.commands[-1], P.toggle)

    def test_stale_lines_and_overlong_input(self):
        for n in range(1, 19):
            d = Speaker()
            d.line = P.toggle[:n]
            d.execute()
            self.assertEqual(d.commands, [P.query])
        d = Speaker()
        d.line = b"x"*20
        with self.assertRaises(ProtocolError):
            d.execute("toggle")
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
                d.execute("toggle")
            self.assertFalse(d.writes)
        d = Speaker()
        d.rx = b"unrelated device\r\n"
        with self.assertRaises(ProtocolError):
            d.execute()
        self.assertFalse(d.writes)

    def test_check_stops_after_firmware(self):
        d = Speaker()
        self.assertEqual(d.execute().replies, ("ver=00070004",))
        self.assertEqual(d.commands, [b"user get_ver"])
        self.assertFalse(any(data.startswith(b"app") for _,data in d.writes))

    def test_failed_final_cr_is_not_retried(self):
        d = Speaker()
        write = d.write
        def fail(data):
            if d.line == P.toggle and data == b"\r":
                d.short = data
            return write(data)
        d.write = fail
        with self.assertRaisesRegex(ProtocolError, "unknown"):
            d.execute("toggle")
        self.assertEqual(d.commands, [P.query])
        self.assertEqual(sum(data == b"\r" for _,data in d.writes), 2)

    def test_short_writes_stop(self):
        for msg in (b"\b", P.query, b"\r", P.toggle):
            d = Speaker()
            d.short = msg
            with self.assertRaises(ProtocolError):
                d.execute("toggle")
            self.assertEqual(d.writes[-1][1], msg)
            self.assertEqual(sum(b==msg for _,b in d.writes), 1)

    def test_manual_build(self):
        d = Speaker()
        d.frames[P.query] = LOG+b"\nSHELL>  Ver\t= 00080000  \r\n"
        result = d.execute("toggle", profile=flip7_profile("0.8.0.0"))
        self.assertEqual(result.firmware, "0.8.0.0")

    def test_experimental_is_not_a_wildcard(self):
        for profile in PROFILES.values():
            if profile.experimental:
                d = Speaker()
                with self.assertRaises(ProtocolError):
                    d.execute(Action.TOGGLE, profile=profile)
                self.assertEqual(d.commands, [P.query])
        for v in ("*", "auto", "0.7.12.0", "0704", "0.7.8.1\n", ""):
            with self.assertRaises(ValueError):
                flip7_profile(v)

    def test_unsafe_profile_rejected(self):
        for fields in (dict(toggle=P.toggle+b"\r"), dict(query=P.toggle), dict(version_code=b"00000000"),
                       dict(log_prefixes=(b"",)), dict(version_code=b"")):
            with self.assertRaises(ValueError):
                replace(P, **fields)

    def test_log_during_each_erase_boundary(self):
        for erase in (LOG+b"\b \b", b"\b \b"+LOG):
            d = Speaker()
            d.line, d.erase = b"x", erase
            d.execute()
            self.assertEqual(d.commands, [P.query])

    def test_post_toggle_disconnect_is_not_retried(self):
        d = Speaker()
        original = d.read
        def broken(count):
            if d.commands and d.commands[-1] == P.toggle:
                raise OSError("disconnected")
            return original(count)
        d.read = broken
        with self.assertRaisesRegex(ProtocolError, "unknown"):
            d.execute("toggle")
        self.assertEqual(d.commands, [P.query, P.toggle])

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
