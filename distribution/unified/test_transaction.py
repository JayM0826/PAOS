"""Disposable journal interruption and replay tests. / 一次性日志中断与重放测试。"""

from hashlib import sha256
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from . import app_runtime, checkpoint, journal, transaction


_RAW = b'{"api":1,"id":"org.demo.meter","capability":"memory.read","view":"available_mib"}\n'
_PIN = sha256(_RAW).hexdigest()
_FILES = {"note": "before"}
_REPLY = dict(id="org.demo.meter", view="available_mib", task="app.1", value=0)


class Interrupted(Exception):
    pass


def cut(n):
    """Fail at the nth journal barrier. / 在指定的日志屏障中断。"""
    calls = []

    def hook(stage):
        calls.append(stage)
        if len(calls) == n:
            raise Interrupted()

    return hook


@unittest.skipUnless(sys.platform == "linux", "Linux journal / Linux 日志")
class Transactions(unittest.TestCase):
    def setUp(self):
        self.base = Path(self.enterContext(TemporaryDirectory()))
        self.run_app = self.enterContext(patch.object(app_runtime, "run", return_value=_REPLY))

    def fresh(self, name="disk"):
        self.path = self.base / name
        self.path.write_bytes(journal.blank())
        self.fd = self.enterContext(self.path.open("r+b")).fileno()
        self.assertIsNone(transaction.restore(self.fd))
        return transaction.initialize(self.fd, _RAW, _PIN, _FILES.copy())

    def reopen(self):
        with self.path.open("rb") as disk:
            return transaction.restore(disk.fileno())

    def blocked(self, state):
        calls = self.run_app.call_count
        for expected in (1, state["generation"]):
            with self.assertRaises(ValueError):
                transaction.execute(self.fd, expected)
            with self.assertRaises(ValueError):
                transaction.revoke(self.fd, expected, {})
        self.assertEqual(self.run_app.call_count, calls)
        self.assertEqual(self.reopen(), state)

    def test_initialization_and_generation(self):
        state = self.fresh()
        self.assertRegex(state["identity"], r"^[a-f0-9]{64}$")
        self.assertEqual(state, dict(generation=1, identity=state["identity"], app=_RAW.decode(),
                                     pin=_PIN, allowed=True, task="pending", result=None, files=_FILES))
        state["files"].clear()
        self.assertEqual(self.reopen()["files"], _FILES)
        with self.assertRaises(ValueError):
            transaction.initialize(self.fd, _RAW, _PIN, {})
        for expected in (0, False, True, 1.0, 2):
            with self.assertRaises(ValueError):
                transaction.execute(self.fd, expected)
            with self.assertRaises(ValueError):
                transaction.revoke(self.fd, expected, {})
        self.assertNotEqual(state["identity"], self.fresh("second")["identity"])
        self.run_app.assert_not_called()

    def test_unsettled_before_dispatch_and_done_after_receipt(self):
        first = self.fresh()

        def verify(raw, pin):
            self.assertEqual((raw, pin), (_RAW, _PIN))
            self.assertEqual(self.reopen(), dict(first, generation=2, task="uncertain", allowed=False))
            self.blocked(self.reopen())
            return _REPLY

        self.run_app.side_effect = verify
        events = []
        result = transaction.execute(self.fd, 1, events.append)
        self.assertEqual(events, ["prepared", "committed"] * 2)
        self.assertEqual(result, dict(first, generation=3, task="done", result=0, allowed=False))
        self.blocked(result)
        self.run_app.assert_called_once_with(_RAW, _PIN)

    def test_every_execute_barrier(self):
        # The first prepared intent cannot have issued a call. Once committed,
        # restart never dispatches the same task. / 意图提交后重启不重放。
        for n, task, generation, calls in ((1, "pending", 1, 0), (2, "uncertain", 2, 0),
                                           (3, "uncertain", 2, 1), (4, "done", 3, 1)):
            first = self.fresh(str(n))
            self.run_app.reset_mock()
            with self.assertRaises(Interrupted):
                transaction.execute(self.fd, 1, cut(n))
            recovered = self.reopen()
            self.assertEqual(recovered, dict(first, generation=generation, task=task,
                                             allowed=n == 1, result=0 if n == 4 else None))
            self.assertEqual(self.run_app.call_count, calls)
            if n != 1:
                self.blocked(recovered)

    def test_revoke_in_one_publication(self):
        for n in (1, 2, 3):
            first = self.fresh(str(n))
            files = {"draft": "after"}
            cancelled = dict(first, generation=2, task="cancelled", allowed=False, files=files)
            if n < 3:
                with self.assertRaises(Interrupted):
                    transaction.revoke(self.fd, 1, files, cut(n))
            else:
                self.assertEqual(transaction.revoke(self.fd, 1, files), cancelled)
            if n == 1:
                self.assertEqual(self.reopen(), first)
            else:
                self.blocked(cancelled)
        self.run_app.assert_not_called()

    def test_invalid_files_and_inconsistent_generation(self):
        first = self.fresh()
        with self.assertRaises(ValueError):
            transaction.revoke(self.fd, 1, {"../other": "x"})
        self.assertEqual(self.reopen(), first)
        journal.commit(self.fd, 1, checkpoint.encode(first))
        with self.assertRaises(ValueError):
            transaction.restore(self.fd)
        with self.assertRaises(ValueError):
            transaction.execute(self.fd, 1)
        self.run_app.assert_not_called()

    def test_worker_or_receipt_failure(self):
        for n, reply in enumerate((OSError(), {}, dict(_REPLY, task="app.2"), dict(_REPLY, id="x"),
                                   dict(_REPLY, view="total_mib"), dict(_REPLY, extra="x"),
                                   dict(_REPLY, value=False), dict(_REPLY, value=-1))):
            first = self.fresh(str(n))
            self.run_app.side_effect = [reply]
            with self.assertRaises((OSError, ValueError)):
                transaction.execute(self.fd, 1)
            self.blocked(dict(first, generation=2, task="uncertain", allowed=False))


@unittest.skipUnless(sys.platform == "linux" and os.getenv("PAOS_CORE_CLI")
                     and os.geteuid() != 0, "ordinary Linux Core / Linux 普通用户核心")
class RustTransaction(unittest.TestCase):
    def test_private_core_task_and_reopen(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "disk"
            path.write_bytes(journal.blank())
            raw = _RAW.replace(b"available_mib", b"total_mib")
            launch = app_runtime.run
            with path.open("r+b") as disk, patch.object(
                    app_runtime, "run", side_effect=lambda r, p: launch(r, p, cli=os.environ["PAOS_CORE_CLI"])) as run:
                first = transaction.initialize(disk.fileno(), raw, sha256(raw).hexdigest(), {})
                done = transaction.execute(disk.fileno(), first["generation"])
                run.assert_called_once_with(raw, first["pin"])
            with path.open("rb") as disk:
                self.assertEqual(transaction.restore(disk.fileno()), done)
            self.assertGreater(done["result"], 0)
            self.assertEqual(done["task"], "done")
