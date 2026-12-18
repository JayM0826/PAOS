"""WP-033 regression tests against the repository's independent proposal oracle."""

import hashlib
import io
import json
import unittest
from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
from unittest.mock import patch

from tools.placement import planner as p
from tools.placement.__main__ import main


class PlacementTests(unittest.TestCase):
    def setUp(self):
        self.request = p.EXCHANGE["request"]
        self.policy = p.FIXTURE["policy"]
        self.patch = p.FIXTURE["operations"]["patch"]
        self.profiles = p.FIXTURE["profiles"]

    def test_reviewed_digest_cannot_replace_arithmetic(self):
        name = "local-v1"
        record = p.load_evidence()[name]
        record["runs"][1]["coding"] = 89
        # Even a matching review pin cannot make the incorrect bound of 90 valid.
        raw = json.dumps(record, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
        with patch.dict(p.RECORD_SHA256, {name: hashlib.sha256(raw).hexdigest()}):
            with self.assertRaisesRegex(ValueError, "lower bounds disagree"):
                p.recompute(name, record)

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

    def test_complete_registry_and_freshness(self):
        records = p.load_evidence()
        self.assertEqual(records.keys(), self.profiles.keys())
        self.assertEqual(records["a-v1-fast"]["rating"], p.EXCHANGE["rating"])
        self.assertEqual(len({r["endpoint"] for r in records.values()}), 3)
        for name, record in records.items():
            lower = self.profiles[name]["lower"]
            for now in (100, 199):
                self.assertEqual(p.recompute(name, record, now=now), lower)
            for now in (99, 200, True, 150.0):
                with self.assertRaises(ValueError):
                    p.recompute(name, record, now=now)

    def test_no_cross_configuration_reuse(self):
        records = p.load_evidence()
        for name, source in records.items():
            for other, replacement in records.items():
                if other == name:
                    continue
                for key in ("endpoint", "rating", "runs"):
                    with self.subTest(name=name, other=other, key=key), self.assertRaises(ValueError):
                        p.recompute(name, source | {key: replacement[key]})
                with self.assertRaises(ValueError):
                    p.recompute(name, replacement)

    def test_changed_rating_inputs(self):
        for name, record in p.load_evidence().items():
            rating = record["rating"]
            for field, value in (("settings_sha256", "e" * 64), ("dataset_sha256", "f" * 64),
                                 ("standard", "fixture-v2"), ("model_revision", "other"),
                                 ("evaluator", "other"), ("quantization", "int2"), ("runtime", "other"),
                                 ("hardware", "other"), ("evidence", "E1"), ("expires_at", 300),
                                 ("protocol", "average"), ("repeats", 4), ("lower", {"coding": 999})):
                with self.subTest(name=name, field=field), self.assertRaises(ValueError):
                    p.recompute(name, record | {"rating": rating | {field: value}})
            with self.assertRaises(ValueError):
                p.recompute(name, record | {"runs": record["runs"][::-1]})

    def test_missing_or_malformed_observations(self):
        for name, record in p.load_evidence().items():
            runs = record["runs"]
            for bad in (runs[:2], runs + [runs[0]], None, {},
                        runs[:2] + [{"coding": 99}], runs[:2] + [{"coding": 100.0, "reasoning": 85}],
                        runs[:2] + [{"coding": True, "reasoning": 95}]):
                with self.assertRaises(ValueError):
                    p.recompute(name, record | {"runs": bad})
            partial = record["rating"] | {"lower": {"coding": runs[0]["coding"]}}
            with self.assertRaises(ValueError):
                p.recompute(name, record | {"rating": partial,
                                            "runs": [{"coding": row["coding"]} for row in runs]})

    def test_selection_rechecks_live_fixture_inputs(self):
        for case, name in ((3, "local-v1"), (5, "a-v1-fast"), (10, "a-v1-high")):
            records = p.load_evidence()
            expected = p.replay(case)
            self.assertEqual(expected["configuration"], name)
            original = records.pop(name)
            with patch.object(p, "load_evidence", return_value=records):
                self.assertNotEqual(p.replay(case).get("configuration"), name)
                for bad in (None, {}, original | {"endpoint": "peer:other"},
                            original | {"runs": original["runs"][:2]},
                            original | {"rating": original["rating"] | {"evaluator": "other"}}):
                    records[name] = bad
                    self.assertNotEqual(p.replay(case).get("configuration"), name)
            self.assertEqual(p.replay(case), expected)

    def test_invalid_registry_and_duplicate_keys(self):
        for raw in ('{"other": {}}', '{"local-v1": {}, "local-v1": {}}', '[]'):
            with patch.object(p.Path, "read_text", return_value=raw), self.assertRaises(ValueError):
                p.replay(5)
        with patch.object(p.Path, "read_text", side_effect=FileNotFoundError), self.assertRaises(ValueError):
            p.replay(10)

    def test_profile_cannot_replace_reviewed_evidence(self):
        name = "a-v1-fast"
        for delta in ({"lower": {"coding": 200, "reasoning": 100}}, {"evidence": "E3"},
                      {"endpoint": "cloud:other"}, {"lower": {"coding": 100.0, "reasoning": 80}}):
            with patch.dict(self.profiles, {name: self.profiles[name] | delta}):
                self.assertEqual(p.replay(6)["result"], "NO_MATCH")

    def test_restrictions_pin_and_fallback(self):
        peer, cloud = "a-v1-high", "a-v1-fast"
        original = p.replay(10)
        for key in ("revoked", "denied_egress", "offline"):
            self.assertEqual(p.replay(10, **{key: [peer]})["result"], "NO_MATCH")
            self.assertEqual(p.replay(5, **{key: [cloud]})["configuration"], peer)
            for bad in (peer, ["other"], [None]):
                with self.assertRaises(ValueError):
                    p.replay(10, **{key: bad})
        self.assertNotEqual(original["policy_revision"], p.replay(10, denied_egress=[cloud])["policy_revision"])
        self.assertEqual(p.replay(5, denied_egress=[cloud, peer])["result"], "NO_MATCH")
        self.assertEqual(p.replay(10), original)
        self.assertEqual(p.replay(10, now=200)["result"], "NO_MATCH")
        self.assertEqual(p.replay(3, now=99)["result"], "NO_MODEL")
        self.assertEqual(p.replay(13, revoked=[peer])["result"], "NO_MATCH")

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

    def test_untyped_targets(self):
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
        options["local-v1"].update(expected_total=7000, max_charge=8000)
        first = self.policy | {"ranking": "local_first"}
        op = p.FIXTURE["operations"]["suggest"]
        request = self.request | {"operation": "suggest"}
        self.assertEqual(p._select(op, request, first, options)["configuration"], "local-v1")
        options["local-v1"]["current"] = False
        self.assertEqual(p._select(op, request, first, options)["configuration"], "a-v1-fast")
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
