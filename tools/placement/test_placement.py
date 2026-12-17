"""WP-033 regression tests against the repository's independent proposal oracle."""

import io
import json
import unittest
from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy

from tools.placement import planner as p
from tools.placement.__main__ import main


class PlacementTests(unittest.TestCase):
    def setUp(self):
        self.request = p.EXCHANGE["request"]
        self.policy = p.FIXTURE["policy"]
        self.patch = p.FIXTURE["operations"]["patch"]
        self.profiles = p.FIXTURE["profiles"]

    def test_table_matches_independent_oracle(self):
        with redirect_stdout(io.StringIO()):
            from tools import verify_wp033_proposal as oracle
        output = io.StringIO()
        with redirect_stdout(output):
            main(["--all"])
        payload = json.loads(output.getvalue())
        self.assertEqual(set(payload), {"simulation_only", "decisions"})
        self.assertIs(payload["simulation_only"], True)
        self.assertEqual(len(payload["decisions"]), len(oracle.fixture["cases"]))
        for case, decision in zip(oracle.fixture["cases"], payload["decisions"], strict=True):
            with self.subTest(case=case):
                self.assertTrue(p.valid("decision", decision))
                self.assertEqual(decision["operation"], case["op"])
                actual = decision.get("configuration", decision["result"])
                self.assertEqual(actual, case["expect"])
                self.assertEqual(actual, oracle.choose(case, oracle.profiles))
                if decision["result"] == "SELECTED":
                    policy = self.policy | case.get("policy", {})
                    reason = "pinned" if policy["mode"] == "pinned" else policy["ranking"]
                    self.assertEqual(decision["reason"], reason)
                    self.assertEqual(decision["max_charge"], self.profiles[actual]["max_charge"])

    def test_decision_roundtrip(self):
        self.assertEqual(p.plan("patch"), p.EXCHANGE["decision"])
        self.assertEqual(p.replay(10)["reason"], "pinned")
        self.assertEqual(p.replay(11)["result"], "NO_MATCH")
        self.assertNotEqual(p.replay(5)["policy_revision"], p.replay(6)["policy_revision"])

    def test_reject_invalid_operations(self):
        for op in p.FIXTURE["invalid_operations"]:
            self.assertFalse(p._declaration(op))
        op = p.FIXTURE["operations"]["plan"]
        self.assertFalse(p._declaration(op | {"maximum": {"reasoning": 110}}))

    def test_ratings(self):
        rating = p.EXCHANGE["rating"]
        self.assertTrue(p._rating_matches(rating, p.RUNS, 100))
        for now in (99, 200):
            self.assertFalse(p._rating_matches(rating, p.RUNS, now))
        for runs in (p.RUNS[:2], p.RUNS[:2] + ({"coding": 99},),
                     p.RUNS[:2] + ({"coding": 101.0, "reasoning": 81},)):
            self.assertFalse(p._rating_matches(rating, runs, 150))
        forged = rating | {"lower": {"coding": 105, "reasoning": 80}}
        self.assertFalse(p._rating_matches(forged, p.RUNS, 150))
        for delta in ({"settings_sha256": "b" * 64}, {"model_revision": "a-v2"}, {"evidence": "E3"}):
            self.assertFalse(p._rating_matches(rating | delta, p.RUNS, 150))

    def test_thresholds_and_unexpected_targets(self):
        self.assertEqual(p.plan("plan", 90)["configuration"], "local-v1")
        self.assertEqual(p.plan("plan", 110)["configuration"], "a-v1-high")
        for coding in (89, 116, None):
            self.assertEqual(p.plan("plan", coding)["result"], "INVALID_TARGET")
        self.assertEqual(p.plan("open", 90)["result"], "INVALID_TARGET")
        for bad in (True, 100.0, "100", 1001):
            with self.assertRaises(ValueError):
                p.plan("plan", bad)
        extra = self.request | {"operation": "plan", "target": {"coding": 90, "reasoning": 80}}
        self.assertEqual(p._decide(extra, self.policy, "p1")["result"], "INVALID_TARGET")

    def test_incomplete_evidence_and_untyped_targets(self):
        report = p.EXCHANGE["rating"] | {"lower": {"coding": 100}}
        runs = [{"coding": row["coding"]} for row in p.RUNS]
        self.assertFalse(p._rating_matches(report, runs, 150))
        op = p.FIXTURE["operations"]["plan"]
        for target in ({"coding": 100.0}, {"coding": True}, ["coding"]):
            result = p._select(op, {"target": target}, self.policy, self.profiles)
            self.assertEqual(result, {"result": "INVALID_TARGET"})

    def test_request_cannot_set_authority_or_listing_revision(self):
        for delta in ({"listing": "other"}, {"revision": "r2"}, {"operation": "other"},
                      {"policy": self.policy}, {"grant": True}, {"allowed_locations": ["cloud"]}):
            with self.assertRaises(ValueError):
                p._decide(self.request | delta, self.policy, "p1")

    def test_invalid_evidence_price_and_destination(self):
        for delta in ({"evidence": "E9"}, {"current": 1}, {"standard": "other"},
                      {"location": "personal_domain"}, {"location": "local"},
                      {"expected_total": False}, {"expected_total": -1}, {"max_charge": 6000.0},
                      {"max_charge": 2999}, {"max_charge": None}, {"lower": {"coding": 100}},
                      {"lower": {"coding": 100, "reasoning": 79}}):
            fast = {"a-v1-fast": self.profiles["a-v1-fast"] | delta}
            self.assertEqual(p._select(self.patch, self.request, self.policy, fast), {"result": "NO_MATCH"})

    def test_policy_and_transfer_fail_closed(self):
        for delta in ({"cap": True}, {"cap": 2**53}, {"egress": "a-v1-fast"},
                      {"allow_cloud": True}, {"pin": "a-v1-fast"},
                      {"allowed_locations": ["unknown"]}, {"mode": "pinned"}, {"evidence_floor": "E0"},
                      {"mode": "pinned", "pin": "a-v1-high", "egress": ["a-v1-fast"]}):
            self.assertEqual(p._decide(self.request, self.policy | delta, "p1")["result"], "NO_MATCH")
        for field in ("authorized", "egress", "allowed_locations"):
            restricted = dict(self.policy)
            del restricted[field]
            self.assertEqual(p._decide(self.request, restricted, "p1")["result"], "NO_MATCH")

    def test_rank_order(self):
        options = deepcopy(self.profiles)
        options["local-v1"].update(lower={"coding": 100, "reasoning": 80},
                                   expected_total=7000, max_charge=8000)
        first = self.policy | {"ranking": "local_first"}
        self.assertEqual(p._select(self.patch, self.request, first, options)["configuration"], "local-v1")
        options["local-v1"]["current"] = False
        self.assertEqual(p._select(self.patch, self.request, first, options)["configuration"], "a-v1-fast")
        for ceiling, winner in [(5000, "a-v1-high"), (6000, "a-v1-fast")]:
            options["a-v1-high"].update(expected_total=3000, max_charge=ceiling)
            for order in (options, dict(reversed(options.items()))):
                self.assertEqual(p._select(self.patch, self.request, self.policy, order)["configuration"], winner)

    def test_cli_rejects_unknown_input_without_echo(self):
        for args in (["--operation", "private"], ["--case", "0"], ["--case", "1", "--case", "2"],
                     ["--all", "--coding", "90"], ["--case", "5", "--grant", "private"],
                     ["--operation", "plan", "--coding", "private"]):
            out, err = io.StringIO(), io.StringIO()
            with redirect_stdout(out), redirect_stderr(err), self.assertRaises(SystemExit) as stopped:
                main(args)
            self.assertEqual(stopped.exception.code, 2)
            self.assertFalse(out.getvalue())
            self.assertNotIn("private", err.getvalue())


if __name__ == "__main__":
    unittest.main()
