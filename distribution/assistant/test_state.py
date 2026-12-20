"""Guest persistence on private, disposable Linux directories.
仅使用 Linux 临时私有目录模拟来宾持久状态。
"""
from contextlib import closing
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest

from ..inference.budget import Ledger
from .intelligence import route
from .state import Receipt, StateError, Store


_OWNER = "ab" * 32
_RECEIPT = Receipt("compare", 64000, 14000, 64000, "LOW", "desktop", 350, 650)


def _settle(root, query="compare"):
    ledger = Ledger(str(Path(root) / "budget.db"), 1000)
    ids = [f"assistant.eval.{n}" for n in range(1, 7)] + ["assistant." + query]
    for n, name in enumerate(ids):
        binding = f"{n:064x}"
        ledger.reserve(name, binding, 320)
        ledger.start(name, binding)
        ledger.settle(name, binding, 50)
    return ledger


def _change(path, sql):
    with closing(sqlite3.connect(path)) as conn:
        with conn:
            conn.execute(sql)


class StateTests(unittest.TestCase):
    def session(self, *, on_disk=False):
        # Keep the many independent malformed-ledger fixtures cheap.
        # 大量独立的异常账本夹具使用临时内存盘。
        folder = tempfile.TemporaryDirectory(prefix="state #", dir=None if on_disk else "/dev/shm")
        self.addCleanup(folder.cleanup)
        root = str(Path(folder.name).resolve(strict=True))
        return root, Store(root, _OWNER)

    def test_live_route_then_read_only_recovery(self):
        for query, code in (("compare device memory", "compare"), ("show memory usage", "show")):
            with self.subTest(code=code):
                root, store = self.session(on_disk=True)
                self.assertFalse(store.authorized())
                store.begin()
                self.assertTrue(store.authorized())
                cost, remaining = route(query, root, store.authorized)
                receipt = Receipt(code, 0, 786432, 786432, "NORMAL", "edge", cost, remaining)
                store.commit(receipt)
                self.assertFalse(store.authorized())
                with self.assertRaises(StateError):
                    store.commit(receipt)
                saved = {path.name: path.read_bytes() for path in Path(root).iterdir()}
                restored = Store(root, _OWNER)
                self.assertEqual(restored.restore(), receipt)
                self.assertFalse(restored.authorized())
                with self.assertRaises(StateError):
                    restored.begin()
                self.assertEqual(saved.keys(), {"state.db", "budget.db"})
                self.assertEqual(saved, {path.name: path.read_bytes() for path in Path(root).iterdir()})

    def test_only_original_store_can_complete(self):
        root, store = self.session()
        store.begin()
        _settle(root)
        for owner in (_OWNER, "cd" * 32):
            handle = Store(root, owner)
            self.assertFalse(handle.authorized())
            with self.assertRaises(StateError):
                handle.begin()
            with self.assertRaises(StateError):
                handle.commit(_RECEIPT)
            with self.assertRaises(StateError):
                handle.restore()
        store.commit(_RECEIPT)
        with self.assertRaises(StateError):
            Store(root, "cd" * 32).restore()
        self.assertEqual(Store(root, _OWNER).restore(), _RECEIPT)

    def test_exclusive_start_and_stale_grant(self):
        root, first = self.session()
        second = Store(root, _OWNER)

        def start(store):
            try:
                store.begin()
                return True
            except StateError:
                return False

        with ThreadPoolExecutor(max_workers=2) as workers:
            started = list(workers.map(start, (first, second)))
        self.assertEqual(sorted(started), [False, True])
        self.assertEqual([first.authorized(), second.authorized()], started)
        _change(Path(root, "state.db"), "UPDATE task SET grant_state='REVOKED'")
        self.assertFalse(first.authorized() or second.authorized())
        _change(Path(root, "state.db"), "UPDATE task SET grant_state='PENDING'")
        self.assertFalse(first.authorized() or second.authorized())
        with self.assertRaises(StateError):
            Store(root, _OWNER).restore()

    def test_unknown_storage_is_not_initialized_by_recovery(self):
        root, store = self.session()
        for owner in ("", "ABC", "g" * 64, "A" * 64, None):
            with self.assertRaises(StateError):
                Store(root, owner)
        with self.assertRaises(StateError):
            store.restore()
        self.assertEqual(list(Path(root).iterdir()), [])
        Path(root, "unknown").touch()
        with self.assertRaises(StateError):
            Store(root, _OWNER).begin()

    def test_reject_shared_or_aliased_storage(self):
        root, store = self.session()
        Path(root).chmod(0o755)
        with self.assertRaises(StateError):
            store.begin()
        for name in ("state.db", "budget.db"):
            for alias in ("hardlink", "symlink", "extra", "permissions", "missing"):
                with self.subTest(name=name, alias=alias):
                    root, store = self.session()
                    store.begin()
                    _settle(root)
                    store.commit(_RECEIPT)
                    file = Path(root, name)
                    sibling, _ = self.session()
                    other = Path(sibling, "linked")
                    if alias == "hardlink":
                        os.link(file, other)
                    elif alias == "symlink":
                        file.rename(other)
                        file.symlink_to(other)
                    elif alias == "extra":
                        Path(root, name + "-journal").touch()
                    elif alias == "permissions":
                        file.chmod(0o644)
                    else:
                        file.unlink()
                    with self.assertRaises(StateError):
                        Store(root, _OWNER).restore()
                    if alias == "missing":
                        self.assertFalse(file.exists())

    def test_reject_wal_before_opening_either_database(self):
        for name in ("state.db", "budget.db"):
            with self.subTest(name=name):
                root, store = self.session()
                store.begin()
                _settle(root)
                store.commit(_RECEIPT)
                with closing(sqlite3.connect(Path(root, name))) as db:
                    self.assertEqual(db.execute("PRAGMA journal_mode=WAL").fetchone(), ("wal",))
                before = {p.name: p.read_bytes() for p in Path(root).iterdir()}
                self.assertEqual(before.keys(), {"state.db", "budget.db"})
                with self.assertRaises(StateError):
                    Store(root, _OWNER).restore()
                self.assertEqual(before, {p.name: p.read_bytes() for p in Path(root).iterdir()})

    def test_edge_status_must_be_possible_for_an_accepted_total(self):
        for edge, status, allowed in ((0, "NORMAL", False), (1638, "NORMAL", False),
                                      (1639, "NORMAL", True), (157286, "LOW", True),
                                      (157287, "LOW", False), (786432, "LOW", False)):
            with self.subTest(edge=edge, status=status):
                root, store = self.session()
                store.begin()
                _settle(root)
                receipt = replace(_RECEIPT, edge=edge, status=status,
                                  winner="edge" if edge > 64000 else "desktop")
                if allowed:
                    store.commit(receipt)
                    self.assertEqual(Store(root, _OWNER).restore(), receipt)
                else:
                    with self.assertRaises(StateError):
                        store.commit(receipt)
                    self.assertFalse(store.authorized())

    def test_reject_bad_receipt_and_consume_live_approval(self):
        for changes in ({"winner": "server"}, {"query": "free text"}, {"desktop": True},
                        {"server": 786433}, {"edge": -1}, {"status": "OK"},
                        {"cost": 350.0}, {"remaining": 649}):
            with self.subTest(changes=changes):
                root, store = self.session()
                store.begin()
                _settle(root)
                with self.assertRaises(StateError):
                    store.commit(replace(_RECEIPT, **changes))
                self.assertFalse(store.authorized())
                with self.assertRaises(StateError):
                    store.commit(_RECEIPT)
                with self.assertRaises(StateError):
                    Store(root, _OWNER).restore()

    def test_unsettled_intent_is_never_retried_or_released(self):
        root, store = self.session()
        store.begin()
        ledger = Ledger(str(Path(root) / "budget.db"), 1000)
        ledger.reserve("assistant.eval.1", "1" * 64, 320)
        ledger.start("assistant.eval.1", "1" * 64)
        with self.assertRaises(StateError):
            store.commit(_RECEIPT)
        with self.assertRaises(StateError):
            Store(root, _OWNER).restore()
        with self.assertRaises(StateError):
            Store(root, _OWNER).begin()
        self.assertEqual(ledger.state("assistant.eval.1"), "STARTED")
        self.assertEqual(ledger.remaining(), 680)

    def test_check_each_settlement_before_commit(self):
        for sql in ("UPDATE account SET cap=1100",
                    "UPDATE intents SET invocation='assistant.show' WHERE invocation='assistant.compare'",
                    "UPDATE intents SET ceiling=330",
                    "UPDATE intents SET binding=upper(hex(zeroblob(32)))",
                    "UPDATE intents SET actual=CASE WHEN invocation='assistant.eval.1' THEN 56 ELSE 49 END",
                    "INSERT INTO intents VALUES ('extra',hex(zeroblob(32)),0,'CANCELED',NULL)",
                    "CREATE TABLE unexpected (v TEXT)"):
            with self.subTest(sql=sql):
                root, store = self.session()
                store.begin()
                _settle(root)
                _change(Path(root, "budget.db"), sql)
                with self.assertRaises(StateError):
                    store.commit(_RECEIPT)
                self.assertFalse(store.authorized())

    def test_reject_changed_files_after_commit(self):
        for name, sql in (("state.db", "UPDATE task SET edge=14001"),
                          ("state.db", "UPDATE task SET grant_state='PENDING'"),
                          ("state.db", "UPDATE task SET status='NORMAL'"),
                          ("budget.db", "UPDATE intents SET binding=lower(hex(randomblob(32)))"),
                          ("budget.db", "DELETE FROM intents WHERE invocation='assistant.eval.3'")):
            with self.subTest(sql=sql):
                root, store = self.session()
                store.begin()
                _settle(root)
                store.commit(_RECEIPT)
                _change(Path(root, name), sql)
                with self.assertRaises(StateError):
                    Store(root, _OWNER).restore()

    def test_ledger_replacement_before_and_after_commit(self):
        for committed in (False, True):
            root, store = self.session()
            other, second = self.session()
            store.begin()
            second.begin()
            _settle(root)
            _settle(other)
            if committed:
                store.commit(_RECEIPT)
            shutil.copyfile(Path(other, "budget.db"), Path(root, "budget.db"))
            self.assertFalse(store.authorized())
            with self.assertRaises(StateError):
                Store(root, _OWNER).restore()

    def test_process_exit_around_commit(self):
        # Stop before or immediately after SQLite COMMIT, before the caller gets confirmation.
        # 在 SQLite 提交前后退出子进程，两种情形下调用者都收不到确认。
        child = """
import os, sqlite3, sys
from distribution.assistant.test_state import _OWNER, _RECEIPT, _settle, Store
root, phase = sys.argv[1:]
store = Store(root, _OWNER)
store.begin()
_settle(root)
original = sqlite3.connect
class ExitAtCommit(sqlite3.Connection):
    def execute(self, sql, *args):
        if sql == "COMMIT":
            if phase == "after":
                super().execute(sql, *args)
            os._exit(23)
        return super().execute(sql, *args)
sqlite3.connect = lambda *a, **kw: original(*a, factory=ExitAtCommit, **kw)
store.commit(_RECEIPT)
"""
        for phase in ("before", "after"):
            with self.subTest(phase=phase):
                root, recovered = self.session(on_disk=True)
                result = subprocess.run([sys.executable, "-B", "-c", child, root, phase],
                                        cwd=Path(__file__).resolve().parents[2], timeout=15)
                self.assertEqual(result.returncode, 23)
                if phase == "before":
                    with self.assertRaises(StateError):
                        recovered.restore()
                else:
                    self.assertEqual(recovered.restore(), _RECEIPT)
                self.assertFalse(recovered.authorized())
                with self.assertRaises(StateError):
                    Store(root, _OWNER).begin()
