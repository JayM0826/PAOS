"""Interrupt shared F8/F9 publications on disposable files. / 临时文件上中断共享日志发布。"""
import os
import sys
from tempfile import TemporaryFile
import unittest
from unittest.mock import Mock

from . import journal, recovery_guest, shared_store


_RAW, _PIN = recovery_guest._METER, recovery_guest._PIN
_FILES = {"root": {"note": "home", "old": "one"}, "work": {"note": "office", "old": "two"}}
_STAGES = ("prepared", "committed")


@unittest.skipUnless(sys.platform == "linux", "Linux journal / Linux 日志")
class SharedFaults(unittest.TestCase):
    def seed(self, keys):
        self.fd = self.enterContext(TemporaryFile()).fileno()
        self.assertEqual(os.pwrite(self.fd, journal.blank(), 0), journal.SIZE)
        self.runner = Mock(return_value=412)
        pages = self.reopen()
        for folder, files in _FILES.items():
            pages.commit(folder, files.copy())
        for key in keys:
            self.assertIs(pages.meter.handle(key), True)

    def reopen(self, **options):
        return shared_store.Pages(self.fd, _RAW, _PIN, self.runner, **options)

    def cut(self, stage, action, publication=1):
        remaining = publication

        def interrupt(barrier):
            nonlocal remaining
            if barrier == stage:
                remaining -= 1
                if not remaining:
                    raise OSError("power cut")

        before = journal.read(self.fd)
        pages = self.reopen(hook=interrupt)
        with self.assertRaisesRegex(OSError, "power cut"):
            action(pages)
        after = journal.read(self.fd)
        self.assertEqual(after[0], before[0] + publication - 1 + (stage == "committed"))
        if after[0] == before[0]:
            self.assertEqual(after, before)
        # Neither page may keep serving a stale view. / 两个页面均不得继续使用旧视图。
        for folder in _FILES:
            self.assertRaises(ValueError, pages.load, folder)
        self.assertRaises(ValueError, pages.meter.snapshot)
        return self.reopen()

    def check(self, pages, status, step, result=None, files=_FILES):
        self.assertEqual({folder: pages.load(folder) for folder in _FILES}, files)
        self.assertEqual(pages.meter.snapshot(), dict(status=status, generation=step,
                                                     result=result, denied=False))

    def test_folder_replacement_preserves_receipt_and_sibling(self):
        for folder in _FILES:
            for stage in _STAGES:
                with self.subTest(folder=folder, stage=stage):
                    self.seed("igr")
                    new = {"note": "edited", "new": "three"}
                    pages = self.cut(stage, lambda p: p.commit(folder, new.copy()))
                    expected = dict(_FILES)
                    if stage == "committed":
                        expected[folder] = new
                    self.check(pages, "done", 4, 412, expected)
                    self.assertIs(pages.meter.handle("x"), True)
                    self.check(self.reopen(), "removed", 5, 412, expected)
                    self.runner.assert_called_once_with(_RAW, _PIN)

    def test_uninstall_preserves_both_folders(self):
        for stage in _STAGES:
            with self.subTest(stage=stage):
                self.seed("igrv")
                pages = self.cut(stage, lambda p: p.meter.handle("x"))
                if stage == "prepared":
                    self.check(pages, "revoked", 5, 412)
                    self.assertIs(pages.meter.handle("x"), True)
                self.check(self.reopen(), "removed", 6, 412)
                self.runner.assert_called_once_with(_RAW, _PIN)

    def test_intent_and_receipt_across_later_file_writes(self):
        for publication, stage, status, step, calls in (
            (1, "prepared", "granted", 2, 0),
            (1, "committed", "uncertain", 3, 0),
            (2, "prepared", "uncertain", 3, 1),
            (2, "committed", "done", 4, 1),
        ):
            with self.subTest(publication=publication, stage=stage):
                self.seed("ig")
                pages = self.cut(stage, lambda p: p.meter.handle("r"), publication)
                result = 412 if status == "done" else None
                self.check(pages, status, step, result)
                self.assertEqual(self.runner.call_count, calls)
                # Rotate both slots before retry. / 先轮换两个日志槽再尝试重放。
                updated = {"root": {"a": "new root"}, "work": {"a": "new work"}}
                for folder, files in updated.items():
                    pages.commit(folder, files.copy())
                pages = self.reopen()
                self.check(pages, status, step, result, updated)
                if status == "granted":
                    self.assertIs(pages.meter.handle("r"), True)
                    self.check(self.reopen(), "done", 4, 412, updated)
                    self.runner.assert_called_once_with(_RAW, _PIN)
                else:
                    before = journal.read(self.fd)
                    for key in "igrvx" if status == "uncertain" else "r":
                        self.assertIs(pages.meter.handle(key), False)
                    self.assertEqual(journal.read(self.fd), before)
                    self.assertEqual(self.runner.call_count, calls)
