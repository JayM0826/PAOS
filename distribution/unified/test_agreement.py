"""Synthetic files only. No boot, activation or live device. / 仅用合成文件，不启动或激活设备。"""
from contextlib import nullcontext, redirect_stderr, redirect_stdout
import hashlib
from io import StringIO
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import call, patch

from cts.test_continuity import encode, fixture

from . import agreement as g
from .test_pc_preflight import complete_fixture


class Agreement(unittest.TestCase):
    def setUp(self):
        self.pin = "b" * 64
        root = Path.cwd()
        self.inputs = (root/"image", root/"cold", root/"duration", self.pin)
        self.pc = self.enterContext(patch.object(g.pc_preflight, "preflight"))
        self.pc.return_value = dict(result="verified", manifest_sha256=self.pin,
                                    schema=g.pc_preflight.SCHEMA, **g.pc_preflight.FLAGS,
                                    profiles=["edge", "full", "micro"],
                                    images=[g.pc_preflight._image("full", "a"*64),
                                            g.pc_preflight._image("edge", "c"*64)])
        self.volumes = self.enterContext(patch.object(g.reconcile, "locked_diagnosis"))
        self.volumes.return_value = nullcontext(dict(state="checkpoint_match", automatic_retry=False))
        self.records = self.enterContext(patch.object(g.continuity, "verify"))
        self.records.return_value = dict(declared_build=self.pin, consistency="matched",
                                         schema="paos.continuity.local.v1", evidence_sha256="d"*64,
                                         authenticity="unverified", system_cases_run=0)

    def test_no_authority(self):
        result = g.inspect(*self.inputs)
        self.assertEqual(self.volumes.call_args_list, [call(path, self.pin) for path in self.inputs[1:3]])
        self.pc.assert_called_once_with(self.inputs[0], self.pin)
        self.records.assert_called_once_with(*self.inputs[1:])
        for field in ("permission_to_start", "activation_allowed", "automatic_retry"):
            self.assertIs(result[field], False)

    def test_nested_inputs(self):
        with self.assertRaises(g.Mismatch):
            g.inspect(self.inputs[0]/"x", *self.inputs[:2], self.pin)
        self.pc.assert_not_called()

    def test_one_incomplete_pair(self):
        self.volumes.side_effect = [self.volumes.return_value,
                                    nullcontext(dict(state="pending", automatic_retry=False))]
        with self.assertRaises(g.Mismatch):
            g.inspect(*self.inputs)
        self.records.assert_not_called()

    def test_one_profile(self):
        self.pc.return_value["images"].pop()
        with self.assertRaises(g.pc_preflight.Denied):
            g.inspect(*self.inputs)

    def test_pc_only_manifest(self):
        self.pc.return_value["profiles"] = ["edge", "full"]
        with self.assertRaises(g.pc_preflight.Denied):
            g.inspect(*self.inputs)
        self.records.assert_not_called()

    def test_substitution(self):
        correct = self.records.return_value
        for field, value in (("declared_build", "a"*64), ("authenticity", "verified"),
                             ("system_cases_run", 1), ("system_cases_run", False),
                             ("evidence_sha256", "private text"), ("schema", "unknown")):
            self.records.return_value = correct | {field: value}
            with self.subTest(field=field), self.assertRaises(g.Mismatch):
                g.inspect(*self.inputs)

    def test_redaction(self):
        self.pc.side_effect = OSError("private-folder")
        with patch.object(g.sys, "argv", ["test", *map(str, self.inputs)]), redirect_stderr(StringIO()) as err:
            self.assertEqual(g.main(), 1)
            self.assertNotIn("private-folder", err.getvalue())


@unittest.skipUnless(sys.platform == "linux" and os.geteuid() != 0, "ordinary Linux account")
class JointFiles(unittest.TestCase):
    """Use real advisory locks, hashes and launch records. / 使用实际文件锁、摘要和启动记录。"""

    def setUp(self):
        root = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.bundle, self.cold, self.long = root / "images", root / "cold", root / "endurance"
        self.bundle.mkdir(mode=0o700)
        self.pin = self.enterContext(complete_fixture(self.bundle))
        for folder, mode in ((self.cold, "once"), (self.long, "endurance")):
            fixture(folder, mode, self.pin)
            (folder / "lock").touch(mode=0o600)
            (folder / "volumes").mkdir(mode=0o700)
            checkpoint = folder / "checkpoint.json"
            data = json.loads(checkpoint.read_bytes())
            for role in ("desktop", "edge"):
                image = folder / "volumes" / f"{role}.img"
                with image.open("x+b") as stream:
                    os.fchmod(stream.fileno(), 0o600)
                    stream.write((mode + role).encode("ascii"))
                    stream.truncate(32 << 20)
                    stream.seek(0)
                    data["pins"][role] = hashlib.file_digest(stream, "sha256").hexdigest()
            checkpoint.chmod(0o600)
            checkpoint.write_bytes(encode(data))
        self.argv = ["agreement", str(self.bundle), str(self.cold), str(self.long), self.pin]

    def run_cli(self, succeeds):
        out, err = StringIO(), StringIO()
        with patch.object(g.sys, "argv", self.argv), redirect_stdout(out), redirect_stderr(err):
            self.assertEqual(g.main(), 0 if succeeds else 1)
        if succeeds:
            self.assertFalse(err.getvalue())
            self.assertNotIn(str(self.bundle.parent), out.getvalue())
            return json.loads(out.getvalue())
        self.assertFalse(out.getvalue())
        self.assertEqual(err.getvalue(), "Incomplete evidence / 证据不完整\n")

    def check_locks(self, held):
        import fcntl
        for folder in (self.cold, self.long):
            for name in ("lock", "volumes/desktop.img", "volumes/edge.img"):
                with (folder / name).open("rb") as stream:
                    with self.assertRaises(BlockingIOError) if held else nullcontext():
                        fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)

    def test_both_locks_cover_bundle_and_timeline(self):
        def guarded(function):
            def check(*args):
                self.check_locks(True)
                return function(*args)
            return check

        with patch.object(g.pc_preflight, "verify_complete", guarded(g.pc_preflight.verify_complete)), \
                patch.object(g.continuity, "verify", guarded(g.continuity.verify)):
            result = self.run_cli(True)
        self.check_locks(False)
        timeline = g.continuity.verify(self.cold, self.long, self.pin)
        self.assertEqual(result["manifest"], self.pin)
        self.assertEqual(result["evidence_sha256"], timeline["evidence_sha256"])
        self.assertEqual(result["system_cases_run"], 0)
        self.assertEqual(result["authenticity"], "unverified")

    def test_late_marker_suppresses_summary_and_survives(self):
        verify = g.continuity.verify
        marker = self.cold / "pending"

        def interrupt(*args):
            result = verify(*args)
            marker.write_bytes(encode({"boot": 22}))
            return result

        with patch.object(g.continuity, "verify", interrupt):
            self.run_cli(False)
        self.assertEqual(marker.read_bytes(), encode({"boot": 22}))
        self.check_locks(False)

    def test_foreign_launch_or_changed_volume(self):
        row = self.cold / "launch-13/evidence.json"
        original = row.read_bytes()
        row.write_bytes(encode(json.loads(original) | {"build": "0"*64}))
        self.run_cli(False)
        row.write_bytes(original)
        with (self.long / "volumes/edge.img").open("r+b") as stream:
            stream.write(b"x")
        self.run_cli(False)
        self.check_locks(False)
