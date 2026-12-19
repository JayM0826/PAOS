"""Host regressions for the read-only intent projection."""

import json
from pathlib import Path
import unittest

from tools.service_directory import (
    DIRECTORY, EDITOR, EXPIRES_AT, REVISION as EDITOR_REVISION, START, Client,
)
from tools.service_directory.operations import (
    CATEGORY, REF, REVISION, OperationDirectory, manifest,
)


def scores():
    return {"service": "paos.local.intent", "version": "1.0.0", "standard": "status-v1",
            "deployment": "local-intent-v1", "compact_score": 50, "context_score": 66}


def search(directory, client):
    query = {"method": "service.search",
             "params": {"directory_ref": DIRECTORY, "category": CATEGORY, "limit": 1}}
    return directory.search(client, query)["result"]["items"]


KEY = DIRECTORY, REF, REVISION


class OperationTests(unittest.TestCase):
    def setUp(self):
        self.directory = OperationDirectory(manifest(), scores())

    def test_matches_cli_regression_fixture(self):
        # Compare the literal expected by the existing CLI test without running Rust.
        path = Path(__file__).resolve().parents[2] / "crates/paos-cli/tests/route_cli.rs"
        source = path.read_text(encoding="utf-8").split('reply("intent-manifest", "")', 1)[1]
        expected, _ = json.JSONDecoder().raw_decode(source.split("json!(", 1)[1].lstrip())
        self.assertEqual(json.dumps(manifest(), sort_keys=True), json.dumps(expected, sort_keys=True))

    def test_equal_visibility_and_no_rights(self):
        d = self.directory
        rows = search(d, Client.BUILTIN)
        self.assertEqual(rows, search(d, Client.THIRD_PARTY))
        self.assertEqual([r["listing_ref"] for r in rows], [REF])
        self.assertEqual(rows[0]["provider_identity"], "unverified")
        self.assertNotIn("operations", rows[0])
        details = d.describe(Client.BUILTIN, *KEY)
        self.assertEqual(details, d.describe(Client.THIRD_PARTY, *KEY))
        self.assertTrue(details["local_only"])
        ops = details["operations"]
        self.assertEqual(set(ops), {"standard", "precise"})
        for name, minimum, profiles in (
                ("standard", 50, [("compact", 4096), ("context", 8192)]),
                ("precise", 66, [("context", 8192)])):
            op = ops[name]
            self.assertEqual(op["min_score"], minimum)
            self.assertEqual(op["max_charge"], 0)
            self.assertEqual(op["data"], "local-utf8-text")
            self.assertEqual(op["fallback"], "NO_MATCH")
            self.assertEqual([(p["profile"], p["estimated_kib"]) for p in op["profiles"]], profiles)
            self.assertTrue(all(p["meets_minimum"] for p in op["profiles"]))
            for client in (Client.BUILTIN, Client.THIRD_PARTY):
                for method in (d.check_invocation, d.placement_request):
                    with self.assertRaises(PermissionError):
                        method(client, *KEY, name)

    def test_detached_inputs_outputs_and_below_threshold(self):
        source = manifest()
        evidence = scores() | {"compact_score": 33, "context_score": 50}
        d = OperationDirectory(source, evidence)
        source["operations"].clear()
        evidence["compact_score"] = 100
        d.describe(Client.BUILTIN, *KEY)["operations"].clear()
        ops = d.describe(Client.BUILTIN, *KEY)["operations"]
        self.assertEqual([p["meets_minimum"] for p in ops["standard"]["profiles"]], [False, True])
        self.assertFalse(ops["precise"]["profiles"][0]["meets_minimum"])

    def test_reject_changed_declaration(self):
        for field, value in (("version", "1.0.1"), ("charge", False), ("local_only", 1),
                             ("capability", "other"), ("operations", []), ("grant", True)):
            with self.subTest(field=field), self.assertRaises(ValueError):
                OperationDirectory(manifest() | {field: value}, scores())
        for section in ("operations", "tiers"):
            for index, row in enumerate(manifest()[section]):
                for field in row:
                    body = manifest()
                    del body[section][index][field]
                    with self.subTest(field=field), self.assertRaises(ValueError):
                        OperationDirectory(body, scores())
        body = manifest()
        body["operations"][1]["requires_context"] = False
        with self.assertRaises(ValueError):
            OperationDirectory(body, scores())

    def test_score_binding(self):
        for key in scores():
            bad = scores()
            del bad[key]
            with self.assertRaises(ValueError):
                OperationDirectory(manifest(), bad)
            with self.assertRaises(ValueError):
                OperationDirectory(manifest(), scores() | {key: "other"})
        for field in ("compact_score", "context_score"):
            for value in (True, 50.0, -1, 49, 65, 67, 90, 101, None):
                with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                    OperationDirectory(manifest(), scores() | {field: value})
        with self.assertRaises(ValueError):
            OperationDirectory(manifest(), scores() | {"client": "system-client"})

    def test_scope_and_deactivation(self):
        d = self.directory
        d.revoke_intent(Client.BUILTIN)
        self.assertEqual(search(d, Client.BUILTIN), [])
        with self.assertRaises(PermissionError):
            d.describe(Client.BUILTIN, *KEY)
        d.describe(Client.BUILTIN, DIRECTORY, EDITOR, EDITOR_REVISION)
        self.assertEqual(len(search(d, Client.THIRD_PARTY)), 1)
        d.remove_deployment()
        self.assertEqual(search(d, Client.THIRD_PARTY), [])
        with self.assertRaises(PermissionError):
            d.describe(Client.THIRD_PARTY, *KEY)

    def test_narrow_one_operation_for_one_caller(self):
        d = self.directory
        first, other = Client.BUILTIN, Client.THIRD_PARTY
        detached = d.describe(first, *KEY)
        d.revoke_intent(first, "standard")
        self.assertEqual(search(d, first), search(d, other))
        visible = d.describe(first, *KEY)
        self.assertEqual(list(visible["operations"]), ["precise"])
        self.assertNotIn("compact", json.dumps(visible))
        self.assertEqual(d.describe(other, *KEY), detached)
        for op in ("standard", "precise"):
            with self.assertRaises(PermissionError):
                d.check_invocation(first, *KEY, op)
            with self.assertRaises(PermissionError):
                d.placement_request(first, *KEY, op)
        d.revoke_intent(first, "precise")
        self.assertEqual(search(d, first), [])
        with self.assertRaises(PermissionError):
            d.describe(first, *KEY)
        self.assertEqual(d.describe(other, *KEY), detached)
        d.describe(first, DIRECTORY, EDITOR, EDITOR_REVISION)

    def test_invalid_operation_or_caller_does_not_change_visibility(self):
        d = self.directory
        original = d.describe(Client.THIRD_PARTY, *KEY)
        for caller, op in ((Client.PUBLISHER, "standard"), (Client.THIRD_PARTY.value, "precise"),
                           (None, "standard"), (Client.THIRD_PARTY, None),
                           (Client.THIRD_PARTY, "other"), (Client.THIRD_PARTY, {})):
            with self.assertRaises(PermissionError):
                d.revoke_intent(caller, op)
            with self.assertRaises(PermissionError):
                d.check_invocation(caller, *KEY, op)
        self.assertEqual(d.describe(Client.THIRD_PARTY, *KEY), original)
        d.remove_deployment()
        for caller in (Client.BUILTIN, Client.THIRD_PARTY):
            self.assertEqual(search(d, caller), [])
            with self.assertRaises(PermissionError):
                d.describe(caller, *KEY)

    def test_denied_callers_and_stale_keys(self):
        d = self.directory
        d.revoke(Client.THIRD_PARTY)
        for client in (Client.THIRD_PARTY, Client.PUBLISHER, Client.BUILTIN.value, None, {}):
            with self.assertRaises(PermissionError):
                search(d, client)
            with self.assertRaises(PermissionError):
                d.describe(client, *KEY)
        for key in (("other", REF, REVISION), (DIRECTORY, REF, True),
                    (DIRECTORY, REF, 2), (DIRECTORY, "listing:hidden", 1)):
            with self.assertRaises(PermissionError):
                d.describe(Client.BUILTIN, *key)
        for now in (START - 1, True, EXPIRES_AT, START):
            with self.assertRaises(PermissionError):
                d.describe(Client.BUILTIN, *KEY, now=now)
