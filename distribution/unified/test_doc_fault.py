"""Exercise durable intent before each effect on a disposable journal.
在临时日志中验证两项操作均先持久化意图，再产生效果。
"""
import os
import sys
from tempfile import TemporaryFile
import unittest
from unittest.mock import Mock

from distribution.inference import provider
from . import doc_task, journal, recovery_guest, shared_store


@unittest.skipUnless(sys.platform == "linux", "Linux journal / Linux 日志")
class DocumentFaults(unittest.TestCase):
    def reopen(self, **options):
        return shared_store.Pages(self.fd, recovery_guest._METER, recovery_guest._PIN,
                                  self.meter, intelligence=True, **options)

    def service(self, pages):
        return doc_task.Service(pages, self.core)

    def seed(self, effect):
        self.fd = self.enterContext(TemporaryFile()).fileno()
        self.assertEqual(os.pwrite(self.fd, journal.blank(), 0), journal.SIZE)
        self.meter = Mock()
        self.core = Mock(return_value=316)
        self.query = Mock(return_value=provider.Reply("system", 64, 2))
        pages = self.reopen()
        pages.commit("root", {"demo": "show memory"})
        self.identity = pages._verified()["identity"]
        for key in "gr":
            self.assertIs(self.service(pages).handle(key), True)
        if effect == "core":
            self.assertIs(doc_task.dispatch(pages, self.query), True)

    def act(self, pages, effect):
        if effect == "query":
            return doc_task.dispatch(pages, self.query)
        return self.service(pages).handle("r")

    def cut(self, effect, publication, barrier):
        remaining = publication

        def interrupt(stage):
            nonlocal remaining
            if stage == barrier:
                remaining -= 1
                if remaining == 0:
                    raise OSError("publication interrupted")

        before = journal.read(self.fd)
        pages = self.reopen(hook=interrupt)
        view = self.service(pages)
        with self.assertRaisesRegex(OSError, "publication interrupted"):
            self.act(pages, effect)
        after = journal.read(self.fd)
        self.assertEqual(after[0], before[0] + publication - 1 + (barrier == "committed"))
        if after[0] == before[0]:
            self.assertEqual(after, before)
        self.assertRaises(ValueError, view.snapshot)

    def check(self, status, queries, executions):
        pages = self.reopen()
        self.assertEqual(pages._verified()["identity"], self.identity)
        self.assertEqual(pages.load("root"), {"demo": "show memory"})
        receipt = status in ("classified", "executing", "done")
        self.assertEqual(self.service(pages).snapshot(), dict(
            status=status, denied=False, result=316 if status == "done" else None,
            input_tokens=64 if receipt else 0, output_tokens=2 if receipt else 0))
        self.assertEqual(self.query.call_count, queries)
        self.assertEqual(self.core.call_count, executions)
        if queries:
            self.query.assert_called_once_with("show memory")
        if executions:
            self.core.assert_called_once_with()
        self.meter.assert_not_called()

    def test_dispatch_and_execution_boundaries(self):
        for effect, publication, barrier, status, queries, executions in (
            ("query", 1, "prepared", "queued", 0, 0),
            ("query", 1, "committed", "uncertain", 0, 0),
            ("query", 2, "prepared", "uncertain", 1, 0),
            ("query", 2, "committed", "classified", 1, 0),
            ("core", 1, "prepared", "classified", 1, 0),
            ("core", 1, "committed", "executing", 1, 0),
            ("core", 2, "prepared", "executing", 1, 1),
            ("core", 2, "committed", "done", 1, 1),
        ):
            with self.subTest(effect=effect, publication=publication, barrier=barrier):
                self.seed(effect)
                self.cut(effect, publication, barrier)
                self.check(status, queries, executions)
                # Rotate both slots before a deliberate replay attempt.
                # 先轮换两个槽位，再主动尝试重放。
                pages = self.reopen()
                for text in ("first", "second"):
                    pages.commit("work", {"note": text})
                self.check(status, queries, executions)
                before = journal.read(self.fd)
                if publication == 1 and barrier == "prepared":
                    self.assertIs(self.act(self.reopen(), effect), True)
                    self.check("classified" if effect == "query" else "done", 1, int(effect == "core"))
                else:
                    self.assertIs(self.act(self.reopen(), effect), False)
                    self.assertIs(doc_task.dispatch(self.reopen(), self.query), False)
                    self.assertEqual(journal.read(self.fd), before)
                    self.check(status, queries, executions)

    def test_stale_writer_cannot_dispatch_or_execute_again(self):
        for effect in ("query", "core"):
            with self.subTest(effect=effect):
                self.seed(effect)
                stale = self.reopen()
                self.assertIs(self.act(self.reopen(), effect), True)
                before = journal.read(self.fd)
                self.assertRaises(ValueError, self.act, stale, effect)
                self.assertEqual(journal.read(self.fd), before)
                self.check("classified" if effect == "query" else "done", 1, int(effect == "core"))

    def test_revocation_invalidates_open_broker_or_desktop(self):
        for effect in ("query", "core"):
            with self.subTest(effect=effect):
                self.seed(effect)
                stale = self.reopen()
                self.assertIs(self.service(self.reopen()).handle("x"), True)
                before = journal.read(self.fd)
                self.assertRaises(ValueError, self.act, stale, effect)
                self.assertIs(self.act(self.reopen(), effect), False)
                self.assertEqual(self.service(self.reopen()).snapshot()["status"], "revoked")
                self.assertEqual(journal.read(self.fd), before)
                self.assertEqual(self.query.call_count, int(effect == "core"))
                self.core.assert_not_called()
