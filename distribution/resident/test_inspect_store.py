"""Synthetic guest filesystems on private anonymous memory files. / 匿名内存文件中的合成来宾卷。"""
from dataclasses import replace
from hashlib import sha256
from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
import stat
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from ..assistant import core as pipe
from . import core, identity, inspect_store as check, vault


def _pack(fd, folder, *, bad_links=False):
    # Test-only ext4 fixture. Format only a new anonymous file and never mount it.
    # 只构建测试夹具，仅格式化新建的匿名内存文件，绝不挂载。
    path = f"/proc/self/fd/{fd}"
    info = os.fstat(fd)
    if not stat.S_ISREG(info.st_mode) or info.st_nlink or info.st_size != 32 << 20:
        raise ValueError("expected private anonymous fixture")
    subprocess.run(["/usr/sbin/mkfs.ext4", "-q", "-L", "PAOSSTATE", "-E",
                    "root_owner=0:0,nodiscard,lazy_itable_init=0,lazy_journal_init=0",
                    "-d", folder, path], pass_fds=(fd,), check=True, timeout=20,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    owners = {"/PAOS-RESIDENT-90": 0, "/.resident-role": 0, "/session": 1101}
    owners.update(("/session/" + item.name, 1101) for item in (folder / "session").iterdir())
    fields = "".join(f"set_inode_field {name} {what} {uid}\n"
                     for name, uid in owners.items() for what in ("uid", "gid"))
    if bad_links:
        fields += "set_inode_field /session/core.db links_count 2\n"
    subprocess.run(["/usr/sbin/debugfs", "-w", "-f", "-", path], input=fields.encode("ascii"),
                   pass_fds=(fd,), check=True, timeout=15,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def _timeout():
    raise TimeoutError


def _stamp(root):
    return {path.name: (path.stat().st_mtime_ns, sha256(path.read_bytes()).digest())
            for path in root.iterdir()}


@unittest.skipUnless(sys.platform == "linux" and os.geteuid() != 0 and os.getenv("PAOS_CORE_CLI"),
                     "requires Linux, unprivileged operator and PAOS_CORE_CLI")
class Inspection(unittest.TestCase):
    def setUp(self):
        self.cli = Path(os.environ["PAOS_CORE_CLI"]).resolve(strict=True)
        self.enterContext(patch.object(pipe, "CLI", str(self.cli)))
        self.base = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.root = self.base / "vault"

    def create(self, fault=None):
        with vault.session(self.root, "a"*64, "b"*64, create=True, approve=True) as state:
            if fault == "empty":
                return
            state.begin()
            labels = {}
            for role, volume in state.volumes.items():
                folder = self.base / role
                session = folder / "session"
                session.mkdir(parents=True, mode=0o700)
                marker = folder / "PAOS-RESIDENT-90"
                marker.write_bytes(b"PAOS-ASSIST-60\n")
                marker.chmod(0o644)
                tag = folder / ".resident-role"
                tag.write_text(role + "\n", encoding="ascii")
                tag.chmod(0o600)
                with (patch.multiple(identity, ROOT=session, STATE=state.root / role),
                      patch.dict(os.environ, RESIDENT_FRESH="1")):
                    user = identity.boot(role)
                    if role == "desktop":
                        user.allow()
                    labels[role] = user.device
                    with core.Ledger(role) as ledger:
                        if role == "edge" and fault == "partial":
                            with self.assertRaises(TimeoutError):
                                ledger.execute(_timeout)
                        else:
                            ledger.execute(lambda: "edge" if role == "edge" and fault == "split" else "equal")
                    if role == "edge":
                        if fault == "event":
                            with closing(sqlite3.connect(session / "core.db")) as db, db:
                                db.execute("UPDATE events SET subject='call.2' WHERE seq=11")
                        if fault == "unsafe":
                            (session / "core.db").chmod(0o644)
                        if fault == "tag":
                            tag.write_bytes(b"desktop\n")
                        if fault == "journal":
                            (session / "core.db-journal").touch()
                        if fault == "revoked":
                            user.revoke()
                        if fault == "mismatch":
                            record = replace(identity._record(role), enrollment="0"*64)
                            (session / "identity.json").write_bytes(record.encode())
                _pack(volume, folder, bad_links=role == "desktop" and fault == "links")
            state.commit(labels)

    def denied(self):
        before = _stamp(self.root)
        with self.assertRaisesRegex(check.InspectionError, "^resident inspection blocked$"):
            check.inspect_pair(self.root, self.cli)
        self.assertTrue(_stamp(self.root) == before)

    def cli_check(self, success):
        result = subprocess.run([sys.executable, "-B", "-m", "distribution.resident.inspect_store",
                                 self.root, self.cli], capture_output=True, timeout=60)
        self.assertEqual(result.returncode, 0 if success else 1)
        self.assertFalse(result.stderr)
        expected = dict(schema="paos.resident.inspect.v1", status="consistent" if success else "blocked",
                        repair=False, physical="not_run")
        if success:
            expected.update(generation=1, matched_receipts=1, remaining_per_role=511)
        self.assertTrue(json.loads(result.stdout) == expected)

    def test_reopen_read_only_across_processes(self):
        self.create()
        before = _stamp(self.root)
        self.cli_check(True)
        self.assertTrue(before == _stamp(self.root))
        with vault.inspect(self.root):
            self.denied()
        with vault.session(self.root, "a"*64, "b"*64, approve=True) as state:
            state.begin()
        self.denied()
        self.cli_check(False)

    def test_no_complete_generation(self):
        self.create("empty")
        self.denied()

    def test_fsck_failure_is_a_hard_stop(self):
        self.create("links")
        with vault.inspect(self.root) as info:
            with os.fdopen(os.memfd_create("test-fsck", os.MFD_ALLOW_SEALING), "w+b") as dst:
                check._image(info.volumes["desktop"], dst.fileno(), info.images["desktop"])
                with self.assertRaises(subprocess.CalledProcessError):
                    check._tool(dst.fileno())
        self.denied()

    def test_changed_second_read_never_reaches_fsck(self):
        self.create()
        original = os.pread
        verified = set()
        changed = []

        def substitute(fd, length, offset):
            data = original(fd, length, offset)
            if length == check._VOLUME and offset == 0:
                verified.add(fd)
            elif fd in verified and length == 1 << 20 and offset == 0:
                # Change a byte outside the filesystem superblock only on the copy.
                # 仅在第二次读取时改变超级块外的一个字节。
                changed.append(fd)
                return bytes([data[0] ^ 1]) + data[1:]
            return data

        with patch.object(os, "pread", side_effect=substitute), patch.object(check, "_tool") as tool:
            self.denied()
        self.assertEqual(len(changed), 1)
        tool.assert_not_called()

    def test_hidden_intermediate_event_mismatch(self):
        self.create("event")
        self.denied()

    def test_divergent_successful_core_receipts(self):
        self.create("split")
        self.denied()

    def test_unfinished_core_step_is_never_recovered(self):
        self.create("partial")
        self.denied()

    def test_wrong_role_marker(self):
        self.create("tag")
        self.denied()

    def test_rehashed_enrollment_change(self):
        self.create("mismatch")
        self.denied()

    def test_unsafe_database_permissions(self):
        self.create("unsafe")
        self.denied()

    def test_rollback_journal_refused(self):
        self.create("journal")
        self.denied()

    def test_revoked_despite_valid_history(self):
        self.create("revoked")
        self.denied()
