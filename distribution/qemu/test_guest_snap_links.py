"""Offline resume with occupied links / 离线验证恢复时完成快照路径被链接占用。"""

import errno
import os
import unittest

import test_guest_snap as snap


class GuestSnapLinks(unittest.TestCase):
    def setUp(self):
        self.fixture = snap.GuestSnap()
        self.addCleanup(self.fixture.doCleanups)
        self.fixture.setUp()
        self.fixture.seed_resume()
        self.root = self.fixture.root
        self.complete = self.root / "complete.sqlite"
        self.target = self.root / "sentinel"

    def create_link(self, *, symbolic):
        try:
            if symbolic:
                self.complete.symlink_to(self.target.name)
            else:
                self.complete.hardlink_to(self.target)
        except NotImplementedError:
            self.skipTest("Link operation unavailable")
        except OSError as exc:
            if exc.errno in (errno.ENOSYS, errno.ENOTSUP, errno.EOPNOTSUPP):
                self.skipTest("Filesystem does not support this link")
            if os.name == "nt" and symbolic and exc.winerror == 1314:
                self.skipTest("Windows symlink privilege unavailable")
            raise

    def check_resume(self, *, dangling=False):
        paths = [self.root / "partial.sqlite", self.root / "partial.sqlite.sha256"]
        if not dangling:
            paths.append(self.target)
        retained = {path: path.read_bytes() for path in paths}
        self.fixture.assert_closed(1)
        # The final status starts snap. Even a failed export would appear in trace.
        read = ["./plan.db plan-status plan:console", "./plan.db status"]
        self.assertEqual((self.root / "trace").read_text().splitlines(),
                         read + ["./plan.db grant grant:second 600 1",
                                 "./plan.db resume-plan plan:console"] + read + ["./plan.db status"])
        for path, original in retained.items():
            self.assertFalse(path.is_symlink())
            self.assertEqual(path.read_bytes(), original)

    def test_relative_symlink(self):
        self.target.write_bytes(b"original sentinel")
        self.create_link(symbolic=True)
        self.check_resume()
        self.assertEqual(os.readlink(self.complete), self.target.name)

    def test_dangling_symlink(self):
        self.create_link(symbolic=True)
        self.check_resume(dangling=True)
        self.assertEqual(os.readlink(self.complete), self.target.name)
        self.assertFalse(os.path.lexists(self.target))

    def test_hardlink(self):
        self.target.write_bytes(b"original sentinel")
        self.create_link(symbolic=False)
        self.check_resume()
        self.assertFalse(self.complete.is_symlink())
        self.assertTrue(self.complete.samefile(self.target))
