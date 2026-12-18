"""Publisher controls and snapshot invalidation across independent clients."""

import unittest
from unittest.mock import patch

from tools.placement import planner
from tools.service_directory import (
    DIRECTORY, EDITOR, EXPIRES_AT, OPERATION, REVISION, START, Client, check_submission,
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

    def test_demo(self):
        result = demo()
        self.assertEqual(result["standalone_suggest"], "local-v1")
        self.assertEqual(result["sends"], 0)
        for client in CLIENTS:
            self.assertEqual(result["clients"][client.name], {
                "before": "a-v1-fast", "cloud_denied": "a-v1-high",
                "all_egress_denied": "NO_MATCH", "cursor": "denied",
                "invoke": "denied", "recheck": "denied", "remaining": ["listing:reader"],
            })
