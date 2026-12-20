"""Synthetic vendor bytes stay inside disposable test directories.
厂商文件替身仅存在于测试用临时目录中。"""

import os
from pathlib import Path
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch

from . import __main__ as pi, status


def fixture(folder):
    folder.mkdir(mode=0o700)
    lines = []
    for name, (size, _) in pi.VENDOR.items():
        data = (b"TEST ONLY " * (size // 10 + 1))[:size]
        (folder / name).write_bytes(data)
        lines.append(f"{pi.sha(data)}  {name}\n")
    record = "".join(lines).encode()
    (folder / "SHA256SUMS").write_bytes(record)
    return pi.sha(record)


class Bench(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.base = Path(directory.name).resolve()

    def test_partition(self):
        mbr = pi.mbr()
        self.assertEqual(len(mbr), 512)
        self.assertEqual(mbr[:446], bytes(446))
        self.assertEqual(mbr[450], 12)
        self.assertEqual(struct.unpack_from("<II", mbr, 454), (2048, 129024))
        self.assertEqual(mbr[462:510], bytes(48))
        self.assertEqual(mbr[510:], b"\x55\xaa")

    def test_vendor_manifest_and_payload(self):
        folder = self.base / "vendor"
        pin = fixture(folder)
        self.assertEqual(set(pi.vendor_files(folder, pin)), set(pi.VENDOR))
        with self.assertRaises(pi.Failure):
            pi.vendor_files(folder, "0" * 64)
        file = folder / "start.elf"
        data = file.read_bytes()
        file.write_bytes(data[:-1] + b"!")
        with self.assertRaises(pi.Failure):
            pi.vendor_files(folder, pin)
        file.unlink()
        with self.assertRaises(pi.Failure):
            pi.vendor_files(folder, pin)

    def test_extra_file_and_hardlink(self):
        folder = self.base / "vendor"
        pin = fixture(folder)
        extra = folder / "extra"
        extra.touch()
        with self.assertRaises(pi.Failure):
            pi.vendor_files(folder, pin)
        extra.unlink()
        os.link(folder / "bootcode.bin", self.base / "copy")
        with self.assertRaises(pi.Failure):
            pi.vendor_files(folder, pin)

    def test_serial_excerpt(self):
        path = self.base / "serial"
        for newline in ("\n", "\r\n"):
            valid = (newline.join(pi.LINES) + newline).encode()
            path.write_bytes(valid)
            self.assertFalse(pi.capture(path, pi.sha(valid))["source_verified"])
            with self.assertRaises(pi.Failure):
                pi.capture(path, "0" * 64)
            for bad in (valid + valid, valid[:-1], valid.replace(b"seen", b"unknown"),
                        b"PAOS BOARD DENY\n" + valid, valid + b"X", b"X" * 300):
                path.write_bytes(bad)
                with self.assertRaises(pi.Failure):
                    pi.capture(path, pi.sha(bad))

    @unittest.skipUnless(sys.platform == "linux" and os.geteuid() != 0, "unprivileged Linux")
    def test_no_overwrite_or_assembly_without_firmware(self):
        image = self.base / "card.img"
        folder = self.base / "vendor"
        folder.mkdir()
        for exists in (False, True):
            if exists:
                image.write_bytes(b"private")
            with patch.object(pi, "assemble") as assemble, self.assertRaises(pi.Failure):
                pi.build(self.base / "bundle", folder, image, "0" * 64, "0" * 64)
            assemble.assert_not_called()
            if exists:
                self.assertEqual(image.read_bytes(), b"private")
            else:
                self.assertFalse(image.exists())

    @unittest.skipUnless(os.environ.get("PAOS_PI3B_OUT"), "requires verified Pi 3B bundle")
    def test_real_extracted_probe_with_synthetic_vendor_bytes(self):
        folder = self.base / "vendor"
        pin = fixture(folder)
        bundle = Path(os.environ["PAOS_PI3B_OUT"])
        board_pin = os.environ["PAOS_PI3B_SHA256"]
        output = self.base / "test.img"
        with self.assertRaises(pi.Failure):
            pi.build(bundle, folder, output, "0" * 64, pin)
        self.assertFalse(output.exists())
        with patch.object(pi, "readback", side_effect=pi.Failure("simulated failure")):
            with self.assertRaises(pi.Failure):
                pi.build(bundle, folder, output, board_pin, pin)
        self.assertFalse(output.exists())
        result = pi.build(bundle, folder, output, board_pin, pin)
        self.assertEqual(output.stat().st_mode & 0o777, 0o600)
        self.assertEqual(output.stat().st_size, pi.SIZE)
        self.assertEqual(result["image_sha256"], pi.sha(output.read_bytes()))
        self.assertEqual(result["trace"], ["probe> " + s for s in pi.LINES])
        self.assertEqual(result["qemu"], "direct_extracted_probe")

    def test_status_requires_reviewed_inputs(self):
        vendor = self.base / "vendor"
        fixture(vendor)
        with patch.object(pi.check, "verify", return_value={}) as verify:
            with self.assertRaisesRegex(pi.Failure, "unapproved vendor"):
                status.inputs(self.base / "board", vendor)
            verify.assert_called_once_with(self.base / "board", status.BOARD)
        (self.base / status.COPYRIGHT).write_bytes(b"wrong revision")
        with (patch.object(pi.check, "verify", return_value={}),
              patch.object(pi, "vendor_files", return_value={}),
              self.assertRaisesRegex(pi.Failure, "wrong firmware notice")):
            status.inputs(self.base / "board", vendor)

    @unittest.skipUnless(sys.platform == "linux" and os.geteuid() != 0, "unprivileged Linux")
    def test_status_no_partial_output(self):
        dest = self.base / "kit"
        board, vendor = self.base / "board", self.base / "vendor"
        dest.mkdir()
        with patch.object(status, "inputs") as inputs, self.assertRaises(pi.Failure):
            status.build(board, vendor, dest)
        inputs.assert_not_called()
        dest.rmdir()
        with (patch.object(status, "inputs", return_value=({}, {}, b"")),
              patch.object(status, "compile_probe", return_value=b"probe"),
              patch.object(pi, "assemble"), patch.object(pi, "extract"),
              patch.object(status, "exercise", side_effect=pi.Failure("guest rejected")),
              self.assertRaisesRegex(pi.Failure, "guest rejected")):
            status.build(board, vendor, dest)
        self.assertFalse(dest.exists())

    def status_fixture(self):
        bundle = Path(os.environ["PAOS_PI3B_OUT"])
        hashes = pi.check.verify(bundle, os.environ["PAOS_PI3B_SHA256"])
        boot = self.base / "boot"
        boot.mkdir()
        for name in ("kernel8.img", "paos-pi3b.dtb"):
            (boot / name).write_bytes((bundle / "boot" / name).read_bytes())
        probe = status.compile_probe(self.base)
        (boot / "probe.gz").write_bytes(probe)
        hashes[status.INIT] = pi.sha(probe)
        return hashes

    @unittest.skipUnless(os.environ.get("PAOS_PI3B_OUT"), "requires verified Pi 3B bundle")
    def test_status_requests_and_rejections(self):
        trace = status.exercise(self.base, self.status_fixture())
        self.assertEqual(trace.count("probe> DENY"), 3)
        self.assertEqual([s for s in trace if s.endswith("RAM512+")],
                         [f"probe> PAOS STATUS {i} PI3B PL011 MMC CPU4 RAM512+" for i in (1, 2, 3)])
        self.assertEqual(trace[-1], "probe> PAOS STATUS END")

    @unittest.skipUnless(os.environ.get("PAOS_PI3B_OUT"), "requires verified Pi 3B bundle")
    def test_incompatible_board_disables_status(self):
        # Mutate a disposable DTB in the emulator only. No candidate is published.
        # 只修改仿真用临时设备树，不发布候选文件。
        hashes = self.status_fixture()
        key = "boot/paos-pi3b.dtb"
        path = self.base / key
        dtb = path.read_bytes()
        self.assertEqual(dtb.count(b"raspberrypi,3-model-b\0"), 1)
        other = dtb.replace(b"raspberrypi,3-model-b\0", b"raspberrypi,3-model-x\0")
        path.write_bytes(other)
        hashes[key] = pi.sha(other)
        with pi.check.guest(self.base, hashes, True, []) as uart:
            uart.expect("PAOS INCOMPATIBLE", boot=True)
            uart.quiet()

    @unittest.skipUnless(os.environ.get("PAOS_PI3B_OUT"), "requires verified Pi 3B bundle")
    def test_status_query_limit(self):
        with pi.check.guest(self.base, self.status_fixture(), True, []) as uart:
            uart.expect("PAOS STATUS READY", boot=True)
            for n in range(1, 9):
                uart.send(f"STATUS {n}\n".encode("ascii"))
                uart.expect(f"PAOS STATUS {n} {status.PROFILE}")
            uart.expect("PAOS STATUS END")
            uart.quiet()
