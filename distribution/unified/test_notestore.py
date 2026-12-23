"""Offline note format and private Linux scratch. / 离线格式和 Linux 私有临时目录。"""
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

from . import notes, notestore, reports
from .notestore import NotesStore, StoreError


DOMAIN, ENROLLMENT, DEVICE = "a" * 64, "b" * 64, "c" * 16
IDENTITY = DOMAIN, ENROLLMENT, DEVICE


def fixture(**changes):
    data = dict(version=1, app="notes", domain=DOMAIN, enrollment=ENROLLMENT,
                device=DEVICE, slots=["Test 1", "", ""])
    data.update(changes)

    def encode():
        return json.dumps(data, sort_keys=True, separators=(",", ":")).encode("ascii")

    data["sha256"] = sha256(encode()).hexdigest()
    return encode() + b"\n"


class Format(unittest.TestCase):
    def test_strict_bytes_and_checksum(self):
        raw = fixture()
        self.assertEqual(notestore.verify(raw, *IDENTITY), ("Test 1", "", ""))
        for bad in (raw[:-1], raw + b" ", b'{"app":"notes",' + raw[1:],
                    raw.replace(b"Test 1", b"Test 2"), raw.replace(b"Test", b"\\u0054est"),
                    bytearray(raw), b"\xff", b"{}", b"[]", b"[" * notestore.MAX_BYTES,
                    b" " * (notestore.MAX_BYTES + 1)):
            self.assertRaises(StoreError, notestore.verify, bad, *IDENTITY)

    def test_deny_even_with_matching_checksum(self):
        for bad in (fixture(app="files"), fixture(extra=0), fixture(version=True),
                    fixture(device="e" * 16), fixture(enrollment="e" * 64), fixture(domain="e" * 64)):
            self.assertRaises(StoreError, notestore.verify, bad, *IDENTITY)
        for slots in (None, "abc", [], [""] * 4, [False, "", ""], ["", "A" * 91, ""],
                      ["", "", "A\n"], ["", "", "中"]):
            self.assertRaises(StoreError, notestore.verify, fixture(slots=slots), *IDENTITY)

    def test_identity_format_and_maximum(self):
        for index, key in enumerate(("domain", "enrollment", "device")):
            for bad in (None, 0, "A" * len(IDENTITY[index]), IDENTITY[index][1:]):
                anchor = list(IDENTITY)
                anchor[index] = bad
                self.assertRaises(StoreError, notestore.verify, fixture(**{key: bad}), *anchor)
        slots = ["9" * notes.LIMIT] * notes.SLOTS
        raw = fixture(slots=slots)
        self.assertLessEqual(len(raw), notestore.MAX_BYTES)
        self.assertEqual(notestore.verify(raw, *IDENTITY), tuple(slots))


@unittest.skipUnless(sys.platform == "linux" and os.geteuid() != 0, "unprivileged Linux")
class Storage(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.enterContext(patch.multiple(reports, ROOT=self.root, UID=os.geteuid(), GID=os.getegid()))
        self.path = self.root / "notes.json"
        self.stage = self.root / ".notes.next"
        self.device = SimpleNamespace(domain=DOMAIN, enrollment=ENROLLMENT, device=DEVICE, boots=1)
        self.store = NotesStore(self.device)

    def denied(self, store):
        self.assertRaises(StoreError, store.load)
        self.assertRaises(StoreError, store.save, 1, "other")

    def test_selective_save_and_reopen(self):
        user = reports.open_user(self.device, SimpleNamespace(role="desktop", history=()))
        self.assertEqual(user.count, 0)
        report = self.root / "reports.json"
        before = report.read_bytes()
        other = NotesStore(self.device)
        self.assertEqual(other.load(), ("", "", ""))
        self.assertFalse(self.path.exists())
        self.assertIsNone(self.store.save(1, "Test 1"))
        self.assertEqual(self.path.read_bytes(), fixture())
        self.assertEqual(self.path.stat().st_mode, stat.S_IFREG | 0o600)
        other.save(3, "end")
        self.store.save(2, "a" * notes.LIMIT)
        self.assertEqual(NotesStore(self.device).load(), ("Test 1", "a" * notes.LIMIT, "end"))
        other.save(1, "")
        self.assertEqual(self.store.load(), ("", "a" * notes.LIMIT, "end"))
        self.assertEqual(report.read_bytes(), before)

    def test_invalid_input_never_writes(self):
        for slot in (True, False, 0, 4, 1.0, "1", -1):
            self.assertRaises(StoreError, self.store.save, slot, "")
        for text in (0, False, b"", None, "a" * 91, "x\n", "中", "!", "\x00"):
            self.assertRaises(StoreError, self.store.save, 1, text)
        self.assertEqual(list(self.root.iterdir()), [])

    def test_second_identity_and_corruption(self):
        self.store.save(1, "Test 1")
        for key, length in (("domain", 64), ("enrollment", 64), ("device", 16)):
            with patch.object(self.device, key, "f" * length):
                self.denied(NotesStore(self.device))
        self.assertEqual(self.path.read_bytes(), fixture())
        for raw in (b"", b"{", fixture(app="wrong"), b" " * (notestore.MAX_BYTES + 1)):
            self.path.write_bytes(raw)
            self.denied(self.store)
            self.assertEqual(self.path.read_bytes(), raw)

    def test_private_regular_file_and_shared_lock(self):
        self.store.save(1, "Test 1")
        with reports._directory():
            self.denied(self.store)
        self.path.chmod(0o644)
        self.denied(self.store)
        self.path.chmod(0o600)
        with TemporaryDirectory() as folder:
            alias = Path(folder) / "linked"
            os.link(self.path, alias)
            self.denied(self.store)
            self.path.unlink()
            self.path.symlink_to(alias)
            self.denied(self.store)
            self.assertEqual(alias.read_bytes(), fixture())
        self.path.unlink()
        os.mkfifo(self.path, 0o600)
        self.denied(self.store)

    def test_foreign_entries_and_interrupted_first_save(self):
        for name in ("unexpected", ".reports.next", ".notes.next"):
            item = self.root / name
            item.write_bytes(fixture())
            item.chmod(0o600)
            self.denied(self.store)
            self.assertEqual(item.read_bytes(), fixture())
            item.unlink()
        self.assertFalse(self.path.exists())

    def test_full_before_publication_preserves_previous(self):
        self.store.save(1, "Test 1")
        with patch.object(os, "fsync", side_effect=[OSError(errno.ENOSPC, "private"), None]):
            with self.assertRaises(StoreError) as failure:
                self.store.save(1, "private")
            self.assertNotIn("private", str(failure.exception))
        self.assertEqual(self.path.read_bytes(), fixture())
        self.assertFalse(self.stage.exists())
        self.assertEqual(NotesStore(self.device).load(), ("Test 1", "", ""))

    def test_full_at_replace_and_unknown_replace_failure(self):
        self.store.save(1, "Test 1")
        for reason in (errno.ENOSPC, errno.EDQUOT, errno.EIO):
            with patch.object(os, "replace", side_effect=OSError(reason, "failure")):
                self.assertRaises(StoreError, self.store.save, 2, "update")
            self.assertEqual(self.path.read_bytes(), fixture())
            if reason == errno.EIO:
                self.assertTrue(self.stage.exists())
                self.denied(NotesStore(self.device))
            else:
                self.assertFalse(self.stage.exists())
                self.assertEqual(self.store.load(), ("Test 1", "", ""))

    def test_failed_cleanup_quarantines_stage(self):
        self.store.save(1, "Test 1")
        with patch.object(os, "fsync", side_effect=OSError(errno.EIO, "failure")), \
                patch.object(os, "unlink", side_effect=OSError(errno.EIO, "failure")):
            self.assertRaises(StoreError, self.store.save, 2, "update")
        self.assertTrue(self.stage.exists())
        self.denied(NotesStore(self.device))
        self.assertEqual(self.path.read_bytes(), fixture())

    def test_uncertain_directory_sync_requires_fresh_open(self):
        self.store.save(1, "Test 1")
        with patch.object(os, "fsync", side_effect=[None, OSError(errno.EIO, "failure")]):
            self.assertRaises(StoreError, self.store.save, 2, "update")
        self.denied(self.store)
        self.assertEqual(NotesStore(self.device).load(), ("Test 1", "update", ""))

    def test_exit_before_and_after_replace(self):
        self.store.save(1, "Test 1")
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
                        self.store.save(2, "update")
                finally:
                    os._exit(74)
            self.assertEqual(os.waitstatus_to_exitcode(os.waitpid(pid, 0)[1]), 73)
            if after:
                self.assertEqual(NotesStore(self.device).load(), ("Test 1", "update", ""))
            else:
                self.denied(NotesStore(self.device))
                self.assertEqual(self.path.read_bytes(), fixture())
                self.stage.unlink()  # Test scratch only. / 仅清理测试目录。
                self.assertEqual(NotesStore(self.device).load(), ("Test 1", "", ""))
