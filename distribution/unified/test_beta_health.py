"""Synthetic stopped records only. / 仅用合成停机记录。"""
from contextlib import redirect_stderr, redirect_stdout
from hashlib import sha256
from io import StringIO
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from . import beta_health as h


_PIN = "a"*64
_USB = 'Boot0001 "UEFI QEMU" from PciRoot(0x0)/Pci(0x3,0x0)/USB(0x1,0x0)'
_FOUND = "UNIFIED PEER FOUND"
_PAIRED = "UNIFIED PEER PAIRED"
_CHECK = "UNIFIED EDGE HEALTH 1 NORMAL"
_EDGE = ["FABRIC UART ready", "RESIDENT PEER READY", _FOUND, _PAIRED,
         _CHECK, _FOUND, _PAIRED, "RESIDENT PEER DONE 2"]
_DESK = ["RESIDENT CONFIRM", "RESIDENT ALLOWED", "RESIDENT DONE 1 edge",
         "RESIDENT ERROR", "RESIDENT DONE 2 desktop", "RESIDENT PAGE 9"]


def _encode(obj):
    return (json.dumps(obj, sort_keys=True)+"\n").encode()


def _data(boot=1, reconnect=True):
    tasks = 2 if reconnect else 1
    return dict(build=_PIN, allowed=True, boots=boot, tasks=tasks, denials=0,
                completed=2 if reconnect else boot, reports=2 if reconnect else boot,
                mode="reconnect" if reconnect else "once", offsets_ms=[0, 22052] if reconnect else [0],
                span_ms=22052 if reconnect else 0, health=int(reconnect), pairings=tasks)


def _log(role, device, boot, lines):
    addr, tag = ("11", "READY") if role == "desktop" else ("13", "EDGE")
    return "\r\n".join([f"BdsDxe: loading {_USB}", f"BdsDxe: starting {_USB}",
                        f"PAOS INIT {role} 10.77.0.{addr}", f"RESIDENT {tag} {boot} {device} 1 {boot-1}",
                        *lines, "RESIDENT STOP", f"PAOS EXIT {role} 0", ""]).encode()


class Events(unittest.TestCase):
    def test_reconnect_proof(self):
        args = (1, ("edge", "desktop"), True)
        self.assertEqual(h._joint(_DESK, _EDGE, *args), (1, 2))
        for i in range(len(_EDGE)):
            self.assertRaises(ValueError, h._joint, _DESK, _EDGE[:i]+_EDGE[i+1:], *args)
        for i in range(len(_DESK)):
            self.assertRaises(ValueError, h._joint, _DESK[:i]+_DESK[i+1:], _EDGE, *args)
        for bad in ("UNIFIED EDGE HEALTH 2 LOW", "UNIFIED EDGE HEALTH 1 UNAVAILABLE",
                    _PAIRED, "RESIDENT FAIL", "FABRIC UART ready"):
            self.assertRaises(ValueError, h._joint, _DESK, _EDGE[:4]+[bad]+_EDGE[5:], *args)
        self.assertRaises(ValueError, h._joint, _DESK, _EDGE, 1, ("edge", "edge"), True)

    def test_boot_handoff_and_exit(self):
        raw = _log("desktop", "b"*16, 1, _DESK)
        args = ("desktop", "b"*16, 1)
        self.assertEqual(h._events(raw, *args), _DESK)
        for bad in (raw.replace(b"USB", b"SATA"), raw.replace(b"READY 1", b"READY 2"), raw[:-1],
                    raw.replace(b"desktop 0", b"desktop 1"), b"PAOS FAIL\r\n"+raw, raw+raw):
            self.assertRaises(ValueError, h._events, bad, *args)

    def test_canonical_reconnect_counters(self):
        raw = _encode(_data())
        args = (_PIN, 1, True, 1, 2)
        self.assertEqual(h._launch(raw, *args), 22052)
        for change in (dict(mode="once"), dict(tasks=1), dict(allowed=1), dict(health=True),
                       dict(pairings=1), dict(offsets_ms=[False, 22052]), dict(build="1"*64),
                       dict(span_ms=14999, offsets_ms=[0, 14999]), dict(denials=1)):
            self.assertRaises(ValueError, h._launch, _encode(dict(_data(), **change)), *args)
        self.assertRaises(ValueError, h._launch, b'{"boots": 1, '+raw[1:], *args)

    def test_frames(self):
        with patch.object(h, "_names"):
            good = b"P6\n800 600\n255\n"+bytes(800*600*3)
            h._frames(None, lambda *args: good, 1, True)
            for value in (good[:-1], good+b"x", b""):
                self.assertRaises(ValueError, h._frames, None, lambda *args: value, 1, True)

    def test_cli_redaction(self):
        with redirect_stderr(StringIO()) as err, redirect_stdout(StringIO()) as out:
            self.assertEqual(h.main(["private"]), 2)
            self.assertEqual(h.main(["private", _PIN, "cli"]), 1)
        self.assertNotIn("private", err.getvalue())
        self.assertEqual(out.getvalue(), "")


def _write(path, raw):
    with path.open("xb") as out:
        os.fchmod(out.fileno(), 0o600)
        out.write(raw)


@unittest.skipUnless(sys.platform == "linux" and os.geteuid() != 0, "ordinary Linux account")
class Sequence(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.args = (self.root, _PIN, Path(sys.executable).resolve())
        self.enterContext(patch.object(h.reconcile, "_SIZE", 1 << 20))
        self.enterContext(patch.object(h, "_frames"))
        self.enterContext(patch.object(h, "_core", side_effect=lambda stack, fd, state, cli:
                                      ("edge", "desktop") if state["boots"] == 1 else ("edge",)*21))
        for reconnect, name, count in ((False, "pair", 21), (True, "reconnect", 1)):
            root = self.root/name
            root.mkdir(mode=0o700)
            _write(root/"lock", b"")
            (root/"volumes").mkdir(mode=0o700)
            pins, devices = {}, {}
            for role, digit in zip(("desktop", "edge"), "12" if reconnect else "34"):
                image = digit.encode() * (1 << 20)
                _write(root/"volumes"/(role+".img"), image)
                pins[role] = sha256(image).hexdigest()
                devices[role] = digit*16
            state = dict(build=_PIN, allowed=True, boots=count, completed=2 if reconnect else count,
                         devices=devices, pins=pins)
            _write(root/"checkpoint.json", _encode(state))
            for boot in range(1, count+1):
                folder = root/f"launch-{boot:02d}"
                folder.mkdir(mode=0o700)
                _write(folder/"evidence.json", _encode(_data(boot, reconnect)))
                desk = ["RESIDENT PAGE 9"] + (_DESK[:2] if boot == 1 else [])
                desk += [f"RESIDENT DONE {boot} edge", "RESIDENT PAGE 9"]
                edge = _EDGE[:4]+["RESIDENT PEER DONE 1"]
                for role, lines in (("desktop", _DESK if reconnect else desk),
                                    ("edge", _EDGE if reconnect else edge)):
                    _write(folder/(role+".log"), _log(role, devices[role], boot, lines))

    def test_full_then_pinned_change(self):
        result = h.inspect(*self.args)
        self.assertEqual(result["micro_indicate_settled"], 23)
        pin = result["evidence_sha256"]
        self.assertTrue(h.inspect(*self.args, pin)["evidence_pinned"])
        path = self.root/"reconnect/launch-01/edge.log"
        path.write_bytes(path.read_bytes().replace(b"NORMAL", b"LOW"))
        self.assertRaises(ValueError, h.inspect, *self.args, pin)

    def test_core_disagrees_with_log(self):
        with patch.object(h, "_core", return_value=("desktop",)*21):
            self.assertRaises(ValueError, h.inspect, *self.args)

    def test_pending_or_torn_volume(self):
        pending = self.root/"pair/pending"
        _write(pending, _encode(dict(boot=22)))
        self.assertRaises(ValueError, h.inspect, *self.args)
        pending.unlink()
        (self.root/"pair/volumes/desktop.img").write_bytes(b"")
        self.assertRaises(ValueError, h.inspect, *self.args)

    def test_aliased_or_missing_log(self):
        path = self.root/"pair/launch-03/edge.log"
        path.unlink()
        self.assertRaises(OSError, h.inspect, *self.args)
        path.symlink_to(self.root/"pair/launch-02/edge.log")
        self.assertRaises(ValueError, h.inspect, *self.args)
