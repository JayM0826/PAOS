"""Synthetic Full documents in private scratch. / 私有临时目录内的合成文档。"""
import errno
from hashlib import sha256
import json
import os
from pathlib import Path
import stat
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from . import filestore, notestore, reports
from .filestore import FileStore, StoreError


DOMAIN, ENROLLMENT, DEVICE = "a" * 64, "b" * 64, "c" * 16
IDENTITY = DOMAIN, ENROLLMENT, DEVICE
BAD_NAMES = (None, 1, b"a", "", "A", "中", "a b", "a.", "../b", "a/b", "a\n", "a" * 13)
BAD_TEXT = (None, True, 0, b"", "中", "a\x00", "abc\n", "!", "a" * 91)


def fixture(**changes):
    data = dict(app="files", version=1, domain=DOMAIN, enrollment=ENROLLMENT,
                device=DEVICE, files={"a1": "Test 1"})
    data.update(changes)

    def encode():
        return json.dumps(data, sort_keys=True, separators=(",", ":")).encode("ascii")

    data["sha256"] = sha256(encode()).hexdigest()
    return encode() + b"\n"


class Format(unittest.TestCase):
    def test_exact_document_and_limits(self):
        files = {str(i) * 12: "A" * 90 for i in range(8)}
        raw = fixture(files=files)
        self.assertLessEqual(len(raw), filestore.MAX_BYTES)
        self.assertEqual(filestore.verify(raw, *IDENTITY), files)
        self.assertEqual(filestore.verify(fixture(files={}), *IDENTITY), {})
        self.assertEqual(filestore.verify(fixture(), *IDENTITY), {"a1": "Test 1"})

    def test_corrupt_or_noncanonical(self):
        raw = fixture()
        for bad in (raw[:-1], raw + b" ", raw.replace(b"Test", b"test"), b"{}",
                    b'{"files":{},' + raw[1:], raw.replace(b"Test", b"\\u0054est"),
                    bytearray(raw), b"\xff", b"[]", b"[" * 4096, b" " * 4097):
            self.assertRaises(StoreError, filestore.verify, bad, *IDENTITY)

    def test_invalid_even_with_checksum(self):
        for bad in (fixture(version=True), fixture(app="notes"), fixture(extra=True),
                    fixture(files=None), fixture(files=[]), fixture(files={"A": ""}),
                    fixture(files={str(i): "" for i in range(9)})):
            self.assertRaises(StoreError, filestore.verify, bad, *IDENTITY)
        for text in BAD_TEXT:
            if not isinstance(text, bytes):
                self.assertRaises(StoreError, filestore.verify, fixture(files={"a": text}), *IDENTITY)
        for i, key in enumerate(("domain", "enrollment", "device")):
            for value in (False, None, "A" * len(IDENTITY[i]), IDENTITY[i][:-1]):
                identity = list(IDENTITY)
                identity[i] = value
                self.assertRaises(StoreError, filestore.verify, fixture(**{key: value}), *identity)


@unittest.skipUnless(sys.platform == "linux" and os.geteuid() != 0, "unprivileged Linux")
class Storage(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.enterContext(patch.multiple(reports, ROOT=self.root, UID=os.geteuid(), GID=os.getegid()))
        self.path = self.root / "files.json"
        self.stage = self.root / ".files.next"
        self.device = SimpleNamespace(domain=DOMAIN, enrollment=ENROLLMENT, device=DEVICE, boots=1)
        self.store = FileStore(self.device)

    def denied(self, store):
        self.assertRaises(StoreError, store.load)
        self.assertRaises(StoreError, store.save, "a1", "overwrite")
        self.assertRaises(StoreError, store.rename, "a1", "b")
        self.assertRaises(StoreError, store.remove, "a1")

    def test_roundtrip_and_independent_writers(self):
        other = FileStore(self.device)
        self.assertEqual(other.load(), {})
        self.assertEqual(list(self.root.iterdir()), [])
        self.assertIsNone(self.store.save("a1", "Test 1"))
        self.assertEqual(self.path.read_bytes(), fixture())
        self.assertEqual(self.path.stat().st_mode, stat.S_IFREG | 0o600)
        copy = other.load()
        copy.clear()
        other.save("2", "")
        self.store.save("a1", "Updated")
        self.assertIsNone(other.rename("a1", "b"))
        self.assertEqual(FileStore(self.device).load(), {"2": "", "b": "Updated"})
        self.assertIsNone(self.store.remove("b"))
        self.assertEqual(other.load(), {"2": ""})
        other.remove("2")
        self.assertEqual(self.path.read_bytes(), fixture(files={}))
        self.assertEqual(list(self.root.iterdir()), [self.path])

    def test_quota_and_collisions(self):
        for i in range(8):
            self.store.save(str(i), "x" * 90)
        before = self.path.read_bytes()
        self.assertRaises(StoreError, self.store.save, "8", "overflow")
        for old, new in (("0", "0"), ("1", "2"), ("8", "9")):
            self.assertRaises(StoreError, self.store.rename, old, new)
        self.assertRaises(StoreError, self.store.remove, "8")
        self.assertEqual(self.path.read_bytes(), before)
        self.store.save("2", "changed")
        self.store.rename("2", "z" * 12)
        self.assertEqual(self.store.load()["z" * 12], "changed")
        self.store.remove("1")
        self.store.save("8", "new")
        self.assertEqual(len(self.store.load()), 8)

    def test_reject_paths_and_invalid_text(self):
        self.store.save("a1", "Test 1")
        for name in BAD_NAMES:
            self.assertRaises(StoreError, self.store.save, name, "")
            self.assertRaises(StoreError, self.store.rename, "a1", name)
            self.assertRaises(StoreError, self.store.rename, name, "b")
            self.assertRaises(StoreError, self.store.remove, name)
        for text in BAD_TEXT:
            self.assertRaises(StoreError, self.store.save, "a1", text)
        self.assertEqual(self.path.read_bytes(), fixture())
        self.assertEqual(list(self.root.iterdir()), [self.path])

    def test_wrong_identity_and_corruption(self):
        self.store.save("a1", "Test 1")
        for key, value in zip(("domain", "enrollment", "device"), IDENTITY):
            with patch.object(self.device, key, "e" * len(value)):
                self.denied(FileStore(self.device))
        self.assertEqual(self.path.read_bytes(), fixture())
        for raw in (b"", b"{}", fixture(app="notes"), b"x" * 4097):
            self.path.write_bytes(raw)
            self.denied(self.store)
            self.assertEqual(self.path.read_bytes(), raw)

    def test_siblings_and_shared_lock(self):
        book = SimpleNamespace(role="desktop", history=())
        reports.open_user(self.device, book)
        notes = notestore.NotesStore(self.device)
        notes.save(1, "Note")
        self.store.save("a1", "Test 1")
        notes.save(2, "Next")
        self.assertEqual(reports.open_user(self.device, book).count, 0)
        self.assertEqual(notes.load(), ("Note", "Next", ""))
        with reports._directory():
            self.denied(self.store)
        self.assertEqual(self.path.read_bytes(), fixture())
        self.path.chmod(0o644)
        self.assertRaises(notestore.StoreError, notes.load)
        self.assertRaises(reports.ReportError, reports.open_user, self.device, book)

    def test_private_regular_file_only(self):
        self.store.save("a1", "Test 1")
        self.path.chmod(0o644)
        self.denied(self.store)
        self.path.chmod(0o600)
        with TemporaryDirectory() as tmp:
            alias = Path(tmp) / "alias"
            os.link(self.path, alias)
            self.denied(self.store)
            self.path.unlink()
            self.path.symlink_to(alias)
            self.denied(self.store)
            self.assertEqual(alias.read_bytes(), fixture())
        self.path.unlink()
        os.mkfifo(self.path, 0o600)
        self.denied(self.store)

    def test_failed_preparation_never_publishes(self):
        self.store.save("a1", "Test 1")
        for op, failure in (("write", dict(return_value=1)), ("pread", dict(return_value=b"bad")),
                            ("fsync", dict(side_effect=[OSError(errno.ENOSPC, "full"), None])),
                            ("replace", dict(side_effect=OSError(errno.EDQUOT, "quota")))):
            with self.subTest(op=op), patch.object(os, op, **failure):
                self.assertRaises(StoreError, self.store.remove, "a1")
            self.assertFalse(self.stage.exists())
            self.assertEqual(self.path.read_bytes(), fixture())
            self.assertEqual(self.store.load(), {"a1": "Test 1"})

    def test_uncertain_rename_and_pending_stages(self):
        self.store.save("a1", "Test 1")
        with patch.object(os, "replace", side_effect=OSError(errno.EIO, "failure")):
            self.assertRaises(StoreError, self.store.rename, "a1", "b")
        self.assertEqual(self.path.read_bytes(), fixture())
        self.assertEqual(self.stage.read_bytes(), fixture(files={"b": "Test 1"}))
        self.denied(FileStore(self.device))
        self.assertTrue(self.stage.exists())

    def test_interrupted_first_save_or_foreign_entry(self):
        for name in (".files.next", ".notes.next", ".reports.next", "other"):
            item = self.root / name
            item.write_bytes(fixture())
            item.chmod(0o600)
            self.denied(self.store)
            self.assertEqual(item.read_bytes(), fixture())
            item.unlink()
        self.assertFalse(self.path.exists())

    def test_unknown_sync_requires_reopen(self):
        self.store.save("a1", "Test 1")
        with patch.object(os, "fsync", side_effect=[None, OSError(errno.EIO, "failure")]):
            self.assertRaises(StoreError, self.store.rename, "a1", "b")
        self.denied(self.store)
        self.assertEqual(FileStore(self.device).load(), {"b": "Test 1"})

    def test_exit_either_side_of_replacement(self):
        self.store.save("a1", "Test 1")
        replace = os.replace
        for after in (False, True):
            def interrupt(*args, **kwargs):
                if after:
                    replace(*args, **kwargs)
                os._exit(73)

            pid = os.fork()
            if not pid:
                try:
                    with patch.object(os, "replace", interrupt):
                        self.store.rename("a1", "b")
                finally:
                    os._exit(74)
            self.assertEqual(os.waitstatus_to_exitcode(os.waitpid(pid, 0)[1]), 73)
            if after:
                self.assertEqual(FileStore(self.device).load(), {"b": "Test 1"})
            else:
                self.denied(FileStore(self.device))
                self.assertEqual(self.path.read_bytes(), fixture())
                self.assertEqual(self.stage.read_bytes(), fixture(files={"b": "Test 1"}))
                self.stage.unlink()  # Test scratch only. / 仅清理测试目录。
