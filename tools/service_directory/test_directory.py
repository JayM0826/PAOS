"""Exercise the disclosure boundary on the fictional ADR-027/029 snapshot."""

from copy import deepcopy
import unittest
from unittest.mock import patch

from tools.placement import planner
from tools.service_directory import (
    CATEGORY, DIRECTORY, EDITOR, EXPIRES_AT, REVISION, START, Client, Directory, check_submission,
)
from tools.verify_wp033_directory import LOOKUP


def search(**options):
    params = {"directory_ref": DIRECTORY, "category": CATEGORY, "limit": 1}
    return {"method": "service.search", "params": params | options}


class PublicationTests(unittest.TestCase):
    def setUp(self):
        self.original = deepcopy(planner.EXCHANGE["listing"])

    def test_five_modes_and_whole_revision(self):
        ops = self.original["operations"]
        self.assertEqual({o["dependency"] for o in ops.values()},
                         {"none", "optional", "required", "dynamic", "embedded"})
        check_submission(Client.PUBLISHER, self.original)
        for bad in planner.FIXTURE["invalid_operations"]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                check_submission(Client.PUBLISHER, self.original | {"operations": ops | {"plan": bad}})
        # A sound schema alone does not approve a subset or a new threshold.
        for op in ({"open": ops["open"]}, ops | {"patch": ops["patch"] | {"minimum": {"coding": 98}}}):
            self.assertTrue(planner.valid_listing(self.original | {"operations": op}))
            with self.assertRaises(PermissionError):
                check_submission(Client.PUBLISHER, self.original | {"operations": op})

    def test_approval_is_scoped(self):
        for field in ("listing", "revision", "audience", "publisher"):
            with self.subTest(field=field), self.assertRaises(PermissionError):
                check_submission(Client.PUBLISHER, self.original | {field: "different"})
        for client in (Client.BUILTIN, Client.THIRD_PARTY, "dev", None):
            with self.assertRaises(PermissionError):
                check_submission(client, self.original)
        for now in (START - 1, EXPIRES_AT, float(START), True):
            with self.assertRaises(PermissionError):
                check_submission(Client.PUBLISHER, self.original, now=now)
        for field in ("approved", "verified", "grant"):
            with self.assertRaises(ValueError):
                check_submission(Client.PUBLISHER, self.original | {field: True})

    def test_failed_revision_cannot_change_visible_content(self):
        existing = Directory()
        bad = self.original | {"audience": "public"}
        with patch.dict(planner.EXCHANGE, {"listing": bad}):
            with self.assertRaises(PermissionError):
                Directory()
        current = existing.describe(Client.BUILTIN, DIRECTORY, EDITOR, REVISION)
        self.assertEqual(current["operations"], self.original["operations"])


class VisibilityTests(unittest.TestCase):
    def setUp(self):
        self.store = Directory()
        self.a, self.b = Client.BUILTIN, Client.THIRD_PARTY

    def test_equal_grants_across_pages_and_no_invocation(self):
        first = self.store.search(self.a, search())
        self.assertTrue(LOOKUP.is_valid(first))
        cursor = first["result"]["next_cursor"]
        second = self.store.search(self.a, search(cursor=cursor))["result"]
        self.assertNotIn("next_cursor", second)
        both = first["result"]["items"] + second["items"]
        self.assertEqual(both, self.store.search(self.b, search(limit=32))["result"]["items"])
        self.assertEqual({(i["listing_ref"], i["revision"]) for i in both},
                         {(EDITOR, REVISION), ("listing:reader", 2)})
        for item in both:
            self.assertEqual(item["provider_identity"], "unverified")
            self.assertNotIn("operations", item)
            ref = (DIRECTORY, item["listing_ref"], item["revision"])
            details = self.store.describe(self.a, *ref)
            self.assertEqual(details, self.store.describe(self.b, *ref))
            self.assertEqual(set(details), {"listing", "revision", "operations"})
            for client in (self.a, self.b):
                with self.assertRaises(PermissionError):
                    self.store.check_invocation(client, *ref, "open")

    def test_cursors_cannot_cross_clients_queries_or_snapshots(self):
        cursor = self.store.search(self.a, search())["result"]["next_cursor"]
        for store, client, change in (
                (self.store, self.b, {}), (self.store, self.a, {"category": "code.review"}),
                (self.store, self.a, {"limit": 2}), (Directory(), self.a, {})):
            with self.assertRaises(PermissionError):
                store.search(client, search(cursor=cursor, **change))
        self.store.search(self.a, search())
        with self.assertRaises(PermissionError):
            self.store.search(self.a, search(cursor=cursor))

    def test_expiration_revocation_and_visibility(self):
        token = self.store.search(self.b, search())["result"]["next_cursor"]
        for client in (self.a, self.b):
            with self.assertRaises(PermissionError):
                self.store.search(client, search(), now=EXPIRES_AT)
            with self.assertRaises(PermissionError):
                self.store.describe(client, DIRECTORY, EDITOR, REVISION, now=EXPIRES_AT)
            for ref, rev in [("listing:hidden", 1), ("listing:absent", 1), (EDITOR, 2),
                             (EDITOR, True), (EDITOR, 1.0)]:
                with self.assertRaisesRegex(PermissionError, "listing unavailable"):
                    self.store.describe(client, DIRECTORY, ref, rev)
        self.store.revoke(self.b)
        for query in (search(), search(cursor=token)):
            with self.assertRaises(PermissionError):
                self.store.search(self.b, query)
        with self.assertRaises(PermissionError):
            self.store.describe(self.b, DIRECTORY, EDITOR, REVISION)
        with self.assertRaises(PermissionError):
            self.store.placement_request(self.b, DIRECTORY, EDITOR, REVISION, "patch")
        self.assertEqual(len(self.store.search(self.a, search(limit=2))["result"]["items"]), 2)

    def test_scope_and_type_checks(self):
        for bad in ({"grant": True}, {"area_ref": "area:demo"}, {"limit": 1.0},
                    {"limit": False}, {"limit": 0}, {"limit": 33}, {"directory_ref": "dir:other"}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.store.search(self.b, search(**bad))
        with self.assertRaises(PermissionError):
            self.store.search(Client.PUBLISHER, search())
        with self.assertRaises(PermissionError):
            self.store.search("system-client", search())

    def test_exact_binding_and_immutable_projection(self):
        item = self.store.search(self.a, search())["result"]["items"][0]
        item["provider_identity"] = "verified"
        self.assertEqual(self.store.search(self.a, search())["result"]["items"][0]["provider_identity"],
                         "unverified")
        key = (self.a, DIRECTORY, EDITOR, REVISION)
        view = self.store.describe(*key)
        view["operations"]["patch"]["minimum"]["coding"] = 0
        self.assertEqual(self.store.describe(*key)["operations"]["patch"]["minimum"]["coding"], 100)
        self.assertEqual(self.store.placement_request(*key, "patch"), planner.EXCHANGE["request"])
        for client, directory, ref, revision, op in (
                (*key, "open"), (self.a, DIRECTORY, "listing:reader", 2, "patch"),
                (self.a, "dir:other", EDITOR, REVISION, "patch")):
            with self.assertRaises(PermissionError):
                self.store.placement_request(client, directory, ref, revision, op)

    def test_mapping_does_not_refresh_ratings(self):
        request = self.store.placement_request(self.b, DIRECTORY, EDITOR, REVISION, "patch")
        self.assertEqual(planner.evaluate_request(request, now=START)["result"], "NO_MATCH")
        self.assertEqual(planner.evaluate_request(request, now=150), planner.EXCHANGE["decision"])
        with self.assertRaises(ValueError):
            planner.evaluate_request(request | {"now": 150}, now=START)
        with self.assertRaises(ValueError):
            planner.evaluate_request(request, now=150.0)
        with self.assertRaises(PermissionError):
            self.store.placement_request(self.b, DIRECTORY, EDITOR, REVISION, "patch", now=150)
