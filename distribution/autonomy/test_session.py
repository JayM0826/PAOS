"""Private session boundaries / 私有会话边界。"""
from contextlib import ExitStack
import hashlib
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from . import __main__ as session


class Session(unittest.TestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.base = Path(self.stack.enter_context(TemporaryDirectory()))
        self.dest = self.base / "staged"
        self.dest.mkdir()
        names = ("bzImage", "Image", "micro.elf", "full.img", "edge.cpio.gz")
        files = {}
        for name in names:
            data = name.encode()
            (self.base / name).write_bytes(data)
            files[name] = dict(sha256=hashlib.sha256(data).hexdigest())
        manifest = json.dumps(dict(artifacts=files)).encode()
        self.pin = hashlib.sha256(manifest).hexdigest()
        (self.base / "manifest.json").write_bytes(manifest)
        self.check = self.stack.enter_context(patch.object(session, "verify", return_value=self.pin))

    def test_only_kernels_and_micro_cross_the_boundary(self):
        session.stage(self.base, self.pin, self.dest)
        self.check.assert_called_once_with(self.base, profile="all", expected_sha256=self.pin)
        self.assertEqual({p.name for p in self.dest.iterdir()}, {"bzImage", "Image", "micro.elf"})

    def test_manifest_swap(self):
        (self.base / "manifest.json").write_bytes(b"{}")
        with self.assertRaisesRegex(ValueError, "changed manifest"):
            session.stage(self.base, self.pin, self.dest)

    def test_input_swap(self):
        (self.base / "micro.elf").write_bytes(b"modified")
        with self.assertRaisesRegex(ValueError, "changed input"):
            session.stage(self.base, self.pin, self.dest)

    def test_failed_pin_cannot_provision(self):
        self.check.side_effect = ValueError("unexpected digest")
        with patch.object(session, "build") as provision:
            with self.assertRaises(ValueError):
                session.trial(self.base, "0" * 64)
            provision.assert_not_called()

    def test_private_cleanup_on_failed_build(self):
        seen = []

        def fake(part, out):
            self.assertEqual(out.stat().st_mode & 0o777, 0o700)
            seen.append(out)
            if part == "trust":
                (out / "edge.key").write_bytes(b"test placeholder")
            if part == "edge":
                raise subprocess.CalledProcessError(2, "build")

        with patch.object(session, "build", side_effect=fake):
            with self.assertRaises(subprocess.CalledProcessError):
                session.trial(self.base, self.pin)
        self.assertEqual(len(seen), 4)
        self.assertFalse(any(p.exists() for p in seen))
