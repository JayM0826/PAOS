"""Offline controls for the F9 probe. / F9 验收探针离线对照测试。"""
from io import BytesIO
import json
import os
from pathlib import Path
import signal
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from PIL import Image

from distribution.unified.desk import Desk
from . import meter_vm as m
from .test_run import READY


def receipt(**updates):
    obj = dict(status="done", result=320, generation=4, denied=False)
    obj.update(updates)
    return [m._PREFIX + json.dumps(obj, sort_keys=True).encode("ascii"), b"STANDALONE DESK apps"]


class Controls(unittest.TestCase):
    def test_fixed_machine(self):
        args = m.command(21, 22, Path("/tmp/example"))
        self.assertEqual(args[args.index("-nic")+1], "none")
        self.assertEqual(args.count("-drive"), 4)
        self.assertEqual(args.count("-fw_cfg"), 2)
        for arg in ("type=1,serial=PAOS-METER-245", "name=opt/paos/app,file=app",
                    "name=opt/paos/pin,file=pin", "virtio-blk-pci,drive=local,serial=paos-meter-245",
                    "if=none,id=usb,format=raw,readonly=on,file=/proc/self/fd/21",
                    "if=none,id=local,format=raw,file=/proc/self/fd/22"):
            self.assertIn(arg, args)
        self.assertFalse(set(args) & {"-netdev", "-append", "-kernel"})

    def test_reject_other_valid_meter_before_opening_media(self):
        raw = m.recovery_guest._METER.replace(b"available_mib", b"total_mib")
        with patch.object(m.usb, "snapshot", side_effect=AssertionError), self.assertRaises(m.Failure):
            m.run(None, "0"*64, None, raw, m.sha256(raw).hexdigest())

    def test_invalid_serial(self):
        done, revoked = m._PLAN["run"][1:3]
        self.assertEqual(m._meter(receipt(), done, None, 1400)["result"], 320)
        for lines in (receipt(result=True), receipt(result=-1), receipt(result=1401),
                      receipt(generation=3), receipt(denied=0), receipt(extra=True),
                      receipt()[::-1], receipt() * 2, receipt()[:1], [receipt()[0]+b" ", receipt()[1]]):
            with self.assertRaises(m.Failure):
                m._meter(lines, done, None, 1400)
        with self.assertRaises(m.Failure):
            m._meter(receipt(status="revoked", generation=5), revoked, 321, 1400)

    def test_no_kill_on_unverified_revoke(self):
        vm = Mock()
        lines = m.usb.trace(READY+b"1\n", True)
        replies = [receipt(status="granted", result=None, generation=2), receipt(), receipt()]
        with patch.object(m, "_read", side_effect=replies), patch.object(m, "_frame"), \
                patch.object(m.time, "sleep"), self.assertRaises(m.Failure):
            m._exercise(vm, 0, "run", None, BytesIO(), lines)
        vm.process.kill.assert_not_called()


@unittest.skipUnless(sys.platform == "linux", "Linux journal")
class Sessions(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.runner = Mock(return_value=123)
        self.sent = []

    def boot(self, usb, fd, folder, phase, value, raw, pin):
        # Feed QMP keystrokes into the actual desktop and render each guest snapshot.
        # 用真实桌面处理探针发出的按键，并合成每一步来宾画面。
        desk = Desk(meter=m.meter_store.Store(fd, raw, pin, self.runner))
        vm = Mock(events=[])
        state = dict(page=1, total=1400, available=1100, cpus=1, tasks=0,
                     core=True, keyboard=True, status="ready")
        keys = []
        self.sent.append(keys)

        def qmp(name, **args):
            if name == "query-status":
                return dict(status="running", running=True)
            if name == "quit":
                return
            self.assertEqual(name, "send-key")
            key = args["keys"][0]["data"]
            keys.append(key)
            self.assertEqual(desk.handle(key), key != "q")

        def read(*args):
            if keys[-1] == "q":
                return [b"STANDALONE STOP", b"PAOS EXIT standalone 0"]
            if not desk.active:
                return [b"STANDALONE DESK closed"]
            view = desk.snapshot([])
            return receipt(**view["meter"]) if "meter" in view else [b"STANDALONE DESK home"]

        def shot(name):
            if desk.active:
                pixels = m.panel.pixels(state, 800, desk=desk.snapshot([]))
                frame = Image.frombytes("RGB", (800, 600), bytes(pixels), "raw", "BGRX")
                if keys == ["f9"]:
                    bad = frame.copy()
                    bad.putpixel((10, 10), (1, 2, 3))
                    with self.assertRaises(m.Failure):
                        m._frame(bad, state, desk.snapshot([])["meter"])
                return frame

        vm.qmp.side_effect = qmp
        vm.shot.side_effect = shot
        vm.process.wait.return_value = -signal.SIGKILL if phase in ("run", "revoke") else 0
        with patch.object(m, "_read", side_effect=read), patch.object(m.time, "sleep"), \
                patch.object(m.persistent, "_io", return_value={}) as io, patch.object(m.core_vm, "_closed"), \
                patch.object(m.usb, "check_power") as power:
            result = m._exercise(vm, 0, phase, value, BytesIO(), m.usb.trace(READY+b"1\n", True))
            io.assert_called_once_with(vm, phase not in ("check", "denied"))
            self.assertEqual(vm.process.kill.call_count, int(phase in ("run", "revoke")))
            self.assertEqual(power.call_count, int(phase not in ("run", "revoke")))
            return result

    def test_four_boot_sequence(self):
        with patch.object(m, "_boot", side_effect=self.boot):
            initial, results = m._sessions(9, self.root, m.recovery_guest._METER, m.recovery_guest._PIN)
            with self.assertRaises(FileExistsError):
                m._sessions(9, self.root, m.recovery_guest._METER, m.recovery_guest._PIN)
        self.runner.assert_called_once_with(m.recovery_guest._METER, m.recovery_guest._PIN)
        self.assertEqual([" ".join(keys) for keys in self.sent], [
            "f9 i r g esc esc q", "f9 r v r", "f9 r x esc esc q", "f9 r esc esc q"])
        self.assertEqual(len({initial, *(r["disk_sha256"] for r in results)}), 4)
        self.assertEqual(results[-1]["disk_sha256"], results[-2]["disk_sha256"])
        self.assertEqual(json.loads((self.root / "check/io.json").read_bytes()), results[-1])

    def test_revoke_unused_grant(self):
        with patch.object(m, "_boot", side_effect=self.boot):
            _, boots = m._sessions(9, self.root, m.recovery_guest._METER, m.recovery_guest._PIN, plan=m._REVOKE)
        self.runner.assert_not_called()
        self.assertEqual([" ".join(keys) for keys in self.sent], [
            "f9 i r g esc esc q", "f9 v r", "f9 r esc esc q"])
        self.assertTrue(all(s["result"] is None for boot in boots for s in boot["meter"]))
        self.assertEqual(boots[1]["disk_sha256"], boots[2]["disk_sha256"])
        self.assertEqual(boots[2]["meter"][-1], dict(status="revoked", generation=3, result=None, denied=True))
        self.assertEqual([boot["forced_kill"] for boot in boots], [False, True, False])
        for value in (None, 0):
            with self.assertRaises(m.Failure):
                m._meter(receipt(status="revoked", generation=3, denied=True, result=0),
                         m._REVOKE["denied"][-1], value, 1400)

    def test_no_resume_after_failed_run(self):
        self.runner.side_effect = RuntimeError()
        with patch.object(m, "_boot", side_effect=self.boot), self.assertRaises(m.Failure):
            m._sessions(9, self.root, m.recovery_guest._METER, m.recovery_guest._PIN)
        self.runner.assert_called_once()
        self.assertTrue((self.root / "grant/io.json").exists())
        self.assertFalse((self.root / "remove").exists())
        with (self.root / "meter.img").open("rb") as disk:
            self.assertEqual(m.journal.read(disk.fileno())[0], 3)
