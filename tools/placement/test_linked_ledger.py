"""Offline linked holds / 离线关联预留。"""

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
import unittest

from tools.placement.reservation import Ledger


class Link:
    def __eq__(self, other):
        raise AssertionError("opaque link compared by value")


class LinkedLedgerTests(unittest.TestCase):
    def setUp(self):
        self.ledger = Ledger(12000)
        self.terms = ("patch", "a" * 64, 6000)
        self.link = Link()

    def check_view(self, expected, balances):
        for _ in range(2):
            self.assertEqual((self.ledger.available, self.ledger.held), balances)
            self.assertEqual(self.ledger.status(*self.terms, self.link), expected)
        self.assertEqual((self.ledger.available, self.ledger.held), balances)

    def test_reconciliation_and_replay(self):
        ledger = self.ledger
        self.assertIs(ledger.hold_linked(*self.terms, self.link), self.link)
        self.assertEqual(ledger.hold(*self.terms), "HELD")
        self.assertIs(ledger.hold_linked(*self.terms, Link()), self.link)
        self.check_view(("HELD", None), (6000, 6000))
        ledger.unknown("patch")
        with self.assertRaises(PermissionError):
            ledger.hold_linked(*self.terms, Link())
        self.check_view(("UNKNOWN", None), (6000, 6000))
        for _ in range(2):
            ledger.settle("patch", "receipt", 4500)
            with self.assertRaises(PermissionError):
                ledger.hold_linked(*self.terms, self.link)
            self.check_view(("SETTLED", 4500), (7500, 0))

    def test_zero_and_falsey_link(self):
        self.link = []
        self.assertIs(self.ledger.hold_linked(*self.terms, self.link), self.link)
        with self.assertRaises(PermissionError):
            self.ledger.status(*self.terms, [])
        self.ledger.settle("patch", "free", 0)
        self.check_view(("SETTLED", 0), (12000, 0))

    def test_no_attachment(self):
        ledger = self.ledger
        with self.assertRaises(ValueError):
            ledger.hold_linked(*self.terms, None)
        ledger.hold(*self.terms)
        with self.assertRaises(PermissionError):
            ledger.hold_linked(*self.terms, self.link)
        for link in (None, self.link):
            with self.assertRaises(PermissionError):
                ledger.status(*self.terms, link)
        self.assertEqual((ledger.available, ledger.held), (6000, 6000))

    def test_scope(self):
        ledger = self.ledger
        ledger.hold_linked(*self.terms, self.link)
        other = Ledger(12000)
        other.hold_linked(*self.terms, Link())
        with self.assertRaises(PermissionError):
            other.status(*self.terms, self.link)
        for args in (("other", "a" * 64, 6000, self.link), (*self.terms, Link()),
                     (*self.terms, None)):
            with self.assertRaises(PermissionError):
                ledger.status(*args)
        for method in (ledger.status, ledger.hold_linked):
            for binding, ceiling in (("b" * 64, 6000), ("a" * 64, 5999)):
                with self.assertRaises(PermissionError):
                    method("patch", binding, ceiling, self.link)
        self.check_view(("HELD", None), (6000, 6000))

    def test_strict_types(self):
        class Token(str):
            pass

        binding = "a" * 64
        self.ledger.hold_linked("patch", binding, 1, self.link)
        for method in (self.ledger.status, self.ledger.hold_linked):
            for args in ((Token("patch"), binding, 1), ("patch", Token(binding), 1),
                         ("patch", binding, True), ("patch", binding, 1.0)):
                with self.assertRaises(ValueError):
                    method(*args, self.link)

    def test_concurrent_retries(self):
        links = [Link() for _ in range(4)]
        barrier = Barrier(len(links))

        def reserve(link):
            barrier.wait(timeout=5)
            return self.ledger.hold_linked(*self.terms, link)

        with ThreadPoolExecutor(max_workers=len(links)) as pool:
            results = list(pool.map(reserve, links))
        self.link = results[0]
        self.assertTrue(any(link is self.link for link in links))
        self.assertTrue(all(result is self.link for result in results))
        self.check_view(("HELD", None), (6000, 6000))
