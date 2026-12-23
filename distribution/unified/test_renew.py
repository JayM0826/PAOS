"""Offline renewal entry points with real locking and publication.
离线续期入口测试使用真实目录锁与切换流程。
"""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from . import cutover, renew, renewal_consent as consent, renewal_stage, run


class RenewalTests(unittest.TestCase):
    def setUp(self):
        base = Path(self.enterContext(TemporaryDirectory(dir="/dev/shm"))).resolve()
        self.root = base / "lab"
        self.bundle = base / "bundle"
        self.cli = base / "reader"
        self.pin = "a" * 64
        self.old = dict(build=self.pin, boots=3, completed=7, allowed=False,
                        devices=dict(desktop="0" * 16, edge="1" * 16),
                        pins=dict(desktop="2" * 64, edge="3" * 64))
        self.new = dict(self.old, pins=dict(desktop="4" * 64, edge="5" * 64))
        with run.locked(self.root, True):
            run.write(self.root / "checkpoint.json", self.old)
            self.pair(self.root / "volumes", self.old["pins"])
        self.status = dict(self.old, observed_utc=100, credential_expires_utc=600,
                           remaining_seconds=500, epoch="6" * 64)
        self.ticket = consent._request(self.status, 100, "7" * 64)
        self.confirm = consent.fingerprint(self.ticket)
        self.build = self.enterContext(patch.object(renew, "_build", autospec=True, return_value=None))
        self.audit = self.enterContext(patch.object(renew, "_audit", side_effect=self.check_pair))
        self.inspect = self.enterContext(patch.object(consent, "inspect", return_value=self.status))
        self.request = self.enterContext(patch.object(consent, "request", return_value=self.ticket))
        self.validate = self.enterContext(patch.object(consent, "validate", side_effect=self.verify))
        self.stage = self.enterContext(patch.object(renewal_stage, "stage", side_effect=self.prepare))

    @staticmethod
    def pair(path, pins):
        path.mkdir(mode=0o700)
        for role, value in pins.items():
            (path / role).write_text(value)

    def check_pair(self, path, pins, cli, state, old):
        self.assertEqual(cli, self.cli)
        if (self.root / "cutover.json").exists():
            self.assertIs(old, pins == self.old["pins"])
        self.assertEqual({p.name: p.read_text() for p in path.iterdir()}, pins)
        with self.assertRaises(BlockingIOError), run.locked(self.root, False):
            self.fail("unlocked audit")

    def verify(self, request_dict, root, build, confirmation):
        if request_dict != self.ticket or confirmation != self.confirm:
            raise consent.ConsentError("invalid approval")

    def prepare(self, old, pins, new):
        self.assertEqual((old, pins, new),
                         (self.root / "volumes", self.old["pins"], self.root / "replacement"))
        self.validate.assert_called_with(self.ticket, self.root, self.pin, self.confirm)
        with self.assertRaises(BlockingIOError), run.locked(self.root, False):
            self.fail("unlocked staging")
        self.pair(new, self.new["pins"])
        return self.new["pins"]

    def execute(self, action, *, approve=True, **kwargs):
        return renew.execute(self.bundle, self.pin, self.cli, self.root, action,
                             approve=approve, **kwargs)

    def test_read_only_then_apply(self):
        before = set(self.root.iterdir())
        self.assertEqual(self.execute("status", approve=False), self.status)
        self.inspect.assert_called_with(self.root, self.pin)
        approval = self.execute("request")
        self.request.assert_called_with(self.root, self.pin)
        self.assertEqual(approval, dict(request=self.ticket, confirm=self.confirm))
        self.assertEqual(set(self.root.iterdir()), before)
        self.stage.assert_not_called()
        self.assertEqual(self.execute("apply", **approval), self.new)
        self.assertEqual(self.validate.call_count, 2)
        with self.assertRaisesRegex(RuntimeError, "consumed"):
            self.execute("apply", **approval)
        self.build.assert_called_with(self.bundle, self.pin, self.cli, self.root)
        self.stage.assert_called_once()
        self.assertEqual(run.prior(self.root, self.pin), self.new)
        cutover.guard(self.root, self.new)
        with self.assertRaises(RuntimeError):
            cutover.guard(self.root, self.old)

    def test_denied_before_staging(self):
        with self.assertRaises(RuntimeError):
            self.execute("request", approve=False)
        for options in (dict(approve=False, request=self.ticket, confirm=self.confirm),
                        dict(approve=1, request=self.ticket, confirm=self.confirm),
                        dict(request=self.ticket), dict(confirm=self.confirm)):
            with self.subTest(options=tuple(options)), self.assertRaises(RuntimeError):
                self.execute("apply", **options)
        self.validate.side_effect = consent.ConsentError("expired")
        with self.assertRaises(RuntimeError):
            self.execute("apply", request=self.ticket, confirm=self.confirm)
        self.stage.assert_not_called()
        self.assertEqual(run.prior(self.root, self.pin), self.old)

    def test_busy_pending_and_incomplete_checkpoint(self):
        with run.locked(self.root, False), self.assertRaises(BlockingIOError):
            self.execute("apply", request=self.ticket, confirm=self.confirm)
        for name in ("pending", "next"):
            path = self.root / name
            path.touch()
            with self.assertRaises(RuntimeError):
                self.execute("apply", request=self.ticket, confirm=self.confirm)
            path.unlink()
        self.stage.assert_not_called()

    def test_invalid_build_or_pair(self):
        for check in (self.build, self.audit):
            check.side_effect = RuntimeError("unverified")
            with self.assertRaises(RuntimeError):
                self.execute("apply", request=self.ticket, confirm=self.confirm)
            self.stage.assert_not_called()
            check.side_effect = None

    def test_interrupted_switch_requires_explicit_recovery(self):
        move = cutover._move

        def stop(source, dest):
            if source == self.root / "replacement":
                raise OSError("interrupted")
            move(source, dest)

        with patch.object(cutover, "_move", stop), self.assertRaises(OSError):
            self.execute("apply", request=self.ticket, confirm=self.confirm)
        self.assertFalse((self.root / "volumes").exists())
        self.assertEqual(run.prior(self.root, self.pin), self.old)
        for action, options in (("request", {}), ("apply", dict(request=self.ticket, confirm=self.confirm)),
                                ("recover", dict(confirm="8" * 64)),
                                ("recover", dict(approve=False, confirm=self.confirm))):
            with self.subTest(action=action), self.assertRaises((RuntimeError, FileNotFoundError)):
                self.execute(action, **options)
        receipt = self.root / ("consumed-" + self.confirm + ".json")
        raw = receipt.read_bytes()
        receipt.write_bytes(raw + b" ")
        with self.assertRaisesRegex(RuntimeError, "intent mismatch"):
            self.execute("recover", confirm=self.confirm)
        receipt.write_bytes(raw)
        self.audit.side_effect = RuntimeError("revalidation failed")
        with self.assertRaises(RuntimeError):
            self.execute("recover", confirm=self.confirm)
        with self.assertRaises(RuntimeError):
            cutover.guard(self.root)
        self.audit.side_effect = self.check_pair
        self.execute("recover", confirm=self.confirm)
        self.assertEqual(run.prior(self.root, self.pin), self.new)
        cutover.guard(self.root, self.new)
        self.stage.assert_called_once()

    def test_failed_staging_preserves_live_pair(self):
        self.stage.side_effect = OSError("staging failed")
        with self.assertRaises(OSError):
            self.execute("apply", request=self.ticket, confirm=self.confirm)
        self.stage.assert_called_once()
        self.assertEqual(run.prior(self.root, self.pin), self.old)
        cutover.guard(self.root, self.old)

    def test_confirmation_expires_during_staging(self):
        self.validate.side_effect = [None, consent.ConsentError("expired")]
        with self.assertRaisesRegex(consent.ConsentError, "expired"):
            self.execute("apply", request=self.ticket, confirm=self.confirm)
        self.stage.assert_called_once()
        self.assertEqual(run.prior(self.root, self.pin), self.old)
        cutover.guard(self.root, self.old)
        self.assertTrue((self.root / "replacement").is_dir())

    def test_active_grant_cannot_be_renewed(self):
        (self.root / "checkpoint.json").write_bytes(cutover._bytes(dict(self.old, allowed=True)))
        with self.assertRaises(RuntimeError):
            self.execute("request")
        with self.assertRaises(RuntimeError):
            self.execute("apply", request=self.ticket, confirm=self.confirm)
        self.request.assert_not_called()
        self.stage.assert_not_called()
