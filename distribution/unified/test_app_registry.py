"""Offline installation and fault tests. / 离线安装与故障测试。"""
from hashlib import sha256
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from . import app_registry as registry


_RAW = b'{"api":1,"id":"org.demo.meter","capability":"memory.read","view":"available_mib"}'
_PIN = sha256(_RAW).hexdigest()
_OTHER = _RAW.replace(b"available_mib", b"total_mib")
_OTHER_PIN = sha256(_OTHER).hexdigest()


@unittest.skipUnless(sys.platform == "linux", "Linux private registry")
class Registry(unittest.TestCase):
    def setUp(self):
        # WSL may alias /dev/shm to /run/shm. Resolve only the test fixture.
        # WSL 的共享内存目录可能是链接，仅测试基目录取真实路径。
        self.base = Path(self.enterContext(TemporaryDirectory())).resolve(strict=True)
        self.root = self.base / "apps"
        self.root.mkdir(mode=0o700)
        self.path = self.root / "app.json"

    def denied(self, root, pin=_PIN):
        for operation in (registry.load, registry.uninstall):
            with self.subTest(operation=operation.__name__), self.assertRaises((OSError, ValueError)):
                operation(root, pin)

    def test_lifecycle_preserves_user_files(self):
        document = self.root / "document"
        document.write_bytes(b"mine")
        self.denied(self.root)
        registry.install(self.root, _RAW, _PIN)
        self.assertEqual(self.path.stat().st_mode & 0o7777, 0o600)
        self.assertEqual(registry.load(self.root, _PIN), _RAW)
        with self.assertRaises(FileExistsError):
            registry.install(self.root, _OTHER, _OTHER_PIN)
        self.denied(self.root, _OTHER_PIN)
        self.assertEqual(self.path.read_bytes(), _RAW)
        registry.uninstall(self.root, _PIN)
        self.assertEqual(list(self.root.iterdir()), [document])
        self.assertEqual(document.read_bytes(), b"mine")
        registry.install(self.root, _OTHER, _OTHER_PIN)
        self.assertEqual(registry.load(self.root, _OTHER_PIN), _OTHER)

    def test_pin_schema_and_byte_limit(self):
        for raw, pin in ((_RAW, _OTHER_PIN), (b"{}", sha256(b"{}").hexdigest()),
                         (_RAW, None), (bytearray(_RAW), _PIN)):
            with self.assertRaises(ValueError):
                registry.install(self.root, raw, pin)
        large = _RAW.ljust(1025)
        with self.assertRaises(ValueError):
            registry.install(self.root, large, sha256(large).hexdigest())
        self.assertEqual(list(self.root.iterdir()), [])
        raw = large[:-1]
        pin = sha256(raw).hexdigest()
        registry.install(self.root, raw, pin)
        self.assertEqual(registry.load(self.root, pin), raw)

    def test_tampering_and_permissions_block_removal(self):
        registry.install(self.root, _RAW, _PIN)
        self.path.chmod(0o640)
        self.denied(self.root)
        self.path.chmod(0o600)
        for raw in (_OTHER, b"", _RAW.ljust(1025)):
            self.path.write_bytes(raw)
            self.denied(self.root)
            self.assertEqual(self.path.read_bytes(), raw)

    def test_unsafe_directory_rejected(self):
        alias = self.base / "link"
        alias.symlink_to(self.root)
        ancestor = self.base / "ancestor"
        ancestor.symlink_to(self.base)
        public = self.base / "public"
        public.mkdir()
        public.chmod(0o755)
        for root in (alias, ancestor / "apps", self.root / ".." / "apps", public, self.base / "absent"):
            with self.assertRaises((OSError, ValueError)):
                registry.install(root, _RAW, _PIN)
            self.denied(root)
        self.assertFalse(self.path.exists())
        self.assertFalse((self.base / "absent").exists())

    def test_links_and_fifo_never_followed_or_replaced(self):
        original = self.base / "original"
        original.write_bytes(_RAW)
        original.chmod(0o600)
        for create in (lambda: self.path.symlink_to(original), lambda: os.link(original, self.path),
                       lambda: os.mkfifo(self.path, 0o600)):
            create()
            before = self.path.lstat()
            self.denied(self.root)
            with self.assertRaises(FileExistsError):
                registry.install(self.root, _RAW, _PIN)
            self.assertTrue(os.path.samestat(before, self.path.lstat()))
            self.path.unlink()
            self.assertEqual(original.read_bytes(), _RAW)

    def test_lease_blocks_competing_operations_and_releases_on_failure(self):
        registry.install(self.root, _RAW, _PIN)
        with self.assertRaisesRegex(RuntimeError, "worker stopped"):
            with registry.leased(self.root, _PIN) as (raw, fd):
                self.assertEqual(raw, _RAW)
                with self.assertRaises(BlockingIOError):
                    registry.uninstall(self.root, _PIN)
                with self.assertRaises(BlockingIOError):
                    registry.install(self.root, _OTHER, _OTHER_PIN)
                with self.assertRaises(BlockingIOError):
                    with registry.leased(self.root, _PIN):
                        self.fail("second lease")
                raise RuntimeError("worker stopped")
        registry.uninstall(self.root, _PIN)
        self.assertFalse(self.path.exists())

    def test_concurrent_writer_excluded(self):
        import fcntl

        fd = os.open(self.root, os.O_DIRECTORY)
        self.addCleanup(os.close, fd)
        fcntl.flock(fd, fcntl.LOCK_EX)
        with self.assertRaises(BlockingIOError):
            registry.install(self.root, _RAW, _PIN)
        self.assertFalse(self.path.exists())

    def test_preparation_failure_leaves_no_entry(self):
        for fault in (patch.object(os, "write", return_value=1),
                      patch.object(os, "fsync", side_effect=OSError),
                      patch.object(os, "pread", return_value=b""),
                      patch.object(os, "link", side_effect=OSError)):
            with fault, self.assertRaises((OSError, ValueError)):
                registry.install(self.root, _RAW, _PIN)
            self.assertEqual(list(self.root.iterdir()), [])

    def test_directory_sync_failure_requires_reinspection(self):
        with patch.object(os, "fsync", side_effect=[None, OSError]), self.assertRaises(OSError):
            registry.install(self.root, _RAW, _PIN)
        self.assertEqual(registry.load(self.root, _PIN), _RAW)
        with patch.object(os, "fsync", side_effect=OSError), self.assertRaises(OSError):
            registry.uninstall(self.root, _PIN)
        self.assertFalse(self.path.exists())
