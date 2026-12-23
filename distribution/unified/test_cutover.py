"""Interrupt every published step on tiny private fixtures. / 用微型私有样本中断每次发布。"""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from . import cutover as c
from . import run


class CutoverTests(unittest.TestCase):
    def setUp(self):
        self.old = dict(build="a" * 64, boots=3, completed=7, allowed=False,
                        devices=dict(desktop="0" * 16, edge="1" * 16),
                        pins=dict(desktop="2" * 64, edge="3" * 64))
        self.pins = dict(desktop="4" * 64, edge="5" * 64)
        self.new = dict(self.old, pins=self.pins)

    def fixture(self):
        root = Path(self.enterContext(TemporaryDirectory(dir="/dev/shm"))).resolve()
        run.write(root / "checkpoint.json", self.old)
        for name, pins in (("volumes", self.old["pins"]), ("replacement", self.pins)):
            (root / name).mkdir(mode=0o700)
            for role, value in pins.items():
                (root / name / role).write_text(value)
        return root

    @staticmethod
    def validate(path, pins):
        if {p.name: p.read_text() for p in path.iterdir()} != pins:
            raise RuntimeError("bad pair")

    def interrupt(self, root, name):
        original = c._sync

        def sync(path):
            original(path)
            if path == root and (root / "cutover.json").exists():
                if (name == "intent"
                        or name == "retired" and not (root / "volumes").exists()
                        or name == "installed" and not (root / "replacement").exists()
                        or name == "committed" and run.prior(root, self.old["build"]) == self.new):
                    raise OSError("interrupted")

        with patch.object(c, "_sync", sync), self.assertRaisesRegex(OSError, "interrupted"):
            c.promote(root, self.old, self.pins, self.validate)

    def test_roll_forward_requires_explicit_recovery_at_each_step(self):
        for name in ("intent", "retired", "installed", "committed"):
            with self.subTest(step=name):
                root = self.fixture()
                self.interrupt(root, name)
                with self.assertRaises(RuntimeError):
                    c.guard(root)
                with self.assertRaises(RuntimeError):
                    c.promote(root, self.old, self.pins, self.validate)
                self.assertEqual(run.prior(root, self.old["build"]),
                                 self.new if name == "committed" else self.old)
                self.assertEqual(c.recover(root, self.validate), self.new)
                c.guard(root, self.new)
                self.validate(root / "volumes", self.pins)
                self.validate(c._retired(root, self.old), self.old["pins"])
                with self.assertRaises(RuntimeError):
                    c.guard(root, self.old)
                with self.assertRaises(FileNotFoundError):
                    c.recover(root, self.validate)

    def test_corruption_on_either_side_stays_blocked(self):
        for name in ("intent", "retired", "installed", "committed"):
            for side in ("old", "new"):
                with self.subTest(step=name, side=side):
                    root = self.fixture()
                    self.interrupt(root, name)
                    pair = (c._retired(root, self.old) if side == "old" else root / "replacement")
                    if not pair.exists():
                        pair = root / "volumes"
                    (pair / "edge").write_text("changed")
                    with self.assertRaisesRegex(RuntimeError, "bad pair"):
                        c.recover(root, self.validate)
                    with self.assertRaises(RuntimeError):
                        c.guard(root)

    def test_no_clobber_or_ambiguous_layout(self):
        root = self.fixture()
        retired = c._retired(root, self.old)
        retired.mkdir()
        with self.assertRaises(RuntimeError):
            c.promote(root, self.old, self.pins, self.validate)
        with self.assertRaises(RuntimeError):
            c._move(root / "volumes", retired)
        retired.rmdir()
        self.interrupt(root, "retired")
        (root / "volumes").symlink_to(root / "replacement")
        with self.assertRaises(RuntimeError):
            c.recover(root, self.validate)
        self.validate(retired, self.old["pins"])
        self.validate(root / "replacement", self.pins)

    def test_reject_partial_replacement_and_stale_checkpoint(self):
        root = self.fixture()
        for old, pins in ((self.old, dict(self.pins, edge=self.old["pins"]["edge"])),
                          (dict(self.old, allowed=0), self.pins)):
            with self.assertRaises(RuntimeError):
                c.promote(root, old, pins, self.validate)
            c.guard(root)
        self.interrupt(root, "intent")
        path = root / "checkpoint.json"
        for state in (self.new, dict(self.old, completed=8)):
            path.write_bytes(c._bytes(state))
            with self.assertRaises(RuntimeError):
                c.recover(root, self.validate)
            self.validate(root / "volumes", self.old["pins"])

    def test_checkpoint_replace_failure_and_retry(self):
        root = self.fixture()
        with patch.object(c.os, "replace", side_effect=OSError), self.assertRaises(OSError):
            c.promote(root, self.old, self.pins, self.validate)
        self.assertEqual(run.prior(root, self.old["build"]), self.old)
        self.assertEqual(c.recover(root, self.validate), self.new)

    def test_invalid_intent_never_clears_itself(self):
        root = self.fixture()
        marker = root / "cutover.json"
        marker.symlink_to(root / "missing")
        with self.assertRaises(RuntimeError):
            c.guard(root)
        marker.unlink()
        run.write(marker, {"old": self.old, "pins": self.pins, "extra": True})
        with self.assertRaises(RuntimeError):
            c.recover(root, self.validate)
        self.assertTrue(marker.exists())

    def test_clean_promotion_and_marker_cleanup_failure(self):
        root = self.fixture()
        self.assertEqual(c.promote(root, self.old, self.pins, self.validate), self.new)
        c.guard(root, self.new)
        self.assertEqual(run.prior(root, self.old["build"]), self.new)
        root = self.fixture()
        original = Path.unlink

        def unlink(path, **kwargs):
            if path == root / "cutover.json":
                raise OSError("cleanup")
            original(path, **kwargs)

        with patch.object(Path, "unlink", unlink), self.assertRaisesRegex(OSError, "cleanup"):
            c.promote(root, self.old, self.pins, self.validate)
        with self.assertRaises(RuntimeError):
            c.guard(root)
        with patch.object(c.os, "replace", side_effect=AssertionError):
            self.assertEqual(c.recover(root, self.validate), self.new)

    def test_prepublication_failure_preserves_both_pairs(self):
        root = self.fixture()
        before = set(root.iterdir())
        with patch.object(c.os, "fsync", side_effect=[None, None, OSError]), self.assertRaises(OSError):
            c.promote(root, self.old, self.pins, self.validate)
        self.assertEqual(set(root.iterdir()), before)
        self.validate(root / "volumes", self.old["pins"])
        self.validate(root / "replacement", self.pins)
        c.guard(root, self.old)
