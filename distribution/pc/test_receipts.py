"""Host-only recovery and authorization checks."""

import multiprocessing
import os
import sqlite3
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from unittest.mock import patch

from receipts import LIMIT, QUESTION, Interrupted, Receipt, _Volume, experiment


def abrupt_exit(uri, confirming, committed):
    """Run only inside the disposable child, leaving the parent to inspect the file."""
    class Cut(_Volume):
        @contextmanager
        def _transaction(self):
            with super()._transaction() as db:
                yield db
                if not db.in_transaction or db.total_changes != (1 if confirming else 2):
                    raise AssertionError("wrong interruption point")
                if not committed:
                    os._exit(71)  # Skip rollback, close and Python cleanup.
            os._exit(72)  # Committed, but no reply has reached the caller.

    peer = object()
    store = Cut(uri, peer)
    action = store.confirm if confirming else store.suggest
    action(peer, "crash", QUESTION)


class ReceiptTests(unittest.TestCase):
    def test_process_exit_at_transaction_boundaries(self):
        ctx = multiprocessing.get_context("spawn")
        for confirming in (False, True):
            for committed in (False, True):
                with self.subTest(confirming=confirming, committed=committed), experiment(1) as pair:
                    store, peer = pair
                    if confirming:
                        store.suggest(peer, "crash", QUESTION)
                    child = ctx.Process(target=abrupt_exit, args=(store._uri, confirming, committed))
                    child.start()
                    try:
                        child.join(30)
                        self.assertEqual(child.exitcode, 72 if committed else 71)
                    finally:
                        if child.is_alive():
                            child.kill()
                            child.join()
                        child.close()
                    fresh = object()
                    reopened = _Volume(store._uri, fresh)
                    dispatches = int(confirming or committed)
                    self.assertEqual(reopened.counts(), (dispatches, int(confirming and committed), dispatches))
                    args = fresh, "crash", QUESTION
                    reopened.suggest(*args)
                    self.assertEqual(reopened.confirm(*args), Receipt("crash", 1, "fixture-memory-v1"))
                    reopened.revoke()
                    with self.assertRaises(PermissionError):
                        _Volume(store._uri, fresh).confirm(*args)
                    self.assertEqual(reopened.counts(), (1, 1, 1))

    def test_reopen_cannot_reset_permissions_or_read_target_again(self):
        with experiment(1) as (store, peer):
            store.suggest(peer, "one", QUESTION)
            receipt = store.confirm(peer, "one", QUESTION)
            with patch("receipts._sample", side_effect=AssertionError("duplicate target read")):
                for field in ("target_allowed", "model_allowed", "fresh"):
                    setattr(store, field, False)
                    fresh = object()
                    reopened = _Volume(store._uri, fresh)
                    with self.assertRaises(PermissionError):
                        reopened.confirm(fresh, "one", QUESTION)
                    setattr(store, field, True)
                    self.assertEqual(reopened.confirm(fresh, "one", QUESTION), receipt)
                self.assertEqual(store.counts(), (1, 1, 1))

    def test_reconstruct_operator_context(self):
        with experiment(1) as (store, peer):
            store.suggest(peer, "one", QUESTION)
            receipt = store.confirm(peer, "one", QUESTION)
            # Trusted harness recreates the same principal with a fresh session.
            fresh = object()
            reopened = type(store)(store._uri, fresh)
            with self.assertRaises(PermissionError):
                reopened.confirm(peer, "one", QUESTION)
            self.assertEqual(reopened.confirm(fresh, "one", QUESTION), receipt)
            reopened.revoke()
            with self.assertRaises(PermissionError):
                type(store)(store._uri, fresh).confirm(fresh, "one", QUESTION)
            self.assertEqual(reopened.counts(), (1, 1, 1))

    def test_failed_insert_rolls_back_deduction(self):
        with experiment(1) as (store, peer):
            with store._transaction() as db:
                db.execute("""CREATE TRIGGER interrupt BEFORE INSERT ON dispatch
                              BEGIN SELECT RAISE(ABORT, 'fixture failure'); END""")
            with self.assertRaises(sqlite3.IntegrityError):
                store.suggest(peer, "one", QUESTION)
            self.assertEqual(store.counts(), (0, 0, 0))

    def test_duplicate_at_exhausted_quota(self):
        with experiment(1) as (store, peer):
            args = peer, "one", QUESTION
            with self.assertRaisesRegex(PermissionError, "missing"):
                store.confirm(*args)
            self.assertEqual(store.suggest(*args), QUESTION)
            self.assertEqual(store.counts(), (1, 0, 1))
            first = store.confirm(*args)
            self.assertEqual(first, Receipt("one", 1, "fixture-memory-v1"))
            store.suggest(*args)
            self.assertEqual(store.confirm(*args), first)
            with self.assertRaisesRegex(PermissionError, "quota"):
                store.suggest(peer, "two", QUESTION)
            self.assertEqual(store.counts(), (1, 1, 1))
        with self.assertRaises(sqlite3.OperationalError):
            store.counts()

    def test_interrupted_transactions_reopen_and_retry(self):
        for confirming in (False, True):
            for point in ("before_commit", "after_commit"):
                with self.subTest(confirming=confirming, point=point), experiment(1) as pair:
                    store, peer = pair
                    args = peer, "retry", QUESTION
                    if confirming:
                        store.suggest(*args)
                    operation = store.confirm if confirming else store.suggest
                    with self.assertRaises(Interrupted):
                        operation(*args, failure=point)
                    committed = int(point == "after_commit")
                    expected = (1, committed, 1) if confirming else (committed, 0, committed)
                    self.assertEqual(store.counts(), expected)
                    store.suggest(*args)
                    self.assertEqual(store.confirm(*args).sequence, 1)
                    self.assertEqual(store.counts(), (1, 1, 1))

    def test_revoked_after_lost_reply(self):
        with experiment(2) as (store, peer):
            args = peer, "one", QUESTION
            store.suggest(*args)
            with self.assertRaises(Interrupted):
                store.confirm(*args, failure="after_commit")
            store.revoke()
            for operation in (store.suggest, store.confirm):
                for key in ("one", "new"):
                    with self.assertRaisesRegex(PermissionError, "^dispatch grant$"):
                        operation(peer, key, QUESTION)
            self.assertEqual(store.counts(), (1, 1, 1))

    def test_separate_permissions_and_freshness(self):
        with experiment(1) as (store, peer):
            args = peer, "one", QUESTION
            for field in ("fresh", "model_allowed"):
                setattr(store, field, 1)
                with self.assertRaises(PermissionError):
                    store.suggest(*args)
                setattr(store, field, True)
            self.assertEqual(store.counts(), (0, 0, 0))
            store.target_allowed = False
            store.suggest(*args)
            for reads in (0, 1):
                for field in ("target_allowed", "fresh", "model_allowed"):
                    setattr(store, field, False)
                    with self.assertRaises(PermissionError):
                        store.confirm(*args)
                    setattr(store, field, True)
                    self.assertEqual(store.counts(), (1, reads, 1))
                store.confirm(*args)

    def test_untrusted_context_and_changed_arguments(self):
        with experiment(2) as (store, peer), experiment(2) as (_, other):
            for operation in (store.suggest, store.confirm):
                for impostor in (other, None, {"approved": True}):
                    with self.assertRaises(PermissionError):
                        operation(impostor, "one", QUESTION)
                with self.assertRaises(PermissionError):
                    operation(peer, "one", QUESTION + "!")
                self.assertEqual(store.counts().reads, 0)
                operation(peer, "one", QUESTION)
            self.assertEqual(store.counts(), (1, 1, 1))

    def test_bounds(self):
        for quota in (-1, True, 1.0, LIMIT + 1, 2**64):
            with self.assertRaises(ValueError), experiment(quota):
                self.fail("invalid quota accepted")
        with experiment(0) as (store, peer):
            with self.assertRaisesRegex(PermissionError, "quota"):
                store.suggest(peer, "one", QUESTION)
            self.assertEqual(store.counts(), (0, 0, 0))
        with experiment(LIMIT) as (store, peer):
            for key in ("", "x" * 49, "a\n", False):
                with self.assertRaises(ValueError):
                    store.suggest(peer, key, QUESTION)
            self.assertEqual(store.counts(), (0, 0, 0))

    def test_concurrent_duplicate(self):
        with experiment(2) as (store, peer):
            def retry(key):
                store.suggest(peer, key, QUESTION)
                return store.confirm(peer, key, QUESTION)

            with ThreadPoolExecutor(max_workers=4) as pool:
                replies = list(pool.map(retry, ["one"] * 8))
            self.assertEqual(len(set(replies)), 1)
            self.assertEqual(retry("two").sequence, 2)
            self.assertEqual(store.counts(), (2, 2, 2))

    def test_concurrent_distinct_requests_compete_for_last_unit(self):
        with experiment(1) as (store, peer):
            def attempt(key):
                try:
                    store.suggest(peer, str(key), QUESTION)
                except PermissionError as error:
                    self.assertEqual(str(error), "quota")
                    return 0
                return 1

            with ThreadPoolExecutor(max_workers=4) as pool:
                self.assertEqual(sum(pool.map(attempt, range(8))), 1)
            self.assertEqual(store.counts(), (1, 0, 1))
