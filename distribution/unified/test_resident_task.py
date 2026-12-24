"""Resident service with an isolated classifier. / 常驻服务与隔离分类器。"""
import os
import sys
from tempfile import TemporaryFile
from threading import current_thread
import unittest
from unittest.mock import Mock

from ..inference.provider import Reply
from . import doc_task, journal, recovery_guest, resident_task, shared_store


@unittest.skipUnless(sys.platform == "linux", "Linux journal / Linux 日志")
class ResidentTests(unittest.TestCase):
    def setUp(self):
        self.fd = self.enterContext(TemporaryFile()).fileno()
        os.pwrite(self.fd, journal.blank(), 0)
        self.runner = Mock(return_value=502)
        self.query = Mock(return_value=Reply("system", 60, 1))
        self.pages = self.pages_on_disk()
        self.pages.commit("root", {"demo": "show memory"})

    def pages_on_disk(self):
        return shared_store.Pages(self.fd, recovery_guest._METER, recovery_guest._PIN,
                                  self.runner, intelligence=True)

    def service(self):
        return resident_task.Service(self.pages, self.runner, self.query)

    def test_same_worker_two_actions_one_boot_and_restore(self):
        threads = []

        def classify(text):
            threads.append(current_thread())
            self.assertEqual(self.pages_on_disk()._current()["ai"]["status"], "uncertain")
            return Reply("system", 60, 1)

        def measure():
            threads.append(current_thread())
            self.assertEqual(self.pages_on_disk()._current()["ai"]["status"], "executing")
            return 502

        self.query.side_effect = classify
        self.runner.side_effect = measure
        service = self.service()
        with self.assertRaises(ValueError):
            service.handle("g")
        with service:
            self.assertTrue(service.resident)
            self.assertFalse(service.handle("r"))
            self.assertFalse(service.handle("b"))
            self.assertTrue(service.handle("g"))
            self.query.assert_not_called()
            self.assertTrue(service.handle("r"))
            self.assertEqual(service.snapshot()["status"], "classified")
            self.runner.assert_not_called()
            self.assertTrue(service.handle("r"))
            self.assertEqual(service.snapshot()["result"], 502)
            self.assertEqual(threads, [service._thread, service._thread])
            self.assertTrue(service._thread.is_alive())
        self.assertFalse(service._thread.is_alive())
        with self.assertRaises(ValueError):
            service.snapshot()
        with self.assertRaises(ValueError):
            service.handle("r")
        self.pages = self.pages_on_disk()
        with self.service() as restored:
            self.assertEqual(restored.snapshot(), dict(status="done", result=502, denied=False,
                                                       input_tokens=60, output_tokens=1))
            self.assertFalse(restored.handle("r"))
        self.query.assert_called_once_with("show memory")
        self.runner.assert_called_once_with()

    def test_recovered_queue_requires_revocation(self):
        old = doc_task.Service(self.pages, self.runner)
        old.handle("g")
        old.handle("r")
        self.pages = self.pages_on_disk()
        with self.service() as service:
            self.assertFalse(service.handle("r"))
            self.assertEqual(service.snapshot()["status"], "queued")
            self.assertTrue(service.handle("x"))
            self.assertFalse(service.handle("g"))
        self.query.assert_not_called()
        self.runner.assert_not_called()

    def test_revocation_after_classification(self):
        with self.service() as service:
            service.handle("g")
            service.handle("r")
            self.assertTrue(service.handle("x"))
            self.assertFalse(service.handle("r"))
        self.query.assert_called_once_with("show memory")
        self.runner.assert_not_called()

    def test_lost_reply_never_retried(self):
        self.query.side_effect = TimeoutError("synthetic")
        with self.service() as service:
            service.handle("g")
            self.assertFalse(service.handle("r"))
            self.assertEqual(service.snapshot()["status"], "uncertain")
        self.pages = self.pages_on_disk()
        with self.service() as restored:
            self.assertFalse(restored.handle("r"))
        self.query.assert_called_once_with("show memory")
        self.runner.assert_not_called()

    def test_stale_journal_stops_worker(self):
        with self.service() as service:
            self.pages_on_disk().commit("work", {"other": "changed"})
            with self.assertRaisesRegex(ValueError, "^document service stopped$"):
                service.handle("g")
            with self.assertRaises(ValueError):
                service.handle("r")
        self.assertFalse(service._thread.is_alive())
        self.query.assert_not_called()
