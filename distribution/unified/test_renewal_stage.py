"""Offline synthetic disks only. / 仅使用离线合成卷。"""
from contextlib import ExitStack
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import time
import unittest
from unittest.mock import patch

from ..fabric import enroll
from ..resident import identity
from ..resident.test_inspect_store import _stamp
from . import anchor, audit, provision as p, renewal_stage as renewal
from .test_audit import _build, _write


@unittest.skipUnless(sys.platform == "linux" and os.geteuid() != 0, "ordinary Linux account")
class RenewalStage(unittest.TestCase):
    def setUp(self):
        self.base = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.old = self.base / "old"
        self.new = self.base / "new"

    def pair(self, granted=False):
        keys = self.base / "keys"
        enroll.provision(keys, approve=True)
        self.old.mkdir(mode=0o700)
        for role in p.ROLES:
            tree = self.base / role
            tree.mkdir()
            tree.chmod(0o755)
            (keys / role).rename(tree / "enroll")
            data = {name: (tree / "enroll" / name).read_bytes() for name in p._FILES}
            record = identity._Record(role, *anchor.wire(role, data), "a"*64, 1, 2,
                                      3 if role == "desktop" else 2, role == "edge" or granted)
            _write(tree / "enroll/role", (role + "\n").encode("ascii"))
            _write(tree / ".resident-role", (role + "\n").encode("ascii"))
            _write(tree / "PAOS-RESIDENT-90", b"PAOS-ASSIST-60\n", 0o644)
            (tree / "session").mkdir(mode=0o700)
            _write(tree / "session/identity.json", record.encode())
            _write(tree / "session/core.lock", b"")
            _write(tree / "session/core.db", b"synthetic ledger" * 1024)
            (tree / "users").mkdir(mode=0o700)
            if role == "desktop":
                _write(tree / "users/reports.json", b"synthetic history")
            _build(tree, self.old / (role + ".img"), role, None)
        return {Path(name).stem: digest.hex() for name, (_, digest) in _stamp(self.old).items()}

    def test_repeated_rotation(self):
        pins = self.pair()
        before = _stamp(self.old)
        previous = self.old
        for target in (self.new, self.base / "again"):
            # Issuance has one-second precision. / 证书签发时间精确到秒。
            time.sleep(1.05)
            updated = renewal.stage(previous, pins, target)
            with ExitStack() as stack:
                for role in p.ROLES:
                    name = role + ".img"
                    old, _ = audit._snapshot(stack, previous / name, pins[role])
                    new, _ = audit._snapshot(stack, target / name, updated[role])
                    self.assertTrue(renewal._state(old, role) == renewal._state(new, role))
                    for item in (*p._FILES, "anchor.json"):
                        cmd = "cat /enroll/" + item
                        self.assertTrue(renewal.disk._tool(old, cmd) != renewal.disk._tool(new, cmd))
            previous, pins = target, updated
            self.assertTrue(_stamp(self.old) == before)

    def test_no_granted_rotation(self):
        pins = self.pair(granted=True)
        with patch.object(enroll, "provision") as issue:
            self.assertRaises(p.ProvisionError, renewal.stage, self.old, pins, self.new)
            issue.assert_not_called()
        self.assertFalse(self.new.exists())

    def test_bad_pin_existing_destination_and_lock(self):
        pins = self.pair()
        before = _stamp(self.old)
        with patch.object(enroll, "provision") as issue:
            self.assertRaises(p.ProvisionError, renewal.stage, self.old, dict(pins, edge="0"*64), self.new)
            self.assertRaises(p.ProvisionError, renewal.stage, self.old, pins, self.old)
            with p.open_pair(self.old, pins):
                self.assertRaises(p.ProvisionError, renewal.stage, self.old, pins, self.new)
            issue.assert_not_called()
        self.assertTrue(_stamp(self.old) == before)

    def test_short_but_valid_and_expired(self):
        pins = self.pair()
        parse = p.lifetime.certificate_dates
        now = int(time.time())
        with patch.object(p.lifetime, "certificate_dates", return_value=(now - 100, now)):
            self.assertRaises(p.ProvisionError, renewal.stage, self.old, pins, self.new)
        self.assertFalse(self.new.exists())

        # Limit only the old pair's four parsed dates. / 仅缩短旧卷对的四个解析有效期。
        def short(raw):
            start, end = parse(raw)
            return (start, now + 600) if dates.call_count <= 4 else (start, end)

        with patch.object(p.lifetime, "certificate_dates", side_effect=short) as dates:
            updated = renewal.stage(self.old, pins, self.new)
            self.assertEqual(set(updated), set(p.ROLES))

    def test_no_improvement(self):
        pins = self.pair()
        before = _stamp(self.old)
        with patch.object(p, "validate", return_value={"ca": (1, 2)}):
            self.assertRaises(p.ProvisionError, renewal.stage, self.old, pins, self.new)
        self.assertTrue(_stamp(self.old) == before)

    def test_failed_second_copy(self):
        pins = self.pair()
        before = _stamp(self.old)
        replace = renewal._replace

        def interrupt(source, role, *args):
            if role == "edge":
                raise OSError("private")
            return replace(source, role, *args)

        with patch.object(renewal, "_replace", side_effect=interrupt):
            with self.assertRaises(p.ProvisionError) as failure:
                renewal.stage(self.old, pins, self.new)
        self.assertNotIn("private", str(failure.exception))
        self.assertTrue(_stamp(self.old) == before)
        self.assertTrue((self.new / "desktop.img").exists())
        self.assertFalse((self.new / "edge.img").exists())
