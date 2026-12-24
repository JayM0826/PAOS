"""Home history, independent dispatch and replay refusal. / 主界面历史、独立派发和拒绝重放。"""
import os
import sys
from tempfile import TemporaryFile
import unittest
from unittest.mock import Mock, call, patch

from ..inference.provider import Reply
from . import journal, recovery_guest, task_queue, task_store


@unittest.skipUnless(sys.platform == "linux", "Linux journal / Linux 日志")
class HomeTasks(unittest.TestCase):
    def setUp(self):
        self.fd = self.enterContext(TemporaryFile()).fileno()
        os.pwrite(self.fd, journal.blank(), 0)
        self.runner = Mock(return_value=2)
        self.process = Mock()
        self.process.poll.return_value = Reply("system", 48, 1)
        self.process.fileno.return_value = 42
        self.pages = self.reopen()
        self.pages.commit("root", {"demo": "count files", "ask": "show memory"})
        self.pages.commit("work", {"demo": "count apps", "ask": "show total memory"})

    def reopen(self):
        return task_store.Pages(self.fd, recovery_guest._METER, recovery_guest._PIN, self.fail)

    def approve(self, q, folder="root", name="demo"):
        self.assertTrue(q.select(folder, name))
        self.assertEqual(q.history()["id"], 0)
        self.assertEqual(q.snapshot()["status"], "absent")
        self.assertFalse(q.handle("r"))
        self.assertFalse(q.handle("b"))
        self.assertTrue(q.handle("g"))
        self.assertTrue(q.locked(folder, name))
        self.assertEqual(q.snapshot()["status"], "approved")
        self.assertFalse(q.handle("g"))

    def test_local_twice_and_reopen(self):
        with task_queue.Service(self.pages, self.runner) as q:
            self.assertFalse(q.handle("h"))
            self.assertFalse(q.handle("g"))
            self.approve(q)
            self.assertFalse(q.handle("n"))
            self.assertTrue(q.handle("r"))
            self.assertEqual(q.history(), dict(id=1, count=1, folder="root", name="demo"))
            self.assertFalse(q.locked("root", "demo"))
            self.assertFalse(q.handle("r"))
            self.assertTrue(q.select("root", "demo"))
            self.assertEqual(q.snapshot()["status"], "done")
            self.assertTrue(q.handle("n"))
            self.assertEqual(q.history(), dict(id=0, count=1, folder="root", name="demo"))
            self.assertTrue(q.handle("g"))
            self.assertTrue(q.handle("r"))
            self.approve(q, "work")
            self.assertTrue(q.handle("r"))
        self.assertEqual(self.runner.call_args_list, [call("files"), call("files"), call("apps")])
        before = journal.read(self.fd)
        with task_queue.Service(self.reopen(), self.runner) as q:
            self.assertEqual(q.history(), dict(id=3, count=3, folder="work", name="demo"))
            self.assertFalse(q.handle("right"))
            self.assertTrue(q.handle("left"))
            self.assertEqual(q.action, "files")
            self.assertEqual(q.history()["id"], 2)
            self.assertFalse(q.handle("r"))
            self.assertTrue(q.handle("right"))
            self.assertTrue(q.select("root", "demo"))
            self.assertEqual(q.history()["id"], 2)
            self.assertTrue(q.handle("h"))
            self.assertEqual(q.history()["id"], 3)
        self.assertEqual(journal.read(self.fd), before)

    def test_parallel_local_and_two_explicit_classifications(self):
        self.process.poll.side_effect = [None, Reply("system", 48, 1), Reply("system", 60, 2)]
        with task_queue.Service(self.pages, self.runner, self.process) as q:
            self.approve(q, name="ask")
            self.assertTrue(q.handle("r"))
            self.assertTrue(q.pending)
            self.assertEqual(q.fileno(), 42)
            self.assertFalse(q.handle("p"))
            self.assertIsNone(q.collect())
            self.assertTrue(q.pending)
            self.approve(q)
            self.assertTrue(q.handle("r"))
            self.assertEqual(q.snapshot()["status"], "done")
            self.approve(q, "work", "ask")
            self.assertFalse(q.handle("r"))
            self.assertTrue(q.pending)
            self.assertEqual(q.collect(), "classified")
            self.assertEqual(q.history()["id"], 3)
            self.assertEqual(q.snapshot()["status"], "approved")
            self.assertTrue(q.handle("r"))
            self.assertTrue(q.select("root", "ask"))
            self.assertEqual(q.snapshot()["input_tokens"], 48)
            self.assertTrue(q.handle("r"))
            self.assertEqual(q.collect(), "classified")
            self.assertEqual(q.snapshot()["status"], "done")
            self.assertTrue(q.handle("h"))
            self.assertEqual(q.snapshot()["input_tokens"], 60)
            self.assertTrue(q.handle("r"))
        self.assertEqual(self.process.start.call_count, 2)
        self.process.close.assert_called_once_with()
        self.assertEqual(self.runner.call_args_list, [call("files"), call("available"), call("total")])

    def test_stale_draft_denied_and_history_survives_removal(self):
        with task_queue.Service(self.pages, self.runner) as q:
            self.assertTrue(q.select("root", "demo"))
            self.pages.commit("root", {"demo": "count apps"})
            self.assertFalse(q.handle("g"))
            self.approve(q)
            self.assertTrue(q.handle("x"))
            self.pages.commit("root", {})
            self.assertFalse(q.handle("n"))
            self.assertTrue(q.handle("h"))
            self.assertEqual(q.snapshot()["status"], "revoked")
            self.assertEqual(q.action, "apps")
            for folder, name in (("root", "demo"), ("bogus", "ask"), (None, True)):
                self.assertFalse(q.select(folder, name))
        self.runner.assert_not_called()

    def test_offline_and_capacity_refusal(self):
        with task_queue.Service(self.pages, self.runner) as q:
            self.assertTrue(q.select("root", "ask"))
            self.assertFalse(q.handle("g"))
            self.approve(q)
            self.assertTrue(q.handle("r"))
            with patch.object(task_store, "MAX_TASKS", 1):
                self.assertFalse(q.handle("n"))
                self.assertTrue(q.select("work", "demo"))
                self.assertFalse(q.handle("g"))
                self.assertTrue(q.handle("h"))
                self.assertEqual(q.snapshot()["result"], 2)

    def test_cancel_then_restart_never_replays(self):
        with task_queue.Service(self.pages, self.runner, self.process) as q:
            self.approve(q, name="ask")
            self.assertTrue(q.handle("r"))
            self.assertTrue(q.handle("x"))
            self.assertFalse(q.pending)
            self.assertRaises(ValueError, q.collect)
        self.process.cancel.assert_called_once_with()
        self.process.poll.assert_not_called()
        before = journal.read(self.fd)
        with task_queue.Service(self.reopen(), self.runner, self.process) as q:
            self.assertEqual(q.snapshot()["status"], "uncertain")
            self.assertTrue(q.select("root", "ask"))
            for key in "ngrx":
                self.assertFalse(q.handle(key))
        self.assertEqual(journal.read(self.fd), before)
        self.process.start.assert_called_once_with()
        self.runner.assert_not_called()

    def test_shutdown_cancels_only_open_attempt(self):
        with task_queue.Service(self.pages, self.runner, self.process) as q:
            self.approve(q, name="ask")
            self.assertTrue(q.handle("r"))
            self.approve(q, "work")
        self.process.cancel.assert_called_once_with()
        self.process.close.assert_called_once_with()
        with task_queue.Service(self.reopen(), self.runner) as q:
            self.assertTrue(q.handle("r"))
            self.assertTrue(q.handle("left"))
            self.assertEqual(q.snapshot()["status"], "uncertain")
            self.assertFalse(q.handle("r"))
        self.runner.assert_called_once_with("apps")

    def test_invalid_reply_never_reaches_core(self):
        self.process.poll.return_value = Reply("system", 4097, 1)
        with task_queue.Service(self.pages, self.runner, self.process) as q:
            self.approve(q, name="ask")
            self.assertTrue(q.handle("r"))
            self.assertEqual(q.collect(), "uncertain")
            self.assertFalse(q.pending)
            self.assertTrue(q.snapshot()["denied"])
            self.assertFalse(q.handle("r"))
        self.process.cancel.assert_called_once_with()
        self.runner.assert_not_called()

    def test_no_replay_after_interrupted_execution_or_queue(self):
        self.runner.side_effect = OSError
        with task_queue.Service(self.pages, self.runner, self.process) as q:
            self.approve(q)
            self.assertFalse(q.handle("r"))
            self.assertEqual(q.snapshot()["status"], "executing")
            self.approve(q, name="ask")
            record = self.pages._current()["tasks"][1]["record"]
            self.pages.update(2, dict(record, generation=2, status="queued"))
        with task_queue.Service(self.reopen(), self.runner, self.process) as q:
            self.assertFalse(q.handle("r"))
            self.assertTrue(q.handle("x"))
            self.assertTrue(q.handle("left"))
            self.assertFalse(q.handle("r"))
            self.assertFalse(q.handle("n"))
            self.assertFalse(q.handle("x"))
        self.runner.assert_called_once_with("files")
        self.process.start.assert_not_called()
