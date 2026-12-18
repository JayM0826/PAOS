"""Re-evaluate the same fictional operation without trusting old decisions."""

from copy import deepcopy
import unittest
from unittest.mock import patch

from tools.placement import planner
from tools.service_directory import (
    DIRECTORY, EDITOR, EXPIRES_AT, OPERATION, REVISION, START, Client,
)
from tools.service_directory.selection import PlacementReview


CLOUD, PEER = "a-v1-fast", "a-v1-high"
SHARED = planner.RegistryFixture.DIRECTORY


class SelectionTests(unittest.TestCase):
    def setUp(self):
        self.review = PlacementReview()
        self.directory = self.review.directory
        self.request = planner.EXCHANGE["request"]

    def test_evidence_registries_and_clocks_are_not_interchangeable(self):
        original = planner.load_evidence()
        shared = planner.load_evidence(registry=SHARED)
        self.assertEqual(set(original), set(shared))
        for name, record in shared.items():
            rating = record["rating"]
            self.assertEqual((rating["issued_at"], rating["expires_at"]), (START, START + 60))
            self.assertNotEqual(record["runs"], original[name]["runs"])
            for when in (START, START + 59):
                self.assertEqual(planner.recompute(name, record, now=when, registry=SHARED),
                                 rating["lower"])
            for when in (150, START - 1, START + 60):
                with self.assertRaises(ValueError):
                    planner.recompute(name, record, now=when, registry=SHARED)
            for sample, clock, fixture in ((original[name], 150, SHARED),
                                           (record, START, planner.RegistryFixture.STANDALONE)):
                with self.assertRaisesRegex(ValueError, "changed evidence"):
                    planner.recompute(name, sample, now=clock, registry=fixture)
        self.assertEqual(planner.evaluate_request(self.request, now=START)["result"], "NO_MATCH")
        self.assertEqual(planner.evaluate_directory_request(self.request, now=150)["result"], "NO_MATCH")
        with self.assertRaises(ValueError):
            planner.load_evidence(registry="evidence.json")

    def test_transfer_rechecked_with_no_cached_choice_or_invocation_grant(self):
        initial = self.review.select(Client.THIRD_PARTY, now=START)
        self.assertEqual(initial, planner.EXCHANGE["decision"] | {"policy_revision": "p1-dir"})
        initial["configuration"] = "local-v1"
        initial["max_charge"] = 0
        self.assertEqual(self.review.select(Client.THIRD_PARTY, now=START)["configuration"], CLOUD)
        self.review.narrow(denied_egress=[CLOUD])
        reduced = self.review.select(Client.THIRD_PARTY, now=START)
        self.assertEqual((reduced["configuration"], reduced["max_charge"]), (PEER, 9000))
        self.assertNotEqual(initial["policy_revision"], reduced["policy_revision"])
        self.review.narrow(denied_egress=[PEER])
        self.review.narrow()
        self.assertEqual(self.review.select(Client.THIRD_PARTY, now=START + 1)["result"], "NO_MATCH")
        with self.assertRaises(PermissionError):
            self.directory.check_invocation(Client.THIRD_PARTY, DIRECTORY, EDITOR, REVISION,
                                            OPERATION, now=START + 1)

    def test_rating_revocation_and_endpoint_loss_are_cumulative(self):
        for first, second in (("revoked", "offline"), ("offline", "revoked")):
            review = PlacementReview()
            self.assertEqual(review.select(Client.BUILTIN, now=START)["configuration"], CLOUD)
            review.narrow(**{first: [CLOUD]})
            self.assertEqual(review.select(Client.BUILTIN, now=START + 1)["configuration"], PEER)
            review.narrow(**{second: [PEER]})
            self.assertEqual(review.select(Client.BUILTIN, now=START + 2)["result"], "NO_MATCH")
            self.assertEqual(review.select(Client.BUILTIN, now=START + 3)["result"], "NO_MATCH")

    def test_changed_caller_cannot_restore_global_availability_or_rewind(self):
        self.review.select(Client.THIRD_PARTY, now=START)
        self.review.narrow(revoked=[CLOUD])
        another = self.review.select(Client.BUILTIN, now=START + 1)
        self.assertEqual(another["configuration"], PEER)
        with self.assertRaises(ValueError):
            self.review.select(Client.THIRD_PARTY, now=START)
        self.review.narrow(denied_egress=[PEER])
        for actor in (Client.THIRD_PARTY, Client.BUILTIN):
            self.assertEqual(self.review.select(actor, now=START + 1)["result"], "NO_MATCH")

    def test_directory_revocation_does_not_revoke_other_client(self):
        self.review.select(Client.THIRD_PARTY, now=START)
        self.directory.revoke(Client.THIRD_PARTY)
        with patch.object(planner, "evaluate_directory_request") as decide:
            with self.assertRaises(PermissionError):
                self.review.select(Client.THIRD_PARTY, now=START)
            decide.assert_not_called()
        self.assertEqual(self.review.select(Client.BUILTIN, now=START)["configuration"], CLOUD)

    def test_exact_expiry_and_no_clock_rollback_even_after_lookup_denial(self):
        self.assertEqual(self.review.select(Client.THIRD_PARTY, now=START + 59)["configuration"], CLOUD)
        self.assertEqual(self.review.select(Client.THIRD_PARTY, now=START + 60)["result"], "NO_MATCH")
        with self.assertRaises(PermissionError):
            self.review.select(Client.THIRD_PARTY, now=EXPIRES_AT)
        for when in (START, START + 60, -1, float(START), True, str(START)):
            with self.assertRaises(ValueError):
                self.review.select(Client.THIRD_PARTY, now=when)

    def test_changed_published_requirement_is_rejected_at_the_same_revision(self):
        self.review.select(Client.THIRD_PARTY, now=START)
        key = (Client.THIRD_PARTY, DIRECTORY, EDITOR, REVISION)
        changed = self.directory.describe(*key)
        changed["operations"]["patch"]["minimum"]["coding"] = 99
        with patch.object(self.directory, "describe", return_value=changed), \
                self.assertRaises(PermissionError):
            self.review.select(Client.THIRD_PARTY, now=START + 1)
        listing = deepcopy(planner.EXCHANGE["listing"])
        listing["audience"] = "private"
        with patch.dict(planner.EXCHANGE, {"listing": listing}), self.assertRaises(PermissionError):
            self.review.select(Client.THIRD_PARTY, now=START + 1)

    def test_corrupt_or_missing_records_are_not_reused(self):
        self.review.select(Client.THIRD_PARTY, now=START)
        records = planner.load_evidence(registry=SHARED)
        records[CLOUD]["endpoint"] = "other"
        with patch.object(planner, "load_evidence", return_value=records):
            self.assertEqual(self.review.select(Client.THIRD_PARTY, now=START)["configuration"], PEER)
            records[PEER]["runs"].reverse()
            self.assertEqual(self.review.select(Client.THIRD_PARTY, now=START)["result"], "NO_MATCH")
        with patch.object(planner, "load_evidence", side_effect=ValueError("unavailable")), \
                self.assertRaises(ValueError):
            self.review.select(Client.THIRD_PARTY, now=START)

    def test_request_cannot_supply_approvals_time_or_broaden_restrictions(self):
        for change in ({"operation": "open"}, {"now": 150}, {"authorized": [CLOUD]},
                       {"revision": "r1"}, {"target": {"coding": 90}}):
            with self.assertRaises(ValueError):
                planner.evaluate_directory_request(self.request | change, now=START)
        self.review.narrow(revoked=[CLOUD])
        for bad in (CLOUD, None, (False,), ["unknown"]):
            with self.assertRaises(ValueError):
                self.review.narrow(offline=[PEER], denied_egress=bad)
        self.assertEqual(self.review.select(Client.THIRD_PARTY, now=START)["configuration"], PEER)
