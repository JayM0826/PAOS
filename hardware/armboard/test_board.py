"""Offline handoff checks with synthetic bytes. / 用合成字节离线测试交付检查。"""

import gzip
import io
import os
from pathlib import Path
import stat
import tempfile
import unittest

from distribution.pc.state_pack import write_newc
from hardware.armboard import check


def rootfs(probe):
    entries = {"dev": (stat.S_IFDIR | 0o755, b""),
               "init": (stat.S_IFREG | 0o755, b"\x7fELF\x02\x01\x01" + bytes(11) + b"\xb7\0")}
    if probe:
        entries["sys"] = entries["dev"]
    stream = io.BytesIO()
    write_newc(stream, entries)
    return gzip.compress(stream.getvalue(), mtime=0)


class BoardTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.out = Path(directory.name).resolve()
        (self.out / "boot").mkdir()
        (self.out / "lab").mkdir()
        for name in ("cmdline.txt", "config.txt"):
            (self.out / "boot" / name).write_bytes((check.HERE / name).read_bytes())
        (self.out / "boot/probe.gz").write_bytes(rootfs(True))
        (self.out / "lab/edge.cpio.gz").write_bytes(rootfs(False))
        (self.out / "boot/kernel8.img").write_bytes(bytes(56) + b"ARM\x64")
        compat = b"raspberrypi,3-model-b\0brcm,bcm2837\0"
        self.dtb = self.out / "boot/paos-pi3b.dtb"
        self.dtb.write_bytes(bytes.fromhex("d00dfeed") + (8 + len(compat)).to_bytes(4, "big") + compat)
        (self.out / "kernel.config").write_bytes((check.HERE / "pi3b.config").read_bytes())
        self.pin = self.record()

    def record(self):
        data = "".join(f"{check.sha((self.out / name).read_bytes())}  {name}\n"
                       for name in sorted(check.FILES)).encode()
        (self.out / "SHA256SUMS").write_bytes(data)
        return check.sha(data)

    def test_exact_layout_and_pin(self):
        self.assertEqual(set(check.verify(self.out, self.pin)), set(check.FILES))
        with self.assertRaisesRegex(check.Failure, "digest"):
            check.verify(self.out, "0" * 64)

    def test_change_and_rehash(self):
        self.dtb.write_bytes(self.dtb.read_bytes().replace(b"model-b", b"model-a"))
        with self.assertRaisesRegex(check.Failure, "changed"):
            check.verify(self.out, self.pin)
        new = self.record()
        with self.assertRaisesRegex(check.Failure, "digest"):
            check.verify(self.out, self.pin)
        with self.assertRaisesRegex(check.Failure, "device tree"):
            check.verify(self.out, new)

    def test_board_config_cannot_be_dropped(self):
        (self.out / "kernel.config").write_bytes(b"CONFIG_ARM64=y\n")
        with self.assertRaisesRegex(check.Failure, "options"):
            check.verify(self.out, self.record())

    def test_reject_custom_command_line(self):
        (self.out / "boot/cmdline.txt").write_bytes(b"rw\n")
        with self.assertRaisesRegex(check.Failure, "settings"):
            check.verify(self.out, self.record())

    def test_never_swap_lab_into_probe(self):
        (self.out / "boot/probe.gz").write_bytes(rootfs(False))
        with self.assertRaisesRegex(check.Failure, "layout"):
            check.verify(self.out, self.record())

    def test_refuse_extra_firmware(self):
        (self.out / "boot/start.elf").touch()
        with self.assertRaisesRegex(check.Failure, "extra"):
            check.verify(self.out, self.pin)

    @unittest.skipUnless(os.name == "posix", "requires local symlink support")
    def test_reject_link(self):
        self.dtb.unlink()
        self.dtb.symlink_to("cmdline.txt")
        with self.assertRaises(check.Failure):
            check.verify(self.out, self.pin)
