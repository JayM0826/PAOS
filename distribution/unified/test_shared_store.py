"""Disposable shared volume tests. / 一次性共享卷测试。"""
import os
import sys
from tempfile import TemporaryFile
import unittest
from unittest.mock import Mock, patch

from . import journal, meter_store, recovery_guest, shared_codec, shared_store


_RAW, _PIN = recovery_guest._METER, recovery_guest._PIN


@unittest.skipUnless(sys.platform == "linux", "Linux journal / Linux 日志")
class SharedStoreTests(unittest.TestCase):
    def setUp(self):
        self.runner = Mock(return_value=0)
        self.fd = self.volume()
        self.pages = self.reopen()

    def volume(self):
        fd = self.enterContext(TemporaryFile()).fileno()
        self.assertEqual(os.pwrite(fd, journal.blank(), 0), journal.SIZE)
        return fd

    def reopen(self):
        return shared_store.Pages(self.fd, _RAW, _PIN, self.runner)

    def invalidated(self, pages):
        with self.assertRaises(ValueError):
            pages.load("root")
        with self.assertRaises(ValueError):
            pages.commit("work", {"a": "q"})
        with self.assertRaises(ValueError):
            pages.meter.snapshot()
        with self.assertRaises(ValueError):
            pages.meter.handle("r")

    def test_blank_and_input_boundaries(self):
        with patch.object(journal, "commit") as publish:
            pages = self.reopen()
            pages.commit("root", {})
            self.assertFalse(pages.meter.handle("r"))
            for field in ("meter", "identity", "", [], None):
                with self.assertRaises(ValueError):
                    pages.load(field)
                with self.assertRaises(ValueError):
                    pages.commit(field, {})
            for raw, pin, runner in ((_RAW, _PIN, None), (_RAW, "0" * 64, self.runner),
                                     (bytearray(_RAW), _PIN, self.runner)):
                with self.assertRaises(ValueError):
                    shared_store.Pages(self.fd, raw, pin, runner)
            publish.assert_not_called()
        self.assertEqual(os.pread(self.fd, journal.SIZE, 0), journal.blank())
        self.runner.assert_not_called()

    def test_interleaved_changes_and_removal(self):
        pages = self.pages
        files = {"a": "Hello 123"}
        pages.commit("root", files)
        files.clear()
        pages.load("root").clear()
        first = shared_codec.decode(journal.read(self.fd)[1], 1)
        self.assertTrue(pages.meter.handle("i"))
        pages.commit("work", {"a": "q"})
        self.assertTrue(pages.meter.handle("g"))
        pages = self.reopen()
        seen = []
        self.runner.side_effect = lambda *_: seen.append(self.reopen().meter.snapshot()) or 0
        self.assertTrue(pages.meter.handle("r"))
        self.assertEqual(seen, [dict(generation=3, status="uncertain", result=None, denied=False)])
        self.assertTrue(pages.meter.handle("v"))
        self.assertTrue(pages.meter.handle("x"))
        self.assertEqual(pages.load("root"), {"a": "Hello 123"})
        pages.commit("root", {"a": "edited"})
        pages = self.reopen()
        self.assertEqual(pages.load("root"), {"a": "edited"})
        self.assertEqual(pages.load("work"), {"a": "q"})
        self.assertEqual(pages.meter.snapshot(), dict(generation=6, status="removed",
                                                      result=0, denied=False))
        for key in "igrvx":
            self.assertFalse(pages.meter.handle(key))
        generation, data = journal.read(self.fd)
        self.assertEqual(generation, 9)
        final = shared_codec.decode(data, generation)
        self.assertEqual(final["identity"], first["identity"])
        self.assertEqual(final["meter"]["identity"], first["identity"])
        self.runner.assert_called_once_with(_RAW, _PIN)

    def test_stale_views_in_both_directions(self):
        self.pages.meter.handle("i")
        stale = self.reopen()
        self.pages.meter.handle("g")
        with self.assertRaises(ValueError):
            stale.commit("root", {"a": "q"})
        self.invalidated(stale)
        stale = self.reopen()
        self.pages.commit("work", {"a": "q"})
        with self.assertRaises(ValueError):
            stale.meter.handle("r")
        self.invalidated(stale)
        self.runner.assert_not_called()
        self.assertEqual(self.reopen().load("work"), {"a": "q"})

    def test_load_rechecks_disk_before_returning_text(self):
        self.pages.commit("root", {"a": "q"})
        stale = self.reopen()
        self.pages.commit("work", {"q": "123"})
        with self.assertRaises(ValueError):
            stale.load("root")
        self.invalidated(stale)
        os.pwrite(self.fd, b"!", 0)
        with self.assertRaises(ValueError):
            self.pages.load("work")
        self.invalidated(self.pages)

    def test_same_generation_substitution(self):
        other = self.volume()
        replacement = shared_store.Pages(other, _RAW, _PIN, self.runner)
        for pages in (self.pages, replacement):
            pages.meter.handle("i")
            pages.meter.handle("g")
        os.pwrite(self.fd, os.pread(other, journal.SIZE, 0), 0)
        with self.assertRaises(ValueError):
            self.pages.meter.handle("r")
        self.invalidated(self.pages)
        self.runner.assert_not_called()

    def test_unverified_intent(self):
        self.pages.meter.handle("i")
        self.pages.meter.handle("g")
        with patch.object(journal, "commit", return_value=3), self.assertRaises(ValueError):
            self.pages.meter.handle("r")
        self.invalidated(self.pages)
        self.runner.assert_not_called()
        self.assertEqual(self.reopen().meter.snapshot()["status"], "granted")

    def test_uncertain_survives_file_change(self):
        self.runner.side_effect = OSError()
        self.pages.meter.handle("i")
        self.pages.meter.handle("g")
        self.assertFalse(self.pages.meter.handle("r"))
        self.pages.commit("work", {"q": "123"})
        pages = self.reopen()
        self.assertEqual(pages.meter.snapshot()["status"], "uncertain")
        for key in "igrvx":
            self.assertFalse(pages.meter.handle(key))
        self.runner.assert_called_once_with(_RAW, _PIN)

    def test_no_conversion_from_meter_only(self):
        meter_store.Store(self.fd, _RAW, _PIN, self.runner).handle("i")
        before = journal.read(self.fd)
        with self.assertRaises(ValueError):
            self.reopen()
        self.assertEqual(journal.read(self.fd), before)
