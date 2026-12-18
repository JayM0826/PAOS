"""G3 WP-033B offline hold exercise / 离线预留演示 (REQ-099, ADR-029 §6)."""

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
import unittest

from tools.placement.reservation import Ledger


DIGEST = "ab" * 32


class ReservationTests(unittest.TestCase):
    def setUp(self):
        self.book = Ledger(6000)

    def balances(self, available, held):
        self.assertEqual((self.book.available, self.book.held), (available, held))

    def test_retry_unknown_and_reconciliation(self):
        for _ in range(2):
            self.assertEqual(self.book.hold("a", DIGEST, 6000), "HELD")
            self.balances(0, 6000)
        for _ in range(2):
            self.book.unknown("a")
            with self.assertRaises(PermissionError):
                self.book.hold("a", DIGEST, 6000)
            self.balances(0, 6000)
        for _ in range(2):
            self.book.settle("a", "r", 4000)
            self.balances(2000, 0)
        with self.assertRaises(PermissionError):
            self.book.unknown("a")
        with self.assertRaises(PermissionError):
            self.book.hold("a", DIGEST, 6000)
        self.book.hold("b", DIGEST, 2000)
        for args in [("a", "r", 0), ("a", "s", 4000), ("b", "r", 2000)]:
            with self.assertRaises(PermissionError):
                self.book.settle(*args)
            self.balances(0, 2000)
        self.book.settle("b", "s", 2000)
        self.balances(0, 0)

    def test_shortfall_and_changed_terms(self):
        self.book = Ledger(5999)
        with self.assertRaises(PermissionError):
            self.book.hold("a", DIGEST, 6000)
        self.balances(5999, 0)
        self.book.hold("a", DIGEST, 100)
        for binding, ceiling in [(DIGEST, 101), ("1" * 64, 100)]:
            with self.assertRaises(PermissionError):
                self.book.hold("a", binding, ceiling)
        self.balances(5899, 100)
        self.book.settle("a", "r", 0)
        with self.assertRaises(PermissionError):
            self.book.hold("a", DIGEST, 100)
        self.balances(5999, 0)

    def test_strict_money(self):
        invalid = [True, False, -1, 1.0, "1", None, 2**63]
        for value in invalid:
            with self.assertRaises(ValueError):
                Ledger(value)
        for value in invalid + [0]:
            with self.assertRaises(ValueError):
                self.book.hold("a", DIGEST, value)
        self.book.hold("a", DIGEST, 1)
        for value in invalid + [2]:
            with self.assertRaises((ValueError, PermissionError)):
                self.book.settle("a", "r", value)
            self.balances(5999, 1)
        self.book.settle("a", "r", 1)
        with self.assertRaises(ValueError):
            self.book.settle("a", "r", True)

    def test_invalid_keys_and_missing_holds(self):
        for digest in [None, DIGEST.upper(), DIGEST[:-1], DIGEST + "0", "z" * 64]:
            with self.assertRaises(ValueError):
                self.book.hold("a", digest, 1)
        with self.assertRaises(PermissionError):
            self.book.unknown("a")
        with self.assertRaises(PermissionError):
            self.book.settle("a", "r", 0)
        self.book.hold("a", DIGEST, 1)
        for key in [None, True, "", " ", "a\n", "a" * 65]:
            with self.assertRaises(ValueError):
                self.book.hold(key, DIGEST, 1)
            with self.assertRaises(ValueError):
                self.book.settle("a", key, 1)
        self.balances(5999, 1)

    def test_concurrent_holds(self):
        start = Barrier(2, timeout=5)

        def attempt(key):
            start.wait()
            try:
                return self.book.hold(key, DIGEST, 6000)
            except PermissionError:
                return "DENIED"

        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertCountEqual(pool.map(attempt, ("a", "b")), ["HELD", "DENIED"])
            self.balances(0, 6000)
            self.book = Ledger(6000)
            self.assertEqual(list(pool.map(attempt, ("a", "a"))), ["HELD", "HELD"])
            self.balances(0, 6000)
