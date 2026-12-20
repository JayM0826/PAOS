"""Use fresh private regular files only. / 只使用专用的临时普通文件。"""

import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]


def run(args, *, cwd=ROOT, expected=0):
    result = subprocess.run(args, capture_output=True, cwd=cwd, timeout=60)
    if result.returncode != expected:
        raise AssertionError(f"unexpected status {result.returncode}, expected {expected}")
    return result.stdout


@unittest.skipUnless(sys.platform == "linux" and os.geteuid() != 0, "unprivileged Linux")
class JournalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root = tempfile.TemporaryDirectory()
        cls.addClassCleanup(root.cleanup)
        cls.work = Path(root.name)
        cls.driver = cls.work / "driver"
        sodium = Path(os.environ["PAOS_SODIUM"]).resolve()
        run(["gcc", "-std=c11", "-Wall", "-Wextra", "-Werror", "-O2",
             "-D_FORTIFY_SOURCE=2", "-DJOURNAL_HOST", "-I", sodium / "include",
             HERE / "test_driver.c", HERE / "journal.c", HERE.parent / "trust/trust.c",
             "-Wl,--wrap=pwrite,--wrap=fdatasync", sodium / "lib/x86_64-linux-gnu/libsodium.a",
             "-o", cls.driver])
        cls.seed = cls.work / "session"
        cls.seed.mkdir(mode=0o700)
        run(["bash", HERE.parent / "trust/build.sh", cls.seed])
        run(["bash", HERE / "build.sh", cls.seed])

    def setUp(self):
        wd = tempfile.TemporaryDirectory(dir=self.work)
        self.addCleanup(wd.cleanup)
        self.out = Path(wd.name) / "run"
        shutil.copytree(self.seed, self.out)
        self.disk = self.out / "state.raw"

    def invoke(self, operation="read", fault="none", *, expected=0):
        out = run([self.driver, str(operation), fault], cwd=self.out, expected=expected)
        return None if expected else int(out)

    def test_reopen_every_phase(self):
        self.assertEqual(self.disk.stat().st_size, 1 << 20)
        self.assertEqual(self.invoke(), 0)
        self.assertEqual(self.invoke(1), 1)
        self.assertEqual(self.invoke(), 1)
        self.assertEqual(self.invoke("finish"), 3)
        self.assertEqual(self.invoke(), 3)
        self.invoke(1, expected=1)
        self.assertEqual(self.invoke(), 3)

    def test_no_skips_or_repeats(self):
        for old in range(4):
            for new in range(5):
                if new == old + 1 and old < 2:
                    continue
                with self.subTest(old=old, new=new):
                    self.invoke(new, expected=1)
                    self.assertEqual(self.invoke(), old)
            if old < 2:
                self.invoke(old + 1)
            elif old == 2:
                shutil.copyfile(self.seed / "state.raw", self.disk)
                self.invoke(1)
                self.invoke("finish")

    def test_corruption_and_missing_mirror(self):
        self.invoke(1)
        with self.disk.open("r+b", buffering=0) as stream:
            for i in (0, 16, 49, 50, 4095, 4096, 8191, 8192, (1 << 20) - 1):
                with self.subTest(offset=i):
                    original = os.pread(stream.fileno(), 1, i)
                    os.pwrite(stream.fileno(), bytes([original[0] ^ 1]), i)
                    self.invoke(expected=1)
                    os.pwrite(stream.fileno(), original, i)
            os.pwrite(stream.fileno(), os.pread(stream.fileno(), 4096, 0), 4096)
            self.invoke(expected=1)
            os.pwrite(stream.fileno(), bytes(4096), 4096)
            self.invoke(expected=1)

    def test_no_format_or_overwrite(self):
        self.invoke(1)
        run(["bash", HERE / "build.sh", self.out], expected=1)
        self.assertEqual(self.invoke(), 1)
        self.invoke(fault="append", expected=1)
        for size in ((1 << 20) + 1, (1 << 20) - 1, 0, 1 << 20):
            os.truncate(self.disk, size)
            self.invoke(expected=1)

    def test_refuse_shared_directory_before_writing(self):
        shared = self.out / "shared"
        shared.mkdir()
        shutil.copy(self.seed / "edge.key", shared)
        shared.chmod(0o755)
        run(["bash", HERE / "build.sh", shared], expected=1)
        self.assertEqual([p.name for p in shared.iterdir()], ["edge.key"])

    def test_private_credentials_and_substitution(self):
        self.invoke(1)
        other = self.out / "other"
        other.mkdir(mode=0o700)
        run(["bash", HERE.parent / "trust/build.sh", other])
        shutil.copyfile(other / "edge.key", self.out / "edge.key")
        self.invoke(expected=1)
        shutil.copyfile(self.seed / "edge.key", self.out / "edge.key")
        key = self.out / "journal.key"
        key.chmod(0o644)
        self.invoke(expected=1)
        key.chmod(0o600)
        self.assertEqual(self.invoke(), 1)
        key.write_bytes(os.urandom(32))
        self.invoke(expected=1)
        key.write_bytes(bytes(32))
        self.invoke(expected=1)
        key.unlink()
        key.symlink_to(self.seed / "journal.key")
        self.invoke(expected=1)

    def test_write_failure_never_advances(self):
        self.invoke(1)
        self.invoke(2, "write", expected=1)
        self.assertEqual(self.invoke(), 1)

    def test_torn_write_blocks_every_transition(self):
        for phase in (1, 2, 3):
            for fault, rc in (("short", 1), ("cut", 42)):
                with self.subTest(phase=phase, fault=fault):
                    shutil.copyfile(self.seed / "state.raw", self.disk)
                    if phase > 1:
                        self.invoke(1)
                    self.invoke("finish" if phase == 3 else phase, fault, expected=rc)
                    self.invoke(expected=1)
                    self.invoke(phase, expected=1)

    def test_sync_error_refuses_current_dispatch(self):
        self.invoke(1)
        self.invoke(2, "sync", expected=1)
        # Both bytes reached the host cache. A new session stays fenced.
        # 两份写入都进入宿主缓存，重新打开仍为禁止重派状态。
        self.assertEqual(self.invoke(), 2)
        self.invoke(2, expected=1)

    def test_exit_after_flush(self):
        self.invoke(1)
        self.invoke(2, "after", expected=43)
        self.assertEqual(self.invoke(), 2)
        self.invoke(2, expected=1)
