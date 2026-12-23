"""Offline synthetic disks only. / 仅使用离线合成卷。"""
from contextlib import ExitStack
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
import unittest
from unittest.mock import patch

from ..fabric import enroll
from ..resident import identity
from ..resident.test_inspect_store import _stamp
from . import anchor, audit, provision as p, renewal_stage as renewal, reports
from .test_audit import _build, _documents, _write


@unittest.skipUnless(sys.platform == "linux" and os.geteuid() != 0, "ordinary Linux account")
class RenewalStage(unittest.TestCase):
    def setUp(self):
        self.base = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.old = self.base / "old"
        self.new = self.base / "new"

    def pair(self, granted=False, documents=None):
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
                raw = reports.encode(record.domain, record.enrollment, (("desktop", 300, 120, (False, True)),))
                _write(tree / "users/reports.json", raw)
                if documents:
                    _documents(tree / "users", identity.Identity(record), mixed=documents == "mixed")
            _build(tree, self.old / (role + ".img"), role, None)
        return {Path(name).stem: digest.hex() for name, (_, digest) in _stamp(self.old).items()}

    def test_rotated_ca_rejects_old_leaves(self):
        pins = self.pair()
        time.sleep(1.05)
        updated = renewal.stage(self.old, pins, self.new)
        for role in p.ROLES:
            with ExitStack() as stack:
                certs = Path(stack.enter_context(TemporaryDirectory(dir="/dev/shm")))
                for root, hashes in ((self.old, pins), (self.new, updated)):
                    fd, _ = audit._snapshot(stack, root / (role + ".img"), hashes[role])
                    for item in ("ca.crt", "peer.crt"):
                        _write(certs / (root.name + "-" + item),
                               renewal.disk._tool(fd, "cat /enroll/" + item))
                # The rejected old leaf must still pass under its own CA.
                # 要求被拒的旧证书仍可在原 CA 下通过校验。
                for purpose in ("sslclient", "sslserver"):
                    for ca, leaf, expected in (("old", "old", 0), ("new", "new", 0), ("new", "old", 2)):
                        with self.subTest(role=role, purpose=purpose, ca=ca, leaf=leaf):
                            result = subprocess.run(
                                ["/usr/bin/openssl", "verify", "-no-CApath", "-no-CAstore",
                                 "-CAfile", ca + "-ca.crt", "-x509_strict", "-check_ss_sig",
                                 "-purpose", purpose, "-verify_hostname", role + ".paos.invalid",
                                 leaf + "-peer.crt"], cwd=certs, timeout=10,
                                env={"OPENSSL_CONF": "/dev/null"}, stdin=subprocess.DEVNULL,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                            self.assertEqual(result.returncode, expected)

    def assert_documents(self, fd, *, mixed):
        # Compare with the original input, independently of the staging digest.
        # 直接对照最初输入，独立于暂存流程的摘要检查。
        for name in ("files.json", "notes.json", "reports.json"):
            raw = renewal.disk._tool(fd, "cat /users/" + name, limit=524288)
            expected = self.base / "desktop" / "users" / name
            if name == "notes.json" and not mixed:
                self.assertFalse(raw)
            else:
                self.assertTrue(raw and raw == expected.read_bytes())

    def test_files_without_notes(self):
        pins = self.pair(documents="files")
        before = _stamp(self.old)
        time.sleep(1.05)
        updated = renewal.stage(self.old, pins, self.new)
        with ExitStack() as stack:
            fd, _ = audit._snapshot(stack, self.new / "desktop.img", updated["desktop"])
            self.assert_documents(fd, mixed=False)
        self.assertTrue(_stamp(self.old) == before)

    def test_changed_files_block_staging(self):
        pins = self.pair(documents="mixed")
        before = _stamp(self.old)
        original = renewal.disk._tool
        reads = 0

        def changed(fd, command=None, **kwargs):
            nonlocal reads
            raw = original(fd, command, **kwargs)
            if command == "cat /users/files.json":
                reads += 1
                if reads == 2:
                    return raw.replace(b"Private", b"Changed")
            return raw

        time.sleep(1.05)
        with patch.object(renewal.disk, "_tool", side_effect=changed):
            self.assertRaises(p.ProvisionError, renewal.stage, self.old, pins, self.new)
        self.assertEqual(reads, 2)
        self.assertTrue(_stamp(self.old) == before)

    def test_repeated_rotation(self):
        pins = self.pair(documents="mixed")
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
                    if role == "desktop":
                        self.assert_documents(new, mixed=True)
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
