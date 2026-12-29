"""Synthetic serial streams only. / 仅使用合成串口记录。"""
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

from . import recovery_check as check
if sys.platform == "linux":
    from .test_beta_health import _DESK, _EDGE, _FOUND, _PIN, _data, _encode, _log


@unittest.skipUnless(sys.platform == "linux", "Linux joint evidence")
class Boundaries(unittest.TestCase):
    def test_error_and_progression(self):
        routes = []
        self.assertEqual(check._boundary(_DESK, _EDGE, 1, routes, True), (1, 2))
        self.assertEqual(routes, ["edge", "desktop"])
        for lines in (_DESK[:3] + _DESK[4:], _DESK[:4] + _DESK[3:],
                      _DESK[:4] + [_DESK[2]] + _DESK[5:],
                      _DESK[:4] + ["RESIDENT DONE 2 remote"] + _DESK[5:]):
            self.assertRaises(ValueError, check._boundary, lines, _EDGE, 1, [], True)
        self.assertRaises(ValueError, check._boundary, _DESK, _EDGE, 1, ["edge"], True)

    def test_discovery_is_not_completion(self):
        tick = "UNIFIED EDGE HEALTH 2 LOW"
        good = _EDGE[:5] + [_FOUND, tick] + _EDGE[5:]
        self.assertEqual(check._boundary(_DESK, good, 1, [], True), (2, 2))
        trailing = _EDGE[:-1] + [tick, _FOUND, _EDGE[-1]]
        self.assertEqual(check._boundary(_DESK, trailing, 1, [], True), (2, 2))
        for lines in (_EDGE[:4] + _EDGE[5:], trailing[:-1], trailing[:-1] + [_FOUND, _EDGE[-1]],
                      _EDGE[:3] + _EDGE[2:], _EDGE[:6] + _EDGE[7:]):
            self.assertRaises(ValueError, check._boundary, _DESK, lines, 1, [], True)

    def test_redacted_error(self):
        with redirect_stdout(StringIO()) as out, redirect_stderr(StringIO()) as err:
            self.assertEqual(check.main(["private", _PIN]), 1)
            self.assertEqual(check.main([]), 2)
        self.assertEqual(out.getvalue(), "")
        self.assertNotIn("private", err.getvalue())


@unittest.skipUnless(sys.platform == "linux" and os.geteuid() != 0, "ordinary Linux account")
class Logs(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve()
        for reconnect, name, count in ((False, "pair", 21), (True, "reconnect", 1)):
            root = self.root/name
            root.mkdir(mode=0o700)
            (root/"volumes").mkdir(mode=0o700)
            (root/"lock").touch(mode=0o600)
            digits = "12" if reconnect else "34"
            devices = dict(desktop=digits[0]*16, edge=digits[1]*16)
            pins = {role: value*4 for role, value in devices.items()}
            self.write(root/"checkpoint.json", _encode(dict(devices=devices, pins=pins, build=_PIN,
                       boots=count, completed=2 if reconnect else count, allowed=True)))
            for boot in range(1, count+1):
                folder = root/f"launch-{boot:02d}"
                folder.mkdir(mode=0o700)
                self.write(folder/"evidence.json", _encode(_data(boot, reconnect)))
                desk = ["RESIDENT PAGE 9"] + (_DESK[:2] if boot == 1 else [])
                desk += [f"RESIDENT DONE {boot} edge", "RESIDENT PAGE 9"]
                edge = _EDGE[:4]+["RESIDENT PEER DONE 1"]
                for role, lines in (("desktop", _DESK if reconnect else desk),
                                    ("edge", _EDGE if reconnect else edge)):
                    self.write(folder/(role+".log"), _log(role, devices[role], boot, lines))

    def write(self, path, raw):
        path.write_bytes(raw)
        path.chmod(0o600)

    def test_log_only_and_pin(self):
        summary = check.inspect(self.root, _PIN)
        self.assertFalse(summary["volumes_checked"])
        self.assertEqual(summary["completion_span_ms"], 22052)
        pin = summary["log_sha256"]
        self.assertTrue(check.inspect(self.root, _PIN, pin)["pinned"])
        log = self.root/"reconnect/launch-01/edge.log"
        self.write(log, log.read_bytes().replace(b"NORMAL", b"LOW"))
        self.assertRaises(ValueError, check.inspect, self.root, _PIN, pin)

    def test_final_discovery_is_not_an_expiration_or_a_task(self):
        before = check.inspect(self.root, _PIN)
        path = self.root/"reconnect/launch-01/edge.log"
        self.write(path, path.read_bytes().replace(b"RESIDENT PEER DONE 2",
                   b"UNIFIED EDGE HEALTH 2 LOW\r\nUNIFIED PEER FOUND\r\nRESIDENT PEER DONE 2"))
        evidence = path.with_name("evidence.json")
        data = _data(1, True)
        data["health"] = 2
        self.write(evidence, _encode(data))
        after = check.inspect(self.root, _PIN)
        self.assertEqual(after["trailing_discoveries"], 1)
        for key in ("expired_discoveries", "pairings", "reconnect_completions"):
            self.assertEqual(after[key], before[key])
        self.assertRaises(ValueError, check.inspect, self.root, _PIN, before["log_sha256"])

    def test_unfinished_or_corrupt(self):
        pending = self.root/"reconnect/pending"
        self.write(pending, b"1")
        self.assertRaises(ValueError, check.inspect, self.root, _PIN)
        pending.unlink()
        path = self.root/"reconnect/launch-01/evidence.json"
        self.write(path, b'{"boots": 1, '+path.read_bytes()[1:])
        self.assertRaises(ValueError, check.inspect, self.root, _PIN)

    def test_repeated_launch(self):
        path = self.root/"pair/launch-21/desktop.log"
        self.write(path, (self.root/"pair/launch-20/desktop.log").read_bytes())
        self.assertRaises(ValueError, check.inspect, self.root, _PIN)
        path.unlink()
        self.assertRaises((ValueError, OSError), check.inspect, self.root, _PIN)
