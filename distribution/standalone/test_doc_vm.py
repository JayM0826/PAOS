"""Offline controls for the queue, execution and restore probe.
文档排队、执行和恢复验收的离线对照。
"""
from io import BytesIO
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from PIL import Image

from distribution.unified import recovery_guest, shared_store
from distribution.unified.desk import Desk
from . import disk, doc_vm as d
from .test_run import READY


class Controls(unittest.TestCase):
    def test_machine(self):
        args = d.command(21, 22, Path("/tmp/example"))
        self.assertEqual(args[args.index("-nic")+1], "none")
        self.assertEqual(args.count("-drive"), 4)
        self.assertIn("type=1,serial=PAOS-AI-260", args)
        self.assertIn("virtio-blk-pci,drive=local,serial=paos-ai-260", args)
        self.assertIn("if=none,id=usb,format=raw,readonly=on,file=/proc/self/fd/21", args)
        self.assertIn("if=none,id=local,format=raw,file=/proc/self/fd/22", args)
        self.assertFalse(set(args) & {"-netdev", "-append", "-kernel"})
        with self.assertRaises(d.Failure):
            d.command(21, 22, Path("/tmp/example"), cut=True)


class DesktopProbe:
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.runner = Mock(return_value=123)
        self.corrupt = False

    def desktop(self, pages, service, phase, value, exercise):
        desk = Desk(files=disk._Folder(pages, "root"), meter=pages.meter,
                    intelligence=service)
        vm = Mock()
        state = dict(page=1, total=1400, available=1100, cpus=1, tasks=0, shared=True,
                     core=True, keyboard=True, status="ready", local_disk=True)
        replies = []

        def qmp(name, **args):
            if name == "quit":
                return
            self.assertEqual(name, "send-key")
            key = args["keys"][0]["data"]
            if not desk.handle("space" if key == "spc" else key):
                self.assertEqual(key, "q")
                replies.append([b"STANDALONE STOP", b"PAOS EXIT standalone 0"])
            elif not desk.active:
                replies.append([b"STANDALONE DESK closed"])
            else:
                view = desk.snapshot([])
                lines = [b"STANDALONE DESK " + view["app"].encode("ascii")]
                if "ai" in view:
                    if self.corrupt and phase == "restore":
                        view["ai"]["result"] += 1
                    lines.insert(0, b"PAOS_AI " + json.dumps(view["ai"], sort_keys=True).encode("ascii"))
                if "history" in view:
                    if getattr(self, "bad_history", False):
                        view["history"]["id"] += 1
                    lines.insert(0, b"PAOS_HISTORY " + json.dumps(
                        {k: view["history"][k] for k in ("id", "count")}, sort_keys=True).encode("ascii"))
                replies.append(lines)

        def shot(name):
            if desk.active:
                pixels = d.panel.pixels(state, 800, desk=dict(desk.snapshot([]), local_disk=True))
                return Image.frombytes("RGB", (800, 600), bytes(pixels), "raw", "BGRX")

        def read(*args):
            if not replies and getattr(service, "events", False) is True:
                self.notice(desk, service, replies)
            return replies.pop(0)

        vm.qmp.side_effect = qmp
        vm.shot.side_effect = shot
        vm.process.wait.return_value = 0
        with patch.object(d.meter_vm, "_read", side_effect=read), \
                patch.object(d.time, "sleep"), patch.object(d.persistent, "_io", return_value={}) as io, \
                patch.object(d.core_vm, "_closed"), patch.object(d.usb, "check_power") as power:
            result = exercise(vm, 0, phase, value, BytesIO(), d.usb.trace(READY+b"1\n", True))
            io.assert_called_once_with(vm, phase != "restore")
            power.assert_called_once()
            vm.process.kill.assert_not_called()
        return result


@unittest.skipUnless(sys.platform == "linux", "Linux journal")
class Sessions(DesktopProbe, unittest.TestCase):
    def boot(self, usb, fd, folder, phase, value, raw, pin, *, machine, exercise):
        self.assertIs(machine, d.command)
        pages = shared_store.Pages(fd, raw, pin, d._never, intelligence=True)
        return self.desktop(pages, d.doc_task.Service(pages, self.runner), phase, value, exercise)

    def sessions(self, stage, sha="a"*64):
        with patch.object(d.shared_vm, "_boot", side_effect=self.boot):
            return d._sessions(9, self.root, recovery_guest._METER, recovery_guest._PIN, sha, stage)

    def test_fixture(self):
        report = self.sessions("fixture")
        self.assertEqual(report["source"], "fixture")
        self.assertFalse(report["online_verified"])
        self.check_report(report, 71, 1)
        with self.assertRaises(FileExistsError):
            self.sessions("fixture")

    def check_report(self, report, inputs, outputs):
        self.runner.assert_called_once_with()
        boots = report["boots"]
        self.assertEqual([b["generation"] for b in boots], [4, 8, 8])
        self.assertEqual([b["frames_checked"] for b in boots], [5, 2, 2])
        self.assertEqual(boots[1]["disk_sha256"], boots[2]["disk_sha256"])
        self.assertEqual([r["denied"] for r in boots[0]["ai"]], [False, True, True, False, False])
        self.assertEqual(boots[2]["ai"][-1], dict(status="done", result=123, denied=True,
                                                  input_tokens=inputs, output_tokens=outputs))
        self.assertEqual(json.loads((self.root / "report.json").read_bytes()), report)

    def test_split(self):
        self.sessions("queue")
        self.runner.assert_not_called()
        with self.assertRaises(d.Failure):
            self.sessions("resume")
        with (self.root / "ai.img").open("r+b") as stream:
            pages = shared_store.Pages(stream.fileno(), recovery_guest._METER, recovery_guest._PIN,
                                       d._never, intelligence=True)
            query = Mock(return_value=d.provider.Reply("system", 89, 3))
            self.assertTrue(d.doc_task.dispatch(pages, query))
            query.assert_called_once_with("show memory")
        with self.assertRaisesRegex(d.Failure, "queue mismatch"):
            self.sessions("resume", "b"*64)
        self.runner.assert_not_called()
        report = self.sessions("resume")
        self.assertEqual(report["source"], "operator")
        self.assertFalse(report["online_verified"])
        self.check_report(report, 89, 3)
        with self.assertRaises(d.Failure):
            self.sessions("resume")

    def test_invalid_resume_never_writes(self):
        with patch.object(d.shared_vm, "_image", return_value=9), self.assertRaises(OSError):
            d.run(None, "a"*64, self.root, recovery_guest._METER, recovery_guest._PIN, "resume")
        self.assertEqual(list(self.root.iterdir()), [])

    def test_reject_changed_receipt(self):
        self.corrupt = True
        with self.assertRaisesRegex(d.Failure, "unexpected AI receipt"):
            self.sessions("fixture")
        self.runner.assert_called_once_with()
        self.assertFalse((self.root / "report.json").exists())
