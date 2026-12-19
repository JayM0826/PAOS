"""Host fixtures only / 仅宿主机测试，不代表救援启动成功。"""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import rescue


GOOD = b"PC RESCUE x86_64 RAM OK\r\n"


class RescueTests(unittest.TestCase):
    def test_isolated_command(self):
        args = rescue.command("kernel", "archive")
        self.assertEqual(args[0], "qemu-system-x86_64")
        self.assertIn("-nodefaults", args)
        self.assertIn("-no-user-config", args)
        for key, value in (("-accel", "tcg"), ("-nic", "none"), ("-monitor", "none"),
                           ("-kernel", "kernel"), ("-initrd", "archive")):
            self.assertEqual(args[args.index(key) + 1], value)
        for forbidden in ("-drive", "-blockdev", "-device", "-hda", "-bios",
                          "usb", "pflash", "ovmf", "/out", "/inputs", "root=", "console=ttys0"):
            self.assertNotIn(forbidden, " ".join(args).lower())

    def test_no_ambiguous_kernel_or_existing_evidence(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            with patch.object(rescue, "boot") as boot:
                for kernels in ([], [output / "unknown"], [output, output]):
                    with patch.object(Path, "glob", return_value=kernels), self.assertRaises(ValueError):
                        rescue.demonstrate(output)
                target = output / "rescue.json"
                target.write_bytes(b"previous")
                with self.assertRaises(FileExistsError):
                    rescue.demonstrate(output)
                self.assertEqual(target.read_bytes(), b"previous")
                boot.assert_not_called()

    def simulate(self, chunks, code=0, readable=True):
        with patch.object(subprocess, "Popen") as launch, \
                patch.object(rescue.select, "select", return_value=([1] if readable else [], [], [])), \
                patch.object(rescue.os, "read", side_effect=[*chunks, b""]):
            vm = launch.return_value.__enter__.return_value
            vm.wait.return_value = code
            vm.poll.return_value = code if readable else None
            try:
                rescue.boot(["fixture"])
            finally:
                self.assertEqual(launch.call_args.kwargs["stdin"], subprocess.DEVNULL)
                if not readable:
                    vm.kill.assert_called_once()

    def test_split_marker(self):
        self.simulate([GOOD[:7], GOOD[7:-1], GOOD[-1:]])

    def test_reject_bad_serial_and_failed_exit(self):
        for data in (b"", GOOD[:-2], GOOD * 2, b"prefix " + GOOD,
                     GOOD + b"panic\n", b"PC READY\n", b"x" * 16385):
            with self.subTest(length=len(data)), self.assertRaises(ValueError):
                self.simulate([data])
        with self.assertRaises(ValueError):
            self.simulate([GOOD], code=1)

    def test_timeout_kills_vm(self):
        with self.assertRaises(TimeoutError):
            self.simulate([], readable=False)

    def test_evidence_only_after_success(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            kernel = output / "kernel"
            kernel.write_bytes(b"fixture")
            target = output / "rescue.json"
            with patch.object(Path, "glob", return_value=[kernel]), \
                    patch.object(rescue.tempfile, "TemporaryDirectory") as temp, \
                    patch.object(rescue, "build_initrd", return_value=kernel), \
                    patch.object(rescue, "boot") as boot:
                temp.return_value.__enter__.return_value = directory
                boot.side_effect = TimeoutError
                with self.assertRaises(TimeoutError):
                    rescue.demonstrate(output)
                self.assertFalse(target.exists())
                boot.side_effect = None
                rescue.demonstrate(output)
                report = json.loads(target.read_bytes())
                self.assertEqual(report["physical_hardware"], "not_run")
                self.assertEqual(report["marker"], rescue.MARKER)
                self.assertNotIn(directory, target.read_text())
                with self.assertRaises(FileExistsError):
                    rescue.demonstrate(output)

    @unittest.skipUnless(sys.platform == "linux", "requires pinned Linux builder")
    def test_real_archive_allowlist(self):
        with tempfile.TemporaryDirectory(dir="/tmp") as directory:
            archive = rescue.build_initrd(Path(directory))
            with archive.open("rb") as stream:
                names = subprocess.check_output(
                    ["cpio", "--quiet", "-it"], stdin=stream, timeout=15)
            self.assertEqual(names.splitlines(), [b"dev", b"sys", b"busybox", b"init"])
            self.assertTrue((Path(directory) / "root/init").stat().st_mode & 0o111)
