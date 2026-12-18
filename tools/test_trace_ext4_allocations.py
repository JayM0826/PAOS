"""Offline ext4 supervisor tests. No sudo, tracefs, mounting or Cargo."""

from contextlib import redirect_stdout
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, call, patch

from tools import trace_ext4_allocations as supervisor


class Reports(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.prefix = Path(folder.name) / "paos-ext4-allocation-default-4096"
        self.raw = self.prefix.with_suffix(".trace")
        self.report = self.prefix.with_suffix(".json")
        self.uid = self.enterContext(patch.object(os, "geteuid", create=True, return_value=1001))
        self.enterContext(redirect_stdout(io.StringIO()))

    def save(self):
        supervisor.save_reports(self.prefix, "trace\n", {"test": True})

    def test_fresh_pair_and_no_overwrite(self):
        self.save()
        self.assertEqual(self.raw.read_text(), "trace\n")
        self.assertEqual(json.loads(self.report.read_text()), {"test": True})
        with self.assertRaises(FileExistsError):
            self.save()

    def test_root_cannot_write(self):
        self.uid.return_value = 0
        with self.assertRaisesRegex(RuntimeError, "as root"):
            self.save()
        self.assertFalse(self.raw.exists())
        self.assertFalse(self.report.exists())

    def test_exclusive_open_if_target_appears_after_preflight(self):
        for path in (self.raw, self.report):
            with self.subTest(path=path.name):
                path.write_bytes(b"existing")
                original = path.stat().st_mode
                with patch.object(os.path, "lexists", return_value=False):
                    with self.assertRaises(FileExistsError):
                        self.save()
                self.assertEqual(path.read_bytes(), b"existing")
                self.assertEqual(path.stat().st_mode, original)
                path.unlink()

    def test_existing_hardlink_preserves_contents_and_mode(self):
        target = self.prefix.parent / "private"
        target.write_bytes(b"original")
        mode = target.stat().st_mode
        self.report.hardlink_to(target)
        with self.assertRaises(FileExistsError):
            self.save()
        self.assertEqual(target.read_bytes(), b"original")
        self.assertEqual(target.stat().st_mode, mode)
        self.assertFalse(self.raw.exists())

    def test_links_and_dangling_links_never_followed(self):
        target = self.prefix.parent / "untouched"
        for path in (self.raw, self.report):
            try:
                path.symlink_to(target)
            except OSError as error:
                if getattr(error, "winerror", None) != 1314:
                    raise
                self.skipTest("Windows symlink creation privilege unavailable")
            with self.assertRaises(FileExistsError):
                self.save()
            self.assertFalse(target.exists())
            target.write_bytes(b"private")
            mode = target.stat().st_mode
            with self.assertRaises(FileExistsError):
                self.save()
            self.assertEqual(target.read_bytes(), b"private")
            self.assertEqual(target.stat().st_mode, mode)
            self.assertTrue(path.is_symlink())
            path.unlink()
            target.unlink()


class Privileges(unittest.TestCase):
    def test_drop_all_ids_in_order(self):
        with patch.object(supervisor, "os") as system:
            system.getresuid.return_value = (1001,) * 3
            system.getresgid.return_value = (1002,) * 3
            supervisor.drop_privileges("caller", 1001, 1002)
            self.assertEqual(system.mock_calls, [
                call.initgroups("caller", 1002), call.setresgid(1002, 1002, 1002),
                call.setresuid(1001, 1001, 1001), call.getresuid(), call.getresgid(),
            ])
            for uid, gid in ((0, 1002), (1001, 0), (-1, 1002)):
                with self.assertRaises(RuntimeError):
                    supervisor.drop_privileges("caller", uid, gid)
            system.getresuid.return_value = (1001, 1001, 0)
            with self.assertRaisesRegex(RuntimeError, "permanently"):
                supervisor.drop_privileges("caller", 1001, 1002)

    def test_cleanup_and_drop_before_any_report(self):
        args = ["trace", "--mount", ".", "--mount-profile", "default",
                "--artifact-prefix", "example", "--", "fixture"]
        order = Mock()
        with (
            patch.dict(sys.modules, {"pwd": Mock()}),
            patch.object(sys, "argv", args),
            patch.object(supervisor, "os") as system,
            patch.object(supervisor.subprocess, "run", return_value=Mock(stdout="rw")),
            patch.object(supervisor.tempfile, "TemporaryDirectory") as directory,
            patch.object(supervisor, "capture", order.capture),
            patch.object(supervisor, "drop_privileges", order.drop),
            patch.object(supervisor, "save_reports", order.save),
        ):
            system.geteuid.return_value = 0
            system.environ = {"SUDO_UID": "1001", "SUDO_GID": "1002"}
            directory.return_value.__enter__.return_value = "/tmp/private"
            order.cleanup.return_value = False
            directory.return_value.__exit__.side_effect = order.cleanup
            order.capture.return_value = ("trace", [], 7, 1, "dev", [], 1)
            order.drop.side_effect = PermissionError("drop failed")
            with self.assertRaises(PermissionError):
                supervisor.main()
            order.save.assert_not_called()
            order.reset_mock()
            order.drop.side_effect = None
            with self.assertRaisesRegex(RuntimeError, "test command exited"):
                supervisor.main()
            self.assertEqual([item[0] for item in order.mock_calls], ["capture", "cleanup", "drop", "save"])
            self.assertEqual(order.capture.call_args.args[-1], Path("/tmp/private/markers.sock"))
