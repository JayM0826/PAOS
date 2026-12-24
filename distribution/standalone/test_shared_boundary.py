"""Offline compatibility boundaries on anonymous Linux files. / 匿名文件上的离线兼容边界。"""
import json
import os
import sys
import unittest
from unittest.mock import Mock

from ..unified import journal, meter_store, recovery_guest, shared_store, transaction
from . import disk


@unittest.skipUnless(sys.platform == "linux", "Linux journal / Linux 日志")
class SharedBoundary(unittest.TestCase):
    def setUp(self):
        self.runner = Mock(return_value=17)
        self.args = recovery_guest._METER, recovery_guest._PIN, self.runner

    def volume(self, image=None):
        fd = os.memfd_create("paos-boundary")
        self.addCleanup(os.close, fd)
        data = journal.blank() if image is None else image
        self.assertEqual(os.pwrite(fd, data, 0), len(data))
        return fd

    def reject_shared(self, fd):
        before = os.pread(fd, journal.SIZE, 0)
        with self.assertRaises(ValueError):
            shared_store.Pages(fd, *self.args)
        self.assertEqual(os.pread(fd, journal.SIZE, 0), before)
        self.runner.assert_not_called()

    def granted(self, fd):
        pages = shared_store.Pages(fd, *self.args)
        self.assertTrue(pages.meter.handle("i"))
        self.assertTrue(pages.meter.handle("g"))
        return pages

    def test_legacy_document_images_are_never_initialized(self):
        for image in (disk.seed(), disk.encode({"a": "old"}),
                      disk.encode({"a": "old"}, work={"b": "new"})):
            disk.decode_folders(image)
            self.reject_shared(self.volume(image))

    def test_committed_legacy_journal_schemas_are_rejected(self):
        fd = self.volume()
        legacy = meter_store.Store(fd, *self.args)
        self.assertTrue(legacy.handle("i"))
        self.assertTrue(legacy.handle("g"))
        self.reject_shared(fd)
        fd = self.volume()
        transaction.initialize(fd, recovery_guest._METER, recovery_guest._PIN, {"note": "old"})
        self.assertEqual(transaction.restore(fd)["task"], "pending")
        self.reject_shared(fd)

    def test_shared_image_rejected_by_legacy_readers(self):
        fd = self.volume()
        pages = self.granted(fd)
        pages.commit("root", {"note": "new"})
        before = os.pread(fd, journal.SIZE, 0)
        with self.assertRaises(disk.DiskError):
            disk._Store(fd)
        with self.assertRaises(ValueError):
            meter_store.Store(fd, *self.args)
        with self.assertRaises(ValueError):
            transaction.restore(fd)
        self.assertEqual(os.pread(fd, journal.SIZE, 0), before)
        self.runner.assert_not_called()

    def test_grant_from_another_volume_is_rejected_even_with_valid_journal(self):
        source, target = self.volume(), self.volume()
        self.granted(source)
        self.granted(target)
        donor = json.loads(journal.read(source)[1])
        generation, data = journal.read(target)
        state = json.loads(data)
        self.assertNotEqual(state["identity"], donor["identity"])
        state.update(generation=generation + 1, meter=donor["meter"])
        wire = (json.dumps(state, sort_keys=True, separators=(",", ":")) + "\n").encode("ascii")
        journal.commit(target, generation, wire)
        self.assertEqual(journal.read(target), (generation + 1, wire))
        self.reject_shared(target)

    def test_equal_generation_volume_swap_blocks_dispatch(self):
        fd, other = self.volume(), self.volume()
        stale = self.granted(fd)
        self.granted(other)
        self.assertEqual(journal.read(fd)[0], journal.read(other)[0])
        replacement = os.pread(other, journal.SIZE, 0)
        self.assertEqual(os.pwrite(fd, replacement, 0), journal.SIZE)
        with self.assertRaises(ValueError):
            stale.meter.handle("r")
        self.runner.assert_not_called()
        self.assertEqual(os.pread(fd, journal.SIZE, 0), replacement)

    def test_other_session_document_change_blocks_old_dispatch_and_retry(self):
        for folder in ("root", "work"):
            with self.subTest(folder=folder):
                fd = self.volume()
                stale = self.granted(fd)
                current = shared_store.Pages(fd, *self.args)
                current.commit(folder, {"note": "changed"})
                before = os.pread(fd, journal.SIZE, 0)
                with self.assertRaises(ValueError):
                    stale.meter.handle("r")
                with self.assertRaises(ValueError):
                    stale.meter.handle("r")
                with self.assertRaises(ValueError):
                    stale.load(folder)
                self.runner.assert_not_called()
                self.assertEqual(os.pread(fd, journal.SIZE, 0), before)
                reopened = shared_store.Pages(fd, *self.args)
                self.assertEqual(reopened.load(folder), {"note": "changed"})
                self.assertEqual(reopened.meter.snapshot()["status"], "granted")
