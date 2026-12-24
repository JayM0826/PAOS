"""Asynchronous approval, cancellation and failure recovery. / 异步授权、取消与故障恢复。"""
import os
import sys
from tempfile import TemporaryFile
import unittest
from unittest.mock import Mock

from ..inference.provider import Reply
from . import async_task, journal, recovery_guest, shared_store


@unittest.skipUnless(sys.platform == "linux", "Linux journal / Linux 日志")
class AsyncTaskTests(unittest.TestCase):
    def pages(self, **options):
        return shared_store.Pages(self.fd, recovery_guest._METER, recovery_guest._PIN,
                                  self.runner, intelligence=True, extended=True, **options)

    def service(self, **options):
        return async_task.Service(self.pages(**options), self.runner, self.process)

    def setUp(self):
        self.fd = self.enterContext(TemporaryFile()).fileno()
        os.pwrite(self.fd, journal.blank(), 0)
        self.runner = Mock(return_value=312)
        self.process = Mock(spec=["start", "poll", "cancel"])
        self.process.poll.return_value = Reply("system", 63, 1)
        self.pages().commit("root", {"demo": "show memory"})

    def start(self, service):
        self.assertTrue(service.handle("g"))
        self.assertTrue(service.handle("r"))
        self.assertEqual(service.snapshot(), dict(status="pending", denied=False, result=None,
                                                  input_tokens=0, output_tokens=0))
        self.assertEqual(self.pages()._current()["ai"]["status"], "uncertain")

    def check_consumed(self):
        before = journal.read(self.fd)
        with self.service() as recovered:
            self.assertEqual(recovered.snapshot()["status"], "uncertain")
            for key in "grp":
                self.assertFalse(recovered.handle(key))
        self.assertEqual(journal.read(self.fd), before)
        self.process.start.assert_called_once_with()
        self.runner.assert_not_called()

    def test_explicit_poll_and_confirmation(self):
        def start():
            self.assertEqual(self.pages()._current()["ai"]["status"], "uncertain")

        self.process.start.side_effect = start
        self.process.poll.side_effect = [None, Reply("system", 63, 1)]
        pages = self.pages()
        with async_task.Service(pages, self.runner, self.process) as service:
            self.start(service)
            self.assertFalse(service.handle("r"))
            self.process.poll.assert_not_called()
            pages.commit("work", {"note": "local"})
            self.assertTrue(service.handle("p"))
            self.assertEqual(service.snapshot()["status"], "pending")
            self.assertFalse(service.snapshot()["denied"])
            self.assertTrue(service.handle("p"))
            self.assertEqual(service.snapshot()["status"], "classified")
            self.runner.assert_not_called()
            self.assertTrue(service.handle("r"))
            self.runner.assert_called_once_with("available")
            self.assertEqual(service.snapshot(), dict(status="done", result=312, denied=False,
                                                      input_tokens=63, output_tokens=1))
            self.assertEqual(pages.load("work"), {"note": "local"})
        self.assertRaises(ValueError, service.handle, "r")
        self.assertRaises(ValueError, service.snapshot)
        self.process.start.assert_called_once_with()

    def test_cancel_late_reply(self):
        with self.service() as service:
            self.start(service)
            self.assertTrue(service.handle("x"))
            self.assertFalse(service.handle("p"))
            self.assertEqual(service.snapshot()["status"], "uncertain")
        self.process.cancel.assert_called_once_with()
        self.process.poll.assert_not_called()
        self.check_consumed()

    def test_shutdown(self):
        with self.service() as service:
            self.start(service)
        self.process.cancel.assert_called_once_with()
        self.check_consumed()

    def test_start_failure(self):
        self.process.start.side_effect = OSError("unavailable")
        with self.service() as service:
            self.assertTrue(service.handle("g"))
            self.assertFalse(service.handle("r"))
        self.check_consumed()

    def test_child_failure(self):
        self.process.poll.side_effect = ValueError("child stopped")
        with self.service() as service:
            self.start(service)
            self.assertFalse(service.handle("p"))
            self.assertTrue(service.snapshot()["denied"])
        self.check_consumed()

    def test_excess_output(self):
        self.process.poll.return_value = Reply("system", 63, 33)
        with self.service() as service:
            self.start(service)
            self.assertFalse(service.handle("p"))
        self.check_consumed()

    def test_stale_writer(self):
        with self.assertRaises(ValueError):
            with self.service() as service:
                self.start(service)
                self.pages().commit("work", {"note": "external"})
                service.handle("p")
        self.process.cancel.assert_called_once_with()
        self.process.poll.assert_not_called()
        self.check_consumed()

    def test_interrupted_publication(self):
        commits = 0

        def interrupt(stage):
            nonlocal commits
            if stage == "committed":
                commits += 1
            if commits == 3:
                raise OSError("interrupted")

        with self.assertRaises(OSError):
            with self.service(hook=interrupt) as service:
                service.handle("g")
                service.handle("r")
        self.process.start.assert_not_called()
        with self.service() as service:
            self.assertFalse(service.handle("r"))
        self.process.start.assert_not_called()
