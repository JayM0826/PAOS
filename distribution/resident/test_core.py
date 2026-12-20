"""Linux host integration against real Rust Core. / Linux 主机上的真实 Rust 核心联验。"""
from contextlib import closing
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

from ..assistant import core as pipe
from ..fabric import enroll
from . import core, identity


@unittest.skipUnless(sys.platform == "linux" and os.environ.get("PAOS_CORE_CLI"),
                     "requires unprivileged Linux and PAOS_CORE_CLI")
class ResidentCore(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.credentials = Path(tmp.name).resolve()
        enroll.provision(cls.credentials, approve=True)

    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.db = self.root / "core.db"
        self.enterContext(patch.object(pipe, "CLI", os.environ["PAOS_CORE_CLI"]))
        self.enterContext(patch.multiple(identity, ROOT=self.root, STATE=self.credentials / "desktop"))
        self.enterContext(patch.dict(os.environ, RESIDENT_FRESH="1"))

    def reboot(self, role="desktop"):
        os.environ["RESIDENT_FRESH"] = "0"
        identity.boot(role)
        return core.Ledger(role)

    def test_admission_and_rotation_preserve_budget(self):
        user = identity.boot("desktop")
        op = Mock(return_value="desktop")
        with core.Ledger("desktop") as ledger:
            self.assertIsNone(ledger.latest)
            self.assertFalse(ledger.blocked or ledger.authorized())
            self.assertRaises(core.CoreError, ledger.execute, op)
            op.assert_not_called()
            user.allow()
            self.assertEqual(ledger.execute(op), "desktop")
            user.rotate()
            self.assertRaises(core.CoreError, ledger.execute, op)
            op.assert_called_once()
            self.assertEqual(ledger.remaining, core.BUDGET - 1)
        with self.reboot() as ledger:
            self.assertEqual(ledger.history, ("desktop",))
            self.assertRaises(core.CoreError, ledger.execute, op)
            identity.read("desktop").allow()
            self.assertEqual(ledger.execute(lambda: "equal"), "equal")
            self.assertEqual((ledger.completed, ledger.latest), (2, "equal"))
            self.assertFalse(ledger.authorized())

    def test_claim_and_reservation_visible_before_callback(self):
        identity.boot("desktop").allow()
        with core.Ledger("desktop") as ledger:
            def operation():
                self.assertTrue(ledger.authorized())
                self.assertRaises(core.CoreError, ledger.execute, self.fail)
                self.assertRaises(identity.IdentityError, identity.read("desktop").revoke)
                with pipe.Client(self.db, identity.read("desktop").domain, read_only=True) as other:
                    self.assertEqual(other.call("inspect", id="comparison.1")["state"], "RUNNING")
                    hold = other.call("hold", account="resident", invocation="call.1")
                    self.assertEqual((hold["state"], hold["ceiling"]), ("STARTED", 1))
                    self.assertEqual(other.call("balance", account="resident")["remaining"],
                                     core.BUDGET - 1)
                return "edge"

            self.assertEqual(ledger.execute(operation), "edge")
            with self.assertRaises(BlockingIOError), core.Ledger("desktop"):
                self.fail("second worker acquired ledger")
            self.assertRaises(pipe.Denied, ledger._client.call, "check", id="comparison.1", index=0)

    def test_edge_uncertain_receipt_never_reissued(self):
        identity.STATE = self.credentials / "edge"
        identity.boot("edge")
        action = Mock(side_effect=TimeoutError)
        with core.Ledger("edge") as ledger:
            ledger.execute(lambda: "desktop")
            self.assertRaises(TimeoutError, ledger.execute, action)
            self.assertTrue(ledger.blocked)
            self.assertRaises(core.CoreError, ledger.execute, action)
        for _ in range(2):
            with self.reboot("edge") as ledger:
                self.assertEqual((ledger.history, ledger.remaining), (("desktop",), core.BUDGET - 2))
                self.assertTrue(ledger.blocked)
                self.assertRaises(core.CoreError, ledger.execute, action)
                self.assertEqual(ledger._client.call("inspect", id="comparison.2")["state"], "UNKNOWN")
                hold = ledger._client.call("hold", account="resident", invocation="call.2")
                self.assertEqual(hold["state"], "STARTED")
        action.assert_called_once()

    def test_real_core_exit_after_effect_does_not_retry(self):
        identity.boot("desktop").allow()
        op = Mock(return_value="edge")
        with self.assertRaises(core.CoreError), core.Ledger("desktop") as ledger:
            def lost():
                winner = op()
                ledger._client.proc.kill()
                ledger._client.proc.wait(timeout=5)
                return winner

            ledger.execute(lost)
        with self.reboot() as ledger:
            self.assertTrue(ledger.blocked)
            self.assertRaises(core.CoreError, ledger.execute, op)
        op.assert_called_once()

    def test_lost_reply_after_committed_finish_restores_once(self):
        identity.boot("desktop").allow()
        with core.Ledger("desktop") as ledger:
            write = ledger._write

            def lose_finish(op, **args):
                write(op, **args)
                if op == "finish":
                    raise core.CoreError("final reply lost")

            with patch.object(ledger, "_write", side_effect=lose_finish):
                self.assertRaises(core.CoreError, ledger.execute, lambda: "equal")
            self.assertTrue(ledger.blocked)
        with self.reboot() as ledger:
            self.assertEqual((ledger.history, ledger.remaining), (("equal",), core.BUDGET - 1))
            self.assertFalse(ledger.blocked)

    def test_orphan_grant_blocks_resume(self):
        identity.boot("desktop").allow()
        with core.Ledger("desktop") as ledger:
            ledger._write("grant", id="grant.1", actor="operator", service="comparison",
                          task="comparison.1")
        with self.reboot() as ledger:
            self.assertTrue(ledger.blocked)
            self.assertRaises(core.CoreError, ledger.execute, self.fail)

    def test_lost_replies_never_repeat_work(self):
        for cut in ("grant", "submit", "claim", "reserve", "start_hold", "settle"):
            with (self.subTest(cut=cut), tempfile.TemporaryDirectory() as path,
                  patch.object(identity, "ROOT", Path(path).resolve()),
                  patch.dict(os.environ, RESIDENT_FRESH="1")):
                identity.boot("desktop").allow()
                operation = Mock(return_value="equal")
                with core.Ledger("desktop") as ledger:
                    call = ledger._client.call

                    def lose_reply(op, **args):
                        result = call(op, **args)
                        if op == cut:
                            raise core.CoreError("reply lost")
                        return result

                    with patch.object(ledger._client, "call", side_effect=lose_reply):
                        self.assertRaises(core.CoreError, ledger.execute, operation)
                    self.assertTrue(ledger.blocked)
                for _ in range(2):
                    with self.reboot() as ledger:
                        self.assertTrue(ledger.blocked)
                        self.assertEqual(ledger.completed, 0)
                        used = int(cut in ("reserve", "start_hold", "settle"))
                        self.assertEqual(ledger.remaining, core.BUDGET - used)
                        self.assertRaises(core.CoreError, ledger.execute, operation)
                self.assertEqual(operation.call_count, int(cut == "settle"))

    def test_bad_winner_not_recorded_as_success(self):
        identity.boot("desktop").allow()
        with core.Ledger("desktop") as ledger:
            self.assertRaises(core.CoreError, ledger.execute, lambda: "LOW")
        with self.reboot() as ledger:
            self.assertTrue(ledger.blocked)
            self.assertEqual((ledger.completed, ledger.remaining), (0, core.BUDGET - 1))

    def test_mismatched_receipt_or_invocation_denied(self):
        identity.boot("desktop").allow()
        with core.Ledger("desktop") as ledger:
            ledger.execute(lambda: "edge")
        for change in ("UPDATE steps SET result='desktop'", "UPDATE holds SET binding=?"):
            with closing(sqlite3.connect(self.db)) as db, db:
                db.execute("UPDATE steps SET result='edge'")
                db.execute(change, ("b" * 64,) if "?" in change else ())
            with self.assertRaises(core.CoreError), self.reboot():
                self.fail("invalid receipt accepted")

    def test_lost_db_and_unsafe_path_never_reinitialized(self):
        identity.boot("desktop")
        with core.Ledger("desktop"):
            pass
        self.db.chmod(0o644)
        with self.assertRaises(core.CoreError), self.reboot():
            self.fail("unsafe store accepted")
        self.db.unlink()
        (self.root / "core.lock").unlink()
        with self.assertRaises(core.CoreError), self.reboot():
            self.fail("silently reset")
        self.assertFalse(self.db.exists())

    def test_first_boot_marker_consumed(self):
        identity.boot("desktop")
        with core.Ledger("desktop"):
            pass
        self.db.unlink()
        (self.root / "core.lock").unlink()
        with self.assertRaises(core.CoreError), core.Ledger("desktop"):
            self.fail("budget reset in one boot")
        self.assertFalse(self.db.exists())

    def test_wrong_enrollment_denied_within_same_domain(self):
        identity.boot("desktop")
        with core.Ledger("desktop"):
            pass
        second = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        with (patch.multiple(identity, ROOT=second, STATE=self.credentials / "edge"),
              patch.dict(os.environ, RESIDENT_FRESH="1")):
            identity.boot("edge")
            (second / "core.lock").touch(mode=0o600)
            (second / "core.db").write_bytes(self.db.read_bytes())
            (second / "core.db").chmod(0o600)
            with self.assertRaises(core.CoreError), self.reboot("edge"):
                self.fail("desktop database accepted by edge")

    def test_repeated_use_reopens_and_exhaustion(self):
        identity.boot("desktop").allow()
        # Use a smaller quota only for this test. / 仅在本测试中缩小配额。
        with patch.object(core, "BUDGET", 111):
            with core.Ledger("desktop") as ledger:
                for _ in range(101):
                    ledger.execute(lambda: "edge")
            for number in range(101, 111):
                with self.reboot() as ledger:
                    self.assertEqual(ledger.history, ("edge",) * number)
                    self.assertEqual(ledger.remaining, 111 - number)
                    ledger.execute(lambda: "edge")
            with self.reboot() as ledger:
                self.assertEqual((ledger.completed, ledger.remaining), (111, 0))
                self.assertTrue(ledger.blocked)
                self.assertRaises(core.CoreError, ledger.execute, self.fail)
