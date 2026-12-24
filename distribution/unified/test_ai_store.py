"""Opt-in task journal isolation. / 可选智能任务卷的隔离测试。"""
import os
import sys
from tempfile import TemporaryFile
import unittest
from unittest.mock import Mock

from . import journal, recovery_guest, shared_codec, shared_store


class ProfileTests(unittest.TestCase):
    def test_codec_requires_exact_profile(self):
        state = dict(generation=1, identity="1" * 64, root={"demo": "show memory"}, work={},
                     meter=dict(generation=0, status="absent", result=None))
        legacy = shared_codec.encode(state)
        trial = shared_codec.encode(dict(state, ai=None), intelligence=True)
        for data, mode in ((legacy, True), (trial, False), (trial, 1), (legacy, 0)):
            with self.subTest(mode=mode), self.assertRaises(ValueError):
                shared_codec.decode(data, 1, intelligence=mode)
        for record in (False, 0, [], {}, {"generation": 1}):
            with self.subTest(record=record), self.assertRaises(ValueError):
                shared_codec.encode(dict(state, ai=record), intelligence=True)


@unittest.skipUnless(sys.platform == "linux", "Linux journal / Linux 日志")
class TaskVolumeTests(unittest.TestCase):
    def setUp(self):
        self.runner = Mock()
        self.fd = self.enterContext(TemporaryFile()).fileno()
        self.assertEqual(os.pwrite(self.fd, journal.blank(), 0), journal.SIZE)

    def open_pages(self, mode=True):
        return shared_store.Pages(self.fd, recovery_guest._METER, recovery_guest._PIN,
                                  self.runner, intelligence=mode)

    def test_no_implicit_profile_conversion(self):
        for mode in (True, False):
            os.pwrite(self.fd, journal.blank(), 0)
            pages = self.open_pages(mode)
            pages.commit("work", {"a": "b"})
            before = journal.read(self.fd)
            for invalid in (not mode, 1, 0, None):
                with self.assertRaises(ValueError):
                    self.open_pages(invalid)
            self.assertEqual(journal.read(self.fd), before)

    def test_bound_source_and_independent_updates(self):
        from . import doc_task

        pages = self.open_pages()
        pages.commit("root", {"demo": "show memory"})
        stale = self.open_pages()
        task = doc_task.Service(pages, self.runner)
        task.handle("g")
        self.assertEqual(task.snapshot()["status"], "approved")
        with self.assertRaises(ValueError):
            stale.commit("root", {})
        before = journal.read(self.fd)
        for files in ({}, {"other": "show memory"}, {"demo": "changed"}):
            with self.assertRaises(ValueError):
                pages.commit("root", files)
        self.assertEqual(journal.read(self.fd), before)
        pages.commit("root", {"demo": "show memory", "other": "abc"})
        pages.commit("work", {"demo": "different"})
        self.assertTrue(pages.meter.handle("i"))
        reopened = self.open_pages()
        self.assertEqual(reopened.load("work"), {"demo": "different"})
        self.assertEqual(reopened.load("root")["other"], "abc")
        self.assertEqual(reopened.meter.snapshot()["status"], "installed")
        snapshot = reopened._verified()
        self.assertEqual(snapshot["ai"]["status"], "approved")
        # Meter, two folders and approval require four distinct commits.
        # 内存应用、两个目录和授权至少分别提交一次。
        with self.assertRaises(ValueError):
            shared_codec.encode(dict(snapshot, generation=3), intelligence=True)
        self.runner.assert_not_called()
