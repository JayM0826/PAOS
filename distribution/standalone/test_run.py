"""Negative controls for USB evidence. / USB 启动证据反例。"""
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock

from . import run


HANDOFF = (b'BdsDxe: starting Boot00AF "UEFI QEMU USB" from '
           b'PciRoot(0x0)/Pci(0x2,0x0)/USB(0x1,0x0)\r\n')
READY = HANDOFF + b"PAOS INIT standalone\r\nSTANDALONE READY 1400 1100 1 "
SESSION = (READY + b"1\r\nSTANDALONE PAGE 2\r\nSTANDALONE DONE 1 1024\r\n"
           b"STANDALONE PAGE 1\r\nSTANDALONE DONE 2 1020\r\n"
           b"STANDALONE STOP\r\nPAOS EXIT standalone 0\r\n")


class Boot(unittest.TestCase):
    def test_mode(self):
        tag = b"set paos_mode=PAOS_STANDALONE\n"
        run.check_mode(tag * 2)
        for data in (b"", tag, tag * 3, tag * 2 + b"PAOS_LAB", tag * 2 + b"PAOS_BENCH_CANDIDATE"):
            with self.subTest(data=data), self.assertRaises(run.Failure):
                run.check_mode(data)

    def test_unified_full_only(self):
        full = b"set paos_mode=PAOS_UNIFIED\n"
        edge = b"set paos_mode=PAOS_UNIFIED_EDGE\n"
        standalone = b"set paos_mode=PAOS_STANDALONE\n"
        run.check_mode(full * 2, unified=True)
        for bad in (edge * 2, standalone * 2, full * 2 + standalone, full * 2 + edge):
            with self.assertRaises(run.Failure):
                run.check_mode(bad, unified=True)
        with self.assertRaises(run.Failure):
            run.check_mode(full * 2)

    def test_command(self):
        for keyboard in (True, False):
            args = run.command(5, Path("/tmp/scratch"), keyboard)
            self.assertEqual("usb-kbd,bus=xhci.0,id=keyboard" in args, keyboard)
            self.assertIn("if=none,id=usb,format=raw,readonly=on,file=/proc/self/fd/5", args)
            self.assertEqual(args[args.index("-nic") + 1], "none")
            self.assertEqual(args.count("-drive"), 3)
            for option in ("-fw_cfg", "-append", "-kernel", "-initrd", "-netdev", "-hda"):
                self.assertNotIn(option, args)

    def test_sequence(self):
        self.assertEqual(len(run.trace(SESSION, True)), 8)
        self.assertEqual(len(run.trace(READY + b"0\r\n", False)), 2)
        for bad in (SESSION.replace(b"starting", b"loading"), HANDOFF + SESSION,
                    HANDOFF.replace(b"/USB", b"/SATA") + SESSION,
                    b"Kernel panic\n" + SESSION, b"Traceback\n" + SESSION,
                    SESSION.replace(b"PAOS INIT", b"unexpected\nPAOS INIT"),
                    SESSION.replace(b"/USB", b"/SATA"), SESSION.replace(b"1100", b"1401"),
                    SESSION.replace(b"1400", b"1537"), SESSION.replace(b"DONE 2", b"DONE 1"),
                    SESSION.replace(b"1020", b"1500"), SESSION.replace(b"PAGE 2", b"PAGE 1"),
                    SESSION.replace(b"standalone 0", b"standalone 1"), SESSION + b"x",
                    SESSION.replace(b"INIT standalone", b"INIT resident"), b"PAOS\n" + SESSION,
                    SESSION.replace(b"STOP", b"STOP\nextra")):
            with self.subTest(data=bad), self.assertRaises(run.Failure):
                run.trace(bad, True)
        for bad in (READY + b"1\n", READY + b"0\nSTANDALONE PAGE 2\n"):
            with self.assertRaises(run.Failure):
                run.trace(bad, False)

    def test_workspace_sequence(self):
        meter = b'PAOS_METER {"denied": false, "generation": 0, "result": null, "status": "absent"}\r\n'
        desk = (b"STANDALONE DESK documents\r\n" * 9 + meter + b"STANDALONE DESK apps\r\n"
                b"STANDALONE DESK home\r\nSTANDALONE DESK closed\r\n")
        session = SESSION.replace(b"STANDALONE PAGE 2", desk + b"STANDALONE PAGE 2")
        self.assertEqual([key for key, _ in run.WORKSPACE],
                         ["f8", "n", *"demo", "f6", "q", "f6", "f9", "esc", "esc"])
        self.assertEqual(len(run.trace(session, True, workspace=True)), 21)
        self.assertEqual(len(run.trace(READY + b"0\n", False, workspace=True)), 2)
        with self.assertRaises(run.Failure):
            run.trace(session, True)
        with self.assertRaisesRegex(run.Failure, "requires --unified"):
            run.verify(None, None, None, workspace=True)
        for bad in (SESSION, session.replace(meter, b""), session.replace(meter, meter * 2),
                    session.replace(b'"generation": 0', b'"generation": 1'),
                    session.replace(b"DESK apps", b"DESK home"),
                    session.replace(b"DESK closed", b"STOP"),
                    session.replace(b"DESK documents", b"DONE 1 10", 1),
                    session.replace(b"DONE 2", b"DONE 1"), session + b"extra\n"):
            with self.assertRaises(run.Failure):
                run.trace(bad, True, workspace=True)
        with self.assertRaises(run.Failure):
            run.trace(READY + b"0\n" + desk, False, workspace=True)

    @unittest.skipUnless(sys.platform == "linux", "Linux RAM journal")
    def test_workspace_pixels(self):
        from PIL import Image
        from distribution.unified import meter_guest, task_queue
        from distribution.unified.desk import Desk
        from distribution.unified.workspace import render

        files, meter = self.enterContext(meter_guest.open_shared(intelligence=True, volatile=True))
        service = self.enterContext(task_queue.Service(files._pages, Mock()))
        desk = Desk(files=files, meter=meter, intelligence=service)
        desk.home_ram = True
        for index, (key, app) in enumerate(run.WORKSPACE[:-1], 1):
            self.assertTrue(desk.handle(key))
            snapshot = desk.snapshot([])
            self.assertEqual(snapshot["app"], app)
            pixels = render(800, snapshot, {"ram_only": True}, [])
            frame = Image.frombytes("RGB", (800, 600), bytes(pixels), "raw", "BGRX")
            run.check_workspace(frame, index)
            if index == 8:
                self.assertEqual(snapshot["documents"]["text"], "q")
                with self.assertRaises(run.Failure):
                    run.check_workspace(frame, 7)

    def test_io(self):
        vm = Mock()
        for ro, read, written in ((True, 1, 0), (False, 1, 0), (True, 0, 0), (True, 1, 1)):
            vm.qmp.side_effect = [[dict(device="usb", inserted=dict(ro=ro))],
                                  [dict(device="usb", stats=dict(rd_bytes=read, wr_bytes=written))]]
            if ro and read and not written:
                self.assertEqual(run.check_usb(vm)["rd_bytes"], read)
            else:
                with self.assertRaises(run.Failure):
                    run.check_usb(vm)

    def test_shutdown(self):
        vm = Mock()
        vm.qmp.return_value = dict(status="shutdown", running=False)
        vm.events = [dict(event="SHUTDOWN", data=dict(guest=True, reason="guest-shutdown"))]
        run.check_power(vm, 0)
        vm.events[0]["data"]["guest"] = False
        with self.assertRaises(run.Failure):
            run.check_power(vm, 0)
