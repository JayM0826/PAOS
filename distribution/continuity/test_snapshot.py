"""Linux cold copies with the actual Core. / 使用真实 Core 验证 Linux 冷归档。"""

from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import stat
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from distribution.corelab.check import Session
from . import snapshot

_OWNER = "domain.lab"


def _digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


@unittest.skipUnless(os.environ.get("PAOS_CORE_CLI"), "requires PAOS_CORE_CLI")
class SnapshotTests(unittest.TestCase):
    def setUp(self):
        self.cli = Path(os.environ["PAOS_CORE_CLI"])
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.live = self.root / "live"
        self.archive = self.root / "saved"
        self.copy = self.root / "recovered"
        with Session(self.cli, self.live, owner=_OWNER) as core:
            core.call("enroll", id="u", kind="user")
            core.call("bind_identity", id="u", fingerprint="a" * 64)
            self.events = core.call("events", after=0, limit=10)

    def save(self):
        return snapshot.save(self.live, self.archive, _OWNER)

    def reject_save(self):
        with self.assertRaises(RuntimeError):
            self.save()
        self.assertFalse(os.path.lexists(self.archive))

    def test_copies_are_private_archives_even_before_restore(self):
        before = self.live.read_bytes()
        digest = self.save()
        self.assertEqual(digest, _digest(self.archive))
        self.assertEqual(self.live.read_bytes(), before)
        with Session(self.cli, self.live, mode="system-open") as core:
            core.call("suspend_identity", id="u", epoch=1)
        suspended = self.live.read_bytes()
        snapshot.restore(self.archive, self.copy, _OWNER, digest)
        self.assertEqual(self.copy.read_bytes(), self.archive.read_bytes())
        self.assertFalse(self.copy.samefile(self.archive))
        for path in (self.archive, self.copy):
            self.assertEqual(path.stat().st_mode, stat.S_IFREG | 0o600)
            self.assertEqual(path.stat().st_nlink, 1)
            with Session(self.cli, path, mode="system-read") as reader:
                self.assertEqual(reader.call("store_info"), {"version": 2, "archived": True})
                self.assertEqual(reader.call("events", after=0, limit=10), self.events)
                self.assertEqual(reader.call("identity", id="u")["epoch"], 1)
                reader.reject("verify_identity", id="u", epoch=1, fingerprint="a" * 64)
                reader.reject("enroll", id="d", kind="device")
                reader.reject("recover_interrupted")
            denied = subprocess.run([self.cli, "system-open", path, _OWNER], input=b"",
                                    capture_output=True, timeout=10, env={})
            self.assertNotEqual(denied.returncode, 0)
            self.assertEqual(json.loads(denied.stderr), {"error": "denied"})
            self.assertEqual(_digest(path), digest)
        self.assertEqual(self.live.read_bytes(), suspended)
        with Session(self.cli, self.live, mode="system-read") as core:
            self.assertEqual(core.call("identity", id="u")["state"], "SUSPENDED")

    def test_wrong_domain_or_image_role(self):
        for owner in ("", "a" * 97, "wrong", "非法", "domain.lab\n", None):
            with self.subTest(owner=owner), self.assertRaises(RuntimeError):
                snapshot.save(self.live, self.archive, owner)
        digest = self.save()
        with self.assertRaises(RuntimeError):
            snapshot.restore(self.archive, self.copy, "wrong", digest)
        with self.assertRaises(RuntimeError):
            snapshot.save(self.archive, self.copy, _OWNER)
        with self.assertRaises(RuntimeError):
            snapshot.restore(self.live, self.copy, _OWNER, _digest(self.live))
        self.assertFalse(self.copy.exists())

    def test_reject_stale_or_malformed_pin(self):
        digest = self.save()
        for pin in (None, 1, "", digest.upper(), digest + "\n", "0" * 64):
            with self.subTest(pin=pin), self.assertRaises(RuntimeError):
                snapshot.restore(self.archive, self.copy, _OWNER, pin)
        # A newer, structurally valid archive must still fail with the old pin.
        # 另一份新归档即使结构完整，也不能接受旧摘要。
        with Session(self.cli, self.live, mode="system-open") as core:
            core.call("suspend_identity", id="u", epoch=1)
        newer = self.root / "newer"
        current = snapshot.save(self.live, newer, _OWNER)
        with self.assertRaises(RuntimeError):
            snapshot.restore(newer, self.copy, _OWNER, digest)
        with self.assertRaises(RuntimeError):
            snapshot.restore(self.archive, self.copy, _OWNER, current)
        self.assertFalse(self.copy.exists())

    def test_detect_schema_tampering_bad_metadata_and_broken_references(self):
        before = self.live.read_bytes()
        for statement in ("DROP TABLE holds", "UPDATE core_meta SET archived=2",
                          "UPDATE core_meta SET version=1", "DELETE FROM principals",
                          "CREATE TRIGGER skip BEFORE UPDATE ON core_meta BEGIN "
                          "SELECT RAISE(IGNORE); END"):
            with self.subTest(sql=statement):
                self.live.write_bytes(before)
                with closing(sqlite3.connect(self.live)) as db:
                    db.executescript("PRAGMA ignore_check_constraints=ON;"
                                     "PRAGMA foreign_keys=OFF;" + statement)
                self.reject_save()

    def test_reject_wal_corruption_and_trailing_data_even_with_matching_pin(self):
        self.save()
        data = self.archive.read_bytes()
        for image in (b"", b"bad", data[:-1], data + b"x", data[:18] + b"\2\2" + data[20:],
                      data[:100] + b"\xff" + data[101:]):
            self.archive.write_bytes(image)
            with self.assertRaises(RuntimeError):
                snapshot.restore(self.archive, self.copy, _OWNER, _digest(self.archive))
        self.assertFalse(self.copy.exists())

    def test_reject_oversized_store(self):
        with self.live.open("r+b") as stream:
            stream.truncate(snapshot._MAX_SIZE + 1)
        self.reject_save()

    def test_reject_sidecars_on_both_paths_including_dangling_links(self):
        for path in (self.live, self.archive):
            for suffix in ("-wal", "-journal", "-shm"):
                sidecar = path.with_name(path.name + suffix)
                sidecar.symlink_to("missing")
                self.reject_save()
                sidecar.unlink()
                sidecar.touch()
                self.reject_save()
                sidecar.unlink()
        with self.assertRaises(RuntimeError):
            snapshot.save(self.live, self.root / "live-journal", _OWNER)

    def test_require_private_canonical_files_and_parents(self):
        self.live.chmod(0o640)
        self.reject_save()
        self.live.chmod(0o600)
        self.root.chmod(0o750)
        self.reject_save()
        self.root.chmod(0o700)
        alias = self.root / "alias"
        alias.symlink_to(self.root)
        with self.assertRaises(RuntimeError):
            snapshot.save(self.live, alias / "out", _OWNER)
        alias.unlink()
        alias.hardlink_to(self.live)
        self.reject_save()
        alias.unlink()
        self.live.rename(alias)
        self.live.symlink_to(alias)
        self.reject_save()
        self.live.unlink()
        os.mkfifo(self.live, 0o600)
        self.reject_save()

    def test_existing_targets_and_aliases_are_never_replaced(self):
        original = self.live.read_bytes()
        self.archive.symlink_to(self.live)
        with self.assertRaises(RuntimeError):
            self.save()
        self.assertTrue(self.archive.is_symlink())
        self.archive.unlink()
        digest = self.save()
        with self.assertRaises(RuntimeError):
            self.save()
        with self.assertRaises(RuntimeError):
            snapshot.restore(self.archive, self.live, _OWNER, digest)
        self.assertEqual(self.live.read_bytes(), original)
        self.assertEqual(_digest(self.archive), digest)

    def test_source_replacement_and_new_journal_before_publication(self):
        sync = os.fsync
        for replace in (False, True):
            def race(fd):
                sync(fd)
                if replace:
                    self.live.rename(self.root / "old")
                    self.live.write_bytes((self.root / "old").read_bytes())
                    self.live.chmod(0o600)
                else:
                    (self.root / "live-journal").touch()

            with patch.object(os, "fsync", side_effect=race):
                self.reject_save()
            (self.root / "live-journal").unlink(missing_ok=True)

    def test_competing_creation_at_link_is_preserved(self):
        link = os.link

        def race(*args, **kwargs):
            self.archive.write_bytes(b"winner")
            link(*args, **kwargs)

        with patch.object(os, "link", side_effect=race), self.assertRaises(RuntimeError):
            self.save()
        self.assertEqual(self.archive.read_bytes(), b"winner")

    def test_reject_published_bytes_changed_during_link(self):
        link = os.link

        def race(*args, **kwargs):
            link(*args, **kwargs)
            with self.archive.open("r+b") as stream:
                stream.write(b"changed")

        with patch.object(os, "link", side_effect=race), self.assertRaises(RuntimeError):
            self.save()
        self.assertTrue(self.archive.read_bytes().startswith(b"changed"))

    def test_sync_failures_before_and_after_publication(self):
        with patch.object(os, "fsync", side_effect=OSError):
            self.reject_save()
        self.assertEqual(list(self.root.iterdir()), [self.live])
        sync = os.fsync

        def fail_directory(fd):
            if stat.S_ISDIR(os.fstat(fd).st_mode):
                raise OSError
            sync(fd)

        with patch.object(os, "fsync", side_effect=fail_directory), self.assertRaises(RuntimeError):
            self.save()
        # Publication occurred but durability is unknown. Never overwrite on retry.
        # 已生成文件但持久性未确认，重试不得覆盖。
        self.assertTrue(self.archive.is_file())
        with self.assertRaises(RuntimeError):
            self.save()
