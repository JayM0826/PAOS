"""Occupied completion paths on offline resume / 离线恢复时完成快照路径已占用。"""

import stat
import unittest

import test_guest_snap as snap


class OccupiedCompletion(unittest.TestCase):
    def setUp(self):
        self.case = snap.GuestSnap()
        self.addCleanup(self.case.doCleanups)
        self.case.setUp()
        self.case.seed_resume()
        self.root = self.case.root
        self.complete = self.root / "complete.sqlite"

    def assert_resume_closed(self):
        partial = self.root / "partial.sqlite"
        digest = self.root / "partial.sqlite.sha256"
        retained = {path: path.read_bytes() for path in (partial, digest)}
        original = self.complete.lstat()
        entries = {path.name for path in self.root.iterdir()}

        self.case.assert_closed(1)

        # The mock logs attempts before refusing overwrites / 模拟程序在拒绝覆盖前记录调用。
        trace = (self.root / "trace").read_text().splitlines()
        read = ["./plan.db plan-status plan:console", "./plan.db status"]
        self.assertEqual(trace, read + ["./plan.db grant grant:second 600 1",
                                        "./plan.db resume-plan plan:console"]
                         + read + ["./plan.db status"])
        self.assertEqual({path.name for path in self.root.iterdir()} - entries,
                         {"calls", "committed", "report", "trace"})
        self.assertEqual(self.complete.lstat().st_ino, original.st_ino)
        for path, data in retained.items():
            self.assertTrue(stat.S_ISREG(path.lstat().st_mode))
            self.assertEqual(path.read_bytes(), data)

    def test_empty_file(self):
        self.complete.touch(exist_ok=False)
        self.assert_resume_closed()
        self.assertTrue(stat.S_ISREG(self.complete.lstat().st_mode))
        self.assertEqual(self.complete.read_bytes(), b"")

    def test_nonempty_directory(self):
        self.complete.mkdir()
        marker = self.complete / "keep"
        with marker.open("xb") as stream:
            stream.write(b"original")
        self.assert_resume_closed()
        self.assertTrue(stat.S_ISDIR(self.complete.lstat().st_mode))
        self.assertEqual(list(self.complete.iterdir()), [marker])
        self.assertTrue(stat.S_ISREG(marker.lstat().st_mode))
        self.assertEqual(marker.read_bytes(), b"original")
