"""Device page display and advice. / 设备页显示与提示。"""
from copy import deepcopy
from itertools import product
import unittest

from distribution.unified import devices


def snapshot(**changes):
    state = dict(page=2, approval=False, status="ready", edge=True, allowed=True,
                 device="0123456789abcdef", generation=1, boots=1, remaining=4,
                 completed=0, latest="none", blocked=False, worker=12,
                 route="online-fixture", credit=320)
    state.update(changes)
    return state


class DeviceTests(unittest.TestCase):
    def test_snapshot_only(self):
        state = snapshot()
        original = deepcopy(state)
        expected = (
            "Full ready  Edge seen",
            "Micro via Edge  No live status here",
            "Grant on  Core runs left 4",
            "Simulated uUSD left 320",
            "Esc twice then 3 to view assistant",
        )
        self.assertEqual(devices.lines(state), expected)
        self.assertEqual(state, original)
        self.assertEqual(devices.lines(snapshot(device="f" * 16, worker=33)), expected)

    def test_constraints_and_discovery(self):
        for changes, hint in (
            (dict(remaining=0, blocked=True), "budget"),
            (dict(credit=319, allowed=False), "budget"),
            (dict(blocked=True, allowed=False), "guard"),
            (dict(worker=0), "services"),
            (dict(edge=False), "network"),
            (dict(allowed=False), "access"),
        ):
            with self.subTest(changes=changes):
                self.assertIn(hint, devices.lines(snapshot(**changes))[-1])
        rows = devices.lines(snapshot(status="revoked", edge=False, allowed=False, blocked=True))
        self.assertEqual(rows[0], "Full revoked  Edge unseen  Blocked")
        self.assertEqual(rows[1], devices.lines(snapshot())[1])
        self.assertIn("Grant off", rows[2])

    def test_maximum_width_and_no_truncation(self):
        limit = 10**16 - 1
        for allowed, blocked, edge in product((True, False), repeat=3):
            rows = devices.lines(snapshot(status="worker", edge=edge, blocked=blocked,
                                          allowed=allowed, remaining=limit, credit=limit))
            self.assertIn("Full worker reset", rows[0])
            self.assertIsInstance(rows, tuple)
            self.assertEqual(len(rows), 5)
            for row in rows:
                self.assertTrue(row.isascii() and row.isprintable())
                self.assertLessEqual(len(row), 42)
            for row in rows[2:4]:
                self.assertTrue(row.endswith(str(limit)))
