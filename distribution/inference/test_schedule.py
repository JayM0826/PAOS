"""Offline scheduling checks. / 离线调度用例。"""

from dataclasses import FrozenInstanceError, replace
from itertools import permutations
import unittest
from unittest.mock import patch

from . import hardware, ratings
from .schedule import Candidate, Policy, select


NOW = 5000
ANSWERS = tuple(label for _, label in ratings.CASES)
HW = hardware.Hardware("Linux", "x86_64", 1, 65536)
CLOUD = Candidate("api", "r.3", "cloud", ratings.measure("api", "r.3", ANSWERS, NOW), 3, 5)
LOCAL = Candidate("cpu", "r.1", "local", ratings.measure("cpu", "r.1", ANSWERS, NOW), 0, 0)


def policy(**edits):
    values = dict(execute=True, spend=True, transfers=("api",), local_opt_in=True,
                  minimum={"overall": 80}, cap=5, revision="p.2")
    return Policy(**{**values, **edits})


class ScheduleTests(unittest.TestCase):
    def test_public_evaluation_is_a_separate_explicit_grant(self):
        self.assertIs(policy().evaluate, False)
        self.assertIs(policy(evaluate=True).evaluate, True)
        for bad in (None, 0, 1, "true"):
            with self.assertRaises(ValueError):
                policy(evaluate=bad)
        denied = policy(evaluate=True, execute=False)
        self.assertIsNone(select((CLOUD,), denied, 5, None, NOW))
        self.assertIsNone(select((CLOUD,), policy(evaluate=True, transfers=()), 5, None, NOW))
        self.assertIs(select((CLOUD,), policy(), 5, None, NOW), CLOUD)

    def test_preference_requires_explicit_policy(self):
        for pair in permutations((CLOUD, LOCAL)):
            self.assertIs(select(pair, policy(), 5, HW, NOW), LOCAL)
            self.assertIs(select(pair, policy(ranking="economy"), 5, HW, NOW), LOCAL)
            self.assertIs(select(pair, policy(ranking="online-first"), 5, HW, NOW), CLOUD)
        # A cheaper eligible local route can win only when the policy permits it.
        self.assertIs(select((CLOUD, LOCAL), policy(local_opt_in=False), 5, HW, NOW), CLOUD)

    def test_money_then_ceiling_then_ascii(self):
        def offer(name, expected, ceiling):
            report = ratings.measure(name, "v1", ANSWERS, NOW)
            return Candidate(name, "v1", "cloud", report, expected, ceiling)

        offers = (offer("x", 2, 5), offer("A", 3, 3), offer("z", 2, 4), offer("Z", 2, 4))
        for ranking in ("economy", "online-first"):
            p = policy(transfers=tuple(c.config for c in offers), ranking=ranking)
            for items in permutations(offers):
                self.assertIs(select(items, p, 5, None, NOW), offers[-1])
                self.assertIs(select(items, p, 3, None, NOW), offers[1])
                self.assertIsNone(select(items, p, 2, None, NOW))

    def test_denial_before_rating(self):
        denied = (
            (CLOUD, policy(execute=False), 5),
            (CLOUD, policy(transfers=("API",)), 5),
            (CLOUD, policy(transfers=()), 5),
            (CLOUD, policy(spend=False), 5),
            (replace(CLOUD, expected=0), policy(spend=False), 5),
            (replace(CLOUD, available=False), policy(), 5),
            (CLOUD, policy(cap=4), 5),
            (CLOUD, policy(), 4),
            (LOCAL, policy(local_opt_in=False), 5),
            (LOCAL, policy(execute=False), 5),
        )
        with patch.object(ratings, "verify") as verify, patch.object(hardware, "admits") as admits:
            for item, p, balance in denied:
                self.assertIsNone(select((item,), p, balance, HW, NOW))
            verify.assert_not_called()
            admits.assert_not_called()

    def test_zero_cost_still_needs_transfer(self):
        free = replace(CLOUD, expected=0, ceiling=0)
        no_spend = policy(spend=False, cap=0)
        self.assertIs(select((free,), no_spend, 0, None, NOW), free)
        self.assertIsNone(select((free,), policy(transfers=()), 5, None, NOW))

    def test_local_is_conditional_and_never_probes(self):
        preferred = policy(ranking="online-first", transfers=(), spend=False)
        with patch.object(hardware, "probe", side_effect=AssertionError):
            for hw in (None, hardware.Hardware("Linux", "x86_64", 1, 65535)):
                self.assertIsNone(select((LOCAL, CLOUD), preferred, 0, hw, NOW))
            self.assertIs(select((LOCAL, CLOUD), preferred, 0, HW, NOW), LOCAL)
            self.assertIs(select((CLOUD,), policy(), 5, None, NOW), CLOUD)

    def test_bilingual_floor_is_conjunctive(self):
        # Five hits. Overall 83, English 100, Chinese 66.
        report = ratings.measure("api", "r.3", ANSWERS[:-1] + ("unknown",), NOW)
        item = replace(CLOUD, report=report)
        floors = {"overall": 83, "en": 100, "zh": 66}
        self.assertIs(select((item,), policy(minimum=floors), 5, None, NOW), item)
        for higher in ({"zh": 67}, {"overall": 84}):
            p = policy(minimum={**floors, **higher}, ranking="online-first")
            self.assertIs(select((item, LOCAL), p, 5, HW, NOW), LOCAL)

    def test_report_binding_expiry_and_tampering(self):
        preferred = policy(ranking="online-first")
        for report in (replace(CLOUD.report, zh=0), replace(CLOUD.report, digest="changed"),
                       replace(CLOUD.report, en=True), LOCAL.report,
                       ratings.measure("api", "r.4", ANSWERS, NOW),
                       ratings.measure("api", "r.3", ANSWERS, NOW - 3600),
                       ratings.measure("api", "r.3", ANSWERS, NOW + 1)):
            item = replace(CLOUD, report=report)
            self.assertIsNone(select((item,), preferred, 5, HW, NOW))
            self.assertIs(select((item, LOCAL), preferred, 5, HW, NOW), LOCAL)
        self.assertIs(select((CLOUD,), preferred, 5, None, NOW + 3599), CLOUD)

    def test_recheck_after_revocation_keeps_local_opt_in_separate(self):
        items = (CLOUD, LOCAL)
        self.assertIs(select(items, policy(local_opt_in=False), 5, HW, NOW), CLOUD)
        revoked = policy(transfers=(), local_opt_in=False)
        self.assertIsNone(select(items, revoked, 5, HW, NOW))
        self.assertIsNone(select((), policy(), 5, HW, NOW))

    def test_snapshots_and_redaction(self):
        thresholds = {"zh": 100}
        snapshot = policy(minimum=thresholds)
        thresholds.clear()
        self.assertEqual(snapshot.minimum, {"zh": 100})
        with self.assertRaises(TypeError):
            snapshot.minimum["zh"] = 0
        with self.assertRaises(FrozenInstanceError):
            snapshot.execute = False
        self.assertNotIn("api", repr(CLOUD))
        self.assertNotIn("api", repr(snapshot))
        with self.assertRaises(ValueError) as caught:
            policy(transfers=("private invalid value",))
        self.assertNotIn("private", str(caught.exception))

    def test_strict_policy(self):
        for invalid in ({}, [], {"en": True}, {"zh": -1}, {"overall": 101}, {0: 1},
                        {"overall": 50.0}, {"en": 100, "other": 1}):
            with self.assertRaises(ValueError):
                policy(minimum=invalid)
        for key, values in (
            ("transfers", ("api", ("api", "api"), ("a" * 65,), ("",), [1], (False,))),
            ("revision", ("", "a\n", "用户", 1)),
            ("ranking", ("cloud", "local", None)),
            ("execute", (1,)), ("spend", (0,)), ("local_opt_in", (None,)),
            ("cap", (-1, False, 1.0, 2**63)),
        ):
            for value in values:
                with self.assertRaises(ValueError):
                    policy(**{key: value})

    def test_fail_closed_on_unchecked_or_incomplete_records(self):
        with self.assertRaisesRegex(ValueError, "incomplete"):
            select((LOCAL,), policy(), 5, object.__new__(hardware.Hardware), NOW)
        bad = policy()
        object.__setattr__(bad, "execute", 1)
        malformed = replace(CLOUD)
        object.__setattr__(malformed, "location", "unlisted")
        for item, current in ((CLOUD, bad), (malformed, policy()),
                              (object.__new__(Candidate), policy()), (LOCAL, object.__new__(Policy))):
            with self.assertRaises(ValueError):
                select((item,), current, 5, HW, NOW)

    def test_strict_candidates_and_snapshot(self):
        for change in (dict(config="a/b"), dict(revision=True), dict(available=1),
                       dict(location="personal_domain"), dict(expected=True), dict(report=None),
                       dict(expected=-1), dict(ceiling=2**63), dict(ceiling=2), dict(ceiling=3.0)):
            with self.assertRaises(ValueError):
                replace(CLOUD, **change)
        for items in ([CLOUD], (False,), (CLOUD, replace(CLOUD, available=False))):
            with self.assertRaises(ValueError):
                select(items, policy(), 5, HW, NOW)
        with self.assertRaises(ValueError):
            select((LOCAL,), policy(), 5, True, NOW)
        with self.assertRaises(ValueError):
            select((CLOUD,), None, 5, HW, NOW)
        for bad in (2**63, 1.0, -1, True):
            with self.assertRaises(ValueError):
                select((CLOUD,), policy(), bad, HW, NOW)
            with self.assertRaises(ValueError):
                select((CLOUD,), policy(), 5, HW, bad)


if __name__ == "__main__":
    unittest.main()
