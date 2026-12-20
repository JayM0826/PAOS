# SPDX-License-Identifier: Apache-2.0
"""Host oracle tests with no firmware or device. / 宿主检查，无需设备或固件。"""
import hashlib
import json
from pathlib import Path
import struct
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from . import verify


class Bench(unittest.TestCase):
    def test_exact_frames(self):
        start, end = verify.READY, verify.END
        handle = b"ab01" * 8
        valid = start + b"HANDLE " + handle + b"\n" + end
        self.assertEqual(verify.reply(b"boot\r\n" + valid), handle)
        self.assertIsNone(verify.reply(start + b"DENY\n" + end))
        for bad in (valid + b"extra", valid[:-1], valid * 2, b"DENY\n" + valid,
                    b"prefix" + valid, valid.replace(handle, b"00" * 16), valid.replace(handle, b"A")):
            with self.assertRaises(ValueError):
                verify.reply(bad)

    def test_status(self):
        valid = verify.READY + b"STATUS 1 ESP32S3 FLASH 2097152 NVS OK\n" + verify.END
        self.assertEqual(verify.reply(valid), 1)
        self.assertEqual(verify.reply(valid.replace(b" 1 ", b" 4294967295 ")), 0xffffffff)
        for bad in (valid.replace(b" 1 ", b" 0 "), valid.replace(b" 1 ", b" 01 "),
                    valid.replace(b" 1 ", b" 4294967296 "), valid.replace(b"S3", b"C3"),
                    valid.replace(b"2097152", b"4194304"), valid.replace(b"OK", b"FAIL"),
                    valid + b"\n", b"STATUS 1\n" + valid, valid + valid):
            with self.assertRaises(ValueError):
                verify.reply(bad)

    def image(self):
        raw = bytearray(b"\xff" * (128 << 10))
        raw[0] = 0xe9
        struct.pack_into("<HBBII16s", raw, 0x8000, 0x50aa, 1, 2, 0x9000, 0x6000, b"nvs")
        return raw

    def test_pristine(self):
        verify.clean_image(self.image())
        for offset in (0, 0x8000, 0x9000, 0xefff):
            raw = self.image()
            raw[offset] ^= 1
            with self.assertRaises(ValueError):
                verify.clean_image(raw)

    def test_wrong_emulator(self):
        with TemporaryDirectory() as temp:
            image = Path(temp) / "bench.bin"
            image.write_bytes(self.image())
            with patch.object(verify, "boot") as boot, self.assertRaises(ValueError):
                verify.verify(image, image)
            boot.assert_not_called()

    def test_session(self):
        for mode in ("success", "replacement", "outside", "forgot", "recreate", "damaged",
                     "frozen", "stale", "broken", "spoofed", "mutated", "after", "bad-marker"):
            with self.subTest(mode=mode), TemporaryDirectory() as temp:
                image = Path(temp) / "bench.bin"
                image.write_bytes(self.image())
                calls = []
                handle = b"af20" * 8

                def boot(_emu, private, _config, command, *, persist=False):
                    self.assertNotEqual(private, image)
                    calls.append(command)
                    if len(calls) == 1:
                        private.write_bytes(private.read_bytes().ljust(verify.FLASH, b"\xff"))
                    if len(calls) == 3:
                        self.assertTrue(persist)
                        data = bytearray(private.read_bytes().ljust(verify.FLASH, b"\xff"))
                        if mode != "forgot":
                            marker = b"PS95" + bytes.fromhex(handle.decode()) + struct.pack("<II", 0, 0xffffffff)
                            offset = 0 if mode == "outside" else verify.BEGIN
                            data[offset:offset + len(marker)] = marker
                        private.write_bytes(data)
                        return handle
                    if len(calls) in (13, 15, 17):
                        self.assertEqual(command, "STATUS 1")
                        self.assertTrue(persist)
                        seq = (len(calls)-11)//2
                        data = bytearray(private.read_bytes())
                        if mode == "frozen":
                            return seq
                        struct.pack_into("<II", data, verify.BEGIN + 20, seq, 0xffffffff ^ seq)
                        if mode == "broken":
                            data[verify.BEGIN + 24] ^= 1
                        private.write_bytes(data)
                        if mode == "stale":
                            return 1
                        if mode == "spoofed":
                            return True
                        return seq
                    if len(calls) == 9 and mode == "bad-marker":
                        return 1
                    if len(calls) == 14 and mode == "mutated":
                        private.write_bytes(self.image())
                    if len(calls) == 18 and mode == "after":
                        return b"0123" * 8
                    if len(calls) in (4, 6, 14, 16, 18):
                        return b"0123" * 8 if mode == "replacement" else handle
                    if (len(calls), mode) in ((5, "recreate"), (8, "damaged")):
                        return handle

                emulator = Path(temp) / "emulator"
                emulator.write_bytes(b"mock")
                with patch.object(verify, "boot", boot), patch.object(
                        verify, "EMU_SHA256", hashlib.sha256(b"mock").hexdigest()):
                    if mode == "success":
                        report = verify.verify(emulator, image)
                        self.assertNotIn(handle.decode(), json.dumps(report))
                        self.assertEqual(report["boots"], len(calls))
                        self.assertEqual(report["boots"], 18)
                        self.assertEqual(report["reads_after_creation"], 5)
                        self.assertEqual(report["denials"], 9)
                        self.assertEqual(report["checkpoint_sequence"], [1, 2, 3])
                    else:
                        with self.assertRaises(ValueError):
                            verify.verify(emulator, image)
                self.assertEqual(image.read_bytes(), self.image())
