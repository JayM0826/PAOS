"""Synthetic GPT fixtures only. / 仅用合成 GPT 样本。"""
from contextlib import redirect_stderr, redirect_stdout
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import stat
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from . import usb_candidate as usb
from .test_pc_preflight import complete_fixture


@unittest.skipUnless(sys.platform == "linux" and os.geteuid() != 0, "ordinary Linux user")
class CandidateTests(unittest.TestCase):
    def setUp(self):
        self.base = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.bundle = self.base / "bundle"
        self.bundle.mkdir(mode=0o700)
        self.pin = self.enterContext(complete_fixture(self.bundle))
        self.out = self.base / "candidate"
        self.image = self.out / usb.IMAGE
        self.source = self.bundle / "full" / usb.IMAGE

    def command(self, action="export", *, out=None, pin=None, success=False):
        args = [action, str(self.bundle), pin or self.pin, str(out or self.out)]
        with redirect_stdout(io.StringIO()) as stdout, redirect_stderr(io.StringIO()) as stderr:
            code = usb.main(args)
        self.assertEqual(stderr.getvalue(), "")
        self.assertNotIn(str(self.base), stdout.getvalue())
        report = json.loads(stdout.getvalue())
        self.assertEqual(code, 0 if success else 1)
        self.assertEqual(report["result"], "verified" if success else "denied")
        for key, value in usb.FLAGS.items():
            self.assertEqual(report[key], value)
        return report

    def test_export_and_read_only_verification(self):
        report = self.command(success=True)
        self.assertEqual(list(self.out.iterdir()), [self.image])
        self.assertEqual(self.out.stat().st_mode, stat.S_IFDIR | 0o700)
        self.assertEqual(self.image.stat().st_mode, stat.S_IFREG | 0o600)
        self.assertEqual(self.image.stat().st_nlink, 1)
        self.assertEqual(self.image.read_bytes(), self.source.read_bytes())
        self.assertEqual(report["image"]["sha256"], sha256(self.image.read_bytes()).hexdigest())
        stamp = usb.pc._stamp(self.image.stat())
        self.assertEqual(self.command("verify", success=True)["image"], report["image"])
        self.command()
        self.assertEqual(usb.pc._stamp(self.image.stat()), stamp)

    def test_wrong_pin_and_efi_preflight_denied_before_creation(self):
        self.command(pin="0" * 64)
        (self.bundle / "full/esp/EFI/BOOT/BOOTX64.EFI").write_bytes(b"broken")
        self.command()
        self.assertFalse(self.out.exists())

    def test_invalid_destinations(self):
        link = self.base / "alias"
        link.symlink_to(self.base)
        public = self.base / "public"
        public.mkdir()
        public.chmod(0o755)
        for path in ("candidate", "/dev/example", "/proc/self/fd/0", "/sys/example",
                     self.bundle / "nested", link / "candidate", public / "candidate",
                     self.base / "../candidate", str(self.base) + "//candidate"):
            with self.subTest(path=path):
                self.command(out=path)
        self.assertFalse(self.out.exists())
        self.assertFalse((public / "candidate").exists())

    def test_preexisting_directory_or_fifo_is_never_reused(self):
        self.out.mkdir(mode=0o700)
        self.command()
        self.assertEqual(list(self.out.iterdir()), [])
        os.mkfifo(self.image, mode=0o600)
        self.command()
        self.command("verify")
        self.assertTrue(stat.S_ISFIFO(self.image.lstat().st_mode))

    def test_no_links_or_extra_files(self):
        self.command(success=True)
        link = self.out / "other"
        link.touch()
        self.command("verify")
        link.unlink()
        os.link(self.image, self.base / "alias")
        self.command("verify")
        self.image.unlink()
        self.image.symlink_to(self.source)
        self.command("verify")

    def test_copy_changed_after_preflight_is_not_published(self):
        real = usb.pc.preflight

        def change(*args):
            report = real(*args)
            with self.source.open("r+b") as stream:
                stream.seek(30000)
                stream.write(b"changed")
            return report

        with patch.object(usb.pc, "preflight", change):
            self.command()
        self.assertFalse(self.image.exists())

    def test_failed_readback_has_no_published_name(self):
        with patch.object(usb, "_readback", side_effect=OSError("private path")):
            self.command()
        self.assertFalse(self.image.exists())
        self.command("verify")

    def test_gpt_and_payload_corruption(self):
        self.command(success=True)
        original = self.image.read_bytes()
        for pos in (0, 512, len(original) - 1, 30000):
            data = bytearray(original)
            data[pos] ^= 1
            self.image.write_bytes(data)
            self.command("verify")
