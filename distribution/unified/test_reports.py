"""Private Linux scratch and pure receipt checks. / Linux 私有临时目录与离线报告校验。"""

import errno
import json
import os
from pathlib import Path
import stat
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from . import notestore, reports


DOMAIN = "a" * 64
ENROLLMENT = "b" * 64
FIRST = ("desktop", 315, 10, (False, True))
SECOND = ("edge", 80, 81, (True, True))


class Format(unittest.TestCase):
    def test_canonical_bilingual_notification(self):
        data = reports.encode(DOMAIN, ENROLLMENT, (FIRST, SECOND))
        rows = reports.verify(data, DOMAIN, ENROLLMENT, ("desktop", "edge"))
        self.assertEqual([row["notification"] for row in rows], ["edge", "both"])
        self.assertIn("Desktop 315", rows[0]["summary_en"])
        self.assertIn("边缘设备 10 MiB", rows[0]["summary_zh"])
        self.assertEqual(json.loads(data)["profile"], {
            "domain": DOMAIN, "enrollment": ENROLLMENT, "languages": ["en", "zh"],
            "unit": "MiB", "low_percent": 20, "notify": "local"})

    def test_rounded_ties_and_flags(self):
        for winner in ("desktop", "edge", "equal"):
            for low, notice in (((True, False), "desktop"), ((False, False), "none")):
                raw = reports.encode(DOMAIN, ENROLLMENT, ((winner, 51, 51, low),))
                self.assertEqual(reports.verify(raw, DOMAIN, ENROLLMENT, (winner,))[0]["notification"],
                                 notice)

    def test_reject_noncanonical_and_wrong_receipts(self):
        data = reports.encode(DOMAIN, ENROLLMENT, (FIRST,))
        for raw in (data + b"\n", data[:-1], data.replace(b'"version":1', b'"version":true'),
                    b'{"version":1,' + data[1:], data.replace(b"315", b"316"), b"{", b"[]",
                    b"\xff", b" " * (reports.MAX_BYTES + 1), b'{"reports":[null]}'):
            self.assertRaises(reports.ReportError, reports.verify, raw, DOMAIN, ENROLLMENT, ("desktop",))
        for history in ((), ("edge",), ("desktop", "edge"), ["desktop"]):
            self.assertRaises(reports.ReportError, reports.verify, data, DOMAIN, ENROLLMENT, history)

    def test_bounds(self):
        maximum = (("edge", 767, 768, (False, False)),) * reports.MAX_REPORTS
        raw = reports.encode(DOMAIN, ENROLLMENT, maximum)
        self.assertLessEqual(len(raw), reports.MAX_BYTES)
        rows = reports.verify(raw, DOMAIN, ENROLLMENT, ("edge",) * len(maximum))
        self.assertEqual(rows[-1]["number"], reports.MAX_REPORTS)
        self.assertRaises(reports.ReportError, reports.encode, DOMAIN, ENROLLMENT, maximum + (FIRST,))
        for row in (("edge", 10, 9), ("desktop", True, 0), ("equal", 20, 21), ("edge", 1, 769),
                    ("desktop", 1, -1), ("other", 5, 5)):
            self.assertRaises(reports.ReportError, reports.encode, DOMAIN, ENROLLMENT,
                              ((*row, (False, False)),))
        for flags in (None, (False,), (0, 1), [True, True], "00"):
            self.assertRaises(reports.ReportError, reports.encode, DOMAIN, ENROLLMENT,
                              ((*FIRST[:3], flags),))


@unittest.skipUnless(sys.platform == "linux" and os.geteuid() != 0, "unprivileged Linux")
class Storage(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.enterContext(patch.multiple(reports, ROOT=self.root, UID=os.geteuid(), GID=os.getegid()))
        self.path = self.root / "reports.json"
        self.device = SimpleNamespace(domain=DOMAIN, enrollment=ENROLLMENT, device="c" * 16, boots=1)
        self.book = SimpleNamespace(role="desktop", history=())
        self.user = reports.open_user(self.device, self.book)

    def append(self, row=FIRST):
        self.book.history += (row[0],)
        return self.user.publish(len(self.book.history), *row[:3], low=row[3])

    def reopen(self):
        self.device.boots += 1
        return reports.open_user(self.device, self.book)

    def test_reopen_and_append(self):
        self.assertEqual(self.path.stat().st_mode, stat.S_IFREG | 0o600)
        self.assertEqual(self.user.count, 0)
        self.assertIsNone(self.user.latest)
        original = self.append()
        original["winner"] = "edge"
        self.assertEqual(self.user.latest["winner"], "desktop")
        self.user = self.reopen()
        self.assertEqual(self.user.count, 1)
        self.assertEqual(self.append(SECOND)["notification"], "both")
        self.assertEqual(self.reopen().latest, self.user.latest)
        self.assertEqual(list(self.root.iterdir()), [self.path])

    def test_interleaved_reports_and_notes_survive_reopen(self):
        self.append()
        first = self.path.read_bytes()
        store = notestore.NotesStore(self.device)
        store.save(2, "middle")
        self.assertEqual(self.path.read_bytes(), first)
        self.user = self.reopen()
        self.assertEqual(self.user.latest["winner"], "desktop")
        sibling = self.root / "notes.json"
        before = sibling.read_bytes()
        self.append(SECOND)
        self.assertEqual(sibling.read_bytes(), before)
        store = notestore.NotesStore(self.device)
        self.assertEqual(store.load(), ("", "middle", ""))
        store.save(3, "last")
        self.assertEqual(self.reopen().count, 2)
        self.assertEqual(self.path.read_bytes(), reports.encode(DOMAIN, ENROLLMENT, (FIRST, SECOND)))
        self.assertEqual(notestore.NotesStore(self.device).load(), ("", "middle", "last"))
        self.assertEqual(set(self.root.iterdir()), {self.path, sibling})

    def test_reject_unsafe_notes_sibling(self):
        sibling = self.root / "notes.json"
        before = self.path.read_bytes()
        for size, mode in ((0, 0o600), (notestore.MAX_BYTES + 1, 0o600), (1, 0o644)):
            with self.subTest(size=size, mode=mode):
                sibling.write_bytes(b"x" * size)
                sibling.chmod(mode)
                self.assertRaises(reports.ReportError, self.reopen)
        sibling.chmod(0o600)
        with TemporaryDirectory() as folder:
            alias = Path(folder) / "linked"
            os.link(sibling, alias)
            self.assertRaises(reports.ReportError, self.reopen)
            sibling.unlink()
            sibling.symlink_to(alias)
            self.assertRaises(reports.ReportError, self.reopen)
            sibling.unlink()
        os.mkfifo(sibling, 0o600)
        self.assertRaises(reports.ReportError, self.reopen)
        self.assertRaises(reports.ReportError, self.append)
        self.assertEqual(self.path.read_bytes(), before)

    def test_notes_deny_invalid_report_metadata_before_load_or_save(self):
        store = notestore.NotesStore(self.device)
        store.save(1, "retain")
        sibling = self.root / "notes.json"
        before = sibling.read_bytes()

        def denied():
            self.assertRaises(notestore.StoreError, store.load)
            self.assertRaises(notestore.StoreError, store.save, 1, "overwrite")
            self.assertEqual(sibling.read_bytes(), before)

        self.path.chmod(0o644)
        denied()
        self.path.chmod(0o600)
        for size in (0, reports.MAX_BYTES + 1):
            self.path.write_bytes(b"x" * size)
            denied()
        self.path.write_bytes(reports.encode(DOMAIN, ENROLLMENT, ()))
        with TemporaryDirectory() as folder:
            alias = Path(folder) / "linked"
            os.link(self.path, alias)
            denied()
            self.path.unlink()
            self.path.symlink_to(alias)
            denied()
            self.path.unlink()
        os.mkfifo(self.path, 0o600)
        denied()

    def test_reject_unexpected_siblings_and_orphan_notes(self):
        notestore.NotesStore(self.device).save(1, "retain")
        sibling = self.root / "notes.json"
        before = sibling.read_bytes()
        for name in (".notes.next", ".reports.next", "extra"):
            path = self.root / name
            path.touch(mode=0o600)
            self.assertRaises(reports.ReportError, self.reopen)
            path.unlink()
        self.path.unlink()
        self.device.boots = 1
        self.assertRaises(reports.ReportError, reports.open_user, self.device, self.book)
        self.assertFalse(self.path.exists())
        self.assertEqual(sibling.read_bytes(), before)

    def test_desktop_only(self):
        with patch.object(self.book, "role", "edge"):
            self.assertRaises(reports.ReportError, self.reopen)

    def test_cross_boot_sequence(self):
        for i in range(100):
            self.append(FIRST if i % 2 else SECOND)
            if i % 25 == 0:
                self.user = self.reopen()
        self.user = self.reopen()
        self.assertEqual((self.user.count, self.user.latest["number"]), (100, 100))
        self.assertEqual(self.user.latest["winner"], "desktop")

    def test_no_reset_without_history(self):
        self.path.unlink()
        self.assertRaises(reports.ReportError, self.reopen)
        self.assertFalse(self.path.exists())

    def test_identity_mismatch_and_no_reconstruction(self):
        self.append()
        for name in ("domain", "enrollment"):
            with patch.object(self.device, name, "d" * 64):
                self.assertRaises(reports.ReportError, self.reopen)
        self.path.unlink()
        self.device.boots = 1
        self.assertRaises(reports.ReportError, reports.open_user, self.device, self.book)
        self.assertFalse(self.path.exists())

    def test_duplicate_claim_and_stale_writer(self):
        stale = reports.open_user(self.device, self.book)
        self.append()
        before = self.path.read_bytes()
        for user in (stale, self.user):
            self.assertRaises(reports.ReportError, user.publish, 1, *FIRST[:3], low=FIRST[3])
        self.assertEqual(self.path.read_bytes(), before)
        self.assertEqual(self.reopen().count, 1)

    def test_missing_or_wrong_core_commit(self):
        before = self.path.read_bytes()
        for history in ((), ("edge",), ("desktop", "desktop")):
            self.book.history = ()
            writer = self.reopen()
            self.book.history = history
            self.assertRaises(reports.ReportError, writer.publish, 1, *FIRST[:3], low=FIRST[3])
        self.assertEqual(self.path.read_bytes(), before)

    def test_corruption_on_open_and_before_next_publish(self):
        self.append()
        self.path.write_bytes(self.path.read_bytes().replace(b"315", b"314"))
        self.assertRaises(reports.ReportError, self.reopen)
        self.assertRaises(reports.ReportError, self.append, SECOND)

    def test_permissions_aliases_and_foreign_files(self):
        with patch.object(reports, "UID", os.geteuid() + 1):
            self.assertRaises(reports.ReportError, self.reopen)
        self.root.chmod(0o755)
        self.assertRaises(reports.ReportError, self.reopen)
        self.root.chmod(0o700)
        self.path.chmod(0o644)
        self.assertRaises(reports.ReportError, self.reopen)
        self.path.chmod(0o600)
        with TemporaryDirectory() as folder:
            alias = Path(folder) / "linked"
            os.link(self.path, alias)
            self.assertRaises(reports.ReportError, self.reopen)
            self.path.unlink()
            self.path.symlink_to(alias)
            self.assertRaises(reports.ReportError, self.reopen)
        self.path.unlink()
        os.mkfifo(self.path, mode=0o600)
        self.assertRaises(reports.ReportError, self.reopen)

    def test_full_storage_leaves_previous_snapshot_and_blocks_writer(self):
        self.append()
        before = self.path.read_bytes()
        with patch.object(reports.os, "fsync", side_effect=OSError(errno.ENOSPC, "full")):
            self.assertRaises(reports.ReportError, self.append, SECOND)
        self.assertEqual(self.path.read_bytes(), before)
        self.assertEqual(self.user.count, 1)
        self.assertRaises(reports.ReportError, self.user.publish, 2, *SECOND[:3], low=SECOND[3])
        self.assertRaises(reports.ReportError, self.reopen)

    def test_directory_sync_uncertain_does_not_reissue(self):
        with patch.object(reports.os, "fsync", side_effect=[None, OSError(errno.EIO, "uncertain")]):
            self.assertRaises(reports.ReportError, self.append)
        self.assertEqual(self.user.count, 0)
        self.assertRaises(reports.ReportError, self.user.publish, 1, *FIRST[:3], low=FIRST[3])
        self.assertEqual(self.reopen().count, 1)

    def test_process_exit_at_replace_boundary(self):
        self.book.history = ("desktop",)
        replace = os.replace
        for after in (False, True):
            with self.subTest(after=after):
                def interrupt(*args, **kwargs):
                    if after:
                        replace(*args, **kwargs)
                    os._exit(73)

                pid = os.fork()
                if not pid:
                    try:
                        with patch.object(reports.os, "replace", interrupt):
                            self.user.publish(1, *FIRST[:3], low=FIRST[3])
                    finally:
                        os._exit(74)
                self.assertEqual(os.waitstatus_to_exitcode(os.waitpid(pid, 0)[1]), 73)
                if after:
                    self.assertEqual(self.reopen().count, 1)
                else:
                    self.assertRaises(reports.ReportError, self.reopen)
                    # Test-only cleanup to exercise the other fault boundary.
                    # 清理此临时测试目录，继续覆盖另一个故障边界。
                    (self.root / ".reports.next").unlink()
                    self.assertRaises(reports.ReportError, self.reopen)
