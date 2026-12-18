"""Publisher controls and snapshot invalidation across independent clients."""

from copy import deepcopy
import unittest
from unittest.mock import patch

from tools.placement import planner
from tools.service_directory import (
    DIRECTORY, EDITOR, EXPIRES_AT, OPERATION, REVISION, START, Client, Directory, check_submission,
)
from tools.service_directory.__main__ import demo
from tools.service_directory.selection import PlacementReview
from tools.service_directory.test_directory import search


KEY = DIRECTORY, EDITOR, REVISION
CLIENTS = Client.BUILTIN, Client.THIRD_PARTY


class WithdrawalTests(unittest.TestCase):
    def setUp(self):
        self.review = PlacementReview()
        self.store = self.review.directory
        self.pages = {}
        for client in CLIENTS:
            page = self.store.search(client, search())["result"]
            self.assertEqual(page["items"][0]["listing_ref"], EDITOR)
            self.pages[client] = search(cursor=page["next_cursor"])

    def test_denial_preserves_rows_grants_and_pages(self):
        owner = Client.PUBLISHER
        for actor, directory, ref, revision, now in (
            *((actor, *KEY, START) for actor in (*CLIENTS, "dev", {"publisher": "dev"}, None)),
            (owner, "dir:other", EDITOR, REVISION, START),
            (owner, DIRECTORY, "listing:hidden", 1, START),
            (owner, DIRECTORY, "listing:reader", 2, START),
            *((owner, DIRECTORY, EDITOR, rev, START) for rev in (True, False, 1.0, "1", 0, 2)),
            *((owner, *KEY, when) for when in (True, START - 1, EXPIRES_AT)),
        ):
            with self.subTest(actor=actor, ref=ref, revision=revision, now=now):
                with self.assertRaises(PermissionError):
                    self.store.withdraw(actor, directory, ref, revision, now=now)
        for client in CLIENTS:
            self.assertEqual(self.review.select(client, now=START)["result"], "SELECTED")
            page = self.store.search(client, self.pages[client])["result"]
            self.assertEqual(page["items"][0]["listing_ref"], "listing:reader")

    def test_withdrawal_precedes_rating_and_survives_clock_reset(self):
        for client in CLIENTS:
            self.assertEqual(self.review.select(client, now=START)["result"], "SELECTED")
        self.store.withdraw(Client.PUBLISHER, *KEY, now=START + 1)
        check_submission(Client.PUBLISHER, planner.EXCHANGE["listing"])
        with self.assertRaises(PermissionError):
            self.store.withdraw(Client.PUBLISHER, *KEY)
        with patch.object(planner, "evaluate_directory_request") as decide:
            for client in CLIENTS:
                with self.assertRaises(PermissionError):
                    self.store.search(client, self.pages[client])
                with self.assertRaises(PermissionError):
                    self.store.describe(client, *KEY)
                with self.assertRaises(PermissionError):
                    self.store.placement_request(client, *KEY, OPERATION)
                with self.assertRaises(PermissionError):
                    self.review.select(client, now=START + 1)
                self.store.describe(client, DIRECTORY, "listing:reader", 2)
            decide.assert_not_called()

    def test_revoked_client_stays_revoked(self):
        a, b = CLIENTS
        self.store.revoke(a)
        self.store.withdraw(Client.PUBLISHER, *KEY)
        with self.assertRaises(PermissionError):
            self.store.search(a, search())
        self.store.describe(b, DIRECTORY, "listing:reader", 2)

    def test_invalid_future_withdrawals_preserve_clock_and_continuations(self):
        for actor, revision in ((CLIENTS[0], REVISION), (Client.PUBLISHER, True),
                                (Client.PUBLISHER, REVISION + 1)):
            with self.assertRaises(PermissionError):
                self.store.withdraw(actor, DIRECTORY, EDITOR, revision, now=START + 61)
        for client in CLIENTS:
            self.assertEqual(self.review.select(client, now=START)["result"], "SELECTED")
            self.assertEqual(self.store.search(client, self.pages[client])["result"]
                             ["items"][0]["listing_ref"], "listing:reader")

    def test_shared_clock_in_both_directions(self):
        a, b = CLIENTS
        for name, args in (
            ("search", (a, search())),
            ("describe", (a, *KEY)),
            ("placement_request", (a, *KEY, OPERATION)),
            ("check_invocation", (a, *KEY, OPERATION)),
            ("withdraw", (Client.PUBLISHER, *KEY)),
        ):
            with self.subTest(operation=name):
                review = PlacementReview()
                action = getattr(review.directory, name)
                review.select(b, now=START + 59)
                for bad in (True, None, START):
                    with self.assertRaises(PermissionError):
                        action(*args, now=bad)
                if name == "check_invocation":
                    with self.assertRaises(PermissionError):
                        action(*args, now=START + 60)
                else:
                    action(*args, now=START + 60)
                with self.assertRaises(ValueError):
                    review.synthetic_suggest(b, now=START + 59)
                review.directory.describe(b, DIRECTORY, "listing:reader", 2)
                self.assertEqual(self.review.select(b, now=START)["result"], "SELECTED")

    def test_omitted_time_and_standalone_compatibility(self):
        client = CLIENTS[0]
        standalone = Directory()
        for store in (standalone, self.store):
            store.describe(client, *KEY, now=START + 60)
            store.placement_request(client, *KEY, OPERATION)
        standalone.describe(client, *KEY, now=START)
        self.store.withdraw(Client.PUBLISHER, *KEY)
        with self.assertRaises(PermissionError):
            self.store.search(client, search(), now=START)
        self.store.describe(client, DIRECTORY, "listing:reader", 2)

    def test_expiry_demo(self):
        result = demo()["expiry"]
        self.assertNotIn("page:", str(result))
        self.assertEqual(result["sends"], 0)
        self.assertEqual(result["publisher_rewind"], "denied")
        for client in CLIENTS:
            self.assertEqual(result["clients"][client.name], {
                "at_59": "SELECTED", "optional_59": "SELECTED",
                "at_60": "NO_MATCH", "optional_60": "NO_MODEL",
                "visible": planner.EXCHANGE["listing"]["listing"], "rewind": "denied",
                "after_withdrawal": {
                    "cursor": "denied", "recheck": "denied", "optional": "denied",
                    "describe": "denied", "invoke": "denied", "mapping": "denied",
                    "remaining": ["listing:reader"],
                },
            })

    def test_demo(self):
        result = demo()
        self.assertEqual(result["standalone_suggest"], "local-v1")
        self.assertEqual(result["sends"], 0)
        for client in CLIENTS:
            self.assertEqual(result["synthetic_directory_suggest"][client.name], {
                "before": "a-v1-fast", "all_egress_denied": "local-v1", "recheck": "denied",
            })
            self.assertEqual(result["clients"][client.name], {
                "before": "a-v1-fast", "cloud_denied": "a-v1-high",
                "all_egress_denied": "NO_MATCH", "cursor": "denied",
                "invoke": "denied", "recheck": "denied", "remaining": ["listing:reader"],
            })

    def test_comparison_changes_only_egress(self):
        original = deepcopy((planner.FIXTURE, planner.EXCHANGE))
        choose = self.review.synthetic_suggest
        with patch.object(planner, "_select", wraps=planner._select) as rank, patch.object(
                planner, "recompute", wraps=planner.recompute) as rate:
            for client in CLIENTS:
                self.assertEqual(choose(client, now=START)["configuration"], "a-v1-fast")
            self.review.narrow(denied_egress=["a-v1-fast", "a-v1-high"])
            for client in CLIENTS:
                self.assertEqual(choose(client, now=START)["configuration"], "local-v1")
            self.assertEqual(rate.call_count, 12)
            self.assertEqual(rate.call_args_list[:6], rate.call_args_list[6:])
            for before, after in zip(rank.call_args_list[:2], rank.call_args_list[2:]):
                op, request, policy, profiles = before.args
                self.assertEqual(request["operation"], "suggest")
                self.assertEqual(after.args, (op, request, policy | {"egress": []}, profiles))
                self.assertEqual(before.kwargs, after.kwargs)
                self.assertEqual(after.kwargs, dict(now=START, registry=planner.RegistryFixture.DIRECTORY))
        self.assertEqual(original, (planner.FIXTURE, planner.EXCHANGE))
        self.assertEqual(planner.plan("suggest")["configuration"], "local-v1")
        for client in CLIENTS:
            with self.assertRaises(PermissionError):
                self.store.placement_request(client, *KEY, "suggest")
            with self.assertRaises(PermissionError):
                self.store.check_invocation(client, *KEY, "suggest")
            for key in ("operation", "price", "policy"):
                with self.assertRaises(TypeError):
                    choose(client, now=START, **{key: None})

    def test_suggestion_access_expiry_and_rewind(self):
        a, b = CLIENTS
        choose = self.review.synthetic_suggest
        self.store.revoke(a)
        with self.assertRaises(PermissionError):
            choose(a, now=START)
        self.review.narrow(denied_egress=["a-v1-fast", "a-v1-high"])
        self.review.narrow()
        self.assertEqual(choose(b, now=START + 59)["configuration"], "local-v1")
        self.assertEqual(choose(b, now=START + 60), {"result": "NO_MODEL"})
        with self.assertRaises(ValueError):
            choose(b, now=START)
        with self.assertRaises(PermissionError):
            choose(b, now=EXPIRES_AT)
        with self.assertRaises(ValueError):
            self.review.select(b, now=START + 59)

    def test_changed_declaration_and_withdrawal_stop_before_ranking(self):
        choose = self.review.synthetic_suggest
        changed = self.store.describe(CLIENTS[0], *KEY)
        changed["operations"]["suggest"]["minimum"]["coding"] = 1
        with patch.object(planner, "_select") as rank:
            with patch.object(self.store, "describe", return_value=changed):
                with self.assertRaises(PermissionError):
                    choose(CLIENTS[0], now=START)
            self.store.withdraw(Client.PUBLISHER, *KEY)
            for client in CLIENTS:
                with self.assertRaises(PermissionError):
                    choose(client, now=START)
            rank.assert_not_called()
