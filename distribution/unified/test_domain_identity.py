"""Offline owner, grant and restart checks. / 离线验证所有者、授权与重启语义。"""

import json
import unittest
from unittest.mock import patch

from . import domain_identity as identity


MEM = ("alpha", "memory.read", "", None)
FILE = ("alpha", "file.inspect", "demo1", 3)
LOCK = ("beta", "file.protect", "demo1", 3)


def reload_state(value):
    return json.loads(json.dumps(value, sort_keys=True))


class IdentityTests(unittest.TestCase):
    def setUp(self):
        self.clock = self.enterContext(patch.object(identity, "time")).time
        self.clock.return_value = 100
        self.ids = identity.new()

    def issue(self, scope=MEM, uses=2, seconds=10):
        return identity.grant(self.ids, *scope, uses, seconds)

    def test_stable_labels_and_owner_snapshot(self):
        ids = self.ids
        self.assertNotEqual(ids["owner"], identity.new()["owner"])
        self.assertEqual(set(ids["agents"]), {"alpha", "beta"})
        self.assertEqual(len({ids["owner"], *(a["id"] for a in ids["agents"].values())}), 3)
        self.issue()
        view = identity.info(ids)
        self.assertEqual(view, reload_state(ids))
        view["agents"]["beta"]["epoch"] = 3
        view["grants"][0]["remaining"] = 0
        self.assertEqual(ids["agents"]["beta"]["epoch"], 1)
        self.assertEqual(ids["grants"][0]["remaining"], 2)

    def test_exact_binding_and_debit_across_reloads(self):
        gid = self.issue(FILE)
        for scope in (MEM, ("beta", *FILE[1:]), ("alpha", *LOCK[1:]),
                      (*FILE[:2], "other", 3), (*FILE[:3], 4), (*FILE[:3], 3.0)):
            with self.assertRaises(ValueError):
                identity.consume(self.ids, gid, *scope)
        for left in (1, 0):
            self.ids = reload_state(self.ids)
            identity.consume(self.ids, gid, *FILE)
            self.assertEqual(self.ids["grants"][0]["remaining"], left)
        with self.assertRaises(ValueError):
            identity.consume(reload_state(self.ids), gid, *FILE)

    def test_expiry_boundary_watermark_and_rollback(self):
        gid = self.issue()
        self.clock.return_value = 109
        identity.consume(self.ids, gid, *MEM)
        self.clock.return_value = 110
        with self.assertRaises(ValueError):
            identity.consume(self.ids, gid, *MEM)
        self.ids = reload_state(self.ids)
        self.assertEqual(self.ids["clock"], 110)
        self.clock.return_value = 109
        with self.assertRaises(ValueError):
            identity.consume(self.ids, gid, *MEM)
        with self.assertRaises(ValueError):
            self.issue()
        self.assertEqual(self.ids["grants"][0]["remaining"], 1)
        identity.revoke(self.ids, gid)
        self.assertTrue(self.ids["grants"][0]["revoked"])

    def test_observed_clock_blocks_earlier_use_even_before_expiry(self):
        gid = self.issue()
        self.clock.return_value = 105
        identity.observe(self.ids)
        self.clock.return_value = 104
        with self.assertRaises(ValueError):
            identity.consume(reload_state(self.ids), gid, *MEM)
        self.clock.return_value = 105
        identity.consume(self.ids, gid, *MEM)

    def test_revocation_and_rotation_never_lower_the_watermark(self):
        gid = self.issue()
        other = self.issue(LOCK)
        self.clock.return_value = 111
        identity.revoke(self.ids, gid)
        self.clock.return_value = 108
        identity.rotate(self.ids, "alpha")
        self.assertEqual(self.ids["clock"], 111)
        with self.assertRaises(ValueError):
            identity.consume(reload_state(self.ids), other, *LOCK)

    def test_rotation_and_revocation_are_persistent_and_actor_scoped(self):
        first, second, third = self.issue(), self.issue(FILE), self.issue(LOCK)
        original = identity.info(self.ids)["agents"]["alpha"]["id"]
        identity.rotate(self.ids, "alpha")
        self.ids = reload_state(self.ids)
        self.assertEqual(self.ids["agents"]["alpha"], dict(id=original, epoch=2))
        for gid, scope in ((first, MEM), (second, FILE)):
            with self.assertRaises(ValueError):
                identity.consume(self.ids, gid, *scope)
        identity.consume(self.ids, third, *LOCK)
        identity.revoke(self.ids, third)
        with self.assertRaises(ValueError):
            identity.consume(reload_state(self.ids), third, *LOCK)
        fresh = self.issue(FILE)
        self.assertEqual(self.ids["grants"][-1]["epoch"], 2)
        identity.consume(self.ids, fresh, *FILE)

    def test_bounds_and_gid_reuse(self):
        for bad in (0, False, 1.0, 33, "1", None):
            with self.assertRaises(ValueError):
                self.issue(uses=bad)
        for bad in (True, 0, 86401, "1", -1):
            with self.assertRaises(ValueError):
                self.issue(seconds=bad)
        for n in range(1, 33):
            self.assertEqual(self.issue(uses=32, seconds=86400), n)
            identity.revoke(self.ids, n)
        with self.assertRaises(ValueError):
            self.issue()
        identity.validate(self.ids)

    def test_malformed_requests_cannot_select_a_record(self):
        for bad in (("owner", *MEM[1:]), ("alpha", "file.unprotect", "demo", 1),
                    ("alpha", "file.inspect", "../other", 1), (*FILE[:3], True),
                    (*FILE[:3], 0), (*MEM[:2], "demo", None), (*MEM[:3], 1)):
            with self.assertRaises(ValueError):
                self.issue(bad)
        self.issue()
        for bad in (0, True, 1.0, "1", 2, -1):
            with self.assertRaises(ValueError):
                identity.revoke(self.ids, bad)
            with self.assertRaises(ValueError):
                identity.consume(self.ids, bad, *MEM)
        self.assertEqual(self.ids["grants"][0]["remaining"], 2)

    def test_invalid_storage_is_never_normalized(self):
        self.issue()
        for key, value in (("extra", 1), ("owner", []), ("clock", 99), ("agents", []),
                           ("grants", {}), ("grants", [None]), ("clock", True)):
            with self.assertRaises(ValueError):
                identity.validate(dict(self.ids, **{key: value}))
        for key, value in (("gid", True), ("actor", []), ("epoch", 2), ("revoked", 0),
                           ("remaining", 3), ("expires", 100), ("issued", 101),
                           ("uses", 0), ("version", 1), ("unknown", False)):
            row = dict(self.ids["grants"][0], **{key: value})
            with self.assertRaises(ValueError):
                identity.validate(dict(self.ids, grants=[row]))
        duplicate = reload_state(self.ids)
        duplicate["agents"]["beta"]["id"] = duplicate["owner"]
        with self.assertRaises(ValueError):
            identity.validate(duplicate)
        identity.rotate(self.ids, "alpha")
        self.ids["grants"][0]["revoked"] = False
        with self.assertRaises(ValueError):
            identity.validate(self.ids)
