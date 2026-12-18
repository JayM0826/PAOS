"""G3/G5 WP-033B/053A offline patch replay / 离线选择复核 (REQ-101–105 subset)."""

from dataclasses import FrozenInstanceError, fields, replace
import unittest
from unittest.mock import patch

from tools.placement import planner
from tools.service_directory import Client, DIRECTORY, EDITOR, EXPIRES_AT, REVISION, START
from tools.service_directory.capture import capture, replay
from tools.service_directory.selection import PlacementReview


class CaptureTests(unittest.TestCase):
    def setUp(self):
        self.review = PlacementReview()
        self.client = Client.BUILTIN
        self.fast = capture(self.review, self.client, now=START)

    def test_history_after_withdrawal(self):
        self.review.narrow(denied_egress=["a-v1-fast"])
        fallback = capture(self.review, Client.THIRD_PARTY, now=START + 59)
        self.review.narrow(offline=["a-v1-high"], revoked=["local-v1"])
        unavailable = capture(self.review, self.client, now=START + 59)
        self.assertEqual(self.fast.configuration, "a-v1-fast")
        self.assertEqual(fallback.configuration, "a-v1-high")
        self.assertEqual(unavailable.result, "NO_MATCH")
        self.review.directory.withdraw(Client.PUBLISHER, DIRECTORY, EDITOR, REVISION)
        for record in (self.fast, fallback, unavailable):
            with self.assertRaises(PermissionError):
                capture(self.review, record.client, now=START + 59)
            with patch.object(planner, "evaluate_directory_request",
                              wraps=planner.evaluate_directory_request) as evaluate:
                self.assertEqual(replay(record), "MATCH")
                evaluate.assert_called_once_with(
                    planner.EXCHANGE["request"], now=record.now,
                    revoked=record.unavailable, denied_egress=record.denied_egress,
                )

    def test_clock_and_grants(self):
        with self.assertRaises(ValueError):
            capture(self.review, self.client, now=True)
        expired = capture(self.review, self.client, now=START + 60)
        self.assertEqual(expired.result, "NO_MATCH")
        self.assertIsNone(expired.max_charge)
        self.review.directory.revoke(self.client)
        with self.assertRaises(PermissionError):
            capture(self.review, self.client, now=START + 60)
        with self.assertRaises(PermissionError):
            capture(self.review, Client.THIRD_PARTY, now=EXPIRES_AT)
        self.assertEqual(replay(expired), "MATCH")
        self.assertEqual(replay(self.fast), "MATCH")
        with self.assertRaises(ValueError):
            capture(self.review, Client.THIRD_PARTY, now=START)

    def test_changed_or_missing_fields(self):
        with self.assertRaises(FrozenInstanceError):
            self.fast.now = START + 1
        for invalid in (None, {}, object()):
            self.assertEqual(replay(invalid), "UNVERIFIABLE")
        for field in fields(self.fast):
            changed = replace(self.fast, **{field.name: None})
            self.assertEqual(replay(changed), "UNVERIFIABLE", field.name)
        for change in (
            dict(client=Client.THIRD_PARTY), dict(client=Client.PUBLISHER),
            dict(now=True), dict(now=START + 1), dict(now=float(START)),
            dict(max_charge=True), dict(max_charge=float(self.fast.max_charge)),
            dict(unavailable=("local-v1",)), dict(denied_egress=[]),
            dict(denied_egress=("unknown",)), dict(configuration="a-v1-high"),
            dict(reason="pinned"), dict(result="NO_MATCH"), dict(fixture="v2"),
        ):
            self.assertEqual(replay(replace(self.fast, **change)), "UNVERIFIABLE")

    def test_input_drift_even_if_winner_unchanged(self):
        for target, change in (
            (planner.FIXTURE["policy"], {"cap": planner.MAX_PRICE}),
            (planner.EXCHANGE["request"], {"operation": "suggest"}),
            (planner.EXCHANGE["listing"], {"revision": "r4"}),
            (planner.FIXTURE["profiles"]["local-v1"], {"current": 1}),
        ):
            with patch.dict(target, change):
                self.assertEqual(replay(self.fast), "UNVERIFIABLE")
        evidence = planner.load_evidence(registry=planner.RegistryFixture.DIRECTORY)
        evidence["local-v1"]["endpoint"] = "changed"
        for invalid in (evidence, {}, None):
            with patch.object(planner, "load_evidence", return_value=invalid):
                self.assertEqual(replay(self.fast), "UNVERIFIABLE")
        self.assertEqual(replay(self.fast), "MATCH")

    def test_sequential_registry_changes(self):
        registry = planner.RegistryFixture.DIRECTORY
        good = planner.load_evidence(registry=registry)
        missing = good.copy()
        del missing["local-v1"]
        corrupt = good | {"local-v1": good["local-v1"] | {"endpoint": "changed"}}
        for bad in (missing, corrupt):
            with patch.object(planner, "load_evidence", side_effect=[good, bad]) as load:
                self.assertEqual(replay(self.fast), "MATCH")
                load.assert_called_once_with(registry=registry)
                self.assertEqual(replay(self.fast), "UNVERIFIABLE")
            with patch.object(planner, "load_evidence", side_effect=[bad, good]) as load:
                with self.assertRaises(ValueError):
                    capture(self.review, self.client, now=START)
                load.assert_called_once_with(registry=registry)
                self.assertEqual(capture(self.review, self.client, now=START), self.fast)
