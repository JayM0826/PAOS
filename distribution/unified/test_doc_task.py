"""Local document controls and bounded replies. / 本地文档控制及有界响应。"""
import os
import sys
from tempfile import TemporaryFile
import unittest
from unittest.mock import Mock

from ..inference.provider import Reply
from . import doc_task, journal, recovery_guest, shared_store


@unittest.skipUnless(sys.platform == "linux", "Linux journal / Linux 日志")
class TaskTests(unittest.TestCase):
    def setUp(self):
        self.fd = self.enterContext(TemporaryFile()).fileno()
        self.runner = Mock(return_value=0)
        self.query = Mock(return_value=Reply("system", 4096, 32))
        self.reset()

    def reset(self):
        os.pwrite(self.fd, journal.blank(), 0)
        self.reopen()

    def reopen(self):
        self.pages = shared_store.Pages(self.fd, recovery_guest._METER, recovery_guest._PIN,
                                       self.runner, intelligence=True)
        self.service = doc_task.Service(self.pages, self.runner)

    def queue(self):
        self.pages.commit("root", {"demo": "show memory"})
        self.assertTrue(self.service.handle("g"))
        self.assertTrue(self.service.handle("r"))

    def test_one_shot_across_reboots(self):
        self.queue()
        self.pages.commit("work", {"demo": "private"})
        self.assertTrue(self.pages.meter.handle("i"))
        self.reopen()
        self.assertTrue(doc_task.dispatch(self.pages, self.query))
        self.query.assert_called_once_with("show memory")
        self.reopen()
        self.assertFalse(doc_task.dispatch(self.pages, self.query))
        self.assertTrue(self.service.handle("r"))
        self.runner.assert_called_once_with()
        self.reopen()
        self.assertEqual(self.service.snapshot(), dict(status="done", denied=False, result=0,
                                                      input_tokens=4096, output_tokens=32))
        self.assertEqual(self.pages.load("work"), {"demo": "private"})
        self.assertEqual(self.pages.meter.snapshot()["status"], "installed")
        for key in "rxgb":
            self.assertFalse(self.service.handle(key))
        self.assertEqual(journal.read(self.fd)[0], 9)
        self.assertEqual((self.query.call_count, self.runner.call_count), (1, 1))

    def test_scope_and_budget(self):
        self.pages.commit("work", {"demo": "show memory"})
        for files in ({}, {"demo": "show memory "}, {"a": "show memory"}):
            self.pages.commit("root", files)
            self.assertFalse(self.service.handle("g"))
        self.pages.commit("root", {"demo": "show memory"})
        before = journal.read(self.fd)
        for key in ("b", "r", "x", "G", ["g"]):
            self.assertFalse(self.service.handle(key))
            self.assertTrue(self.service.snapshot()["denied"])
            self.assertFalse(doc_task.dispatch(self.pages, self.query))
        self.assertEqual(before, journal.read(self.fd))
        self.query.assert_not_called()
        self.runner.assert_not_called()

    def test_revocation_preserves_usage(self):
        for step in (1, 2, 4):
            self.reset()
            self.pages.commit("root", {"demo": "show memory"})
            self.assertTrue(self.service.handle("g"))
            if step >= 2:
                self.assertTrue(self.service.handle("r"))
            if step == 4:
                self.assertTrue(doc_task.dispatch(self.pages, self.query))
            self.assertTrue(self.service.handle("x"))
            self.reopen()
            self.assertEqual(self.service.snapshot()["status"], "revoked")
            self.assertEqual(self.service.snapshot()["output_tokens"], 32 if step == 4 else 0)
            self.assertFalse(doc_task.dispatch(self.pages, self.query))
            for key in "grx":
                self.assertFalse(self.service.handle(key))
        self.query.assert_called_once()
        self.runner.assert_not_called()

    def test_unusable_reply_never_executes_or_retries(self):
        for reply in (Reply("unknown", 1, 1), Reply("service", 1, 1), Reply("task", 1, 1),
                      Reply("system", 1, 33), Reply("system", 4097, 1), "system", None):
            self.reset()
            self.queue()
            query = Mock(return_value=reply)
            self.assertFalse(doc_task.dispatch(self.pages, query))
            self.reopen()
            self.assertEqual(self.service.snapshot()["status"], "uncertain")
            self.assertFalse(doc_task.dispatch(self.pages, query))
            query.assert_called_once()
            for key in "grx":
                self.assertFalse(self.service.handle(key))
        self.runner.assert_not_called()

    def test_invalid_measurement_cannot_be_replayed(self):
        for invalid in (False, -1, 1537, None):
            self.reset()
            self.queue()
            self.assertTrue(doc_task.dispatch(self.pages, self.query))
            self.runner.return_value = invalid
            self.assertFalse(self.service.handle("r"))
            self.reopen()
            self.assertEqual(self.service.snapshot()["status"], "executing")
            self.assertFalse(self.service.handle("r"))
        self.assertEqual(self.runner.call_count, 4)


class BindingTests(unittest.TestCase):
    def test_recovery_constraints(self):
        from hashlib import sha256

        snapshot = dict(identity="a" * 64, generation=7, root={"demo": "show memory"})
        receipt = dict(identity=snapshot["identity"], document=sha256(b"show memory").hexdigest(),
                       model="Qwen3.7-Plus", calls=1, max_output=32, status="done", generation=6,
                       label="system", input_tokens=1, output_tokens=1, result=1536)
        doc_task.validate(receipt, snapshot)
        for change in (dict(identity="b" * 64), dict(document="0" * 64), dict(model="other"),
                       dict(calls=True), dict(calls=0), dict(calls=2), dict(max_output=33),
                       dict(status="executing"), dict(generation=5), dict(label="task"),
                       dict(input_tokens=True), dict(output_tokens=0), dict(output_tokens=33),
                       dict(result=False), dict(result=1537), dict(extra=0)):
            with self.subTest(change=change), self.assertRaises(ValueError):
                doc_task.validate(dict(receipt, **change), snapshot)
        for change in (dict(generation=5), dict(root={"demo": "other"}), dict(root={})):
            with self.subTest(change=change), self.assertRaises(ValueError):
                doc_task.validate(receipt, dict(snapshot, **change))
