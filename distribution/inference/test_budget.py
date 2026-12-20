"""Disposable local ledgers only. / 只对临时本地账本做测试。"""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, contextmanager
from pathlib import Path
import os
import sqlite3
import stat
import subprocess
import sys
import tempfile
from threading import Barrier
import unittest
from unittest.mock import patch

from .budget import BudgetError, BudgetUncertain, Ledger


BIND = "ab" * 32
OTHER = "cd" * 32
LIMIT = 2**63 - 1
ROOT = Path(__file__).resolve().parents[2]


class Alias(str):
    pass


@contextmanager
def lost_commit(*, persisted):
    """Inject a failure either side of a real commit. / 在真实提交前后分别注入故障。"""
    attempts = []
    connect = sqlite3.connect

    class Fault(sqlite3.Connection):
        def execute(self, sql, *args):
            if sql != "COMMIT":
                return super().execute(sql, *args)
            attempts.append(sql)
            if persisted:
                super().execute(sql, *args)
            raise sqlite3.OperationalError("private storage failure")

    with patch.object(sqlite3, "connect", lambda *a, **kw: connect(*a, factory=Fault, **kw)):
        yield attempts


class BudgetTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve()
        self.path = str(self.root / "account #1.sqlite")
        self.db = Ledger(self.path, 100)

    def test_held_ceiling_and_single_reconciliation(self):
        self.db.reserve("one", BIND, 80)
        self.assertEqual(self.db.state("one"), "RESERVED")
        self.assertEqual(self.db.remaining(), 20)
        self.db.start("one", BIND)
        self.assertEqual(self.db.remaining(), 20)
        with self.assertRaises(BudgetError):
            self.db.reserve("two", OTHER, 21)
        self.db.settle("one", BIND, 33)
        reopened = Ledger(self.path, 100)
        reopened.settle("one", BIND, 33)
        self.assertEqual(reopened.state("one"), "SETTLED")
        self.assertEqual(self.db.remaining(), 67)
        for binding, actual in [(BIND, 34), (BIND, 32), (OTHER, 33)]:
            with self.assertRaises(BudgetError):
                reopened.settle("one", binding, actual)
        reopened.reserve("two", OTHER, 67)
        self.assertEqual(self.db.remaining(), 0)

    def test_binding_and_order(self):
        with self.assertRaises(BudgetError):
            self.db.state("none")
        self.db.reserve("one", BIND, 100)
        for method, args in [(self.db.settle, (BIND, 10)), (self.db.start, (OTHER,)),
                             (self.db.start, (BIND.upper(),)), (self.db.cancel, (OTHER,))]:
            with self.assertRaises(BudgetError):
                method("one", *args)
        self.assertEqual(self.db.state("one"), "RESERVED")
        self.db.start("one", BIND)
        for method, args in [(self.db.start, (BIND,)), (self.db.cancel, (BIND,)),
                             (self.db.settle, (OTHER, 10)), (self.db.settle, (BIND, 101))]:
            with self.assertRaises(BudgetError):
                method("one", *args)
        self.assertEqual(self.db.state("one"), "STARTED")
        self.assertEqual(self.db.remaining(), 0)

    def test_cancel_releases_held_funds_once(self):
        self.db.reserve("one", BIND, 60)
        self.db.cancel("one", BIND)
        self.assertEqual(self.db.state("one"), "CANCELED")
        for method in [self.db.cancel, self.db.start]:
            with self.assertRaises(BudgetError):
                method("one", BIND)
        with self.assertRaises(BudgetError):
            self.db.settle("one", BIND, 0)
        self.assertEqual(self.db.remaining(), 100)

    def test_reserve_lost_commit_neither_retries_nor_assumes_outcome(self):
        for persisted in (False, True):
            with self.subTest(persisted=persisted), lost_commit(persisted=persisted) as attempts:
                with self.assertRaises(BudgetUncertain) as caught:
                    self.db.reserve("one", BIND, 80)
                self.assertNotIn("private", str(caught.exception))
                self.assertIsInstance(caught.exception, BudgetError)
                self.assertEqual(attempts, ["COMMIT"])
            self.assertEqual(Ledger(self.path, 100).remaining(), 20 if persisted else 100)

    def test_start_cancel_and_settlement_unconfirmed(self):
        self.db.reserve("sent", BIND, 60)
        self.db.reserve("other", OTHER, 40)
        for fn, args, state, remaining in [
            (self.db.start, ("sent", BIND), "STARTED", 0),
            (self.db.cancel, ("other", OTHER), "CANCELED", 40),
            (self.db.settle, ("sent", BIND, 15), "SETTLED", 85),
        ]:
            with lost_commit(persisted=True) as attempts:
                with self.assertRaises(BudgetUncertain):
                    fn(*args)
                self.assertEqual(attempts, ["COMMIT"])
            self.assertEqual(self.db.state(args[0]), state)
            self.assertEqual(self.db.remaining(), remaining)

    def test_known_denials_do_not_report_uncertain_commit(self):
        self.db.reserve("one", BIND, 80)
        with lost_commit(persisted=True) as attempts:
            for fn, args in [(self.db.reserve, ("over", OTHER, 21)),
                             (self.db.reserve, ("one", BIND, 10)),
                             (self.db.start, ("one", OTHER))]:
                with self.assertRaises(BudgetError) as caught:
                    fn(*args)
                self.assertNotIsInstance(caught.exception, BudgetUncertain)
            self.assertEqual(attempts, [])
        self.assertEqual(self.db.state("one"), "RESERVED")

    def test_invocation_is_never_reusable(self):
        for identity in ["reserved", "started", "settled", "canceled"]:
            self.db.reserve(identity, BIND, 5)
            if identity == "canceled":
                self.db.cancel(identity, BIND)
            if identity in ("started", "settled"):
                self.db.start(identity, BIND)
            if identity == "settled":
                self.db.settle(identity, BIND, 3)
            for binding, amount in [(BIND, 5), (BIND, 0), (OTHER, 5)]:
                with self.assertRaises(BudgetError):
                    Ledger(self.path, 100).reserve(identity, binding, amount)
        self.assertEqual(self.db.remaining(), 87)

    def test_process_exit_does_not_reset_start_or_cap(self):
        # Crash after the durable start without ever reporting a provider outcome.
        # 持久化派发状态后立即退出，模拟未收到供应商回执。
        source = """
import os, sys
from distribution.inference.budget import Ledger
db = Ledger(sys.argv[1], 100)
db.reserve('waiting', 'ab' * 32, 10)
db.reserve('sent', 'ab' * 32, 90)
db.start('sent', 'ab' * 32)
os._exit(0)
"""
        subprocess.run([sys.executable, "-EsB", "-c", source, self.path],
                       cwd=ROOT, stdin=subprocess.DEVNULL, timeout=30, check=True)
        for cap in (99, 101):
            with self.assertRaises(BudgetError):
                Ledger(self.path, cap)
        restarted = Ledger(self.path, 100)
        self.assertEqual(restarted.state("waiting"), "RESERVED")
        self.assertEqual(restarted.state("sent"), "STARTED")
        self.assertEqual(restarted.remaining(), 0)
        with self.assertRaises(BudgetError):
            restarted.start("sent", BIND)
        with self.assertRaises(BudgetError):
            restarted.cancel("sent", BIND)
        restarted.settle("sent", BIND, 51)
        self.assertEqual(self.db.remaining(), 39)

    def test_integer_boundaries_and_zero_cost(self):
        for cap in (0, LIMIT):
            db = Ledger(str(self.root / str(cap)), cap)
            db.reserve("x" * 64, BIND, cap)
            db.start("x" * 64, BIND)
            db.settle("x" * 64, BIND, cap)
            self.assertEqual(db.remaining(), 0)
            db.reserve("local", OTHER, 0)
            with self.assertRaises(BudgetError):
                db.reserve("cloud", OTHER, 1)

    def test_strict_amounts(self):
        self.db.reserve("active", BIND, 50)
        self.db.start("active", BIND)
        for amount in [False, True, -1, 0.0, "1", LIMIT + 1, None]:
            with self.subTest(amount=amount):
                with self.assertRaises(BudgetError):
                    Ledger(str(self.root / "bad"), amount)
                with self.assertRaises(BudgetError):
                    self.db.reserve("bad", BIND, amount)
                with self.assertRaises(BudgetError):
                    self.db.settle("active", BIND, amount)
        self.assertEqual(self.db.state("active"), "STARTED")
        self.assertEqual(self.db.remaining(), 50)

    def test_reject_noncanonical_keys_without_disclosing_values(self):
        self.assertNotIn(self.path, repr(self.db))
        for invalid in ["", "a" * 65, "one\n", "a/b", "汉", b"x", 3, None, Alias("one")]:
            with self.assertRaises(BudgetError):
                self.db.reserve(invalid, BIND, 1)
        for invalid in ["a" * 63, "X" * 64, BIND + "\n", None, Alias(BIND), BIND.encode()]:
            with self.assertRaises(BudgetError) as error:
                self.db.reserve("private-value", invalid, 1)
            self.assertNotIn("private-value", str(error.exception))
            self.assertNotIn(BIND, str(error.exception))

    def test_reject_special_or_unrecognized_files(self):
        for path in [":memory:", "file:account?mode=memory", "", None, self.root,
                     str(self.root), "\x00", str(self.root / "missing" / "x")]:
            with self.assertRaises(BudgetError):
                Ledger(path, 10)
        unknown = self.root / "unknown"
        for data in (b"", b"unrecognized"):
            unknown.write_bytes(data)
            with self.assertRaises(BudgetError):
                Ledger(str(unknown), 10)
            self.assertEqual(unknown.read_bytes(), data)

    @unittest.skipUnless(os.name == "posix", "POSIX aliases and permissions")
    def test_private_file_without_aliases(self):
        self.assertEqual(stat.S_IMODE(os.stat(self.path).st_mode), 0o600)
        alias = self.root / "alias"
        alias.symlink_to(self.path)
        with self.assertRaises(BudgetError):
            Ledger(str(alias), 100)
        alias.unlink()
        os.link(self.path, alias)
        with self.assertRaises(BudgetError):
            self.db.reserve("bad", BIND, 10)

    def test_never_reinitialize_on_loss_or_replacement(self):
        self.db.reserve("one", BIND, 80)
        os.unlink(self.path)
        with self.assertRaises(BudgetError):
            self.db.remaining()
        self.assertFalse(Path(self.path).exists())
        new = Ledger(self.path, 100)
        with self.assertRaises(BudgetError):
            self.db.reserve("two", BIND, 100)
        self.assertEqual(new.remaining(), 100)

    def test_invalidated_account_or_schema_stops_writes(self):
        with closing(sqlite3.connect(self.path)) as db:
            db.execute("DELETE FROM account")
            db.commit()
            with self.assertRaises(BudgetError):
                self.db.reserve("one", BIND, 80)
            with self.assertRaises(BudgetError):
                Ledger(self.path, 100)
            db.execute("DROP TABLE intents")
            db.commit()
            with self.assertRaises(BudgetError):
                self.db.remaining()

    def test_inconsistent_balance_stops_an_existing_reservation(self):
        self.db.reserve("pending", BIND, 70)
        self.db.reserve("other", OTHER, 30)
        with closing(sqlite3.connect(self.path)) as db:
            db.execute("UPDATE intents SET ceiling=31 WHERE invocation='other'")
            db.commit()
            with self.assertRaises(BudgetError):
                self.db.start("pending", BIND)
            self.assertEqual(db.execute("SELECT state FROM intents WHERE invocation='pending'").fetchone(),
                             ("RESERVED",))

    def race(self, action, n=8):
        handles = [Ledger(self.path, 100) for _ in range(n)]
        barrier = Barrier(n, timeout=15)

        def worker(index):
            barrier.wait()
            try:
                action(handles[index], index)
                return True
            except BudgetError:
                return False

        with ThreadPoolExecutor(max_workers=n) as pool:
            return list(pool.map(worker, range(n)))

    def test_concurrent_reservations_cannot_overdraw(self):
        wins = self.race(lambda db, i: db.reserve(f"plan-{i}", BIND, 30))
        self.assertEqual(sum(wins), 3)
        self.assertEqual(self.db.remaining(), 10)

    def test_duplicate_reservation_start_and_receipt(self):
        self.assertEqual(sum(self.race(lambda db, _: db.reserve("one", BIND, 80))), 1)
        self.assertEqual(sum(self.race(lambda db, _: db.start("one", BIND))), 1)
        self.assertTrue(all(self.race(lambda db, _: db.settle("one", BIND, 30))))
        self.assertEqual(self.db.remaining(), 70)

    def test_cancel_vs_start_and_conflicting_receipts(self):
        self.db.reserve("one", BIND, 90)
        race = self.race(lambda db, i: (db.cancel if i == 0 else db.start)("one", BIND), 2)
        self.assertEqual(sum(race), 1)
        self.assertEqual(self.db.remaining(), 100 if race[0] else 10)
        self.db.reserve("two", BIND, 10)
        self.db.start("two", BIND)
        receipts = self.race(lambda db, i: db.settle("two", BIND, i))
        self.assertEqual(sum(receipts), 1)
        self.assertEqual(self.db.remaining(), (100 if race[0] else 10) - receipts.index(True))


if __name__ == "__main__":
    unittest.main()
