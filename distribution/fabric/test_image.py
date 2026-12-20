"""Builder boundary tests. No guest or user credentials. / 构建边界测试，不读来宾或用户凭据。"""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

if __package__:
    from . import image_pack
else:
    import image_pack


class GuestFiles(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.dest = self.base / "output"
        for name in image_pack.GUEST:
            (self.base / f"{name}.py").write_bytes(b"pass\n")

    def test_no_host_or_secrets(self):
        for name in ("peer.key", "ca.crt", "pins.json", "enroll.py", "run.py",
                     "test_runtime.py", "extra.py", "sitecustomize.py"):
            (self.base / name).write_bytes(b"excluded\n")
        image_pack.guest_code(self.base, self.dest)
        self.assertEqual({p.name for p in self.dest.iterdir()},
                         {"runtime.py", "service.py", "discovery.py", "trust.py",
                          "jobs.py", "panel.py"})

    def test_missing_runtime(self):
        (self.base / "runtime.py").unlink()
        with self.assertRaises(ValueError):
            image_pack.guest_code(self.base, self.dest)

    def test_module_link_rejected(self):
        with patch.object(Path, "is_symlink", return_value=True):
            with self.assertRaises(ValueError):
                image_pack.guest_code(self.base, self.dest)


class Dependencies(unittest.TestCase):
    def parse(self, line):
        with patch.object(image_pack.subprocess, "check_output", return_value=line):
            return list(image_pack.dependencies("/usr/bin/python3"))

    def test_debian_loader(self):
        self.assertEqual(self.parse("linux-vdso.so.1 (0x123)\n"
                                    "libc.so.6 => /lib/x86_64-linux-gnu/libc.so.6 (0x456)\n"
                                    "/lib64/ld-linux-x86-64.so.2 (0x789)\n"),
                         [Path("/lib/x86_64-linux-gnu/libc.so.6"), Path("/lib64/ld-linux-x86-64.so.2")])
        self.assertEqual(self.parse("statically linked\n"), [])

    def test_bad_library_paths(self):
        for line in ["libc.so => not found", "libc.so => /tmp/a.so",
                     "libc.so => /lib/../tmp/a.so", "libc.so => ./a.so"]:
            with self.subTest(line=line), self.assertRaises(ValueError):
                self.parse(line)


if __name__ == "__main__":
    unittest.main()
