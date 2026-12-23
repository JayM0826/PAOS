"""Disposable simulated state only. / 只用临时模拟状态。"""
from dataclasses import replace
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from . import action_receipt as journal, advice, reports


_CHILD = """
from dataclasses import replace
import os
from pathlib import Path
import sys
from unittest.mock import patch
from distribution.unified import action_receipt as journal, advice

root = Path(sys.argv[1])
scope, raw, history = advice._example(True)
scope = replace(scope, sampled_ns=int(sys.argv[2]))
mode = sys.argv[3]
if mode == "revoke":
    journal.revoke(root, scope)
elif mode == "crash":
    with patch.object(advice, "_indicator_double", side_effect=lambda *args: os._exit(27)):
        journal.deliver(root, scope, journal._approved(scope, raw, history))
elif mode == "match":
    journal.deliver(root, scope, journal._approved(scope, raw, history))
else:
    raise AssertionError
"""


@unittest.skipUnless(sys.platform == "linux" and os.geteuid() != 0, "unprivileged Linux")
class ActionReceipt(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve() / "journal"
        self.scope, self.raw, self.history = advice._example(True)
        journal.initialize(self.root, self.scope)

    def review(self, scope=None):
        return journal._approved(scope or self.scope, self.raw, self.history)

    def child(self, mode, code=0):
        result = subprocess.run([sys.executable, "-B", "-c", _CHILD, str(self.root),
                                 str(self.scope.sampled_ns), mode], timeout=15,
                                stdin=subprocess.DEVNULL, cwd=Path(__file__).resolve().parents[2])
        self.assertEqual(result.returncode, code)

    def denied(self, scope=None):
        scope = scope or self.scope
        with patch.object(advice, "_indicator_double") as show:
            self.assertRaises(PermissionError, journal.deliver, self.root, scope, self.review(scope))
            show.assert_not_called()

    def test_new_process_reopens_and_rejects_relabelled_task(self):
        self.child("match")
        row = journal.inspect(self.root, self.scope)
        self.assertEqual(row["state"], "matched")
        self.assertEqual(row["receipt"], list(advice._indicator_double(self.scope.session, 1, "LOW")))
        self.denied()
        self.denied(replace(self.scope, session="a"*32))
        self.assertRaises(FileExistsError, journal.initialize, self.root, self.scope)

    def test_revoked_in_other_process_after_approval(self):
        review = self.review()
        self.child("revoke")
        with patch.object(advice, "_indicator_double") as show:
            self.assertRaises(PermissionError, journal.deliver, self.root, self.scope, review)
            show.assert_not_called()
        self.assertEqual(journal.inspect(self.root, self.scope)["state"], "revoked")
        self.denied()

    def test_process_exit_during_delivery_blocks_new_work(self):
        self.child("crash", 27)
        row = journal.inspect(self.root, self.scope)
        self.assertEqual((row["state"], row["receipt"]), ("uncertain", None))
        self.denied()
        self.assertRaises(PermissionError, journal.revoke, self.root, replace(self.scope, number=2))
        self.assertRaises(PermissionError, journal.revoke, self.root, self.scope)

    def test_live_check_after_intent(self):
        review = self.review()
        publish = journal._publish

        def revoke(*args):
            publish(*args)
            review.revoke()

        with patch.object(journal, "_publish", revoke), patch.object(advice, "_indicator_double") as show:
            self.assertRaises(PermissionError, journal.deliver, self.root, self.scope, review)
            show.assert_not_called()
        self.denied()

    def test_mismatched_receipt_and_replay(self):
        with patch.object(advice, "_indicator_double", return_value=("ACK",)):
            self.assertRaises(PermissionError, journal.deliver, self.root, self.scope, self.review())
        self.assertEqual(journal.inspect(self.root, self.scope)["state"], "uncertain")
        self.denied()

    def test_incomplete_publication_stops_before_write(self):
        with patch.object(journal.os, "replace", side_effect=OSError), patch.object(
                advice, "_indicator_double") as show:
            self.assertRaises(OSError, journal.deliver, self.root, self.scope, self.review())
            show.assert_not_called()
        self.assertTrue((self.root / "pending").is_file())
        self.denied()

    def test_receipt_commit_failure_after_indicator(self):
        publish = journal._publish

        def fail_final(fd, owner, rows):
            if rows[-1]["state"] == "matched":
                raise OSError("publication failed")
            publish(fd, owner, rows)

        with patch.object(journal, "_publish", fail_final), patch.object(
                advice, "_indicator_double", wraps=advice._indicator_double) as show:
            self.assertRaises(OSError, journal.deliver, self.root, self.scope, self.review())
            show.assert_called_once()
        self.assertEqual(journal.inspect(self.root, self.scope)["state"], "uncertain")
        self.denied()

    def test_missing_and_truncated_files_never_recreated(self):
        path = self.root / journal._NAME
        path.write_bytes(b"{")
        self.denied()
        self.assertEqual(path.read_bytes(), b"{")
        path.unlink()
        self.denied()
        self.assertFalse(path.exists())

    def test_stale_or_unapproved_and_wrong_owner(self):
        self.assertRaises(PermissionError, journal.deliver, self.root, self.scope, advice.Review(self.scope))
        self.denied(replace(self.scope, edge_device="9"*16))
        review = self.review()
        with patch.object(advice, "monotonic_ns", return_value=self.scope.sampled_ns+advice._FRESH_NS):
            self.assertRaises(PermissionError, journal.deliver, self.root, self.scope, review)
        self.assertRaises(LookupError, journal.inspect, self.root, self.scope)

    def test_corrupted_receipt_even_with_updated_checksum(self):
        row = journal.deliver(self.root, self.scope, self.review())
        row["receipt"][1] = "STATE stale"
        (self.root / journal._NAME).write_bytes(journal._encode(journal._owner(self.scope), [row]))
        self.assertRaises(PermissionError, journal.inspect, self.root, self.scope)
        self.denied()

    def test_locked_or_aliased_store(self):
        with journal._locked(self.root, journal._owner(self.scope)):
            self.assertRaises(BlockingIOError, journal.revoke, self.root, self.scope)
        other = self.root.parent / "alias"
        other.hardlink_to(self.root / journal._NAME)
        self.denied()

    def test_next_independent_report(self):
        journal.revoke(self.root, self.scope)
        raw = reports.encode(self.scope.domain, self.scope.enrollment,
                             (("desktop", 300, 50, (False, True)), ("edge", 100, 220, (False, False))))
        second = replace(self.scope, digest=journal.sha256(raw).hexdigest(), number=2)
        review = advice.Review(second)
        proposal = review.propose(second, raw, ("desktop", "edge"))
        review.grant_indicator(second, proposal, "NORMAL")
        self.assertEqual(journal.deliver(self.root, second, review)["status"], "NORMAL")
        self.assertEqual(journal.inspect(self.root, self.scope)["state"], "revoked")
        self.denied()

    def test_demo(self):
        self.assertEqual(journal.run_demo(), dict(scope="offline", recovered="matched", receipts=3,
                                                  replay="denied", device_writes=0, external_calls=0))
