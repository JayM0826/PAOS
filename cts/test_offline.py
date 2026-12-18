"""Independent regressions for the partial intelligence report."""

import json
import unittest
from unittest.mock import patch

from cts import offline
from tools.placement import planner
from tools.service_directory import Directory


class OfflineTests(unittest.TestCase):
    def test_repeatable_summary_contains_no_permissions_or_private_records(self):
        facts = offline.exercise()
        self.assertEqual(offline.exercise(), facts)
        self.assertIs(facts["simulation_only"], True)
        self.assertEqual(facts["ratings"]["trials"], 9)
        self.assertEqual(facts["ratings"]["rating_mutations_rejected"], 15)
        self.assertEqual(facts["selection"]["outcomes"], {
            "SELECTED": 9, "NO_MATCH": 10, "NO_MODEL": 2,
            "INVALID_TARGET": 3, "SEPARATE_SERVICE_REVIEW": 1,
        })
        self.assertEqual(facts["selection"]["transfer"], {
            "local_first": "local", "economy": "personal_domain", "offline_local_only": "NO_MATCH",
            "pin_without_transfer": "NO_MATCH", "with_transfer": "cloud",
            "after_revocation": "personal_domain",
        })
        self.assertEqual(facts["discovery"]["selection_at_directory_time"], "NO_MATCH")
        shared = facts["shared_clock"]
        self.assertEqual(shared["trials"], 9)
        self.assertEqual(shared["evidence_sha256"],
                         "85dfdbbfcd7dd1c3cdee81df7e6dd8fcdb26da7919067c65d8b0b416d7adb213")
        self.assertEqual((shared["initial"], shared["after_withdrawal"]), ("cloud", "personal_domain"))
        self.assertEqual((shared["remaining_node_offline"], shared["at_expiry"]), ("NO_MATCH", "NO_MATCH"))
        self.assertTrue(shared["revoked_lookup_denied"] and shared["invocation_denied"])
        public = json.dumps(facts)
        for private in ("listing:", "page:", "provider:", "a-v1-", "endpoint",
                        "publisher", "audience", "authorized", "egress"):
            self.assertNotIn(private, public)

    def test_independent_lower_bound_check(self):
        # Simulate a regression shared by both the reviewed report and the planner.
        records = planner.load_evidence()
        records[next(iter(records))]["rating"]["lower"]["coding"] += 1
        with patch.object(planner, "load_evidence", return_value=records), \
                patch.object(planner, "recompute", side_effect=lambda _, r: r["rating"]["lower"]):
            with self.assertRaisesRegex(RuntimeError, "rating did not reproduce"):
                offline.check_ratings()

    def test_ignoring_transfer_restrictions_stops_the_report(self):
        select = planner._select

        def unsafe(op, request, policy, profiles, **kwargs):
            return select(op, request, policy | {"egress": list(profiles)}, profiles, **kwargs)

        with patch.object(planner, "_select", unsafe), self.assertRaises(RuntimeError):
            offline.check_transfer()

    def test_extra_fields_leaked_equally_to_both_clients_are_detected(self):
        describe = Directory.describe

        def leaking(*args, **kwargs):
            return describe(*args, **kwargs) | {"audience": "private"}

        with patch.object(Directory, "describe", leaking), self.assertRaisesRegex(
                RuntimeError, "unexpected disclosure"):
            offline.check_discovery()

    def test_revocation_must_take_effect(self):
        with patch.object(Directory, "revoke", lambda *_: None), self.assertRaisesRegex(
                RuntimeError, "unexpected acceptance"):
            offline.check_discovery()

    def test_denied_details_cannot_mask_a_page_leaked_after_revocation(self):
        search = Directory.search
        builtin, other = offline.Client.BUILTIN, offline.Client.THIRD_PARTY

        def leaky(store, client, query):
            if client is other and client not in store._grants:
                client = builtin
            return search(store, client, query)

        with patch.object(Directory, "search", leaky), self.assertRaisesRegex(
                RuntimeError, "unexpected acceptance"):
            offline.check_discovery()

    def test_both_clients_must_follow_continuations(self):
        search = Directory.search

        def blocked(store, client, query):
            if client is offline.Client.THIRD_PARTY and "cursor" in query["params"]:
                raise PermissionError("third-party pagination denied")
            return search(store, client, query)

        with patch.object(Directory, "search", blocked), self.assertRaisesRegex(
                PermissionError, "third-party pagination denied"):
            offline.check_discovery()

    def test_right_configuration_cannot_mask_wrong_binding_or_price(self):
        selected = planner.replay(5)
        for change in ({"listing": "different"}, {"revision": "r9"}, {"operation": "open"},
                       {"max_charge": 9999999}, {"reason": "pinned"}):
            with self.subTest(change=change), patch.object(planner, "replay", return_value=selected | change), \
                    self.assertRaises(RuntimeError):
                offline.check_decision(5, "a-v1-fast")

    def test_reusing_a_winner_or_ignoring_expiry_stops_the_report(self):
        decide = planner.evaluate_directory_request

        def freeze(request, *, now, **limits):
            return decide(request, now=min(now, offline.START + 59), **limits)

        with patch.object(planner, "evaluate_directory_request", side_effect=freeze), \
                self.assertRaisesRegex(RuntimeError, "expired replacement"):
            offline.check_shared_clock()
        with patch.object(offline.PlacementReview, "narrow", return_value=None), \
                self.assertRaisesRegex(RuntimeError, "stale or misbound"):
            offline.check_shared_clock()

    def test_no_match_must_not_retain_a_winner_price_or_wrong_revision(self):
        select = offline.PlacementReview.select
        for at_expiry in (True, False):
            for stale in ({"configuration": "a-v1-fast", "max_charge": 6000},
                          {"operation": "open"}, {"policy_revision": "stale"}):
                def retain(review, client, *, now):
                    result = select(review, client, now=now)
                    if result["result"] == "NO_MATCH" and (now == offline.START + 60) == at_expiry:
                        return result | stale
                    return result

                with self.subTest(at_expiry=at_expiry, stale=stale), \
                        patch.object(offline.PlacementReview, "select", retain), \
                        self.assertRaises(RuntimeError):
                    offline.check_shared_clock()

    def test_ignoring_directory_time_stops_the_report(self):
        with patch.object(planner, "evaluate_request", return_value=planner.EXCHANGE["decision"]), \
                self.assertRaisesRegex(RuntimeError, "expired rating"):
            offline.check_discovery()

    def test_expired_standalone_decision_must_match_the_original_binding(self):
        evaluate = planner.evaluate_request
        for change in ({"configuration": "a-v1-fast", "max_charge": 6000},
                       {"operation": "open"}, {"policy_revision": "p1-dir"}):
            def stale(request, *, now):
                decision = evaluate(request, now=now)
                return decision | change if now == offline.START else decision

            with self.subTest(change=change), patch.object(planner, "evaluate_request", stale), \
                    self.assertRaisesRegex(RuntimeError, "expired rating"):
                offline.check_discovery()

    def test_equal_float_prices_cannot_replace_integer_charges(self):
        for entry, check, price in (("_select", offline.check_transfer, 9000),
                                    ("evaluate_request", offline.check_discovery, 6000),
                                    ("evaluate_directory_request", offline.check_shared_clock, 6000),
                                    ("evaluate_directory_request", offline.check_shared_clock, 9000)):
            evaluate = getattr(planner, entry)

            def wrong_type(*args, **kwargs):
                decision = evaluate(*args, **kwargs)
                if (decision.get("max_charge") == price
                        and decision.get("policy_revision") in (None, "p1", "p1-dir")):
                    return decision | {"max_charge": float(price)}
                return decision

            with self.subTest(entry=entry, price=price), patch.object(planner, entry, wrong_type), \
                    self.assertRaises(RuntimeError):
                check()
