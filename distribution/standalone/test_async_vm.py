"""Controlled asynchronous progress and receipt checks.
可控的异步进度与回执核验。
"""
import io
import json
import socket
import sys
import unittest
from unittest.mock import Mock, patch

from distribution.constellation.machines import Failure
from distribution.inference.provider import Reply
from distribution.unified import async_task, recovery_guest, shared_store
from . import async_lab, async_vm as a, shared_vm
from .test_doc_vm import DesktopProbe


@unittest.skipUnless(sys.platform == "linux", "Linux journal and Unix sockets")
class Sessions(DesktopProbe, unittest.TestCase):
    def setUp(self):
        super().setUp()
        self.runner.return_value = 1400
        self.process = Mock()
        self.process.poll.side_effect = [None, Reply("system", 48, 1)]
        self.tls, self.control = self.root / "tls", self.root / "control"
        for endpoint in (self.tls, self.control):
            listener = self.enterContext(socket.socket(socket.AF_UNIX))
            listener.bind(str(endpoint))

    def boot(self, usb, fd, folder, phase, value, raw, pin, *, machine, exercise):
        args = machine(usb, fd, folder)
        self.assertEqual("guestfwd" in " ".join(args), phase == "queue")
        self.assertIn("type=1,serial=PAOS-AI-280", args)
        self.assertIn("virtio-blk-pci,drive=local,serial=paos-ai-280", args)
        pages = shared_store.Pages(fd, raw, pin, self.fail, intelligence=True, extended=True)
        with async_task.Service(pages, self.runner, self.process) as service:
            return self.desktop(pages, service, phase, value, exercise)

    def probe(self):
        with patch.object(shared_vm, "_boot", side_effect=self.boot), \
                patch.object(shared_vm, "_image", return_value=9):
            return a.run(None, "a"*64, self.root / "run", recovery_guest._METER,
                         recovery_guest._PIN, self.tls, self.control)

    def test_navigation_during_pending_then_restore(self):
        report = self.probe()
        first, restored = report["boots"]
        self.assertEqual([item["status"] for item in first["ai"]],
                         ["absent"]*3 + ["approved"] + ["pending"]*3 + ["classified", "done"])
        self.assertEqual(first["frames_checked"], 9)
        self.assertEqual(first["disk_sha256"], restored["disk_sha256"])
        self.assertEqual(restored["ai"][-1], dict(status="done", denied=True, result=1400,
                                                   input_tokens=48, output_tokens=1))
        self.assertEqual(json.loads((self.root / "run/report.json").read_bytes()), report)
        self.assertEqual(report["schema"], "paos.standalone.async_vm.v1")
        self.runner.assert_called_once_with("total")
        self.process.start.assert_called_once_with()
        self.assertEqual(self.process.poll.call_count, 2)

    def test_wrong_metric(self):
        self.runner.return_value = 1200
        with self.assertRaisesRegex(Failure, "wrong memory measurement"):
            self.probe()
        self.assertFalse((self.root / "run/report.json").exists())

    def test_timeout_is_not_resubmission(self):
        self.process.poll.side_effect = None
        self.process.poll.return_value = None
        with patch.object(a, "MAX_POLLS", 2), self.assertRaisesRegex(Failure, "poll limit"):
            self.probe()
        self.process.start.assert_called_once_with()
        self.process.cancel.assert_called_once_with()
        self.runner.assert_not_called()

    def test_no_live_cli(self):
        with patch.object(sys, "stderr", io.StringIO()):
            self.assertEqual(async_lab.main(["image", "run", "--app", "sample", "--pin", "p",
                                             "--sha256", "sha", "--live"]), 1)
