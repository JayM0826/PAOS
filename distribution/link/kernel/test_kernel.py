"""Kernel configuration and build guards. / 内核配置与构建防护。"""
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from distribution.link.kernel import smoke


class ConfigTests(unittest.TestCase):
    def fragments(self, arch):
        return b"".join((path / f"{part}.config").read_bytes()
                        for path in (smoke.HERE.parents[1] / "triad/kernel", smoke.HERE)
                        for part in ("common", arch))

    def test_both_targets(self):
        for arch, other in (("arm64", "x86"), ("x86", "arm64")):
            config = self.fragments(arch)
            smoke.check_config(config, arch)
            with self.assertRaises(smoke.Failure):
                smoke.check_config(config, other)

    def test_missing_base_and_link_drivers(self):
        for arch, clock in (("arm64", b"RTC_DRV_PL031"), ("x86", b"RTC_DRV_CMOS")):
            config = self.fragments(arch)
            for option in (clock, b"VIRTIO_NET", b"INET", b"VIRTIO_BLK", b"HW_RANDOM_VIRTIO"):
                with self.subTest(arch=arch, option=option), self.assertRaises(smoke.Failure):
                    smoke.check_config(config.replace(b"CONFIG_" + option + b"=y", b""), arch)

    def test_conflicting_options(self):
        for value in (b"CONFIG_VIRTIO_NET=m", b"# CONFIG_VIRTIO_NET is not set"):
            with self.assertRaises(smoke.Failure):
                smoke.check_config(self.fragments("arm64") + value, "arm64")

    def test_no_network_backend_or_physical_disk(self):
        for arch in smoke.TARGETS:
            bare = smoke.command(arch, 10, "init.gz", 11, False)
            nic = smoke.command(arch, 10, "init.gz", 11, True)
            self.assertEqual(nic[:-2], bare)
            self.assertTrue(nic[-1].startswith("virtio-net-"))
            self.assertEqual(nic[nic.index("-nic") + 1], "none")
            self.assertNotIn("-netdev", nic)
            self.assertNotIn("netdev=", " ".join(nic))
            self.assertEqual(nic.count("-drive"), 1)
            self.assertTrue(nic[nic.index("-drive") + 1].endswith("file=/proc/self/fd/11"))
            self.assertEqual(nic.count("-serial"), 2)


@unittest.skipUnless(sys.platform == "linux" and os.geteuid() != 0, "unprivileged Linux")
class BuildTests(unittest.TestCase):
    def setUp(self):
        scratch = TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        self.out = self.root / "kernels"

    def reject(self, reason, **extra):
        env = dict(os.environ, PAOS_KERNEL_WORK=str(self.root / "objects"), PAOS_JOBS="1",
                   TMPDIR=str(self.root), PAOS_LINUX_SRC=str(self.root))
        env.update(extra)
        result = subprocess.run(["bash", smoke.HERE / "build.sh", self.out],
                                env=env, capture_output=True, timeout=10, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(reason, result.stderr)
        self.assertFalse(list(self.root.glob("tmp.*")))

    def test_always_builds_both_without_overwrite(self):
        self.out.mkdir()
        existing = self.out / "arm64.config"
        existing.write_bytes(b"saved")
        self.reject("refusing to overwrite arm64.config", PAOS_KERNEL_ARCH="x86")
        self.assertEqual(existing.read_bytes(), b"saved")
        self.assertFalse((self.out / "bzImage").exists())

    def test_invalid_jobs_and_version(self):
        self.reject("PAOS_JOBS", PAOS_JOBS="0")
        (self.root / "Makefile").write_text("kernelversion:\n\t@echo 6.12.1\n")
        self.reject("expected Linux 6.12.122")
        self.assertFalse((self.out / "Image").exists())

    def test_busy_cache(self):
        import fcntl
        fd = os.open(self.root, os.O_RDONLY)
        self.addCleanup(os.close, fd)
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        self.reject("kernel object directory in use", PAOS_KERNEL_WORK=str(self.root))
