"""Offline failures before any compilation. / 离线构建前的拒绝路径。"""

import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

HERE = Path(__file__).resolve().parent


@unittest.skipUnless(sys.platform.startswith("linux") and os.geteuid() != 0, "unprivileged Linux")
class KernelTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.out = self.root / "out"

    def reject(self, reason, *cmd, **env):
        settings = dict(os.environ, PAOS_LINUX_SRC=str(self.root),
                        PAOS_KERNEL_ARCH="all", PAOS_JOBS="1",
                        PAOS_KERNEL_WORK=str(self.root / "objects"))
        settings.update(env)
        result = subprocess.run(["bash", *cmd, self.out], cwd=HERE, timeout=10,
                                env=settings, capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(reason, result.stderr)

    def test_wrong_package(self):
        deb = self.root / "other.deb"
        deb.write_bytes(b"not Linux")
        self.reject("expected Debian", "extract.sh", deb)
        self.assertFalse(self.out.exists())

    def test_wrong_version(self):
        (self.root / "Makefile").write_text("kernelversion:\n\t@echo 6.12.1\n")
        self.reject("expected Linux", "build.sh")
        self.assertFalse((self.out / "bzImage").exists())

    def test_arch_and_jobs(self):
        self.reject("PAOS_KERNEL_ARCH", "build.sh", PAOS_KERNEL_ARCH="mips")
        self.reject("PAOS_JOBS", "build.sh", PAOS_JOBS="0")
        self.assertFalse(self.out.exists())

    def test_existing_image_and_dangling_link(self):
        self.out.mkdir()
        image = self.out / "Image"
        image.write_bytes(b"preserve")
        self.reject("refusing to overwrite Image", "build.sh")
        self.assertEqual(image.read_bytes(), b"preserve")
        target = self.root / "never"
        (self.out / "bzImage").symlink_to(target)
        self.reject("refusing to overwrite bzImage", "build.sh")
        self.assertFalse(target.exists())

    def test_busy_workspace(self):
        import fcntl
        fd = os.open(self.root, os.O_RDONLY)
        self.addCleanup(os.close, fd)
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        self.reject("kernel object directory in use", "build.sh",
                    PAOS_KERNEL_WORK=str(self.root))
