"""G3 WP-033B restricted display / 受限展示 (REQ-103–105 subset)."""

from dataclasses import asdict, replace
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from tools.placement import planner
from tools.service_directory import Client, START
from tools.service_directory.capture import capture
from tools.service_directory.selection import PlacementReview
from tools.service_directory.settlement_view import project


class SettlementViewTests(unittest.TestCase):
    def setUp(self):
        self.review = PlacementReview()
        self.client = Client.BUILTIN
        self.record = capture(self.review, self.client, now=START)

    def test_history(self):
        original = replace(self.record)
        for state, amount in (("HELD", None), ("UNKNOWN", None), ("SETTLED", 4500),
                              ("SETTLED", 0), ("SETTLED", 6000)):
            expected = dict(result="SELECTED", configuration="a-v1-fast",
                            max_charge=6000, reason="economy", state=state,
                            settled_amount=amount)
            view = project(self.record, self.client, state, amount)
            self.assertEqual(view, expected)
            view.clear()
            self.assertEqual(self.record, original)
            self.assertEqual(project(self.record, self.client, state, amount), expected)

    def test_fallback_ceiling(self):
        self.review.narrow(denied_egress=["a-v1-fast"])
        other = Client.THIRD_PARTY
        record = capture(self.review, other, now=START)
        self.assertEqual(project(record, other, "SETTLED", 9000)["settled_amount"], 9000)
        with self.assertRaises(PermissionError):
            project(record, other, "SETTLED", 9001)

    def test_invalid_status(self):
        class State(str):
            pass

        class Amount(int):
            pass

        for state, amount in (
            ("HELD", 0), ("UNKNOWN", False), ("unknown", None), (None, None),
            (State("HELD"), None), ("SETTLED", Amount(1)), ("SETTLED", None),
            ("SETTLED", False), ("SETTLED", True), ("SETTLED", 1.0),
            ("SETTLED", -1), ("SETTLED", 6001),
        ):
            with self.subTest(state=state, amount=amount), self.assertRaises(PermissionError):
                project(self.record, self.client, state, amount)

    def test_identity_and_record(self):
        class Impostor:
            def __eq__(self, other):
                return True

        for viewer in (Client.THIRD_PARTY, Client.PUBLISHER, self.client.name, Impostor(), None):
            with self.assertRaises(PermissionError):
                project(self.record, viewer, "HELD", None)
        for invalid in (
            SimpleNamespace(**asdict(self.record)),
            replace(self.record, checksum="changed"),
            replace(self.record, max_charge=6000.0),
            replace(self.record, configuration="a-v1-high", max_charge=9000),
            capture(self.review, self.client, now=START + 60),
        ):
            with self.assertRaises(PermissionError):
                project(invalid, self.client, "HELD", None)

    def test_recheck_evidence(self):
        project(self.record, self.client, "UNKNOWN", None)
        with patch.object(planner, "load_evidence", return_value={}):
            with self.assertRaises(PermissionError):
                project(self.record, self.client, "UNKNOWN", None)
