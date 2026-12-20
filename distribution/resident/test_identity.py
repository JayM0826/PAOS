"""Host checks with isolated enrollment and private fixtures. / 私有登记与独立状态测试。"""
from dataclasses import replace
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from distribution.fabric import enroll
from . import identity as i


@unittest.skipUnless(sys.platform == "linux", "Linux guest protocol")
class ResidentIdentity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.base = Path(tmp.name).resolve()
        for name in ("lab", "other"):
            enroll.provision(cls.base / name, approve=True)

    def setUp(self):
        tmp = tempfile.TemporaryDirectory(dir=self.base)
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name)
        self.root = self.work / "session"
        self.root.mkdir(mode=0o700)
        self.file = self.root / "identity.json"
        self.state = self.work / "state"
        shutil.copytree(self.base / "lab/desktop", self.state)
        self.enterContext(patch.multiple(i, ROOT=self.root, STATE=self.state))
        self.enterContext(patch.dict(os.environ, RESIDENT_FRESH="1"))

    def first(self, role="desktop"):
        current = i.boot(role)
        os.environ["RESIDENT_FRESH"] = "0"
        return current

    def test_persist_admission_across_process_restart(self):
        first = self.first()
        self.assertFalse(first.allowed)
        self.assertRegex(first.device, r"^[0-9a-f]{16}$")
        ca = (self.state / "ca.crt").read_bytes()
        self.assertEqual(first.domain, hashlib.sha256(ca).hexdigest())
        self.assertEqual(self.file.stat().st_mode & 0o777, 0o600)
        self.assertNotIn(b"BEGIN", self.file.read_bytes())
        first.allow()
        self.assertTrue(first.allowed)
        command = """from distribution.resident import identity as i
from pathlib import Path
import sys
i.ROOT, i.STATE = map(Path, sys.argv[1:])
active = i.boot("desktop")
if not active.allowed or active.boots != 2:
    raise SystemExit(1)
active.revoke()
"""
        child = subprocess.run([sys.executable, "-B", "-c", command, self.root, self.state],
                               capture_output=True, timeout=30)
        self.assertEqual(child.returncode, 0)
        self.assertFalse(child.stdout or child.stderr)
        active = i.boot("desktop")
        self.assertEqual((active.boots, active.device, active.generation), (3, first.device, 1))
        self.assertFalse(active.allowed)
        self.assertFalse(first.allowed)
        self.assertRaises(i.IdentityError, first.allow)

    def test_rotation_resets_grant_not_enrollment(self):
        current = self.first()
        current.allow()
        previous = i.read("desktop")
        current.rotate()
        self.assertFalse(current.allowed or previous.allowed)
        self.assertEqual((current.generation, current.boots), (2, 1))
        self.assertNotEqual(current.device, previous.device)
        self.assertEqual(current.enrollment, previous.enrollment)
        self.assertRaises(i.IdentityError, previous.rotate)
        current.allow()
        restored = i.boot("desktop")
        self.assertTrue(restored.allowed)
        self.assertEqual((restored.device, restored.generation), (current.device, 2))

    def test_edge_initial_pin_and_revocation(self):
        with patch.object(i, "STATE", self.base / "lab/edge"):
            edge = self.first("edge")
            self.assertTrue(edge.allowed)
            edge.revoke()
            restored = i.boot("edge")
            self.assertFalse(restored.allowed)
            restored.allow()
            restored.rotate()
            self.assertFalse(i.boot("edge").allowed)
        self.assertRaises(i.IdentityError, i.boot, "desktop")
        self.assertRaises(i.IdentityError, i.read, "desktop")

    def test_resumed_core_layout_and_stale_grant(self):
        first = self.first()
        first.allow()
        snapshot = i.read("desktop")
        first.revoke()
        first.allow()
        self.assertFalse(snapshot.allowed)
        self.assertRaises(i.IdentityError, snapshot.revoke)
        # Only check coexistence. Core owns the ledger and recovery checks.
        # 此处只检查目录共存，账本和恢复由 Core 校验。
        (self.root / "core.lock").touch(mode=0o600)
        paths = [self.root / name for name in ("core.db", "core.db-journal")]
        for path in paths:
            path.write_bytes(b"untouched")
        for number in range(2, 12):
            restored = i.boot("desktop")
            self.assertEqual((restored.boots, restored.device, restored.generation), (number, first.device, 1))
            self.assertTrue(restored.allowed)
        self.assertTrue(all(path.read_bytes() == b"untouched" for path in paths))

    def test_concurrent_boot_cannot_invalidate_idle_core(self):
        import fcntl
        active = self.first()
        active.allow()
        lock = self.root / "core.lock"
        lock.touch(mode=0o600)
        with lock.open("rb") as lease:
            fcntl.flock(lease, fcntl.LOCK_EX)
            self.assertRaises(i.IdentityError, i.boot, "desktop")
            self.assertTrue(active.allowed)
            self.assertEqual(i.read("desktop").boots, 1)
            active.revoke()
            self.assertFalse(active.allowed)
        self.assertEqual(i.boot("desktop").boots, 2)

    def test_noncanonical_directory_and_unsafe_pin_paths(self):
        alias = self.work / "alias"
        alias.symlink_to(self.root)
        with patch.object(i, "ROOT", alias):
            self.assertRaises(i.IdentityError, i.boot, "desktop")
        pins = self.state / "pins.json"
        pins.chmod(0o644)
        self.assertRaises(i.IdentityError, i.boot, "desktop")
        pins.chmod(0o600)
        twin = self.work / "twin"
        twin.hardlink_to(pins)
        self.assertRaises(i.IdentityError, i.boot, "desktop")
        pins.unlink()
        pins.symlink_to(twin)
        self.assertRaises(i.IdentityError, i.boot, "desktop")
        self.assertFalse(self.file.exists())

    def test_freshness_role_and_layout(self):
        for bad in ("edge", "server", "", True):
            self.assertRaises(i.IdentityError, i.boot, bad)
        for marker in ("", "true", "0"):
            os.environ["RESIDENT_FRESH"] = marker
            self.assertRaises(i.IdentityError, i.boot, "desktop")
        os.environ["RESIDENT_FRESH"] = "1"
        self.assertFalse(list(self.root.iterdir()))
        i.boot("desktop")
        self.assertRaises(i.IdentityError, i.boot, "desktop")
        os.environ["RESIDENT_FRESH"] = "0"
        stray = self.root / ".identity.next"
        stray.touch()
        self.assertRaises(i.IdentityError, i.boot, "desktop")
        stray.unlink()
        self.file.unlink()
        self.assertRaises(i.IdentityError, i.boot, "desktop")

    def test_invalid_storage_and_record(self):
        self.first()
        good = self.file.read_bytes()
        record = i._record("desktop")
        for changes in (dict(grant=1), dict(nonce="1"), dict(boots=True), dict(generation=-1),
                        dict(generation=2), dict(revision=2**63), dict(domain="0"*64)):
            self.file.write_bytes(replace(record, **changes).encode())
            self.assertRaises(i.IdentityError, i.read, "desktop")
        for bad in (b"", b"{}", b"[]", good[:-1], good.replace(b"false", b"true"), bytes(8193)):
            self.file.write_bytes(bad)
            self.assertRaises(i.IdentityError, i.boot, "desktop")
            self.assertEqual(self.file.read_bytes(), bad)
        self.file.write_bytes(good)
        self.root.chmod(0o750)
        self.assertRaises(i.IdentityError, i.boot, "desktop")
        self.root.chmod(0o700)
        self.file.chmod(0o644)
        self.assertRaises(i.IdentityError, i.boot, "desktop")
        self.file.chmod(0o600)
        alias = self.work / "alias"
        alias.hardlink_to(self.file)
        self.assertRaises(i.IdentityError, i.boot, "desktop")
        self.file.unlink()
        self.file.symlink_to(alias)
        self.assertRaises(i.IdentityError, i.boot, "desktop")

    def test_transport_mismatch(self):
        active = self.first()
        active.allow()
        before = self.file.read_bytes()
        with patch.object(i, "STATE", self.base / "other/desktop"):
            self.assertRaises(i.IdentityError, lambda: active.allowed)
            self.assertRaises(i.IdentityError, i.boot, "desktop")
        for name in ("ca.crt", "peer.crt", "peer.key", "pins.json"):
            path = self.state / name
            original = path.read_bytes()
            path.write_bytes((self.base / "other/desktop" / name).read_bytes())
            self.assertRaises(i.IdentityError, i.boot, "desktop")
            path.write_bytes(original)
        path = self.state / "pins.json"
        data = json.loads(path.read_bytes())
        data["peers"]["edge"] = "d" * 64
        path.write_text(json.dumps(data, sort_keys=True), encoding="ascii")
        self.assertRaises(i.IdentityError, i.boot, "desktop")
        self.assertRaises(i.IdentityError, active.allow)
        self.assertEqual(before, self.file.read_bytes())

    def test_bad_chain_on_fresh_boot(self):
        shutil.copyfile(self.base / "other/desktop/ca.crt", self.state / "ca.crt")
        self.assertRaises(i.IdentityError, i.boot, "desktop")
        self.assertFalse(self.file.exists())

    def test_writer_lock_and_publication_failure(self):
        import fcntl
        active = self.first()
        fd = os.open(self.root, os.O_DIRECTORY | os.O_RDONLY)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX)
            self.assertFalse(i.read("desktop").allowed)
            self.assertRaises(i.IdentityError, active.allow)
        finally:
            os.close(fd)
        with patch.object(i.os, "replace", side_effect=OSError):
            self.assertRaises(i.IdentityError, active.allow)
        self.assertFalse(i.read("desktop").allowed)
        self.assertEqual(set(self.root.iterdir()), {self.file})
        active.allow()
        with patch.object(i.os, "fsync", side_effect=[None, OSError()]):
            with self.assertRaisesRegex(i.IdentityError, "publication uncertain"):
                active.revoke()
        self.assertFalse(active.allowed or i.read("desktop").allowed)
