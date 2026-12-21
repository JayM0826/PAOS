"""In-memory fixtures only. / 仅使用内存合成数据。"""
from dataclasses import FrozenInstanceError
import json
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from . import history, reports


DOMAIN, ENROLLMENT = "a"*64, "b"*64
FIRST = ("desktop", 512, 55, (False, True))
SECOND = ("edge", 38, 38, (True, True))  # Different KiB, identical MiB. / 取整后相同。
THIRD = ("equal", 224, 224, (False, False))
PUBLIC = {"number", "winner", "desktop_mib", "edge_mib", "desktop_low", "edge_low"}


def reopen(rows, *, raw=None):
    device = SimpleNamespace(domain=DOMAIN, enrollment=ENROLLMENT)
    book = SimpleNamespace(role="desktop", history=tuple(row[0] for row in rows))
    if raw is None:
        raw = reports.encode(DOMAIN, ENROLLMENT, rows)
    records = reports.verify(raw, DOMAIN, ENROLLMENT, book.history)
    return reports.User(device, book, raw, records)


class HistoryTests(unittest.TestCase):
    def test_empty_and_single(self):
        empty = history.browse(reopen(()))
        self.assertEqual((empty.count, empty.page, empty.pages, empty.rows), (0, 0, 0, ()))
        self.assertIsNone(empty.current)
        with self.assertRaises(IndexError):
            empty.go(1)
        first = history.browse(reopen((FIRST,)))
        self.assertEqual((first.count, first.page, first.pages), (1, 1, 1))
        self.assertEqual(first.current, dict(number=1, winner="desktop", desktop_mib=512,
                                             edge_mib=55, desktop_low=False, edge_low=True))
        for view in (empty, first):
            self.assertFalse(view.has_older or view.has_newer)
            self.assertIs(view.older(), view)
            self.assertIs(view.newer(), view)

    def test_both_directions_and_partial_last_page(self):
        first = history.browse(reopen((FIRST, SECOND, THIRD, SECOND, THIRD)), size=2)
        self.assertEqual((first.count, first.size, first.pages), (5, 2, 3))
        self.assertTrue(first.has_older and not first.has_newer)
        second = first.older()
        self.assertTrue(second.has_older and second.has_newer)
        last = second.older()
        self.assertTrue(last.has_newer and not last.has_older)
        self.assertEqual([[r["number"] for r in page.rows] for page in (first, second, last)],
                         [[5, 4], [3, 2], [1]])
        self.assertEqual(first.go(3), last)
        self.assertEqual(last.newer().newer(), first)
        self.assertEqual(second.rows[-1]["winner"], "edge")
        self.assertIs(last.older(), last)

    def test_strict_bounds(self):
        user = reopen((FIRST, SECOND))
        view = history.browse(user)
        for invalid in (None, "1", True, False, 1.0, 0, -1, reports.MAX_REPORTS+1):
            with self.assertRaises(ValueError):
                history.browse(user, size=invalid)
            with self.assertRaises(IndexError):
                view.go(invalid)
        with self.assertRaises(IndexError):
            view.go(3)
        with self.assertRaises(FrozenInstanceError):
            view.page = 2

    def test_maximum_history_no_gaps(self):
        maximum = reports.MAX_REPORTS
        user = reopen((FIRST,) * maximum)
        view = history.browse(user, size=7)
        numbers = [r["number"] for n in range(1, view.pages+1) for r in view.go(n).rows]
        self.assertEqual(numbers, list(range(maximum, 0, -1)))
        self.assertEqual(len(history.browse(user, size=maximum).rows), maximum)

    def test_reboot_rebuilds_from_latest(self):
        rows = (FIRST, SECOND)
        original = reopen(rows)
        before = history.browse(original).older()
        after = history.browse(reopen(rows, raw=original._raw))
        self.assertEqual(after.page, 1)
        self.assertEqual(after.current["number"], 2)
        self.assertEqual(after.older().current, before.current)
        extended = history.browse(reopen(rows + (THIRD,)))
        self.assertEqual(extended.current["number"], 3)
        self.assertEqual(after.count, 2)

    def test_reject_untrusted_or_unsettled_history(self):
        user = reopen((FIRST,))
        with self.assertRaises(reports.ReportError):
            history.browse(user.latest)
        for owner, attr, value in ((user, "_blocked", True), (user, "_raw", user._raw+b" "),
                                   (user, "_domain", "c"*64), (user, "_enrollment", "d"*64),
                                   (user._book, "role", "edge"), (user._book, "history", ()),
                                   (user._book, "history", ("edge",))):
            with patch.object(owner, attr, value), self.assertRaises(reports.ReportError):
                history.browse(user)

    def test_only_public_copies_survive(self):
        user = reopen((FIRST, SECOND))
        view = history.browse(user)
        original = user.latest
        self.assertTrue(all(set(row) == PUBLIC for row in view.rows))
        view.current["desktop_mib"] = 0
        view.rows[0].clear()
        self.assertEqual(view.current, {k: original[k] for k in PUBLIC})
        self.assertEqual(user.latest, original)
        for hidden in (DOMAIN, ENROLLMENT, "summary_en", "summary_zh", "notification"):
            self.assertNotIn(hidden, json.dumps(view.rows))
        self.assertNotIn("winner", repr(view))
        user._records[-1]["winner"] = "equal"
        self.assertEqual(view.current["winner"], "edge")

    def test_paging_never_dispatches_or_reads_storage(self):
        user = reopen((FIRST, SECOND, THIRD))
        # The fixture's Core has only a role and history, no command channel.
        # 合成核心只有角色与结果列表，没有任务或推理入口。
        for target in ("builtins.open", "os.open", "subprocess.Popen", "socket.socket"):
            self.enterContext(patch(target, side_effect=AssertionError("unexpected I/O")))
        self.enterContext(patch.object(reports.User, "publish", side_effect=AssertionError))
        with patch.object(reports, "verify", wraps=reports.verify) as verify:
            view = history.browse(user)
            self.assertEqual(view.older().newer().current, view.current)
            self.assertEqual(view.go(3).current["number"], 1)
            verify.assert_called_once()
