"""Synthetic state only. / 只使用本次创建的合成状态。"""
from contextlib import redirect_stdout
from hashlib import file_digest, sha256
import io
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from . import reconcile as r


_BUILD = "a" * 64
_FIRST = dict(desktop="1"*64, edge="2"*64)
_SECOND = dict(desktop="3"*64, edge="4"*64)


def encoded(obj):
    return (json.dumps(obj, sort_keys=True) + "\n").encode("ascii")


def record(boots=1, pins=_FIRST, **updates):
    data = dict(build=_BUILD, boots=boots, completed=boots, allowed=True,
                devices=dict(desktop="a"*16, edge="b"*16), pins=pins)
    return encoded({**data, **updates})


def classify(boot=None, checkpoint=None, staged=None, pins=_FIRST):
    marker = None if boot is None else encoded(dict(boot=boot))
    return r._classify(_BUILD, marker, checkpoint, staged, pins)


class Classify(unittest.TestCase):
    def test_unused_and_initial(self):
        self.assertEqual(classify(), "no_checkpoint")
        self.assertEqual(classify(1), "pending_initial")
        self.assertEqual(classify(2), "inconsistent")
        self.assertEqual(classify(1, None, record()), "pending_staged")
        self.assertEqual(classify(None, None, record()), "orphan_next")

    def test_checkpoint_and_terminal_boot(self):
        for n in (1, 32):
            self.assertEqual(classify(None, record(n)), "checkpoint_match")
            self.assertEqual(classify(None, record(n), pins=_SECOND), "checkpoint_mismatch")
            self.assertEqual(classify(n, record(n)), "pending_published")
            self.assertEqual(classify(n, record(n), pins=_SECOND), "pending_mismatch")
        self.assertEqual(classify(None, record(33)), "invalid_checkpoint")

    def test_before_and_after_candidate_publication(self):
        current, candidate = record(), record(2, _SECOND)
        self.assertEqual(classify(2, current), "pending_unchanged")
        self.assertEqual(classify(2, current, pins=_SECOND), "pending_changed")
        self.assertEqual(classify(2, current, candidate, _SECOND), "pending_staged")
        self.assertEqual(classify(2, current, candidate), "pending_mismatch")
        self.assertEqual(classify(2, candidate, pins=_SECOND), "pending_published")
        self.assertEqual(classify(None, current, candidate), "orphan_next")

    def test_only_reachable_launch_counts_and_admission(self):
        for boots, tasks, allowed in ((1, 2, False), (1, 49, True), (2, 50, True),
                                      (2, 51, False), (21, 21, True), (32, 111, False)):
            self.assertEqual(classify(None, record(boots, completed=tasks, allowed=allowed)),
                             "checkpoint_match")
        for boots, tasks, allowed in ((1, 1, False), (1, 49, False), (2, 50, False),
                                      (2, 5, True), (32, 112, True)):
            self.assertEqual(classify(None, record(boots, completed=tasks, allowed=allowed)),
                             "inconsistent")
        for now, later, allowed in ((1, 50, True), (1, 4, True), (2, 3, False)):
            candidate = record(2, _SECOND, completed=later, allowed=allowed)
            self.assertEqual(classify(2, record(completed=now), candidate, _SECOND), "inconsistent")

    def test_unrelated_records(self):
        current = record(completed=2)
        for candidate in (record(2, _SECOND), record(3, _SECOND),
                          record(2, _SECOND, completed=3, devices=dict(desktop="c"*16, edge="b"*16)),
                          record(2, dict(_SECOND, edge=_FIRST["desktop"]), completed=3)):
            self.assertEqual(classify(2, current, candidate, _SECOND), "inconsistent")
        for n in (1, 4):
            self.assertEqual(classify(n, record(2)), "inconsistent")
        self.assertEqual(classify(1, record(), record()), "inconsistent")
        self.assertEqual(classify(2, record(build="0"*64)), "build_mismatch")
        self.assertEqual(classify(2, record(), record(2, _SECOND, build="0"*64)), "build_mismatch")

    def test_invalid_shape_and_duplicate_keys(self):
        for raw in (b"", b"{}", b"\xff", b" "*2049, record().rstrip(), b'{"allowed":true,' + record()[1:],
                    record(0), record(True), record(2, completed=1), record(completed=513),
                    record(allowed=1), record(extra=True), record(pins=dict(_FIRST, edge="1"*64)),
                    record(devices={"edge": "b"*16})):
            self.assertEqual(classify(2, raw), "invalid_checkpoint")
        self.assertEqual(classify(2, record(), b'{"build":'), "invalid_next")
        for n in (True, 0, 33, 2.0, "2"):
            self.assertEqual(classify(n), "invalid_pending")
        self.assertEqual(classify(1, pins={"desktop": "1"*64}), "invalid_volumes")

    def test_stream_length(self):
        block = b"x" * (1 << 20)
        with patch.object(r, "_SIZE", len(block)):
            self.assertEqual(r._digest(io.BytesIO(block)), sha256(block).hexdigest())
            for data in (block[:-1], block + b"x"):
                self.assertRaises(ValueError, r._digest, io.BytesIO(data))

    def test_public_result_contains_no_inputs_and_never_authorizes(self):
        path = "private-example"
        with patch.object(sys, "argv", ["reconcile", path, _BUILD]), redirect_stdout(io.StringIO()) as out:
            self.assertEqual(r.main(), 1)
        self.assertEqual(json.loads(out.getvalue()), dict(state="unavailable", automatic_retry=False))
        with patch.object(sys, "argv", ["reconcile", path]), redirect_stdout(io.StringIO()) as usage:
            self.assertEqual(r.main(), 2)
        self.assertNotIn(path, usage.getvalue())


@unittest.skipUnless(sys.platform == "linux" and os.geteuid() != 0, "ordinary Linux account")
class Files(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.volumes = self.root / "volumes"
        self.volumes.mkdir(mode=0o700)
        self.file("lock", b"")
        self.pins = {}
        for role in ("desktop", "edge"):
            image = self.file("volumes/" + role + ".img", role.encode("ascii"))
            with image.open("r+b") as stream:
                stream.truncate(32 << 20)
                self.pins[role] = file_digest(stream, "sha256").hexdigest()
        self.file("checkpoint.json", record(pins=self.pins))

    def file(self, name, raw):
        path = self.root / name
        with path.open("xb") as stream:
            os.fchmod(stream.fileno(), 0o600)
            stream.write(raw)
        return path

    def expect(self, label):
        observed = r.diagnose(self.root, _BUILD)
        self.assertEqual(observed, dict(state=label, automatic_retry=False))

    def desk(self, boot, mode, tasks=1):
        data = dict(build=_BUILD, allowed=False, boots=boot, mode=mode, denials=0,
                    completed=boot * tasks, reports=boot * tasks, health=1,
                    pairings=tasks, tasks=tasks, offsets_ms=[0] * tasks, span_ms=0)
        fields = {}
        if mode == "workspace":
            data["publication"] = "checkpoint.json"
            fields["workspace"] = sha256(encoded(data)).hexdigest()
        folder = self.root / f"launch-{boot:02d}"
        folder.mkdir(mode=0o700)
        evidence = self.file(folder / "evidence.json", encoded(data))
        (self.root / "checkpoint.json").write_bytes(record(
            boot, self.pins, allowed=False, completed=boot * tasks, **fields))
        return evidence

    def test_workspace_requires_matching_current_evidence(self):
        path = self.desk(1, "workspace", 0)
        os.utime(path, ns=(1_000_000_000, path.stat().st_mtime_ns))
        self.expect("checkpoint_match")
        self.assertEqual(path.stat().st_atime_ns, 1_000_000_000)
        path.write_bytes(encoded(dict(json.loads(path.read_bytes()), health=2)))
        self.expect("unavailable")

    def test_notes_require_both_launches_in_order(self):
        saved = self.desk(1, "save-note")
        self.expect("checkpoint_match")
        reopened = self.desk(2, "reopen-note")
        self.expect("checkpoint_match")
        original = reopened.read_bytes()
        reopened.write_bytes(encoded(dict(json.loads(original), mode="save-note")))
        self.expect("unavailable")
        reopened.write_bytes(original)
        saved.unlink()
        self.expect("unavailable")

    def test_desk_cannot_override_pending_or_retirement(self):
        self.desk(1, "workspace", 4)
        checkpoint = (self.root / "checkpoint.json").read_bytes()
        for name in ("demo-final.json", "cutover.json", "retired-" + sha256(checkpoint).hexdigest()):
            marker = self.file(name, b"")
            self.expect("unavailable")
            marker.unlink()
        self.file("pending", encoded(dict(boot=1)))
        self.expect("invalid_checkpoint")

    def test_no_writes_or_marker_clear(self):
        with patch.object(sys, "argv", ["reconcile", str(self.root), _BUILD]), redirect_stdout(io.StringIO()) as output:
            self.assertEqual(r.main(), 0)
        self.assertEqual(json.loads(output.getvalue()), {"state": "checkpoint_match", "automatic_retry": False})
        self.file("pending", encoded({"boot": 2}))
        self.expect("pending_unchanged")
        self.file("next", b'{"allowed":')

        def stamps():
            return {p.relative_to(self.root): r._stamp(p.lstat())
                    for p in (self.root, *self.root.rglob("*"))}

        before = stamps()
        self.expect("invalid_next")
        self.assertEqual(stamps(), before)

    def test_candidate_remains_unresolved_after_rename(self):
        self.file("pending", encoded({"boot": 2}))
        (self.root / "checkpoint.json").write_bytes(record())
        self.file("next", record(2, self.pins))
        self.expect("pending_staged")
        # Simulate the launcher publishing its next checkpoint, then stopping.
        # 模拟启动器发布检查点后停止。
        (self.root / "next").replace(self.root / "checkpoint.json")
        self.expect("pending_published")
        self.assertEqual((self.root / "pending").read_bytes(), encoded(dict(boot=2)))

    def test_pre_pending_launch_is_not_a_clean_checkpoint(self):
        (self.root / "launch-01").mkdir(mode=0o700)
        self.expect("checkpoint_match")
        (self.root / "launch-02").mkdir(mode=0o700)
        self.expect("orphan_launch")
        (self.root / "checkpoint.json").unlink()
        self.expect("orphan_launch")

    def test_gap_or_alias_cannot_look_clean(self):
        (self.root / "launch-01").mkdir(mode=0o700)
        for name in ("launch-03", "LAUNCH-02", "launch-2"):
            path = self.file(name, b"")
            self.expect("orphan_launch")
            path.unlink()
        self.file("Pending", encoded(dict(boot=2)))
        self.expect("unavailable")

    def test_launcher_writer_endurance_and_cold_restart(self):
        from . import run
        self.assertEqual(run.TASKS, r._ENDURANCE)
        checkpoint = self.root / "checkpoint.json"
        for boots, completed in ((1, run.TASKS), (21, 21)):
            checkpoint.unlink()
            with run.locked(self.root, False):
                for n in range(1, boots + 1):
                    launch = self.root / f"launch-{n:02d}"
                    launch.mkdir(mode=0o700, exist_ok=True)
                run.write(checkpoint, json.loads(record(boots, self.pins, completed=completed)))
                self.expect("busy")
            self.expect("checkpoint_match")
            self.assertEqual(run.prior(self.root, _BUILD)["completed"], completed)

    def test_locks_cover_joint_inspection_and_release_after_failure(self):
        from . import run
        import fcntl
        with self.assertRaises(ValueError):
            with r.locked_diagnosis(self.root, _BUILD) as report:
                self.assertEqual(report, dict(state="checkpoint_match", automatic_retry=False))
                with self.assertRaises(BlockingIOError), run.locked(self.root, False):
                    self.fail("launcher acquired a shared pair")
                with (self.volumes / "edge.img").open("rb") as reader:
                    with self.assertRaises(BlockingIOError):
                        fcntl.flock(reader, fcntl.LOCK_EX | fcntl.LOCK_NB)
                with (self.volumes / "desktop.img").open("r+b") as image:
                    image.write(b"X")
        with run.locked(self.root, False):
            self.assertEqual(run.prior(self.root, _BUILD)["boots"], 1)
        self.expect("checkpoint_mismatch")

    def test_no_access_time_changes(self):
        paths = (self.root, self.volumes, self.root / "checkpoint.json",
                 self.root / "lock", self.volumes / "desktop.img", self.volumes / "edge.img")
        for path in paths:
            os.utime(path, ns=(1_000_000_000, path.stat().st_mtime_ns))
        before = [p.stat().st_atime_ns for p in paths]
        with patch.object(r.os, "open", wraps=os.open) as opened:
            self.expect("checkpoint_match")
        self.assertTrue(opened.called)
        for call in opened.call_args_list:
            flags = call.args[1]
            self.assertFalse(flags & (os.O_ACCMODE | os.O_CREAT | os.O_APPEND | os.O_TRUNC))
            self.assertTrue(flags & os.O_NOFOLLOW)
        self.assertEqual([p.stat().st_atime_ns for p in paths], before)

    def test_bad_or_missing_lock_is_never_repaired(self):
        lock = self.root / "lock"
        with patch.object(r, "_digest", side_effect=AssertionError("unsafe pair read")):
            lock.write_bytes(b"x")
            self.expect("unavailable")
            self.assertEqual(lock.read_bytes(), b"x")
            lock.unlink()
            self.expect("unavailable")
            self.assertFalse(lock.exists())

    def test_root_scan_is_bounded(self):
        for index in range(126):
            self.file(f"extra-{index}", b"")
        self.expect("unavailable")

    def test_oversized_marker_and_partial_record(self):
        marker = self.file("pending", b"X" * 4096)
        self.expect("invalid_pending")
        marker.write_bytes(encoded(dict(boot=2)))
        self.file("next", b"X" * 4096)
        self.expect("invalid_next")
        (self.root / "checkpoint.json").write_bytes(b'{"allowed":')
        self.expect("invalid_checkpoint")

    def test_intermediate_link_or_replaced_parent(self):
        with TemporaryDirectory() as tmp:
            parent = Path(tmp).resolve()
            link = parent / "alias"
            link.symlink_to(self.root.parent, target_is_directory=True)
            with patch.object(r, "_digest", side_effect=AssertionError("link followed")):
                result = r.diagnose(link / self.root.name, _BUILD)
                self.assertEqual(result["state"], "unavailable")
            sub = parent / "private"
            sub.mkdir(mode=0o700)
            nested = sub / "pair"
            self.root.rename(nested)
            with self.assertRaises(OSError):
                with r.locked_diagnosis(nested, _BUILD):
                    sub.rename(parent / "moved")

    def test_special_files_rejected_before_hashing(self):
        with patch.object(r, "_digest", side_effect=AssertionError("unsafe pair read")):
            pipe = self.root / "pending"
            os.mkfifo(pipe, mode=0o600)
            self.expect("unavailable")
            pipe.unlink()
            target = self.volumes / "edge.img"
            target.unlink()
            target.symlink_to(self.volumes / "desktop.img")
            self.expect("unavailable")

    def test_other_state_and_release_roots_block_before_hashing(self):
        with patch.object(r, "_digest", side_effect=AssertionError("unrelated pair read")):
            for marker in (".git", "manifest.json", "paos-live-x86_64.img", "vault.json",
                           "identity.json", "peer.key", "desktop.img", "edge.img"):
                path = self.file(marker, b"")
                self.expect("unavailable")
                path.unlink()

    def test_writer_lock_blocks_reads(self):
        import fcntl
        for name in ("lock", "volumes/desktop.img"):
            with (self.root / name).open("rb") as guard:
                fcntl.flock(guard.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                with patch.object(r, "_digest", side_effect=AssertionError("busy pair read")):
                    self.expect("busy")

    def test_tamper_and_metadata_race(self):
        with (self.volumes / "desktop.img").open("r+b") as image:
            image.write(b"X")
        self.expect("checkpoint_mismatch")
        digest = r._digest

        def change(stream):
            if not (self.root / "pending").exists():
                self.file("pending", encoded(dict(boot=2)))
            return digest(stream)

        with patch.object(r, "_digest", side_effect=change):
            self.expect("unavailable")
        self.expect("pending_changed")

    def test_permission_links_and_lost_files(self):
        target = self.root / "checkpoint.json"
        target.chmod(0o644)
        self.expect("unavailable")
        target.chmod(0o600)
        alias = self.root / "alias"
        alias.hardlink_to(target)
        self.expect("unavailable")
        target.unlink()
        target.symlink_to(alias)
        self.expect("unavailable")
        target.unlink()
        self.expect("no_checkpoint")
        (self.volumes / "edge.img").unlink()
        self.expect("unavailable")
        self.assertFalse((self.volumes / "edge.img").exists())

    def test_reject_extra_members_or_wrong_size(self):
        extra = self.file("volumes/extra", b"x")
        self.expect("unavailable")
        extra.unlink()
        (self.volumes / "edge.img").write_bytes(b"x")
        self.expect("unavailable")
