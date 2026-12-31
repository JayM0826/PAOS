"""Linux PAOS2 package integration and volume checks. / 包存储与离线卷测试。"""
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from . import make_disk, packages


_APP = "org.example.inspector"
_MODULE = b"\0asm\1\0\0\0"


def _wire(module=_MODULE, asset=b"", **fields):
    record = dict(id=_APP, version=1, cap="documents.read", tool="document.inspect",
                  wasm=len(module), asset=len(asset))
    record.update(fields)
    return (b"PAOS2\n" + json.dumps(record, separators=(",", ":")).encode()
            + b"\n" + module + asset)


@unittest.skipUnless(sys.platform == "linux", "Linux file durability")
class Packages(unittest.TestCase):
    def setUp(self):
        self.base = Path(self.enterContext(TemporaryDirectory()))
        self.root = self.base / "packages"
        self.store = packages.Store(self.root)
        self.path = self.base / "app.paos"

    def install(self, data):
        self.path.write_bytes(data)
        return self.store.install(self.path, sha256(data).hexdigest())

    def test_sdk_and_store_snapshot_contract(self):
        from sdk.preview import paos
        self.assertEqual(paos.CAPABILITIES, packages.CAPABILITIES)
        for cap in paos.CAPABILITIES:
            with self.subTest(cap=cap):
                self.assertEqual(self.install(_wire(cap=cap))["cap"], cap)
                self.assertEqual(packages.Store(self.root).get(_APP)["cap"], cap)
                self.store.uninstall(_APP)
        for cap in ("network.connect", "files.write", ["events.read"]):
            with self.assertRaises(ValueError):
                self.install(_wire(cap=cap))
        self.assertEqual(self.store.list(), [])

    def test_upgrade_rollback_and_remove_preserve_external_data(self):
        history = self.base / "reports"
        history.write_bytes(b"retain")
        older = self.install(_wire(asset=b"one"))
        newer = self.install(_wire(asset=b"two", version=2))
        self.assertEqual(newer["version"], 2)
        self.assertEqual(packages.Store(self.root).rollback(_APP), older)
        self.assertEqual(self.store.module(_APP).read_bytes(), _MODULE)
        self.assertEqual(self.store.asset(_APP).read_bytes(), b"one")
        with self.assertRaises(ValueError):
            self.store.rollback(_APP)
        self.assertEqual(self.store.uninstall(_APP), older)
        self.assertEqual(packages.Store(self.root).list(), [])
        self.assertEqual(history.read_bytes(), b"retain")
        self.assertEqual(list(self.root.iterdir()), [self.root / "index"])

    def test_twelve_apps_and_unique_tool_on_install_and_rollback(self):
        for letter in "abcdefghijkl":
            self.install(_wire(id="org.test." + letter, tool="test." + letter))
        self.assertEqual(len(self.store.list()), 12)
        with self.assertRaises(ValueError):
            self.install(_wire(tool="test.a"))
        self.install(_wire(id="org.test.a", tool="test.new", version=2))
        self.install(_wire(tool="test.a"))
        with self.assertRaises(ValueError):
            self.store.rollback("org.test.a")
        self.assertEqual(self.store.get("org.test.a")["tool"], "test.new")

    def test_sdk_streams_large_binary_resource(self):
        # A real index of 32-byte block digests. / 用真实的分块摘要表验证流式安装。
        from sdk.preview import paos
        app = self.base / "workspace"
        app.mkdir()
        source = app / "module.wasm"
        source.write_bytes(_MODULE)
        (app / "manifest.json").write_text(json.dumps(dict(
            id=_APP, cap="resources.read", tool="block.lookup", version=1)))
        with (app / "asset.bin").open("wb") as out:
            for i in range(330_000):
                out.write(sha256(i.to_bytes(4, "little")).digest())
        paos.package(app, source, self.path, paos.DEFAULT_QUOTA)
        info = paos.inspect(self.path)
        self.assertGreater(info["asset"], 10 * 1024**2)
        pin = info["sha256"]
        with patch.object(Path, "read_bytes", side_effect=AssertionError("unbounded read")):
            self.assertEqual(self.store.install(self.path, pin)["pin"], pin)
            asset = packages.Store(self.root).asset(_APP)
        with asset.open("rb") as f:
            f.seek(329999 * 32)
            self.assertEqual(f.read(), sha256((329999).to_bytes(4, "little")).digest())
        with asset.open("r+b") as f:
            f.seek(1024 * 1024)
            f.write(b"changed")
        with self.assertRaises(ValueError):
            self.store.module(_APP)

    def test_exact_quota_accounts_for_previous_and_staging(self):
        a, b, c = _wire(), _wire(version=2), _wire(version=3)
        self.store = packages.Store(self.root, quota=len(a) + len(b))
        self.install(a)
        self.install(b)
        with self.assertRaises(ValueError):
            self.install(c)
        self.assertEqual(self.store.get(_APP)["version"], 2)
        self.assertEqual(self.store.rollback(_APP)["version"], 1)

    def test_manifest_and_stream_validation(self):
        valid = _wire()
        for bad in (valid[:-1], valid + b"!", valid.replace(b"PAOS2", b"PAOS1"),
                    valid.replace(b"1,", b'1,"version":1,'), valid.replace(b"{", b"{ "),
                    _wire(id="../invalid"), _wire(cap="host.read"), _wire(version=True),
                    _wire(version=2**63), _wire(tool="oops"), _wire(module=b"x" * 8),
                    _wire(wasm=True), _wire(extra=False), _wire(asset=b"x")[:-1],
                    b"PAOS2\n" + b" " * 1024 + valid[6:]):
            with self.subTest(bad=bad[:100]), self.assertRaises(ValueError):
                self.install(bad)
        self.assertEqual(self.store.list(), [])

    def test_pin_and_validation_before_publication(self):
        first = self.install(_wire())
        with self.assertRaises(ValueError):
            self.install(_wire(asset=b"changed"))
        self.path.write_bytes(_wire(version=2))
        with self.assertRaises(ValueError):
            self.store.install(self.path, first["pin"])
        rejected = []
        self.store = packages.Store(self.root, validate=lambda p: rejected.append(p.read_bytes()) or False)
        with self.assertRaises(ValueError):
            self.install(_wire(version=2))
        self.assertEqual(rejected, [_MODULE])
        self.assertEqual(packages.Store(self.root).get(_APP), first)

    def test_prepublication_crash_and_storage_fault(self):
        first = self.install(_wire())
        with patch.object(packages.os, "replace", side_effect=InterruptedError), \
                self.assertRaises(InterruptedError):
            self.install(_wire(version=2))
        self.assertEqual(packages.Store(self.root).get(_APP), first)
        copy = packages._copy

        def fail(src, n, digest, out=None):
            if out is not None:
                out.write(b"partial")
                raise OSError(28, "full")
            copy(src, n, digest)

        with patch.object(packages, "_copy", side_effect=fail):
            with self.assertRaises(OSError):
                self.install(_wire(version=2))
        self.assertEqual(packages.Store(self.root).get(_APP), first)
        self.assertFalse(self.store.stage.exists())

    def test_after_rename_io_error_requires_inspection(self):
        self.install(_wire())
        replace = os.replace

        def fail_after_rename(src, dest):
            replace(src, dest)
            raise OSError("lost acknowledgement")

        with patch.object(packages.os, "replace", side_effect=fail_after_rename), \
                self.assertRaises(OSError):
            self.install(_wire(version=2))
        restarted = packages.Store(self.root)
        self.assertEqual(restarted.get(_APP)["version"], 2)
        self.assertEqual(restarted.rollback(_APP)["version"], 1)

    def test_bad_metadata_and_unsafe_paths(self):
        data = _wire()
        self.path.write_bytes(data)
        alias = self.base / "link"
        alias.symlink_to(self.path)
        with self.assertRaises(ValueError):
            self.store.install(alias, sha256(data).hexdigest())
        fifo = self.base / "pipe"
        os.mkfifo(fifo)
        with self.assertRaises(ValueError):
            self.store.install(fifo, sha256(data).hexdigest())
        self.install(data)
        module = self.store.module(_APP)
        module.unlink()
        module.symlink_to(self.path)
        with self.assertRaises(ValueError):
            self.store.get(_APP)
        self.store.index.write_bytes(b"corrupt")
        with self.assertRaises(ValueError):
            packages.Store(self.root)
        self.assertTrue(module.is_symlink())


@unittest.skipUnless(sys.platform == "linux" and all(shutil.which(tool)
                     for tool in ("debugfs", "mkfs.ext4", "e2fsck", "e2label")), "Linux e2fsprogs")
class Volume(unittest.TestCase):
    def test_fresh_only_label_ownership_and_marker(self):
        with TemporaryDirectory() as d:
            path = Path(d) / "disk.img"
            make_disk.create(path)
            self.assertEqual(path.stat().st_size, 256 * 1024**2)
            with self.assertRaises(FileExistsError):
                make_disk.create(path)
            make_disk.verify(path)
            make_disk._run("debugfs", "-w", "-R", "set_inode_field /apps uid 0", path)
            with self.assertRaises(ValueError):
                make_disk.verify(path)
            link = path.with_suffix(".link")
            link.symlink_to(path)
            with self.assertRaises(ValueError):
                make_disk.create(link)
