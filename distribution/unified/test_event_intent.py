"""Local counts never start a classifier. / 本地计数不会启动分类进程。"""
import os
import sys
from tempfile import TemporaryFile
import unittest
from unittest.mock import Mock

from . import async_task, doc_task, journal, recovery_guest, shared_store


class LocalIntent(unittest.TestCase):
    def test_exact_phrases_only_in_event_mode(self):
        for action, phrases in (("files", ("count files", "how many files do i have")),
                                ("apps", ("count apps", "how many apps are installed")),
                                ("cpus", ("show cpu count", "how many cpus do i have"))):
            for phrase in phrases:
                self.assertEqual(doc_task.intent(phrase.upper(), events=True), action)
                self.assertIsNone(doc_task.intent(phrase))
                self.assertIsNone(doc_task.intent(phrase, events=1))
                self.assertIsNone(doc_task.intent(phrase + " and send", events=True))


@unittest.skipUnless(sys.platform == "linux", "Linux journal / Linux 日志")
class LocalService(unittest.TestCase):
    def pages(self, events=True):
        return shared_store.Pages(self.fd, recovery_guest._METER, recovery_guest._PIN, Mock(),
                                  intelligence=True, extended=True, events=events)

    def service(self):
        return async_task.Service(self.pages(), self.runner, self.process, events=True)

    def setup_task(self, text="count files"):
        self.fd = self.enterContext(TemporaryFile()).fileno()
        os.pwrite(self.fd, journal.blank(), 0)
        self.process = Mock()
        self.runner = Mock(return_value=1)
        self.pages().commit("root", {"demo": text})

    def test_approve_execute_resume(self):
        for text, action in (("count files", "files"), ("count apps", "apps"), ("show cpu count", "cpus")):
            self.setup_task(text)
            with self.service() as service:
                self.assertFalse(service.handle("r"))
                self.assertFalse(service.handle("b"))
                self.assertTrue(service.handle("g"))
                self.assertFalse(doc_task.dispatch(self.pages(), self.process.start))
                self.assertTrue(service.handle("r"))
                self.assertEqual(service.snapshot(), dict(status="done", input_tokens=0,
                                                          output_tokens=0, result=1, denied=False))
            with self.assertRaises(ValueError):
                self.pages(events=False)
            with self.service() as service:
                self.assertFalse(service.handle("r"))
                self.assertEqual(service.snapshot()["result"], 1)
            self.runner.assert_called_once_with(action)
            self.assertFalse(self.process.mock_calls)

    def test_no_replay_after_revocation_or_failed_execution(self):
        for revoke in (True, False):
            self.setup_task()
            self.runner.side_effect = OSError
            with self.service() as service:
                self.assertTrue(service.handle("g"))
                self.assertIs(service.handle("x" if revoke else "r"), revoke)
            with self.service() as service:
                self.assertEqual(service.snapshot()["status"], "revoked" if revoke else "executing")
                for key in "grpx":
                    self.assertFalse(service.handle(key))
            self.assertFalse(self.process.mock_calls)
            self.assertEqual(self.runner.call_count, 0 if revoke else 1)

    def test_reject_forged_local_receipts(self):
        self.setup_task()
        with self.service() as service:
            self.assertTrue(service.handle("g"))
            self.assertTrue(service.handle("r"))
        snapshot = self.pages()._verified()
        for change in (dict(calls=1), dict(calls=False), dict(model=doc_task.MODEL), dict(max_output=32),
                       dict(input_tokens=1), dict(output_tokens=1), dict(label="system"),
                       dict(action="available"), dict(result=0), dict(result=True), dict(result=17),
                       dict(status="queued", generation=2, result=None)):
            with self.subTest(change=change), self.assertRaises(ValueError):
                doc_task.validate(dict(snapshot["ai"], **change), snapshot, extended=True, events=True)
