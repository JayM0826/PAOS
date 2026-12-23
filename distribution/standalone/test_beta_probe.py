"""Offline controls for the work folder probe. No emulator or device access.
工作目录探针离线测试，不启动仿真器、不接触设备。
"""
from hashlib import sha256
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from PIL import Image

from distribution.unified.desk import Desk
from distribution.unified.workspace import render
from . import beta_probe as beta, disk, persistent
from .test_run import READY


class Protocol(unittest.TestCase):
    def test_boot_sequence(self):
        self.assertEqual(beta.SAVE, ("f8", "w", "n", *"demo", "f6", *"hello", "spc",
                                     "4", "2", "f6", "esc", "esc"))
        self.assertEqual(beta.OPEN, ("f8", "w", "s", "esc", "esc"))
        for keys, count in ((beta.SAVE, 17), (beta.OPEN, 3)):
            raw = (READY + b"1\n" + b"STANDALONE DESK documents\n" * count
                   + b"STANDALONE DESK home\nSTANDALONE DESK closed\n"
                     b"STANDALONE STOP\nPAOS EXIT standalone 0\n")
            self.assertEqual(len(persistent._trace(raw, keys)), count + 6)
            with self.assertRaises(persistent.run.Failure):
                persistent._trace(raw.replace(b"documents", b"home", 1), keys)

    def test_reject_wrong_counts_or_wrong_folder(self):
        for folder, digits in (("work", 1), (None, 2)):
            doc = dict(mode="stats", names=["demo"], index=0, name="", text="", cursor=0,
                       status="ready", stats=dict(characters=8, words=2, lines=1, digits=digits))
            if folder:
                doc["folder"] = folder
            pixels = render(800, dict(app="documents", documents=doc, local_disk=True), {}, [])
            frame = Image.frombytes("RGB", (800, 600), bytes(pixels), "raw", "BGRX")
            with self.assertRaises(persistent.run.Failure):
                beta._frame(frame, "stats", "ready")


@unittest.skipUnless(sys.platform == "linux" and os.geteuid() != 0, "ordinary Linux user")
class Sessions(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve()

    def editor(self, usb, fd, folder, saving, steps, views, check):
        folder.mkdir()
        desk = Desk(files=disk._Store(fd))
        self.assertEqual(sorted(views), [2, 16, 17] if saving else [2, 3])
        for index, key in enumerate(steps, 1):
            self.assertTrue(desk.handle("space" if key == "spc" else key))
            if index in views:
                snapshot = dict(desk.snapshot([]), local_disk=True)
                pixels = render(800, snapshot, dict(local_disk=True, ram_only=False), [])
                frame = Image.frombytes("RGB", (800, 600), bytes(pixels), "raw", "BGRX")
                check(frame, *views[index])
        self.assertFalse(desk.active)
        return dict(keys_sent=len(steps)+1, frames_checked=len(views))

    def test_real_editor_store_and_statistics(self):
        with patch.object(persistent, "_boot", side_effect=self.editor):
            initial, results = beta._sessions(99, self.root)
        self.assertEqual(initial, sha256(disk.seed()).hexdigest())
        self.assertEqual([r["keys_sent"] for r in results], [20, 6])
        self.assertEqual([r["frames_checked"] for r in results], [3, 2])
        raw = (self.root / "local.img").read_bytes()
        self.assertEqual(raw, disk.encode({}, work={"demo": "hello 42"}))
        self.assertEqual([r["disk_sha256"] for r in results], [sha256(raw).hexdigest()] * 2)
        with self.assertRaises(disk.DiskError):
            disk.decode(raw)

    def test_wrong_location_stops_before_next_boot(self):
        def misplaced(usb, fd, folder, saving):
            os.pwrite(fd, disk.encode({"demo": "hello 42"}), 0)
            return {}

        with patch.object(beta, "exercise", side_effect=misplaced) as launch:
            with self.assertRaises(persistent.run.Failure):
                beta._sessions(99, self.root)
            launch.assert_called_once()
        self.assertFalse((self.root / "open").exists())
        self.assertTrue((self.root / "local.img").exists())

    def test_changed_disk_on_reopen(self):
        def changed(usb, fd, folder, saving):
            folder.mkdir()
            os.pwrite(fd, disk.encode({}, work={"demo": "hello 42" if saving else "hello 43"}), 0)
            return {}

        with patch.object(beta, "exercise", side_effect=changed), self.assertRaises(persistent.run.Failure):
            beta._sessions(99, self.root)
        self.assertTrue((self.root / "save/io.json").exists())
        self.assertFalse((self.root / "open/io.json").exists())
