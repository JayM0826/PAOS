"""Disposable meter journal and crash tests. / 一次性内存应用日志与中断测试。"""
from hashlib import sha256
import json
import os
import sys
from tempfile import TemporaryFile
import unittest
from unittest.mock import Mock, patch

from . import journal, meter_store, recovery_guest


_RAW, _PIN = recovery_guest._METER, recovery_guest._PIN


@unittest.skipUnless(sys.platform == "linux", "Linux journal / Linux 日志")
class MeterStoreTests(unittest.TestCase):
    def setUp(self):
        self.runner = Mock(return_value=0)
        self.fresh()

    def fresh(self):
        self.fd = self.enterContext(TemporaryFile()).fileno()
        self.assertEqual(os.pwrite(self.fd, journal.blank(), 0), journal.SIZE)
        self.store = self.reopen()

    def reopen(self):
        return meter_store.Store(self.fd, _RAW, _PIN, self.runner)

    def act(self, keys):
        for key in keys:
            self.assertIs(self.store.handle(key), True)
            before = self.store.snapshot()
            self.store = self.reopen()
            self.assertEqual(self.store.snapshot(), before)

    def blocked(self, keys):
        before = self.store.snapshot()
        disk = os.pread(self.fd, journal.SIZE, 0)
        calls = self.runner.call_count
        for key in keys:
            self.assertIs(self.store.handle(key), False)
            self.assertEqual(self.store.snapshot(), dict(before, denied=True))
        self.assertEqual(os.pread(self.fd, journal.SIZE, 0), disk)
        self.assertEqual(self.reopen().snapshot(), dict(before, denied=False))
        self.assertEqual(self.runner.call_count, calls)

    def test_reviewed_bytes_only(self):
        for raw in (_RAW + b"\n", _RAW.replace(b"available", b"total"),
                    _RAW.replace(b"meter", b"other")):
            with self.assertRaises(ValueError):
                meter_store.Store(self.fd, raw, sha256(raw).hexdigest(), self.runner)
        for raw, pin, runner in ((_RAW, "0" * 64, self.runner), (bytearray(_RAW), _PIN, self.runner),
                                 (_RAW, _PIN, None)):
            with self.assertRaises(ValueError):
                meter_store.Store(self.fd, raw, pin, runner)
        self.assertEqual(journal.read(self.fd), (0, b""))

    def test_one_run_and_history(self):
        seen = []
        self.runner.side_effect = lambda raw, pin: seen.append(self.reopen().snapshot()) or 0
        self.assertEqual(self.store.snapshot(), dict(status="absent", generation=0, result=None, denied=False))
        self.blocked(["g", "r", "v", "x", "I", "ig", [], b"i", None])
        self.act("i")
        identity = json.loads(journal.read(self.fd)[1])["identity"]
        self.assertRegex(identity, r"^[a-f0-9]{64}$")
        self.blocked("irv")
        self.act("g")
        self.blocked("ig")
        self.act("r")
        self.runner.assert_called_once_with(_RAW, _PIN)
        self.assertEqual(seen, [dict(status="uncertain", generation=3, result=None, denied=False)])
        for status, generation in (("done", 4), ("revoked", 5), ("removed", 6)):
            if generation > 4:
                self.act("v" if generation == 5 else "x")
            self.assertEqual(self.store.snapshot(), dict(status=status, generation=generation,
                                                        result=0, denied=False))
            self.assertEqual(json.loads(journal.read(self.fd)[1])["identity"], identity)
            self.blocked("igr" if generation == 4 else "igrv")
        self.blocked("x")
        self.fresh()
        self.act("i")
        self.assertNotEqual(json.loads(journal.read(self.fd)[1])["identity"], identity)

    def test_uninstall_without_receipt_and_grant_cancellation(self):
        for keys in ("i", "ig", "igv"):
            self.fresh()
            self.act(keys)
            if keys == "igv":
                self.blocked("igrv")
            self.act("x")
            self.assertEqual(self.store.snapshot(), dict(status="removed", generation=len(keys) + 1,
                                                        result=None, denied=False))
            self.blocked("igrvx")
        self.runner.assert_not_called()

    def test_uncertain_is_terminal(self):
        for result in (-1, 1537, True, 1.0, None, "1", {}, OSError()):
            self.fresh()
            self.act("ig")
            self.runner.side_effect = [result]
            self.assertIs(self.store.handle("r"), False)
            self.assertEqual(self.store.snapshot(), dict(status="uncertain", generation=3,
                                                        result=None, denied=True))
            self.blocked("igrvx")

    def test_interrupt_each_side_of_dispatch(self):
        commit = journal.commit
        for expected, stage, status in ((2, "prepared", "granted"), (2, "committed", "uncertain"),
                                        (3, "prepared", "uncertain"), (3, "committed", "done")):
            self.fresh()
            self.act("ig")
            self.runner.reset_mock()

            def fail(fd, current, data):
                def hook(barrier):
                    if current == expected and barrier == stage:
                        raise OSError("cut")
                return commit(fd, current, data, hook)

            with patch.object(journal, "commit", fail), self.assertRaises(OSError):
                self.store.handle("r")
            with self.assertRaises(ValueError):
                self.store.handle("r")
            self.store = self.reopen()
            self.assertEqual(self.store.snapshot()["status"], status)
            if status != "granted":
                self.blocked("r")
            self.assertEqual(self.runner.call_count, expected - 2)

    def test_stale_grant(self):
        self.act("ig")
        other = self.reopen()
        self.act("v")
        with self.assertRaises(ValueError):
            other.handle("r")
        self.runner.assert_not_called()

    def test_same_generation_substitution_before_dispatch(self):
        self.act("ig")
        original = self.store
        other = self.enterContext(TemporaryFile()).fileno()
        os.pwrite(other, journal.blank(), 0)
        self.store = meter_store.Store(other, _RAW, _PIN, self.runner)
        self.store.handle("i")
        self.store.handle("g")
        os.pwrite(self.fd, os.pread(other, journal.SIZE, 0), 0)
        with self.assertRaises(ValueError):
            original.handle("r")
        self.runner.assert_not_called()

    def test_unverified_intent_never_runs(self):
        self.act("ig")
        with patch.object(journal, "commit", return_value=3), self.assertRaises(ValueError):
            self.store.handle("r")
        with self.assertRaises(ValueError):
            self.store.snapshot()
        self.runner.assert_not_called()

    def test_invalid_records(self):
        self.act("i")
        record = json.loads(journal.read(self.fd)[1])
        for changes in (dict(identity="A" * 64), dict(pin="0" * 64), dict(app="other"),
                        dict(generation=True), dict(generation=2), dict(status="granted"),
                        dict(status=[]), dict(result=False), dict(result=0), dict(extra=True)):
            self.fresh()
            journal.commit(self.fd, 0, meter_store._encode(dict(record, **changes)))
            with self.assertRaises(ValueError):
                self.reopen()
        self.fresh()
        journal.commit(self.fd, 0, meter_store._encode(record) + b" ")
        with self.assertRaises(ValueError):
            self.reopen()
        self.runner.assert_not_called()

    def test_upper_limit_and_direct_removal(self):
        self.runner.return_value = 1536
        self.act("igrx")
        self.assertEqual(self.store.snapshot(), dict(status="removed", generation=5,
                                                    result=1536, denied=False))
