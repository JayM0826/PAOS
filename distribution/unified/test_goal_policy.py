"""Grant preview and goal results. / 授权预检与目标结果。"""

from copy import deepcopy
import unittest
from unittest.mock import patch

from . import domain_identity as ids
from .goal_policy import check, verify_result


class GoalPolicyTests(unittest.TestCase):
    def setUp(self):
        clock = patch.object(ids, "_now", return_value=100)
        self.now = clock.start()
        self.addCleanup(clock.stop)
        self.identity = ids.new()
        self.caps = ["memory.read", "file.inspect", "file.protect"]
        for cap in self.caps:
            scope = ("", None) if cap == "memory.read" else ("note", 4)
            ids.grant(self.identity, "alpha", cap, *scope, 1, 10)
        self.args = ["alpha", 1, "note", 4, self.caps, [1, 2, 3]]

    def denied(self, *args):
        before = deepcopy(self.identity)
        with self.assertRaises(ValueError):
            check(self.identity, *(args or self.args))
        self.assertEqual(before, self.identity)

    def test_preflight_does_not_reserve_or_advance_clock(self):
        before = deepcopy(self.identity)
        self.now.return_value = 109
        check(self.identity, *self.args)
        check(self.identity, "alpha", 1, "note", 4, self.caps[1:], [2, 3])
        self.assertEqual(before, self.identity)
        ids.consume(self.identity, 3, "alpha", "file.protect", "note", 4)
        self.denied()

    def test_wrong_target_or_authority(self):
        for index, value in [(0, "beta"), (0, "gamma"), (1, 2), (1, True),
                             (2, "other"), (3, 3), (4, tuple(self.caps)),
                             (5, [1, 2]), (5, [True, 2, 3]), (5, [1, 2, 2]),
                             (5, [1, 3, 2]), (5, [1, 2, 4]), (5, [0, 2, 3])]:
            args = self.args.copy()
            args[index] = value
            self.denied(*args)
        self.denied("alpha", 1, "note", 4, [], [])
        self.denied("alpha", 1, "note", 4, ["file.write"], [2])
        self.denied("alpha", 1, "note", 4, ["memory.read"] * 2, [1, 1])

    def test_revoke_last_step_and_rotate(self):
        ids.revoke(self.identity, 3)
        self.denied()
        ids.rotate(self.identity, "alpha")
        self.denied("alpha", 2, "note", 4, ["file.inspect"], [2])
        gid = ids.grant(self.identity, "alpha", "file.inspect", "note", 4, 1, 10)
        self.denied("alpha", 1, "note", 4, ["file.inspect"], [gid])
        check(self.identity, "alpha", 2, "note", 4, ["file.inspect"], [gid])

    def test_expiry_and_clock_regression_even_mid_preview(self):
        for times in ([99], [110], [109, 109, 110], [109, 108]):
            self.now.side_effect = times
            self.denied()

    def test_exact_core_results(self):
        verify_result("memory.read", 0, 5)
        verify_result("file.inspect", 5, 5)
        verify_result("file.protect", 1, 5)
        for probe in [("file.inspect", 4, 5), ("file.inspect", 81, 81),
                      ("file.inspect", 1, True), ("memory.read", 2**63, 5),
                      ("memory.read", False, 5), ("memory.read", -1, 5),
                      ("file.protect", True, 5), ("file.protect", 0, 5),
                      ("file.write", 1, 1)]:
            with self.assertRaises(ValueError):
                verify_result(*probe)
