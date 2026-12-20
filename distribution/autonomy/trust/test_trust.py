"""Fresh private records per test. / 每次测试使用新建的私有记录。"""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest


HERE = Path(__file__).resolve().parent


class Trust(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        sodium = Path(os.environ["PAOS_SODIUM"])
        work = tempfile.TemporaryDirectory()
        cls.addClassCleanup(work.cleanup)
        cls.work = Path(work.name)
        cls.checker = cls.work / "checker"
        cls.provision = cls.work / "provision"
        for output, sources in [(cls.checker, ["test_trust.c", "trust.c"]),
                                (cls.provision, ["provision.c"])]:
            subprocess.run(["gcc", "-Wall", "-Wextra", "-Werror", "-O2", "-std=c11",
                            "-D_FORTIFY_SOURCE=2", "-I", sodium / "include", *sources,
                            sodium / "lib/x86_64-linux-gnu/libsodium.a",
                            "-o", output], cwd=HERE, check=True, timeout=60)

    def setUp(self):
        tmp = tempfile.TemporaryDirectory(dir=self.work)
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.full = self.root / "full.key"
        self.edge = self.root / "edge.key"

    def call(self, *cmd, ok=True):
        r = subprocess.run(cmd, capture_output=True, timeout=15)
        self.assertEqual(len(r.stdout), 0)
        self.assertEqual(r.returncode, 0 if ok else 1)
        self.assertEqual(len(r.stderr), 0)

    def test_roles_sessions_claims_and_expiry(self):
        other = self.root / "other"
        other.mkdir(mode=0o700)
        self.call(self.provision, self.root)
        self.call(self.provision, other)
        self.call(self.checker, self.full, self.edge, other / "edge.key")
        self.call(self.checker, self.full)

    def test_provision_is_exclusive(self):
        self.edge.touch(mode=0o600)
        self.call(self.provision, self.root, ok=False)
        self.assertFalse(self.full.exists())
        self.assertEqual(self.edge.stat().st_size, 0)
        self.edge.unlink()
        for mode in (0o777, 0o755, 0o750):
            self.root.chmod(mode)
            self.call(self.provision, self.root, ok=False)
        self.assertFalse(self.full.exists())
        self.root.chmod(0o700)
        self.call(self.provision, self.root)
        self.call(self.provision, self.root, ok=False)
        for item in (self.full, self.edge):
            self.assertEqual(item.stat().st_mode & 0o777, 0o600)

    def test_key_path_and_contents(self):
        self.call(self.provision, self.root)
        link = self.root / "alias"
        link.symlink_to(self.full)
        self.call(self.checker, link, ok=False)
        link.unlink()
        os.link(self.full, link)
        self.call(self.checker, self.full, ok=False)
        link.unlink()
        self.full.chmod(0o644)
        self.call(self.checker, self.full, ok=False)
        self.full.chmod(0o400)
        self.call(self.checker, self.full)
        self.full.chmod(0o600)
        data = self.full.read_bytes()
        for invalid in [data[:-1], data + b"x", bytes(len(data)),
                        data[:-1] + bytes([data[-1] ^ 1]), data[:9] + b"\xff" * 8 + data[17:]]:
            self.full.write_bytes(invalid)
            self.call(self.checker, self.full, ok=False)
        self.call(self.checker, self.edge, ok=False)
