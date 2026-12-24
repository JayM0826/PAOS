"""Unsolicited completion must never press a key. / 主动通知不得代替用户按键。"""
import os
import sys
from tempfile import TemporaryFile
import unittest
from unittest.mock import Mock, call, patch

from . import disk, guest
from ..inference.provider import Reply
from ..unified import event_task, journal, recovery_guest, shared_store
from ..unified.desk import Desk


@unittest.skipUnless(sys.platform == "linux", "Linux journal / Linux 日志")
class EventConsole(unittest.TestCase):
    def setUp(self):
        fd = self.enterContext(TemporaryFile()).fileno()
        os.pwrite(fd, journal.blank(), 0)
        self.session = Mock(count=0)
        self.session.measure.return_value = 1280, 600
        self.process = Mock()
        self.process.poll.return_value = Reply("system", 48, 1)
        self.process.fileno.return_value = 8
        self.pages = shared_store.Pages(fd, recovery_guest._METER, recovery_guest._PIN,
                                        self.fail, intelligence=True, extended=True, events=True)
        self.pages.commit("root", {"demo": "show total memory"})
        self.service = self.enterContext(event_task.Service(
            self.pages, lambda op: guest._task_reading(self.session, self.pages, self.desk, op),
            self.process))
        self.desk = Desk(files=disk._Folder(self.pages, "root"), intelligence=self.service)
        self.desk.local_disk = self.desk.shared = True
        self.keys = Mock(fd=7)
        self.frames = Mock()
        self.emit = self.enterContext(patch.object(guest, "event"))
        self.enterContext(patch.object(guest, "memory", return_value=(1280, 600)))
        self.enterContext(patch("builtins.print"))

    def drive(self, keys, readiness):
        self.keys.read.side_effect = ["f8", "a", "g", "r", *keys, "esc", "esc", "q"]
        with patch.object(guest.select, "select", side_effect=[
                (fds, [], []) for fds in readiness]) as wait:
            guest.console(self.session, self.frames, self.keys, self.desk)
        self.assertEqual(wait.call_count, len(readiness))
        self.process.start.assert_called_once_with()

    def test_completion_after_leaving_task_and_before_confirmation(self):
        self.process.poll.side_effect = [None, Reply("system", 48, 1)]
        self.drive(["f7", "a", "r"], [[7], [8], [8]])
        notice = self.emit.call_args_list.index(call("NOTICE", "classified"))
        self.assertEqual(self.emit.call_args_list[notice+1], call("DESK", "documents"))
        frame = self.frames.call_args_list[notice].kwargs["desk"]
        self.assertEqual(frame["notice"], "classified")
        self.assertNotIn("ai", frame)
        self.session.measure.assert_called_once_with()
        self.assertEqual(self.service.snapshot()["result"], 1280)

    def test_stale_confirmation_loses_authority(self):
        self.drive(["r"], [[8, 7], [8]])
        self.session.measure.assert_not_called()
        self.assertEqual(self.service.snapshot()["status"], "classified")
        self.assertEqual(self.emit.call_args_list.count(call("NOTICE", "classified")), 1)

    def test_hold_during_notice_requires_second_drain(self):
        self.keys.arm.side_effect = [None] * 5 + [PermissionError()] + [None] * 4
        self.drive([], [[8], [7]])
        self.session.measure.assert_not_called()
        self.assertEqual(self.service.snapshot()["status"], "classified")

    def test_autorepeat_waits_for_release_without_confirming(self):
        self.keys.arm.side_effect = [None] * 5 + [PermissionError()] * 4 + [None] * 4
        self.drive([], [[8]] + [[7]] * 4)
        self.session.measure.assert_not_called()
        self.assertEqual(self.emit.call_args_list.count(call("NOTICE", "classified")), 1)

    def test_cancel_beats_pending_reply(self):
        self.drive(["x"], [[8, 7]])
        self.process.cancel.assert_called_once_with()
        self.process.poll.assert_not_called()
        self.assertEqual(self.service.snapshot()["status"], "uncertain")
        self.session.measure.assert_not_called()

    def test_failure_notice_on_dashboard(self):
        self.process.poll.side_effect = ValueError()
        self.keys.read.side_effect = ["f8", "a", "g", "r", "esc", "esc", "q"]
        with patch.object(guest.select, "select", side_effect=[
                ([7], [], []), ([7], [], []), ([8], [], [])]):
            guest.console(self.session, self.frames, self.keys, self.desk)
        self.assertEqual(self.frames.call_args_list[-2].args[0]["notice"], "uncertain")
        self.assertIn(call("NOTICE", "uncertain"), self.emit.call_args_list)
        self.session.measure.assert_not_called()
        self.assertFalse(self.service.pending)

    def test_local_counts(self):
        self.pages.commit("work", {"a": "abc", "b": "def"})
        self.desk.catalog.handle("d")
        self.assertEqual(guest._task_reading(self.session, self.pages, self.desk, "apps"), 5)
        self.desk.catalog.handle("x")
        self.desk.catalog.handle("y")
        self.assertEqual(guest._task_reading(self.session, self.pages, self.desk, "apps"), 4)
        self.assertEqual(guest._task_reading(self.session, self.pages, self.desk, "files"), 3)
        with patch.object(os, "cpu_count", return_value=2):
            self.assertEqual(guest._task_reading(self.session, self.pages, self.desk, "cpus"), 2)
        self.session.measure.assert_not_called()
