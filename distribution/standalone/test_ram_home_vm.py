"""Offline RAM Home controls. / 内存主界面离线对照。"""
from io import BytesIO
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch

from PIL import Image

from distribution.constellation.machines import Failure
from distribution.unified import meter_guest, task_queue
from distribution.unified.desk import Desk
from . import guest, ram_home_vm as d
from .test_run import READY


class Controls(unittest.TestCase):
    def test_no_journal_disk(self):
        args = d.command(21, Path("/tmp/example"))
        self.assertEqual(args[args.index("-nic")+1], "none")
        self.assertEqual(args.count("-drive"), 3)
        self.assertIn("if=none,id=usb,format=raw,readonly=on,file=/proc/self/fd/21", args)
        self.assertFalse(set(args) & {"-netdev", "-append", "-kernel", "-smbios", "-fw_cfg"})
        with patch.object(d.usb, "command", return_value=args + ["-drive", "file=state"]), \
                self.assertRaises(Failure):
            d.command(21, Path("/tmp/example"))


@unittest.skipUnless(sys.platform == "linux", "Linux journal")
class Sessions(unittest.TestCase):
    def setUp(self):
        files, meter = self.enterContext(meter_guest.open_shared(intelligence=True, volatile=True))
        self.runner = Mock(side_effect=lambda action: guest._task_reading(None, files._pages, None, action))
        service = self.enterContext(task_queue.Service(files._pages, self.runner))
        self.desk = Desk(files=files, meter=meter, intelligence=service)
        self.desk.home_ram = True

    def exercise(self, corrupt=False):
        desk = self.desk
        vm = Mock()
        state = dict(page=1, total=1400, available=1100, cpus=1, tasks=0,
                     core=True, keyboard=True, status="ready")
        replies = []

        def qmp(name, **args):
            if name == "quit":
                return
            if name == "query-block":
                return [dict(device="usb", inserted=dict(ro=True))]
            if name == "query-blockstats":
                return [dict(device="usb", stats=dict(rd_bytes=4096, wr_bytes=0))]
            self.assertEqual(name, "send-key")
            key = args["keys"][0]["data"]
            if not desk.handle("space" if key == "spc" else key):
                self.assertEqual(key, "q")
                replies.append([b"STANDALONE STOP", b"PAOS EXIT standalone 0"])
            elif not desk.active:
                replies.append([b"STANDALONE DESK closed"])
            else:
                view = desk.snapshot([])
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
            view = desk.snapshot([])
            if corrupt and name == "002-composed":
                view["documents"]["text"] = "查应用"
            pixels = d.panel.pixels(state, 800, desk=view)
            return Image.frombytes("RGB", (800, 600), bytes(pixels), "raw", "BGRX")

        vm.qmp.side_effect = qmp
        vm.shot.side_effect = shot
        vm.process.wait.return_value = 0
        with patch.object(d.meter_vm, "_read", side_effect=lambda *_: replies.pop(0)), \
                patch.object(d.time, "sleep"), patch.object(d.core_vm, "_closed"), \
                patch.object(d.usb, "check_power") as power:
            result = d._exercise(vm, 0, BytesIO(), d.usb.trace(READY+b"1\n", True))
            power.assert_called_once()
            vm.process.kill.assert_not_called()
        return result

    def test_composed_task(self):
        result = self.exercise()
        self.runner.assert_called_once_with("files")
        self.assertEqual(result["composition"], "查文件")
        self.assertEqual(result["ai"]["result"], 1)
        self.assertEqual(result["usb_write_bytes"], 0)

    def test_wrong_glyphs(self):
        with self.assertRaisesRegex(Failure, "RAM Home frame mismatch"):
            self.exercise(corrupt=True)
        self.runner.assert_not_called()
