"""Only disposable synthetic private roots. / 仅使用可丢弃的私有合成目录。"""
import errno
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from . import userfs as u


class Paths(unittest.TestCase):
    def test_components(self):
        for name in ("A", "docs/Report-1.txt", "x" * 64, "/".join(["n"] * 8)):
            self.assertIsNone(u.validate_path(name))
        for name in (None, True, b"f", "", ".", "..", "a/../b", "f/", "/abs", "a//b",
                     "a/./b", "C:/x", "a\\b", "a\n", ".paos-next", "中", "x" * 65,
                     "a/\x00", "a/.hidden", "/".join(["n"] * 9)):
            self.assertRaises(u.UserFSError, u.validate_path, name)


@unittest.skipUnless(sys.platform == "linux" and os.geteuid() != 0, "ordinary Linux user")
class Files(unittest.TestCase):
    def setUp(self):
        self.base = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.root = self.base / "lab"
        self.fs = u.UserFS.create(self.root)

    def denied(self, func, *args):
        self.assertRaises(u.UserFSError, func, *args)

    def test_hierarchy_and_atomic_replacement(self):
        fs = self.fs
        fs.mkdir("docs")
        fs.mkdir("docs/sub")
        fs.write("docs/demo.txt", b"first")
        source = self.root / "docs/demo.txt"
        before = source.stat()
        self.assertEqual(before.st_mode & 0o777, 0o600)
        fs.write("docs/demo.txt", b"second\0")
        self.assertNotEqual(before.st_ino, source.stat().st_ino)
        fs.copy("docs/demo.txt", "copy")
        fs.rename("copy", "docs/sub/demo")
        fs.rename("docs", "new")
        self.assertEqual(fs.list(), ["new/"])
        self.assertEqual(fs.list("new"), ["demo.txt", "sub/"])
        self.assertEqual(u.UserFS(self.root).read("new/sub/demo"), b"second\0")
        fs.remove("new/demo.txt")
        fs.remove("new/sub/demo")
        fs.remove("new/sub")
        fs.remove("new")
        self.assertEqual(fs.list(), [])

    def test_root_admission(self):
        self.denied(u.UserFS.create, self.root)
        self.denied(u.UserFS.create, self.root / "nested")
        self.denied(u.UserFS, "relative")
        foreign = self.base / "foreign"
        foreign.mkdir(mode=0o700)
        self.denied(u.UserFS(foreign).list)
        (foreign / u._MARKER).write_bytes((self.root / u._MARKER).read_bytes())
        (foreign / u._MARKER).chmod(0o600)
        self.denied(u.UserFS(foreign).list)
        self.denied(u.UserFS, self.root / "../lab")
        self.root.chmod(0o755)
        self.denied(self.fs.list)
        self.root.chmod(0o700)
        self.base.chmod(0o755)
        self.denied(self.fs.list)
        self.denied(u.UserFS.create, self.base / "another")

    def test_reserved_roots_cannot_block_sibling(self):
        for name in (".git", "manifest.json", "checkpoint.json", "volumes", ".paos-userfs",
                     "lock", "cutover.json", "launch-01", "retired-pair", "consumed-approval"):
            path = self.base / name
            self.denied(u.UserFS.create, path)
            self.assertFalse(path.exists())
        self.assertEqual(self.fs.list(), [])

    def test_restrictive_umask_leaves_no_unusable_entries(self):
        self.fs.write("a", b"old")
        mask = os.umask(0o777)
        try:
            self.denied(u.UserFS.create, self.base / "blocked")
            self.denied(self.fs.mkdir, "hidden")
            self.denied(self.fs.write, "a", b"new")
        finally:
            os.umask(mask)
        self.assertFalse((self.base / "blocked").exists())
        self.assertEqual(self.fs.list(), ["a"])
        self.assertEqual(self.fs.read("a"), b"old")

    def test_links_devices_and_modes(self):
        outside = self.base / "outside"
        outside.write_bytes(b"outside")
        outside.chmod(0o600)
        link = self.root / "link"
        for create in (lambda: link.symlink_to(outside), lambda: link.hardlink_to(outside),
                       lambda: link.symlink_to(self.base), lambda: os.mkfifo(link, 0o600)):
            create()
            self.denied(self.fs.read, "link")
            self.denied(self.fs.write, "link", b"bad")
            self.denied(self.fs.write, "link/outside", b"bad")
            self.denied(self.fs.list)
            self.denied(self.fs.remove, "link")
            link.unlink()
        self.assertEqual(outside.read_bytes(), b"outside")
        self.fs.write("link", b"x")
        link.chmod(0o644)
        self.denied(self.fs.read, "link")
        alias = self.base / "alias"
        alias.symlink_to(self.base)
        self.denied(u.UserFS(alias / "lab").list)
        self.denied(u.UserFS.create, alias / "another")
        self.assertFalse((self.base / "another").exists())

    def test_escaping_names_and_collisions(self):
        f = self.fs
        f.mkdir("a")
        f.write("a/f", b"content")
        f.write("g", b"keep")
        for name in ("../outside", "/abs", ".paos-userfs", "a/../g", "missing/f"):
            self.denied(f.write, name, b"")
            self.denied(f.rename, "a/f", name)
            self.denied(f.copy, "a/f", name)
            self.denied(f.remove, name)
        self.denied(f.rename, "a", "a/sub")
        self.denied(f.rename, "a/f", "g")
        self.denied(f.copy, "a/f", "g")
        self.denied(f.copy, "a", "b")
        self.denied(f.write, "a", b"")
        self.denied(f.remove, "a")
        self.denied(f.write, "g", "text")
        self.assertEqual(f.read("g"), b"keep")
        self.assertEqual(f.read("a/f"), b"content")
        self.assertFalse((self.base / "outside").exists())

    def test_moving_subtree_cannot_exceed_depth(self):
        f = self.fs
        f.mkdir("a")
        f.write("a/f", b"")
        prefix = ""
        for _ in range(7):
            f.mkdir(prefix + "b")
            prefix += "b/"
        self.denied(f.rename, "a", prefix + "a")
        self.assertEqual(f.read("a/f"), b"")

    def test_quota_update_and_reclaim(self):
        f = self.fs
        data = b"x" * u.MAX_FILE_BYTES
        self.denied(f.write, "oversize", data + b"x")
        for i in range(u.MAX_BYTES // u.MAX_FILE_BYTES):
            f.write(str(i), data)
        self.denied(f.write, "new", b"x")
        self.denied(f.copy, "1", "new")
        f.write("0", b"")
        f.copy("1", "new")
        self.assertEqual(f.read("new"), data)
        f.remove("new")
        f.write("0", data)

    def test_entry_quota_and_rescan(self):
        with patch.object(u, "MAX_ENTRIES", 2):
            self.fs.mkdir("docs")
            self.fs.write("docs/a", b"")
            self.denied(self.fs.mkdir, "b")
            self.denied(self.fs.copy, "docs/a", "c")
            self.fs.rename("docs/a", "b")
            self.fs.write("b", b"replace")
            (self.root / "extra").touch(mode=0o600)
            self.denied(self.fs.list)

    def test_busy_and_stage_block_all_access(self):
        f = self.fs
        f.write("a", b"previous")
        with f._locked():
            self.denied(u.UserFS(self.root).list)
        with patch.object(os, "replace", side_effect=OSError(errno.EIO, "uncertain")):
            self.denied(f.write, "a", b"new")
        self.assertEqual((self.root / "a").read_bytes(), b"previous")
        self.assertEqual((self.root / u._STAGE).read_bytes(), b"new")
        self.denied(f.read, "a")
        self.denied(f.write, "a", b"retry")
        self.denied(f.remove, u._STAGE)

    def test_failed_prepare_and_uncertain_directory_sync(self):
        f = self.fs
        f.write("a", b"previous")
        with patch.object(os, "write", return_value=1):
            self.denied(f.write, "a", b"new")
        with patch.object(os, "fsync", side_effect=[OSError(errno.ENOSPC, "full"), None]):
            self.denied(f.write, "a", b"new")
        self.assertEqual(f.read("a"), b"previous")
        with patch.object(os, "fsync", side_effect=[None, OSError(errno.EIO, "uncertain")]):
            self.denied(f.write, "a", b"new")
        self.assertEqual(u.UserFS(self.root).read("a"), b"new")

    def test_cli(self):
        root = self.base / "cli"

        def command(*args, data=b"", ok=True):
            result = subprocess.run([sys.executable, "-B", "-m", "distribution.unified.userfs",
                                     str(root), *args], input=data, capture_output=True, timeout=10)
            self.assertEqual(result.returncode, 0 if ok else 1)
            self.assertNotIn(bytes(root), result.stderr)
            return result.stdout

        command("init")
        command("init", ok=False)
        command("mkdir", "docs")
        command("write", "docs/a", data=b"synthetic\x00")
        command("write", "docs/a", data=b"x" * 65537, ok=False)
        command("write", "docs/a", data=b"", ok=False)
        command("copy", "docs/a", "copy")
        command("rename", "copy", "docs/b")
        self.assertEqual(command("list", "docs"), b'["a", "b"]\n')
        self.assertEqual(command("read", "docs/b"), b"synthetic\x00")
        command("remove", "docs/b")
        command("remove", "docs", ok=False)
        command("read", "../outside", ok=False)
        command("remove", "docs/a")
        command("remove", "docs")
        self.assertEqual(command("list"), b"[]\n")
