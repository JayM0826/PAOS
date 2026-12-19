"""Offline disk checks and Linux roundtrip. / 离线镜像检查与 Linux 回读测试。"""

import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
from zlib import crc32

import disk


class LayoutTests(unittest.TestCase):
    def test_gpt_copies_and_corruption(self):
        with tempfile.TemporaryFile() as image:
            image.truncate(192 * 1024**2)
            for sector, block in disk.metadata():
                image.seek(sector * 512)
                image.write(block)
            disk.verify_gpt(image)
            image.seek(446)
            self.assertEqual(image.read(5), b"\0\0\2\0\xee")
            for here, other in ((1, 393215), (393215, 1)):
                image.seek(here * 512)
                header = bytearray(image.read(92))
                self.assertEqual(header[:8], b"EFI PART")
                checksum = struct.unpack_from("<I", header, 16)[0]
                header[16:20] = bytes(4)
                self.assertEqual(checksum, crc32(header))
                self.assertEqual(struct.unpack_from("<QQ", header, 24), (here, other))
                table, count, size, expected = struct.unpack_from("<QIII", header, 72)
                image.seek(table * 512)
                entries = image.read(count * size)
                self.assertEqual(crc32(entries), expected)
                self.assertEqual(entries[:16].hex(), "28732ac11ff8d211ba4b00a0c93ec93b")
                self.assertEqual(struct.unpack_from("<QQ", entries, 32), (2048, 391167))
                for offset in (here * 512 + 16, table * 512 + 32):
                    image.seek(offset)
                    old = image.read(1)
                    image.seek(offset)
                    image.write(bytes([old[0] ^ 1]))
                    with self.assertRaises(ValueError):
                        disk.verify_gpt(image)
                    image.seek(offset)
                    image.write(old)

    def test_nested_timestamps_and_cycle(self):
        with tempfile.TemporaryFile() as volume:
            volume.truncate(disk.FAT_BYTES)
            boot = bytearray(512)
            struct.pack_into("<HBHB", boot, 11, 512, 1, 32, 2)
            struct.pack_into("<III", boot, 28, 2048, 389120, 3000)
            struct.pack_into("<I", boot, 44, 2)
            struct.pack_into("<I", boot, 67, disk.SERIAL)
            boot[82:90] = b"FAT32   "
            boot[510:] = b"\x55\xaa"
            volume.write(boot)
            data = 6032 * 512
            for start in (32, 3032):
                volume.seek(start * 512 + 8)
                volume.write(struct.pack("<III", 4, 0xfffffff, 0xfffffff))
            for index, (name, attr, target) in enumerate((
                    (b".", 16, 2), (b"FILE", 32, 5), (b"DIR", 16, 3))):
                volume.seek(data + index * 512)
                entry = bytearray(32)
                entry[:len(name)] = name
                entry[11] = attr
                entry[13:20] = bytes([55]) * 7
                entry[22:26] = bytes([66]) * 4
                entry[26] = target
                volume.write(entry)
                volume.write(b"A" * 11 + b"\x0f" + b"B" * 20)
            disk.normalize(volume)
            for index in range(3):
                volume.seek(data + index * 512)
                entry = volume.read(32)
                self.assertEqual(entry[13:20], bytes(3) + b"!\x28" * 2)
                self.assertEqual(entry[22:26], b"\0\0!\x28")
                self.assertEqual(volume.read(32), b"A" * 11 + b"\x0f" + b"B" * 20)
            for start in (32, 3032):
                volume.seek(start * 512 + 16)
                volume.write(struct.pack("<I", 2))
            with self.assertRaisesRegex(ValueError, "chain"):
                disk.normalize(volume)


class BuildTests(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.base = Path(work.name)
        self.source = self.base / "source"
        self.output = self.base / "disk.img"
        for name in disk.FILES:
            path = self.source / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(name.encode() * 100 + b"\0\xff")

    def test_existing_and_nested_output(self):
        self.output.write_bytes(b"keep")
        with self.assertRaises(FileExistsError):
            disk.build(self.source, self.output)
        self.assertEqual(self.output.read_bytes(), b"keep")
        with self.assertRaises(ValueError):
            disk.build(self.source, self.source / "boot/disk.img")

    def test_extra_missing_empty_and_hardlinked(self):
        extra = self.source / "unexpected"
        extra.mkdir()
        with self.assertRaises(ValueError):
            disk.build(self.source, self.output)
        extra.rmdir()
        path = self.source / disk.FILES[0]
        path.unlink()
        with self.assertRaises(ValueError):
            disk.build(self.source, self.output)
        path.touch()
        with self.assertRaises(ValueError):
            disk.build(self.source, self.output)
        path.unlink()
        os.link(self.source / disk.FILES[1], path)
        with self.assertRaises(ValueError):
            disk.build(self.source, self.output)
        self.assertFalse(self.output.exists())

    @unittest.skipUnless(sys.platform == "linux", "Linux filesystem fixtures")
    def test_links_and_fifo(self):
        self.output.symlink_to(self.base / "missing")
        with self.assertRaises(FileExistsError):
            disk.build(self.source, self.output)
        self.output.unlink()
        path = self.source / disk.FILES[0]
        path.unlink()
        path.symlink_to(self.source / disk.FILES[1])
        with self.assertRaises(ValueError):
            disk.build(self.source, self.output)
        path.unlink()
        os.mkfifo(path)
        with self.assertRaises(ValueError):
            disk.build(self.source, self.output)

    @unittest.skipUnless(sys.platform == "linux", "pinned Linux mtools and dosfstools")
    def test_reproducible_roundtrip(self):
        for iteration in range(2):
            for name in disk.DIRS + disk.FILES:
                path = self.source / name
                stamp = 1000000000 + iteration * 100000000
                os.utime(path, (stamp, stamp))
                if path.is_file():
                    path.chmod(0o600 if iteration else 0o444)
            disk.build(self.source, self.output)
            with self.output.open("rb") as image:
                disk.verify_gpt(image)
                checksum = disk.digest(image)
            if iteration:
                self.assertEqual(checksum, first)
            else:
                first = checksum
            for name in disk.FILES:
                result = subprocess.check_output(
                    ["mcopy", "-i", str(self.output) + "@@1048576", "::/" + name, "-"],
                    timeout=30)
                self.assertEqual(result, (self.source / name).read_bytes())
            self.output.unlink()
