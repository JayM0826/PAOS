"""Require an unsolicited banner without refresh keys.
无需刷新按键，验证主动通知。
"""
import io
import json
import socket
import sys
import unittest
from unittest.mock import Mock, patch

from distribution.constellation.machines import Failure
from distribution.inference.provider import Reply
from distribution.unified import recovery_guest, task_queue, task_store
from . import count_lab, event_lab, event_vm as a, shared_vm
from .test_doc_vm import DesktopProbe


@unittest.skipUnless(sys.platform == "linux", "Linux journal and Unix sockets")
class Sessions(DesktopProbe, unittest.TestCase):
    def setUp(self):
        super().setUp()
        self.runner.return_value = 1400
        self.process = Mock()
        self.process.poll.return_value = Reply("system", 48, 1)
        self.release = Mock()
        self.bad_notice = self.hide = False
        self.tls, self.control = self.root / "tls", self.root / "control"
        for endpoint in (self.tls, self.control):
            listener = self.enterContext(socket.socket(socket.AF_UNIX))
            listener.bind(str(endpoint))

    def boot(self, usb, fd, folder, phase, value, raw, pin, *, machine, exercise):
        args = machine(usb, fd, folder)
        self.assertEqual("guestfwd" in " ".join(args), phase == "queue")
        self.assertIn("type=1,serial=PAOS-AI-290", args)
        self.assertIn("virtio-blk-pci,drive=local,serial=paos-ai-290", args)
        pages = task_store.Pages(fd, raw, pin, self.fail)
        with task_queue.Service(pages, self.runner, self.process) as service:
            return self.desktop(pages, service, phase, value, exercise)

    def probe(self):
        with patch.object(shared_vm, "_boot", side_effect=self.boot), \
                patch.object(shared_vm, "_image", return_value=9):
            return a.run(None, "a"*64, self.root / "run", recovery_guest._METER,
                         recovery_guest._PIN, self.tls, self.control, release=self.release)

    def notice(self, desk, service, replies):
        self.release.assert_called_once_with()
        self.runner.assert_not_called()
        self.assertNotIn("ai", desk.snapshot([]))
        status = service.collect()
        if not self.hide:
            desk.notify(status)
        if self.bad_notice:
            status = "uncertain"
        replies.append([b"STANDALONE NOTICE " + status.encode(), b"STANDALONE DESK documents"])

    def test_navigation_during_pending_then_restore(self):
        report = self.probe()
        first, restored = report["boots"]
        self.assertEqual([item["status"] for item in first["ai"]],
                         ["absent"]*3 + ["approved"] + ["pending"] + ["classified", "done"])
        self.assertEqual(first["frames_checked"], 8)
        self.assertEqual(first["notices"], ["classified"])
        self.assertEqual(restored["notices"], [])
        self.assertEqual(restored["frames_checked"], 2)
        self.assertNotIn("p", first["keys"])
        self.assertEqual(first["disk_sha256"], restored["disk_sha256"])
        self.assertEqual(restored["ai"][-1], dict(status="done", denied=True, result=1400,
                                                   input_tokens=48, output_tokens=1))
        self.assertEqual(json.loads((self.root / "run/report.json").read_bytes()), report)
        self.assertEqual(report["schema"], "paos.standalone.event_vm.v1")
        self.runner.assert_called_once_with("total")
        self.process.start.assert_called_once_with()
        self.process.poll.assert_called_once_with()

    def test_wrong_history(self):
        self.bad_history = True
        with self.assertRaisesRegex(Failure, "unexpected task history"):
            self.probe()
        self.process.start.assert_not_called()

    def test_local_counts(self):
        def boot(usb, fd, folder, phase, value, raw, pin, *, machine, exercise):
            self.assertNotIn("guestfwd", " ".join(machine(usb, fd, folder)))
            pages = task_store.Pages(fd, raw, pin, self.fail)
            with task_queue.Service(pages, self.runner, self.process) as service:
                return self.desktop(pages, service, phase, value, exercise)

        self.runner.side_effect = {"files": 1, "apps": 5, "cpus": 1}.__getitem__
        with patch.object(shared_vm, "_boot", side_effect=boot), \
                patch.object(shared_vm, "_image", return_value=9), \
                patch.object(count_lab, "os") as account:
            account.geteuid.return_value = 1000
            count_lab.run(None, "a"*64, self.root / "counts")
        self.process.start.assert_not_called()
        self.assertEqual(self.runner.call_count, 3)

    def test_wrong_metric(self):
        self.runner.return_value = 1200
        with self.assertRaisesRegex(Failure, "wrong memory measurement"):
            self.probe()
        self.assertFalse((self.root / "run/report.json").exists())

    def test_wrong_serial_refused(self):
        self.bad_notice = True
        with self.assertRaisesRegex(Failure, "missing notification"):
            self.probe()
        self.runner.assert_not_called()

    def test_banner_required_even_after_valid_serial(self):
        self.hide = True
        with self.assertRaisesRegex(Failure, "frame mismatch"):
            self.probe()
        self.runner.assert_not_called()

    def test_no_live_cli(self):
        with patch.object(sys, "stderr", io.StringIO()):
            self.assertEqual(event_lab.main(["image", "run", "--app", "sample", "--pin", "p",
                                             "--sha256", "sha", "--live"]), 1)
