"""Synthetic private filesystems, no guests. / 仅用合成私有卷，不启动来宾。"""
from contextlib import closing
import json
import os
import sqlite3
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless
from unittest.mock import patch

from ..assistant import core as pipe
from ..fabric import enroll
from ..resident import core, identity
from ..resident.test_inspect_store import _pack, _stamp
from . import audit, filestore, notestore, reports


def _write(path, data, mode=0o600):
    with path.open("xb") as out:
        os.fchmod(out.fileno(), mode)
        out.write(data)


def _documents(users, device, *, mixed=False, fault=None):
    binding = (device.domain, device.enrollment, device.device)
    if fault == "files-device":
        foreign = "0" * 16 if device.device != "0" * 16 else "1" * 16
        binding = (device.domain, device.enrollment, foreign)
    raw = filestore._snapshot({"draft1": "Private sample", "empty": ""}, *binding)
    if fault == "files-corrupt":
        raw = raw.replace(b"Private", b"Changed")
    _write(users / "files.json", raw)
    if mixed:
        raw = notestore._snapshot(["Note", "", ""], device.domain, device.enrollment, device.device)
        _write(users / "notes.json", raw)


def _build(folder, path, role, fault):
    # All formatting and ownership changes target a new anonymous fixture only.
    # 格式化和属主调整仅作用于新建的匿名测试文件。
    owners = {"/users": 1101, "/enroll": 0}
    for name in ("role", "ca.crt", "peer.crt", "peer.key", "pins.json"):
        owners["/enroll/" + name] = 0
    if role == "desktop":
        owners["/users/reports.json"] = 0 if fault == "owner" else 1101
    for name in ("files.json", "notes.json"):
        if (folder / "users" / name).exists():
            owners["/users/" + name] = 0 if fault == "files-owner" and name == "files.json" else 1101
    commands = "".join(f"set_inode_field {name} {field} {uid}\n"
                       for name, uid in owners.items() for field in ("uid", "gid"))
    with os.fdopen(os.memfd_create("unified-fixture"), "w+b") as disk:
        fd = disk.fileno()
        os.ftruncate(fd, 32 << 20)
        _pack(fd, folder)
        subprocess.run(["/usr/sbin/debugfs", "-w", "-f", "-", f"/proc/self/fd/{fd}"],
                       input=commands.encode("ascii"), timeout=15, check=True, pass_fds=(fd,),
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        _write(path, os.pread(fd, 32 << 20, 0))


@skipUnless(sys.platform == "linux" and os.geteuid() != 0 and os.getenv("PAOS_CORE_CLI"),
            "unprivileged Linux with PAOS_CORE_CLI")
class Audit(TestCase):
    def setUp(self):
        self.cli = Path(os.environ["PAOS_CORE_CLI"]).resolve(strict=True)
        self.enterContext(patch.object(pipe, "CLI", str(self.cli)))
        self.base = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.root = self.base / "pair"
        self.root.mkdir(mode=0o700)

    def pair(self, fault=None, count=2, revoke=False, reopen=0, documents=None):
        keys = self.base / "keys"
        enroll.provision(keys, approve=True)
        for role in ("desktop", "edge"):
            folder = self.base / role
            session = folder / "session"
            session.mkdir(mode=0o700, parents=True)
            folder.chmod(0o755)
            _write(folder / "PAOS-RESIDENT-90", b"PAOS-ASSIST-60\n", 0o644)
            _write(folder / ".resident-role", role.encode("ascii") + b"\n")
            users = folder / "users"
            users.mkdir(mode=0o700)
            credentials = keys / role
            if role == "desktop" and fault == "pin":
                path = credentials / "pins.json"
                pins = json.loads(path.read_bytes())
                pins["peers"]["edge"] = "e"*64
                path.write_bytes(json.dumps(pins, sort_keys=True).encode("ascii"))
            with (patch.multiple(identity, ROOT=session, STATE=credentials),
                  patch.dict(os.environ, RESIDENT_FRESH="1")):
                device = identity.boot(role)
                if role == "desktop" and count:
                    device.allow()
                with core.Ledger(role) as ledger:
                    for i in range(count):
                        changed = fault == "core" or (role == "edge" and fault == "split")
                        winner = "edge" if changed and i == 0 else "desktop"
                        ledger.execute(lambda: winner)
                if role == "desktop":
                    rows = (("desktop", 300, 120, (False, True)),) * count
                    if fault == "missing":
                        rows = rows[:-1]
                    profile = "f"*64 if fault == "binding" else device.enrollment
                    if fault == "report":
                        rows = (("edge", 120, 300, (True, False)), *rows[1:])
                    raw = reports.encode(device.domain, profile, rows)
                    # Even altered rows are valid in isolation. The comparison to
                    # the original Core history must detect the divergent report.
                    # 单独验算可通过，只有与原核心历史交叉核对才会发现差异。
                    reports.verify(raw, device.domain, profile, tuple(row[0] for row in rows))
                    _write(users / "reports.json", raw)
                    if documents:
                        _documents(users, device, mixed=documents == "mixed", fault=fault)
                    if fault == "event":
                        with closing(sqlite3.connect(session / "core.db")) as db, db:
                            self.assertEqual(db.execute("UPDATE events SET subject='call.2' "
                                                        "WHERE seq=11").rowcount, 1)
                    if revoke:
                        device.revoke()
                    if fault == "regrant":
                        device.allow()
                elif fault == "edge-files":
                    _documents(users, device)
                elif fault == "boots":
                    os.environ["RESIDENT_FRESH"] = "0"
                    identity.boot(role)
                elif fault == "extra":
                    _write(users / "reports.json", b"unexpected")
                for _ in range(reopen):
                    os.environ["RESIDENT_FRESH"] = "0"
                    identity.boot(role)
            credentials.rename(folder / "enroll")
            _write(folder / "enroll/role", role.encode("ascii") + b"\n")
            _build(folder, self.root / f"{role}.img", role, fault)

    def denied(self):
        before = _stamp(self.root)
        with self.assertRaisesRegex(audit.AuditError, "^unified pair audit blocked$"):
            audit.inspect_pair(self.root, self.cli)
        self.assertTrue(_stamp(self.root) == before)

    def test_two_receipts_per_boot_and_no_writes(self):
        self.pair()
        before = _stamp(self.root)
        self.assertEqual(audit.inspect_pair(self.root, self.cli),
                         dict(boots=1, completed=2, reports=2, allowed=True))
        self.assertTrue(_stamp(self.root) == before)

    def test_files_without_notes_or_comparisons(self):
        self.pair(count=0, documents="files")
        before = _stamp(self.root)
        self.assertEqual(audit.inspect_pair(self.root, self.cli),
                         dict(boots=1, completed=0, reports=0, allowed=False))
        self.assertTrue(_stamp(self.root) == before)

    def test_files_with_notes_and_reports(self):
        self.pair(count=1, revoke=True, reopen=1, documents="mixed")
        before = _stamp(self.root)
        self.assertEqual(audit.inspect_pair(self.root, self.cli),
                         dict(boots=2, completed=1, reports=1, allowed=False))
        self.assertTrue(_stamp(self.root) == before)

    def test_files_wrong_device(self):
        self.pair(count=0, documents="mixed", fault="files-device")
        self.denied()

    def test_files_corrupt(self):
        self.pair(count=0, documents="files", fault="files-corrupt")
        self.denied()

    def test_files_wrong_owner(self):
        self.pair(count=0, documents="mixed", fault="files-owner")
        self.denied()

    def test_files_rejected_on_edge(self):
        self.pair(count=0, documents="files", fault="edge-files")
        self.denied()

    def test_revoked_after_completion(self):
        self.pair(count=1, revoke=True)
        self.assertEqual(audit.inspect_pair(self.root, self.cli),
                         dict(boots=1, completed=1, reports=1, allowed=False))

    def test_no_grant_and_no_tasks(self):
        self.pair(count=0)
        self.assertEqual(audit.inspect_pair(self.root, self.cli),
                         dict(boots=1, completed=0, reports=0, allowed=False))

    def test_twenty_boots_keep_history_and_renewed_permission(self):
        self.pair("regrant", count=2, revoke=True, reopen=19)
        self.assertEqual(audit.inspect_pair(self.root, self.cli),
                         dict(boots=20, completed=2, reports=2, allowed=True))

    def test_hidden_first_receipt_diverges(self):
        self.pair("split")
        self.denied()

    def test_rehashed_earlier_report_disagrees_with_unchanged_cores(self):
        self.pair("report")
        self.denied()

    def test_both_cores_agree_but_earlier_winner_disagrees_with_reports(self):
        self.pair("core")
        self.denied()

    def test_earlier_reservation_event_changed_with_reports_intact(self):
        self.pair("event")
        self.denied()

    def test_explicit_pins_bind_the_checked_copies(self):
        self.pair(count=0)
        pins = {Path(name).stem: digest.hex() for name, (_, digest) in _stamp(self.root).items()}
        self.assertEqual(audit.inspect_pair(self.root, self.cli, pins=pins)["completed"], 0)
        for bad in (dict(pins, desktop="0"*64), {"edge": pins["edge"]}, dict(pins, desktop=None)):
            with patch.object(audit.reader, "_tool") as tool, self.assertRaises(audit.AuditError):
                audit.inspect_pair(self.root, self.cli, pins=bad)
            tool.assert_not_called()

    def test_missing_report(self):
        self.pair("missing")
        self.denied()

    def test_report_owner(self):
        self.pair("owner")
        self.denied()

    def test_report_profile(self):
        self.pair("binding")
        self.denied()

    def test_edge_extra_user_file(self):
        self.pair("extra")
        self.denied()

    def test_boot_counter_split(self):
        self.pair("boots")
        self.denied()

    def test_mismatched_peer_even_when_bound_in_core(self):
        self.pair("pin")
        self.denied()

    def test_different_snapshot_and_unsafe_paths(self):
        self.pair(count=0)
        original = os.pread
        changes = []

        def altered(fd, length, offset):
            data = original(fd, length, offset)
            if not changes and length == (1 << 20) and offset == 0:
                changes.append(1)
                return bytes([data[0] ^ 1]) + data[1:]
            return data

        with patch.object(os, "pread", side_effect=altered), patch.object(audit.reader, "_tool") as tool:
            self.denied()
            self.assertEqual(changes, [1])
            tool.assert_not_called()
        source = self.root / "desktop.img"
        source.chmod(0o644)
        self.denied()
        source.chmod(0o600)
        (self.base / "alias").hardlink_to(source)
        self.denied()
