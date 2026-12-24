"""Keyboard and journal checks without QEMU. / 离线检查按键、任务回执与日志盘。"""
from io import BytesIO
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, call, patch

from PIL import Image

from distribution.constellation.machines import Failure
from distribution.unified import recovery_guest, task_queue, task_store
from distribution.unified.desk import Desk
from . import disk, home_vm as d
from .test_run import READY


class Controls(unittest.TestCase):
    def test_plain_machine(self):
        args = d.command(21, 22, Path("/tmp/example"))
        self.assertEqual(args[args.index("-nic")+1], "none")
        self.assertEqual(args.count("-drive"), 4)
        self.assertIn("virtio-blk-pci,drive=local,serial=paos-home", args)
        self.assertIn("if=none,id=usb,format=raw,readonly=on,file=/proc/self/fd/21", args)
        self.assertIn("if=none,id=local,format=raw,file=/proc/self/fd/22", args)
        self.assertFalse(set(args) & {"-netdev", "-append", "-kernel", "-smbios", "-fw_cfg"})
        with self.assertRaises(Failure):
            d.command(21, 22, Path("/tmp/example"), cut=True)

    def test_bounds(self):
        for count in (True, 0, 128, 2.0):
            with self.assertRaises(Failure):
                d.run(None, "a"*64, None, count)


@unittest.skipUnless(sys.platform == "linux" and d.os.geteuid() != 0, "ordinary Linux user")
class Sessions(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())) / "home"
        self.runner = Mock(side_effect={"files": 1, "apps": 5}.__getitem__)
        self.meter = Mock(return_value=333)
        self.corrupt = False

    def boot(self, usb, fd, folder, phase, count, raw, pin, *, machine, exercise):
        self.assertIs(machine, d.command)
        self.assertEqual((raw, pin), (b"", ""))
        pages = task_store.Pages(fd, recovery_guest._METER, recovery_guest._PIN, self.meter)
        with task_queue.Service(pages, self.runner) as service:
            desk = Desk(files=disk._Folder(pages, "root"), meter=pages.meter, intelligence=service)
            return self.desktop(desk, phase, count, exercise)

    def desktop(self, desk, phase, count, exercise):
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
                if self.corrupt and key == "h":
                    view["history"]["id"] += 1
                lines = []
                for field in ("meter", "history", "ai"):
                    if field in view:
                        data = view[field]
                        if field == "history":
                            data = {k: data[k] for k in ("id", "count")}
                        payload = json.dumps(data, sort_keys=True)
                        lines.append(f"PAOS_{field.upper()} {payload}".encode("ascii"))
                replies.append(lines + [b"STANDALONE DESK " + view["app"].encode("ascii")])

        def shot(name):
            pixels = d.panel.pixels(state, 800, desk=dict(desk.snapshot([]), local_disk=True))
            return Image.frombytes("RGB", (800, 600), bytes(pixels), "raw", "BGRX")

        vm.qmp.side_effect = qmp
        vm.shot.side_effect = shot
        vm.process.wait.return_value = 0
        with patch.object(d.meter_vm, "_read", side_effect=lambda *_: replies.pop(0)), \
                patch.object(d.time, "sleep"), patch.object(d.persistent, "_io", return_value={}) as io, \
                patch.object(d.core_vm, "_closed"), patch.object(d.usb, "check_power") as power:
            result = exercise(vm, 0, phase, count, BytesIO(), d.usb.trace(READY+b"1\n", True))
            io.assert_called_once_with(vm, True)
            power.assert_called_once()
            vm.process.kill.assert_not_called()
        return result

    def sessions(self, count):
        with patch.object(d.shared_vm, "_boot", side_effect=self.boot), \
                patch.object(d.shared_vm, "_image", return_value=9):
            return d.run(None, "a"*64, self.root, count)

    def test_restore_history(self):
        report = self.sessions(2)
        self.assertEqual(self.runner.call_args_list, [call("files"), call("files"), call("apps")])
        self.assertEqual([b["generation"] for b in report["boots"]], [10, 17])
        self.assertEqual([b["frames_checked"] for b in report["boots"]], [2, 7])
        self.assertEqual([b["completed_ids"] for b in report["boots"]], [[1, 2], [3]])
        self.assertTrue(report["boots"][1]["repeat_denied"])
        self.meter.assert_called_once_with(recovery_guest._METER, recovery_guest._PIN)
        self.assertEqual(report["boots"][1]["meter"][-1],
                         dict(status="done", generation=4, result=333, denied=True))
        self.assertEqual(json.loads((self.root / "report.json").read_bytes()), report)
        with self.assertRaises(FileExistsError):
            self.sessions(2)

    def test_changed_history(self):
        self.corrupt = True
        with self.assertRaisesRegex(Failure, "unexpected Home receipt"):
            self.sessions(1)
        self.runner.assert_called_once_with("files")
        self.assertFalse((self.root / "report.json").exists())
