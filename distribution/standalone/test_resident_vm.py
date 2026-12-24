"""Offline controls for the in-guest task and recovery.
来宾内任务与恢复的离线对照。
"""
import json
from pathlib import Path
import socket
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from distribution.constellation.machines import Failure
from distribution.inference.provider import Reply
from distribution.unified import recovery_guest, resident_task, shared_store
from . import resident_vm as r
from .test_doc_vm import DesktopProbe


@unittest.skipUnless(sys.platform == "linux", "Linux journal and Unix sockets")
class Sessions(DesktopProbe, unittest.TestCase):
    def setUp(self):
        super().setUp()
        self.query = Mock(return_value=Reply("system", 48, 1))
        self.tls, self.control = self.root / "tls", self.root / "control"
        for endpoint in (self.tls, self.control):
            listener = self.enterContext(socket.socket(socket.AF_UNIX))
            listener.bind(str(endpoint))

    def test_network(self):
        args = r.command(11, 12, Path("/tmp/vm"), tls=self.tls, control=self.control)
        self.assertIn("type=1,serial=PAOS-AI-270", args)
        self.assertIn("virtio-blk-pci,drive=local,serial=paos-ai-270", args)
        self.assertIn("virtio-net-pci,netdev=n,mac=52:54:00:08:01:71", args)
        self.assertIn("user,id=n,restrict=on,guestfwd=tcp:10.0.2.100:443-unix:"
                      f"{self.tls},guestfwd=tcp:10.0.2.101:444-unix:{self.control}", args)
        self.assertEqual(args[args.index("-serial")+1], "stdio")
        self.assertNotIn("-nic", args)
        restore = r.command(11, 12, self.root)
        self.assertIn("user,id=n,restrict=on", restore)
        self.assertNotIn("guestfwd", " ".join(restore))
        for options in (dict(tls=self.tls), dict(tls=self.tls, control=self.tls), dict(cut=True)):
            with self.assertRaises(Failure):
                r.command(11, 12, self.root, **options)

    def boot(self, usb, fd, folder, phase, value, raw, pin, *, machine, exercise):
        args = machine(usb, fd, folder)
        self.assertEqual("guestfwd" in " ".join(args), phase == "queue")
        pages = shared_store.Pages(fd, raw, pin, self.fail, intelligence=True)
        with resident_task.Service(pages, self.runner, self.query) as service:
            return self.desktop(pages, service, phase, value, exercise)

    def run_probe(self):
        with patch.object(r.shared_vm, "_boot", side_effect=self.boot), \
                patch.object(r.shared_vm, "_image", return_value=9):
            return r.run(None, "a"*64, self.root / "run", recovery_guest._METER,
                         recovery_guest._PIN, self.tls, self.control)

    def test_same_boot_then_restore(self):
        report = self.run_probe()
        first, restored = report["boots"]
        self.assertEqual([a["status"] for a in first["ai"]],
                         ["absent", "absent", "absent", "approved", "classified", "done"])
        self.assertEqual([a["denied"] for a in first["ai"]], [False, True, True, False, False, False])
        self.assertEqual([first["frames_checked"], restored["frames_checked"]], [6, 2])
        self.assertEqual(first["disk_sha256"], restored["disk_sha256"])
        self.assertEqual(first["ai"][-1], dict(status="done", denied=False, input_tokens=48,
                                                output_tokens=1, result=123))
        self.assertEqual(restored["ai"][-1], dict(first["ai"][-1], denied=True))
        self.assertEqual(json.loads((self.root / "run/report.json").read_bytes()), report)
        with self.assertRaises(FileExistsError):
            self.run_probe()
        self.query.assert_called_once_with("show memory")
        self.runner.assert_called_once_with()

    def test_corruption(self):
        self.corrupt = True
        with self.assertRaisesRegex(Failure, "unexpected AI receipt"):
            self.run_probe()
        self.assertFalse((self.root / "run/report.json").exists())

    def test_no_retry(self):
        self.query.side_effect = ValueError("sensitive")
        with self.assertRaisesRegex(Failure, "invalid usage"):
            self.run_probe()
        record = json.loads((self.root / "run/failure.json").read_bytes())
        self.assertEqual(record, {"automatic_retry": False})
        self.query.assert_called_once()
        self.runner.assert_not_called()
