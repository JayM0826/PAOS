"""Private file fixtures only. / 仅使用私有普通文件夹具。"""
import os
from pathlib import Path
import stat
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from . import provision as p


@unittest.skipUnless(sys.platform == "linux" and os.geteuid() != 0, "ordinary Linux account")
class Provision(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.base = Path(tmp.name).resolve()
        cls.root = cls.base / "pair"
        cls.pins = p.create(cls.root)

    def test_private_initial_pair(self):
        self.assertEqual(self.root.stat().st_mode, stat.S_IFDIR | 0o700)
        self.assertEqual({item.name for item in self.root.iterdir()}, {"desktop.img", "edge.img"})
        self.assertNotEqual(self.pins["desktop"], self.pins["edge"])
        with p.open_pair(self.root, self.pins, fresh=True) as pair:
            for role, fd in pair.items():
                entry = os.fstat(fd)
                self.assertTrue(os.path.samestat(entry, (self.root / (role + ".img")).stat()))
                self.assertEqual((entry.st_mode, entry.st_size, entry.st_nlink),
                                 (stat.S_IFREG | 0o600, 32 << 20, 1))
                self.assertEqual(os.pread(fd, 2, 1024 + 56), b"\x53\xef")
            self.assertRaises(p.ProvisionError, p.validate, self.root, self.pins)
        for fd in pair.values():
            self.assertRaises(OSError, os.fstat, fd)

    def test_fresh_seed_cannot_resume(self):
        with self.assertRaises(p.ProvisionError), p.open_pair(self.root, self.pins):
            self.fail("fresh volume reused as a committed guest")

    def test_exact_pins_and_types(self):
        for bad in (None, {}, dict(self.pins, server="b"*64), dict(self.pins, edge=False),
                    dict(self.pins, edge="0"*64), dict(self.pins, desktop=self.pins["edge"])):
            self.assertRaises(p.ProvisionError, p.validate, self.root, bad)
        with self.assertRaises(p.ProvisionError), p.open_pair(self.root, self.pins, fresh=1):
            self.fail("non-boolean")

    def test_refuse_overwrite_and_nested_paths(self):
        self.assertRaises(p.ProvisionError, p.create, self.root)
        self.assertRaises(p.ProvisionError, p.create, self.root / "new")
        self.assertRaises(p.ProvisionError, p.create, Path("relative"))
        alias = self.base / "other"
        alias.symlink_to(self.root)
        self.assertRaises(p.ProvisionError, p.validate, alias, self.pins)
        unsafe = self.base / "unsafe"
        unsafe.mkdir()
        unsafe.chmod(0o755)
        self.assertRaises(p.ProvisionError, p.create, unsafe / "new")
        self.assertFalse((unsafe / "new").exists())

    def test_modes_links_extras_and_wrong_owner(self):
        path = self.root / "desktop.img"
        path.chmod(0o640)
        try:
            self.assertRaises(p.ProvisionError, p.validate, self.root, self.pins)
        finally:
            path.chmod(0o600)
        alias = self.base / "hardlink"
        alias.hardlink_to(path)
        try:
            self.assertRaises(p.ProvisionError, p.validate, self.root, self.pins)
        finally:
            alias.unlink()
        extra = self.root / "unexpected"
        extra.touch()
        try:
            self.assertRaises(p.ProvisionError, p.validate, self.root, self.pins)
        finally:
            extra.unlink()
        with patch.object(p.os, "geteuid", return_value=os.geteuid() + 1):
            self.assertRaises(p.ProvisionError, p.validate, self.root, self.pins)

    def test_no_private_state_inside_release_artifacts(self):
        with TemporaryDirectory(dir=self.base) as work:
            bundle = Path(work)
            full = bundle / "full"
            full.mkdir(mode=0o700)
            for marker in (bundle / "manifest.json", full / "paos-live-x86_64.img"):
                marker.touch(mode=0o600)
                target = full / "volumes"
                self.assertRaises(p.ProvisionError, p.create, target)
                self.assertFalse(target.exists())
                marker.unlink()

    def test_role_mismatch_despite_new_correct_digest(self):
        write = p._write

        def wrong_role(path, data, mode=0o600):
            write(path, b"edge\n" if path.name == "role" else data, mode)

        with TemporaryDirectory(dir=self.base) as base, patch.object(p, "_write", side_effect=wrong_role):
            self.assertRaises(p.ProvisionError, p.create, Path(base) / "wrong-role")

    def test_no_new_issuance_on_failure(self):
        root = self.base / "interrupted"
        with patch.object(p, "_build", side_effect=OSError("private")):
            with self.assertRaises(p.ProvisionError) as failure:
                p.create(root)
            self.assertNotIn("private", str(failure.exception))
        self.assertTrue(root.is_dir())
        self.assertFalse(list(root.iterdir()))
        self.assertRaises(p.ProvisionError, p.create, root)

    def test_no_launch_on_short_certificate_lifetime(self):
        run = subprocess.run
        failed = []

        def reject(args, **kwargs):
            if "-checkend" in args:
                failed.append(args[args.index("-checkend")+1])
                raise subprocess.CalledProcessError(1, args)
            return run(args, **kwargs)

        with patch.object(p.subprocess, "run", side_effect=reject):
            self.assertRaises(p.ProvisionError, p.validate, self.root, self.pins)
        self.assertEqual(failed, ["28800"])

    def test_mutation_after_inspection(self):
        check = p._check_disk
        path = self.root / "desktop.img"
        with path.open("r+b", buffering=0) as file:
            byte = file.read(1)

            def change(fd, role, fresh):
                result = check(fd, role, fresh)
                if role == "edge":
                    os.pwrite(file.fileno(), bytes([byte[0] ^ 1]), 0)
                return result

            try:
                with patch.object(p, "_check_disk", side_effect=change):
                    self.assertRaises(p.ProvisionError, p.validate, self.root, self.pins)
            finally:
                os.pwrite(file.fileno(), byte, 0)

    def test_distinct_issuer_rejected(self):
        other = Path(self.enterContext(TemporaryDirectory(dir=self.base))) / "other-pair"
        pins = p.create(other)
        slot = self.root / "edge.img"
        saved = self.base / "old"
        slot.rename(saved)
        try:
            (other / "edge.img").rename(slot)
            self.assertRaises(p.ProvisionError, p.validate, self.root, dict(self.pins, edge=pins["edge"]))
        finally:
            if slot.exists():
                slot.rename(other / "edge.img")
            saved.rename(slot)
