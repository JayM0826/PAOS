"""Synthetic journal faults on private files only. / 仅在私有文件上模拟日志故障。"""
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from . import journal


@unittest.skipUnless(sys.platform == "linux", "Linux virtual disk")
class Journal(unittest.TestCase):
    def setUp(self):
        self.path = Path(self.enterContext(TemporaryDirectory())) / "journal"
        self.path.write_bytes(journal.blank())
        self.fd = self.enterContext(self.path.open("r+b", buffering=0)).fileno()

    def test_round_trip_boundaries_and_wrap(self):
        self.assertEqual(self.path.stat().st_size, 1 << 20)
        self.assertEqual(journal.read(self.fd), (0, b""))
        os.lseek(self.fd, 123, os.SEEK_SET)
        for n, data in enumerate((b"x", bytes(range(256)) * 256, b"\0", b"end\0")):
            stages = []
            self.assertEqual(journal.commit(self.fd, n, data, stages.append), n + 1)
            self.assertEqual(stages, ["prepared", "committed"])
            with self.path.open("rb") as other:
                self.assertEqual(journal.read(other.fileno()), (n + 1, data))
        self.assertEqual(os.lseek(self.fd, 0, os.SEEK_CUR), 123)

    def test_invalid_and_stale_inputs_never_write(self):
        journal.commit(self.fd, 0, b"one")
        with patch.object(os, "pwrite") as write:
            for expected in (0, -1, True, 1.0, 2, 2**64 - 1):
                self.assertRaises(ValueError, journal.commit, self.fd, expected, b"x")
            for data in (None, "text", b"", bytearray(b"x"), bytes(65537)):
                self.assertRaises(ValueError, journal.commit, self.fd, 1, data)
            with self.path.open("a+b") as append:
                self.assertRaises(ValueError, journal.commit, append.fileno(), 1, b"x")
            write.assert_not_called()

    def test_reject_wrong_disk_and_missing_markers(self):
        image = journal.blank()
        for bad in (image[:-1], image + b"x", bytes(len(image)), b"!" + image[1:],
                    image[:-1] + b"!", journal._HEADER.ljust(len(image), b"\0")):
            self.path.write_bytes(bad)
            self.assertRaises(ValueError, journal.read, self.fd)
            self.assertRaises(ValueError, journal.commit, self.fd, 0, b"x")
            self.assertEqual(self.path.read_bytes(), bad)

    def test_corrupt_data_under_either_valid_marker_blocks_recovery(self):
        journal.commit(self.fd, 0, b"one")
        journal.commit(self.fd, 1, b"two")
        image = self.path.read_bytes()
        for slot in (0, 1):
            for index in (0, journal.MAX_BYTES - 1):
                self.path.write_bytes(image)
                os.pwrite(self.fd, b"!", 2 * journal._PAGE + slot * journal._SLOT + index)
                self.assertRaises(ValueError, journal.read, self.fd)
                self.assertRaises(ValueError, journal.commit, self.fd, 2, b"next")

    def test_process_exit_at_each_sync_boundary(self):
        script = """
import os, sys
from distribution.unified import journal
def stop(stage):
    if stage == sys.argv[2]:
        os._exit(23)
journal.commit(os.open(sys.argv[1], os.O_RDWR), 0, b"new", stop)
"""
        for stage, result in (("prepared", (0, b"")), ("committed", (1, b"new"))):
            child = subprocess.run([sys.executable, "-EsB", "-c", script, str(self.path), stage],
                                   cwd=Path(__file__).resolve().parents[2],
                                   timeout=15)
            self.assertEqual(child.returncode, 23)
            self.assertEqual(journal.read(self.fd), result)

    def test_interrupted_reuse_and_reopen(self):
        journal.commit(self.fd, 0, b"one")
        journal.commit(self.fd, 1, b"two")
        for stop, result in (("prepared", (2, b"two")), ("committed", (3, b"three"))):
            def interrupt(stage):
                if stage == stop:
                    raise RuntimeError("interrupted")

            self.assertRaises(RuntimeError, journal.commit, self.fd, 2, b"three", interrupt)
            with self.path.open("rb") as fresh:
                self.assertEqual(journal.read(fresh.fileno()), result)

    def test_erased_or_damaged_latest_marker_and_water_never_roll_back(self):
        journal.commit(self.fd, 0, b"pending")
        journal.commit(self.fd, 1, b"revoked")
        image = self.path.read_bytes()
        for offset in (journal._PAGE, journal._WATER):
            for damage in (bytes(journal._PAGE), b"!"):
                self.path.write_bytes(image)
                os.pwrite(self.fd, damage, offset)
                self.assertRaises(ValueError, journal.read, self.fd)
                self.assertRaises(ValueError, journal.commit, self.fd, 1, b"repeat")

    def test_interruption_before_water_can_continue_from_new_generation(self):
        journal.commit(self.fd, 0, b"pending")
        original = os.pwrite

        def interrupt(fd, data, offset):
            if offset == journal._WATER:
                raise OSError("interrupted before high water")
            return original(fd, data, offset)

        with patch.object(os, "pwrite", interrupt):
            self.assertRaises(OSError, journal.commit, self.fd, 1, b"revoked")
        self.assertEqual(journal.read(self.fd), (2, b"revoked"))
        self.assertEqual(journal.commit(self.fd, 2, b"new"), 3)
        self.assertEqual(journal.read(self.fd), (3, b"new"))

    def test_short_writes_block_ambiguous_publication(self):
        journal.commit(self.fd, 0, b"a")
        journal.commit(self.fd, 1, b"b")
        image = self.path.read_bytes()
        original = os.pwrite
        for fault in (1, 2, 3, 4):
            self.path.write_bytes(image)
            writes = []

            def torn(fd, data, offset):
                writes.append(offset)
                return original(fd, data[:8] if len(writes) == fault else data, offset)

            with patch.object(os, "pwrite", torn):
                self.assertRaises(OSError, journal.commit, self.fd, 2, b"c" * 65536)
            self.assertEqual(len(writes), fault)
            if fault == 2:
                self.assertEqual(journal.read(self.fd), (2, b"b"))
            else:
                self.assertRaises(ValueError, journal.read, self.fd)

    def test_sync_errors_do_not_advance_hook_or_retry(self):
        for fault in (1, 2, 3, 4):
            self.path.write_bytes(journal.blank())
            stages = []
            with patch.object(os, "fsync", side_effect=[None] * (fault - 1) + [OSError]) as sync:
                self.assertRaises(OSError, journal.commit, self.fd, 0, b"data", stages.append)
            self.assertEqual(sync.call_count, fault)
            self.assertEqual(stages, ["prepared"] if fault >= 3 else [])
            # A marker may be visible even when its durability is unknown.
            # 持久性未决时，已写入的标记仍可能可见。
            self.assertEqual(journal.read(self.fd), (1, b"data") if fault >= 3 else (0, b""))

    def test_exclusion_and_release(self):
        import fcntl
        other = self.enterContext(self.path.open("r+b")).fileno()
        duplicate = os.dup(self.fd)
        self.addCleanup(os.close, duplicate)
        fcntl.flock(other, fcntl.LOCK_EX)
        self.assertRaises(BlockingIOError, journal.commit, self.fd, 0, b"busy")
        fcntl.flock(other, fcntl.LOCK_UN)

        def contend(stage):
            for fd in (other, self.fd, duplicate):
                self.assertRaises(BlockingIOError, journal.read, fd)
                self.assertRaises(BlockingIOError, journal.commit, fd, 0, b"busy")

        journal.commit(self.fd, 0, b"done", contend)
        self.assertEqual(journal.read(other), (1, b"done"))
