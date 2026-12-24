"""Offline controls for shared F8/F9 evidence. / 共卷验收的离线对照。"""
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

from distribution.unified import shared_store
from distribution.unified.desk import Desk
from . import disk, shared_vm as s
from .test_meter_vm import receipt
from .test_run import READY


class Controls(unittest.TestCase):
    def test_machine(self):
        for cut in (False, True):
            args = s.command(21, 22, Path("/tmp/example"), cut=cut)
            self.assertEqual(args[args.index("-nic")+1], "none")
            self.assertEqual(args.count("-drive"), 4)
            self.assertEqual(args.count("-fw_cfg"), 2)
            for arg in ("type=1,serial=PAOS-SHARED-250" + ("-cut" if cut else ""),
                        "name=opt/paos/app,file=app", "name=opt/paos/pin,file=pin",
                        "virtio-blk-pci,drive=local,serial=paos-shared-250",
                        "if=none,id=usb,format=raw,readonly=on,file=/proc/self/fd/21",
                        "if=none,id=local,format=raw,file=/proc/self/fd/22"):
                self.assertIn(arg, args)
            self.assertFalse(set(args) & {"-netdev", "-append", "-kernel"})

    def test_no_cut_without_prepared_or_live_guest(self):
        for marker, events in ((b"PAOS_SHARED_CUT committed", []),
                               (b"PAOS_SHARED_CUT prepared", [{"event": "STOP"}])):
            vm = Mock(events=events)
            vm.qmp.return_value = dict(status="running", running=True)
            replies = [[b"STANDALONE DESK documents"]] * 3 + [[marker]]
            with patch.object(s.meter_vm, "_read", side_effect=replies), patch.object(s, "_frame"), \
                    patch.object(s.time, "sleep"), patch.object(s.persistent, "_io"), self.assertRaises(s.Failure):
                s._exercise(vm, 0, "cut", None, BytesIO(), s.usb.trace(READY+b"1\n", True))
            vm.process.kill.assert_not_called()


class Interrupted(Exception):
    pass


@unittest.skipUnless(sys.platform == "linux", "Linux journal")
class Sessions(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.runner = Mock(return_value=123)
        self.damage = False

    def boot(self, usb, fd, folder, phase, value, raw, pin):
        cut = phase == "cut"

        def hook(stage):
            if cut:
                self.assertEqual(stage, "prepared")
                raise Interrupted

        pages = shared_store.Pages(fd, raw, pin, self.runner, hook)
        desk = Desk(files=disk._Folder(pages, "root"), meter=pages.meter)
        vm = Mock(events=[])
        state = dict(page=1, total=1400, available=1100, cpus=1, tasks=0, shared=True,
                     core=True, keyboard=True, status="ready", local_disk=True)
        replies = []

        def qmp(name, **args):
            if name == "query-status":
                return dict(status="running", running=True)
            if name == "quit":
                return
            self.assertEqual(name, "send-key")
            key = args["keys"][0]["data"]
            try:
                consumed = desk.handle(key)
            except Interrupted:
                replies.append([b"PAOS_SHARED_CUT prepared"])
                return
            if not consumed:
                self.assertEqual(key, "q")
                replies.append([b"STANDALONE STOP", b"PAOS EXIT standalone 0"])
            elif not desk.active:
                replies.append([b"STANDALONE DESK closed"])
            else:
                view = desk.snapshot([])
                replies.append(receipt(**view["meter"]) if "meter" in view else
                               [b"STANDALONE DESK " + view["app"].encode("ascii")])

        def shot(name):
            if desk.active:
                pixels = s.panel.pixels(state, 800, desk=dict(desk.snapshot([]), local_disk=True))
                return Image.frombytes("RGB", (800, 600), bytes(pixels), "raw", "BGRX")

        vm.qmp.side_effect = qmp
        vm.shot.side_effect = shot
        vm.process.wait.return_value = -signal.SIGKILL if cut else 0
        with patch.object(s.meter_vm, "_read", side_effect=lambda *args: replies.pop(0)), \
                patch.object(s.time, "sleep"), patch.object(s.persistent, "_io", return_value={}) as io, \
                patch.object(s.core_vm, "_closed"), patch.object(s.usb, "check_power") as power:
            result = s._exercise(vm, 0, phase, value, BytesIO(), s.usb.trace(READY+b"1\n", True))
            io.assert_called_once_with(vm, phase != "check")
            self.assertEqual(vm.process.kill.call_count, int(cut))
            self.assertEqual(power.call_count, int(not cut))
        if cut and self.damage:
            # An unreadable pending edit must fail even if the previous generation still opens.
            # 即使旧代仍可读取，也须拒绝损坏的待发布正文。
            offset = os.pread(fd, s.journal.SIZE, 0).index(b'"qx"')
            os.pwrite(fd, b'"qy"', offset)
            self.assertEqual(s.journal.read(fd)[0], 4)
        return result

    def sessions(self):
        with patch.object(s, "_boot", side_effect=self.boot):
            return s._sessions(9, self.root, s.recovery_guest._METER, s.recovery_guest._PIN)

    def test_complete(self):
        initial, boots = self.sessions()
        with self.assertRaises(FileExistsError):
            self.sessions()
        self.runner.assert_called_once_with(s.recovery_guest._METER, s.recovery_guest._PIN)
        self.assertEqual([" ".join(b["keys"]) for b in boots], [
            "f8 n d e m o f6 q f6 f9 i r g esc esc q", "f8 o x f6",
            "f8 o f9 r v r x esc esc q", "f9 r f8 o esc esc q"])
        self.assertEqual([b["generation"] for b in boots], [4, 4, 8, 8])
        self.assertEqual([b["frames_checked"] for b in boots], [6, 3, 7, 4])
        self.assertEqual(len({initial, *(b["disk_sha256"] for b in boots)}), 4)
        self.assertEqual(boots[-1]["disk_sha256"], boots[-2]["disk_sha256"])
        self.assertEqual(json.loads((self.root / "check/io.json").read_bytes()), boots[-1])

    def test_pending_edit_mismatch(self):
        self.damage = True
        with self.assertRaisesRegex(s.Failure, "interrupted slot"):
            self.sessions()
        self.runner.assert_not_called()
        self.assertFalse((self.root / "remove").exists())
