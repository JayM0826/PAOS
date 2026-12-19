"""Host-only fixtures for the separate two-boot lab. No devices or privilege changes."""
from contextlib import closing, redirect_stderr, redirect_stdout
from io import StringIO
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

import lab_guest as lab
import receipts


MOUNTS = """1 1 0:1 / / rw - rootfs rootfs rw
2 1 0:2 / /dev rw,nosuid,noexec - devtmpfs devtmpfs rw
3 1 0:3 / /proc ro,nosuid,nodev,noexec - proc proc ro
4 1 0:4 / /sys ro,nosuid,nodev,noexec - sysfs sysfs ro
5 1 8:0 / /lab-data rw,nodev,nosuid,noexec,relatime - vfat /dev/sda rw,uid=1101,gid=1101
"""


class LabGuest(unittest.TestCase):
    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.enterContext(patch.object(lab, "_MOUNT", self.folder))
        self.file = self.folder / "r.db"

    def test_cold_replay_without_second_sample_or_deduction(self):
        with patch.object(receipts, "_sample", wraps=receipts._sample) as sample:
            lab._exercise("1")
            sample.assert_called_once_with()
        committed = self.file.read_bytes()
        # A fresh process opens only this private temporary directory. Fail if
        # the synthetic target is called at all on replay or after revocation.
        child = """
import sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import lab_guest as lab
import receipts
def forbidden():
    raise AssertionError('unexpected second synthetic sample')
receipts._sample = forbidden
lab._MOUNT = Path.cwd()
lab._exercise('2')
"""
        result = subprocess.run([sys.executable, "-B", "-S", "-c", child, str(Path(__file__).resolve().parent)],
                                cwd=self.folder, capture_output=True, timeout=20, check=True)
        self.assertEqual((result.stdout, result.stderr), (b"", b""))
        self.assertNotEqual(self.file.read_bytes(), committed)
        self.assertEqual(list(self.folder.iterdir()), [self.file])
        peer = object()
        store = receipts._Volume(self.file.as_uri() + "?mode=rw", peer)
        self.assertEqual(store.counts(), (1, 1, 1))
        for method in (store.suggest, store.confirm):
            for request in (lab._REQUEST, "another"):
                with self.assertRaisesRegex(PermissionError, "^dispatch grant$"):
                    method(peer, request, receipts.QUESTION)
        with self.assertRaises(RuntimeError):
            lab._exercise("2")  # The already revoked grant cannot be replayed again.

    def test_wrong_phase_missing_database_or_leftover_journal(self):
        for phase in ("2", "3", "", "../"):
            with self.assertRaises(RuntimeError):
                lab._exercise(phase)
        self.assertFalse(self.file.exists())
        lab._exercise("1")
        before = self.file.read_bytes()
        with self.assertRaises(RuntimeError):
            lab._exercise("1")
        for suffix in ("-journal", "-wal", "-shm", ".extra"):
            other = self.folder / ("r.db" + suffix)
            other.write_bytes(b"residue")
            with self.subTest(suffix=suffix), self.assertRaises(RuntimeError):
                lab._exercise("2")
            other.unlink()
        self.assertEqual(before, self.file.read_bytes())

    def test_reject_changed_receipt_or_policy_before_replay(self):
        lab._exercise("1")
        original = self.file.read_bytes()
        for statement in ("UPDATE dispatch SET result='other'",
                          "UPDATE dispatch SET receipt=NULL, result=NULL",
                          "UPDATE dispatch SET request='replacement'",
                          "INSERT INTO dispatch(request) VALUES ('extra')",
                          "UPDATE policy SET spent=0", "UPDATE policy SET revoked=1",
                          "UPDATE policy SET target_allowed=0",
                          "CREATE TABLE unexpected (value TEXT)"):
            self.file.write_bytes(original)
            with closing(sqlite3.connect(self.file)) as db, db:
                db.execute(statement)
            before = self.file.read_bytes()
            with self.subTest(sql=statement), self.assertRaises(RuntimeError):
                lab._exercise("2")
            self.assertEqual(before, self.file.read_bytes())

    def test_failed_revocation_cannot_report_success(self):
        lab._exercise("1")
        with patch.object(receipts._Volume, "revoke", return_value=None), self.assertRaises(RuntimeError):
            lab._exercise("2")

    def test_mount_is_unique_restricted_unpartitioned_volume(self):
        lab._mounts(MOUNTS, "8:0")
        for invalid in (MOUNTS.replace("nodev,", ""), MOUNTS.replace("nosuid,", ""),
                        MOUNTS.replace("noexec", "exec"), MOUNTS.replace("rw,nodev", "ro,nodev"),
                        MOUNTS.replace("vfat", "tmpfs"), MOUNTS.replace("8:0", "8:1"),
                        MOUNTS.replace("/dev/sda", "/dev/sda1"), MOUNTS.replace("/lab-data", "/other"),
                        MOUNTS + "6 1 8:0 / /copy rw - vfat /dev/sda rw\n", MOUNTS + MOUNTS):
            with self.subTest(invalid=invalid), self.assertRaises(RuntimeError):
                lab._mounts(invalid, "8:0")

    def test_entry_only_accepts_one_phase_and_drops_privileges_before_io(self):
        order = []
        with patch.object(lab, "_guest", side_effect=lambda phase: order.append("guest" + phase)), \
             patch.object(lab, "_drop", side_effect=lambda: order.append("drop")), \
             patch.object(lab, "_exercise", side_effect=lambda phase: order.append("db" + phase)), \
             redirect_stdout(StringIO()) as out, redirect_stderr(StringIO()) as err:
            for bad in ([], ["0"], ["2", "/other"], ["1 "], ["1", "2"]):
                self.assertNotEqual(lab.main(bad), 0)
            self.assertEqual(order, [])
            self.assertEqual(lab.main(["1"]), 0)
            self.assertEqual(order, ["guest1", "drop", "db1"])
            self.assertFalse(out.getvalue() or err.getvalue())
        for stage in ("_guest", "_drop", "_exercise"):
            with self.subTest(stage=stage), patch.object(lab, "_guest"), patch.object(lab, "_drop"), \
                 patch.object(lab, "_exercise") as run:
                getattr(lab, stage).side_effect = OSError()
                self.assertNotEqual(lab.main(["2"]), 0)
                if stage != "_exercise":
                    run.assert_not_called()
        self.assertFalse(self.file.exists())

    def test_foreign_parent_exits_before_reading_guest_metadata(self):
        with patch.object(lab.sys, "platform", "linux"), patch.object(os, "getppid", return_value=2), \
             patch.object(lab, "Path", Mock(side_effect=AssertionError("unexpected metadata lookup"))), \
             patch.object(lab, "_drop") as drop:
            with self.assertRaises(RuntimeError):
                lab._guest("1")
            drop.assert_not_called()


if __name__ == "__main__":
    unittest.main()
