"""Synthetic examples only. No port access or private speaker data."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from jblibre import (Action, BENCH_BUILDS, PROFILES, ProtocolError, Session, ShellError,
                     ToggleUnconfirmed, flip7_profile, run)
from jblibre.diagnostics import listen
from test_protocol import P, Speaker, NORMAL, TOGGLE

LOGS = [json.loads(s.rstrip(",")).encode() + b"\n" for s in
        Path(__file__).with_name("uart_logs.inc").read_text().splitlines()]
BT = LOGS[0]
ACK = b"[dolphin_comm_send_wait_finish:264] OK\n"


def session(code, log=BT, reply=TOGGLE, *, before=False):
    speaker = Speaker()
    speaker.rx = BT
    speaker.frames[P.query] = b"\r\nshell> ver=" + code + b"\n" + log
    speaker.frames[P.toggle] = reply
    send = speaker.write

    def inject(msg):
        count = send(msg)
        if msg in (P.query, P.toggle):
            speaker.rx = log + speaker.rx if before else speaker.rx + log
        return count

    speaker.write = inject
    return speaker


class FirmwareLogs(unittest.TestCase):
    def test_shared_record_corpus_both_directions(self):
        for p in PROFILES.values():
            for log in LOGS:
                for frame, mode in ((NORMAL, "normal"), (TOGGLE, "bypass")):
                    with self.subTest(code=p.firmware, record=log, mode=mode):
                        reply = frame.replace(b":731", b":740").replace(b":733", b":742")
                        d = session(p.version_code, log, reply + ACK, before=mode=="normal")
                        d.chunk = 1
                        result = d.execute("toggle", profile=None)
                        self.assertTrue(result.dsp_ack)
                        self.assertEqual(result.firmware, p.firmware)
                        self.assertEqual(result.requested_mode, mode)
                        self.assertEqual(d.commands, [P.query, P.toggle])

    def test_bench_versions_and_older_unlisted_version(self):
        self.assertEqual(BENCH_BUILDS, {"0.7.0.4","0.7.6.0"})
        self.assertFalse(flip7_profile("0.7.6.0").experimental)
        d = session(b"00050600")
        self.assertEqual(d.execute("toggle",profile=None,any_version=True).firmware,"0.5.6.0")

    def test_ack_must_follow_path_and_never_substitutes_for_it(self):
        for frame in (TOGGLE, ACK + TOGGLE):
            result = session(b"00070600",reply=frame).execute("toggle",profile=None)
            self.assertFalse(result.dsp_ack)
        for frame in (ACK, TOGGLE+ACK+NORMAL, TOGGLE+ACK+b"ERROR\n", TOGGLE+b"\b\n"):
            d = session(b"00070600",reply=frame)
            with self.assertRaises(ToggleUnconfirmed):
                d.execute("toggle",profile=None)
            self.assertEqual(d.commands, [P.query,P.toggle])

    def test_bad_records_do_not_grant_enter(self):
        for bad in (b"manudata:\n", b"manudata:\n00001000: 01 02\n", b"manudata:\nver=00070600\n",
                    b"[bt_manager_audio:8159] 0 ERROR\n", b"usb hot status is: 1\n",
                    b"[display_led_off:5] key 0x400020\n",b"[bt_manager_audio:1] 0\xff\n",
                    b"[faps]time/in/out  :1 2 3 warning\n",b"[bt_manager_audio:8159] 0"):
            d = Speaker()
            send = d.write
            def inject(msg):
                n = send(msg)
                if d.line == P.toggle:
                    d.rx += bad
                return n
            d.write = inject
            with self.subTest(bad=bad), self.assertRaises(ShellError):
                d.execute("toggle")
            self.assertNotIn(P.toggle,d.commands)

    def test_busy_startup_waits_for_complete_records(self):
        d = Speaker()
        d.rx = BT
        read = d.read
        def repeat(count):
            if not d.writes and not d.rx and d.now >= repeat.next_at:
                d.rx = BT
                repeat.next_at = d.now + .022
            return read(count)
        repeat.next_at = .022
        d.read = repeat
        self.assertEqual(d.execute("check").firmware, "0.7.0.4")
        self.assertGreaterEqual(d.writes[0][0], .120)
        self.assertLess(d.writes[0][0], .2)
        self.assertEqual(d.commands, [P.query])

    def test_complete_startup_only(self):
        for data in (b"prefix "+BT, BT.rstrip(), BT + b"[partial", b"<CT-E> adv_crc\n", BT+b"\xff",
                     b"[bt_manager_audio:9] 0 WARNING\n", b"manudata:\n"):
            d = Speaker()
            d.rx = data
            with self.assertRaises(ShellError):
                d.execute("toggle")
            self.assertEqual(d.writes,[])

    def test_late_traffic_vetoes_untrusted_writes(self):
        for extra in [BT, BT+b"ver=00070600\n", b"water leak\n", b"unrecognized\n"]:
            d = Speaker()
            s = Session(d,clock=d)
            s.deadline = 10
            d.rx = extra
            if extra == BT:
                s._write(P.query)
                self.assertEqual(d.line,P.query)
            else:
                with self.assertRaises(ProtocolError):
                    s._write(P.query)
                self.assertEqual(d.writes,[])

    def test_receive_only_statistics_and_warnings(self):
        for data,title in ((BT,"Speaker logs received"),(b"","No incoming data"),
                           (b"abcdefgh\n","Unrecognized traffic"),(BT+b"\x00\xff","Noisy UART"),
                           (BT+b"factory ATS mode\n","ATS factory mode"),
                           (BT+b"usb water status is: 1\n","Speaker warning")):
            d = Speaker()
            d.rx,d.chunk = data,1
            result = listen(d,P,lambda _:None,clock=d,duration=.5)
            self.assertEqual(result.title,title)
            self.assertEqual(result.non_text,2 if title=="Noisy UART" else 0)
            self.assertFalse(d.writes)
            with self.assertRaises(ValueError):
                Session(d,clock=d).execute(Action.LISTEN)
            self.assertFalse(d.writes)

    def test_public_listen_never_writes(self):
        d = Speaker()
        with patch("jblibre.open_port",return_value=d),patch("jblibre.listen",side_effect=lambda port, p, cb:listen(port,p,cb,clock=d,duration=.3)):
            self.assertGreater(run("COM21","listen").recognized,0)
        self.assertTrue(d.closed)
        self.assertEqual(d.writes,[])

    def test_opt_in_private_capture_preserves_each_result(self):
        with tempfile.TemporaryDirectory() as folder:
            for ok in (True,False):
                d = Speaker()
                d.is_open=False
                d.frames[P.query]=b"\nver=00070600\n"
                d.frames[P.toggle]=TOGGLE+ACK if ok else b"ERROR\n"
                with patch("jblibre.open_port", return_value=d),patch("jblibre.Session", side_effect=lambda port,p,cb,any_version:Session(port,p,cb,clock=d,any_version=any_version)):
                    if ok:
                        self.assertEqual(run("COM1","toggle",capture_dir=folder).requested_mode,"bypass")
                    else:
                        with self.assertRaises(ToggleUnconfirmed):
                            run("COM1","toggle",capture_dir=folder)
                self.assertTrue(d.closed)
            files=list(Path(folder).glob("*/result.json"))
            self.assertEqual(len(files),2)
            self.assertEqual({json.loads(f.read_text()).get("mode") for f in files},{None,"bypass"})
            for f in files:
                saved=json.loads(f.read_text())
                self.assertTrue(saved["closed"])
                rows=[json.loads(x) for x in (f.parent/"trace.jsonl").read_text().splitlines()]
                for kind in ("RX","TX"):
                    self.assertEqual((f.parent/(kind+".bin")).read_bytes(),
                                     b"".join(bytes.fromhex(v) for _,k,v in rows if k==kind))
                self.assertEqual((f.parent/"TX.bin").read_bytes().count(P.toggle+b"\r"),1)
