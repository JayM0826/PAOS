"""Host probe controls only. No QEMU or hardware. / 宿主探针单测，不启动仿真或实机。"""
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from . import persistent as p
from .test_run import READY


class Probe(unittest.TestCase):
    def test_only_two_guest_media(self):
        args = p.command(21, 22, Path("/tmp/example"))
        self.assertEqual(args[args.index("-nic") + 1], "none")
        self.assertEqual(args.count("-drive"), 4)  # OVMF pair, USB and state / 固件双盘、USB 与状态
        self.assertIn("if=none,id=usb,format=raw,readonly=on,file=/proc/self/fd/21", args)
        self.assertIn("if=none,id=local,format=raw,file=/proc/self/fd/22", args)
        self.assertIn("virtio-blk-pci,drive=local,serial=paos-local-141", args)
        self.assertFalse(set(args) & {"-fw_cfg", "-netdev", "-append", "-kernel"})

    def test_exact_serial(self):
        for steps, count in ((p.SAVE, 9), (p.OPEN, 2)):
            raw = (READY + b"1\r\n" + b"STANDALONE DESK documents\r\n" * count
                   + b"STANDALONE DESK home\r\nSTANDALONE DESK closed\r\n"
                     b"STANDALONE STOP\r\nPAOS EXIT standalone 0\r\n")
            self.assertEqual(len(p._trace(raw, steps)), count + 6)
            for bad in (raw.replace(b"/USB", b"/SATA"), raw.replace(b"documents", b"apps"),
                        raw.replace(b"home", b"closed"), raw.replace(b"standalone 0", b"standalone 1"),
                        raw.replace(b"DESK home", b"DONE 1 200"), raw + b"extra\n"):
                with self.assertRaises(p.run.Failure):
                    p._trace(bad, steps)

    def test_disk_io(self):
        for saving, written, ro, valid in ((True, 512, False, True), (False, 0, False, True),
                                           (True, 0, False, False), (False, 512, False, False),
                                           (True, 512, True, False), (True, -1, False, False)):
            vm = Mock()
            vm.qmp.side_effect = [
                [dict(device="usb", inserted=dict(ro=True))],
                [dict(device="usb", stats=dict(rd_bytes=10, wr_bytes=0))],
                [dict(device="local", inserted=dict(ro=ro, drv="raw"))],
                [dict(device="local", stats=dict(rd_bytes=512, wr_bytes=written))]]
            if valid:
                self.assertEqual(p._io(vm, saving)["disk_write_bytes"], written)
            else:
                with self.assertRaises(p.run.Failure):
                    p._io(vm, saving)

    def test_real_editor_matches_fixed_frames(self):
        from PIL import Image
        from distribution.unified.desk import Desk

        files = {}
        store = Mock()
        store.load.side_effect = files.copy
        store.save.side_effect = files.__setitem__
        for steps in (p.SAVE, p.OPEN):
            desk = Desk(files=store)
            for i, key in enumerate(steps, 1):
                self.assertTrue(desk.handle(key))
                if (steps == p.SAVE and i not in (8, 9)) or (steps == p.OPEN and i > 2):
                    continue
                view = dict(desk.snapshot([]), local_disk=True)
                pixels = p.render(800, view, {"ram_only": False, "local_disk": True}, [])
                frame = Image.frombytes("RGB", (800, 600), bytes(pixels), "raw", "BGRX")
                expected = {8: ("edit", "dirty", "q"), 9: ("list", "saved"),
                            1: ("list", "ready"), 2: ("edit", "ready", "q")}
                p._frame(frame, *expected[i])
                with self.assertRaises(p.run.Failure):
                    p._frame(frame, "edit", "ready", "wrong")
        self.assertEqual(files, {"demo": "q"})


@unittest.skipUnless(sys.platform == "linux" and os.geteuid() != 0, "ordinary Linux user")
class Sessions(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.path = self.root / "local.img"

    def boot(self, usb, fd, folder, saving):
        folder.mkdir()
        if saving:
            self.assertEqual(os.pread(fd, p.disk.SIZE, 0), p.disk.seed())
            os.pwrite(fd, p.disk.encode({"demo": "q"}), 0)
        return {}

    def test_same_file_both_boots_and_no_overwrite(self):
        with patch.object(p, "exercise", side_effect=self.boot) as start:
            initial, results = p._sessions(99, self.root)
            self.assertEqual(start.call_count, 2)
            self.assertNotEqual(initial, results[0]["disk_sha256"])
            self.assertEqual(results[0]["disk_sha256"], results[1]["disk_sha256"])
            self.assertEqual(json.loads((self.root / "open/io.json").read_bytes()), results[1])
            with self.assertRaises(FileExistsError):
                p._sessions(99, self.root)
            self.assertEqual(start.call_count, 2)

    def test_failed_reopen_preserves_first_boot(self):
        def stop(usb, fd, folder, saving):
            if not saving:
                raise RuntimeError("interrupted")
            return self.boot(usb, fd, folder, saving)

        with patch.object(p, "exercise", side_effect=stop), self.assertRaisesRegex(RuntimeError, "interrupted"):
            p._sessions(99, self.root)
        self.assertTrue((self.root / "save/io.json").exists())
        self.assertEqual(p.disk.decode(self.path.read_bytes()), {"demo": "q"})
        self.assertFalse((self.root / "report.json").exists())

    def test_wrong_disk_bytes_stop_before_reopen(self):
        with patch.object(p, "exercise", return_value={}) as start, self.assertRaises(p.run.Failure):
            p._sessions(99, self.root)
        start.assert_called_once()
        self.assertEqual(self.path.read_bytes(), p.disk.seed())

    def test_destination_rejected_before_launch(self):
        public = self.root / "public"
        public.mkdir()
        public.chmod(0o755)
        with patch.object(p.run, "snapshot", side_effect=AssertionError("opened image")):
            for dest in (public / "out", self.root / "..", Path("/dev/out")):
                with self.assertRaises((ValueError, RuntimeError)):
                    p.verify(self.root / "unused", "0" * 64, dest)

    def test_disk_failure_diagnostics_hide_inputs(self):
        evidence = self.root / "new"
        source = self.root / "fake"
        source.write_bytes(b"set paos_mode=PAOS_UNIFIED\n" * 2)
        with source.open("rb") as stream, patch.object(p.run, "snapshot", return_value=stream.fileno()), \
                patch.object(p.run.disk, "verify_gpt"), patch.object(p, "exercise", side_effect=OSError("private")):
            with self.assertRaises(OSError):
                p.verify(source, "0" * 64, evidence)
        self.assertEqual(json.loads((evidence / "failure.json").read_bytes()),
                         dict(phase="save", error="OSError", automatic_retry=False))
        self.assertTrue((evidence / "local.img").exists())
        self.assertFalse((evidence / "report.json").exists())
