"""Offline build record fixtures only. / 离线测试使用合成产物和简化计划。"""
import gzip
import hashlib
import json
import os
from pathlib import Path
import shutil
import struct
import tempfile
import unittest

from distribution.constellation import inventory
from distribution.constellation.test_inventory import guest, newc
from distribution.forge import record
from distribution.pc import disk


REVISION = "1a" * 20
MICRO = dict(profile="micro", target="mps2-an385", role="indicator", ui="none", kernel="bare-metal",
             drivers=["cmsdk-uart"], components=["indicator"], conformance="unverified",
             required_behaviors=["revocation", "safe_offline"])
FULL = dict(MICRO, profile="full", target="qemu-x86_64", role="desktop", ui="panel",
            kernel="linux", drivers=["serial8250", "bochs"], components=["desktop", "panel"])
EDGE = dict(FULL, profile="edge", role="collector", ui="none", components=["edge"],
            drivers=["serial8250"])


def firmware(diagnostics=False):
    # ELF32 with one read-only executable segment. / 单个只读可执行段，仅供文件头检查。
    data = bytearray(84)
    data[:7] = b"\x7fELF\x01\x01\x01"
    struct.pack_into("<HHIIIIIHHH", data, 16, 2, 40, 1, 193, 52, 0, 0x5000200, 52, 32, 1)
    segment = struct.pack("<II", 0x20004000, 193) + bytes(184) + b"\0\xbf"
    if diagnostics:
        segment += b"INFO PAOS-MICRO 1\n"
    struct.pack_into("<8I", data, 52, 1, 84, 0, 0, len(segment), len(segment), 5, 4)
    return bytes(data) + segment


def kernel():
    data = bytearray(1536)
    data[0x1f1], data[0x1f4], data[0x236] = 1, 32, 1
    data[510:512], data[514:518] = b"\x55\xaa", b"HdrS"
    return data


def initrd(role):
    entries = guest(role)
    entries["init"] = (entries["init"][0], (inventory.HERE / "init.sh").read_bytes())
    return gzip.compress(newc(entries), mtime=0)


class Records(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve() / "out"
        self.root.mkdir()
        self.manifest = self.root / "build.json"
        self.elf = self.root / "indicator.elf"

    def build(self):
        self.elf.write_bytes(firmware())
        return record.write(self.root, REVISION, MICRO)

    def test_portable_record_and_independent_digest(self):
        result = self.build()
        expected = {"schema": "paos.forge.build.v1", "revision": REVISION, "plan": MICRO,
                    "files": {"indicator.elf": {"size": len(firmware()),
                                                "sha256": hashlib.sha256(firmware()).hexdigest()}}}
        self.assertEqual(result, expected)
        self.assertIsNot(result["plan"]["drivers"], MICRO["drivers"])
        self.assertEqual(json.loads(self.manifest.read_bytes()), expected)
        copy = shutil.copytree(self.root, self.root.parent / "copy")
        self.assertEqual(record.verify(copy, REVISION, dict(reversed(list(MICRO.items())))), expected)
        with self.assertRaises(ValueError):
            record.write(copy, REVISION, MICRO)

    def test_expected_revision_and_plan_are_external(self):
        self.build()
        with self.assertRaises(ValueError):
            record.verify(self.root, "f"*40, MICRO)
        for change in ({"kernel": "other"}, {"drivers": ["different"]}, {"components": ["extra"]},
                       {"required_behaviors": MICRO["required_behaviors"][::-1]}, {"ui": "panel"},
                       {"profile": "full"}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                record.verify(self.root, REVISION, MICRO | change)

    def test_bad_inputs_do_not_create_a_record(self):
        self.elf.write_bytes(firmware())
        for bad in (REVISION.upper(), REVISION + "\n", "1"*39, "z"*40, None):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                record.write(self.root, bad, MICRO)
        for bad in ({}, MICRO | {"conformance": "verified"}, MICRO | {"extra": "accepted"},
                    MICRO | {"drivers": ["x", "x"]}, MICRO | {"required_behaviors": []},
                    MICRO | {"components": [True]}, MICRO | {"target": "../indicator.elf"},
                    MICRO | {"role": "desktop"}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                record.write(self.root, REVISION, bad)
        self.assertFalse(self.manifest.exists())

    def test_exact_bytes_even_for_duplicate_keys_and_numeric_types(self):
        self.build()
        raw = self.manifest.read_bytes()
        key = b'"size":' + str(len(firmware())).encode()
        self.assertIn(key, raw)
        for bad in (raw.replace(key, key + b"," + key), raw.replace(key, key + b".0"),
                    raw.replace(key, b'"size":true'), raw.replace(b"indicator.elf", b"../firmware"),
                    b'{"extra":1,' + raw[1:], raw[:-1], raw + b"\n", raw + bytes(65536), b"\xff"):
            self.manifest.write_bytes(bad)
            with self.assertRaises(ValueError):
                record.verify(self.root, REVISION, MICRO)

    def test_same_size_substitution_and_changed_diagnostics(self):
        self.build()
        self.elf.write_bytes(firmware()[:-1] + b"\x00")
        with self.assertRaisesRegex(ValueError, "record mismatch"):
            record.verify(self.root, REVISION, MICRO)
        self.manifest.unlink()
        enabled = MICRO | {"components": ["indicator", "diagnostics"]}
        with self.assertRaisesRegex(ValueError, "diagnostics"):
            record.write(self.root, REVISION, enabled)
        # A marker outside a loaded segment cannot enable diagnostics.
        # 仅在加载段外附加标记不能作为启用诊断的依据。
        self.elf.write_bytes(firmware() + b"INFO PAOS-MICRO 1\n")
        for plan in (MICRO, enabled):
            with self.assertRaisesRegex(ValueError, "diagnostics"):
                record.write(self.root, REVISION, plan)
        self.elf.write_bytes(firmware(True))
        with self.assertRaisesRegex(ValueError, "diagnostics"):
            record.write(self.root, REVISION, MICRO)
        self.assertEqual(record.write(self.root, REVISION, enabled),
                         record.verify(self.root, REVISION, enabled))

    def test_arm_headers_vectors_segments_and_limit(self):
        raw = firmware()
        for offset in (0, 4, 18, 24, 28, 32, 39, 42, 44, 48, 52, 56, 64, 72, 76, 80, 84, 88):
            bad = bytearray(raw)
            bad[offset] ^= 1
            self.elf.write_bytes(bad)
            with self.subTest(offset=offset), self.assertRaises(ValueError):
                record.write(self.root, REVISION, MICRO)
        self.elf.write_bytes(raw[:80] + struct.pack("<I", 16) + raw[84:])
        with self.assertRaisesRegex(ValueError, "alignment"):
            record.write(self.root, REVISION, MICRO)
        with self.elf.open("wb") as stream:
            stream.write(raw)
            stream.truncate((1 << 20) + 1)
        with self.assertRaises(ValueError):
            record.write(self.root, REVISION, MICRO)

    def test_guest_names_and_inventories(self):
        server = dict(FULL, role="server", ui="none", components=["server"], drivers=["serial8250"])
        for role, plan in (("desktop", FULL), ("edge", EDGE), ("server", server)):
            out = self.root / role
            out.mkdir()
            (out / "vmlinuz").write_bytes(kernel())
            archive = out / (role + ".gz")
            archive.write_bytes(initrd(role))
            result = record.write(out, REVISION, plan)
            self.assertEqual(set(result["files"]), {"vmlinuz", role + ".gz"})
            self.assertEqual(record.verify(out, REVISION, plan), result)
            archive.write_bytes(initrd("desktop" if role == "edge" else "edge"))
            with self.assertRaisesRegex(ValueError, "wrong guest role"):
                record.verify(out, REVISION, plan)

    def test_guest_artifacts_must_be_complete(self):
        (self.root / "vmlinuz").write_bytes(kernel()[:-1])
        (self.root / "edge.gz").write_bytes(initrd("edge"))
        with self.assertRaises(ValueError):
            record.write(self.root, REVISION, EDGE)
        (self.root / "vmlinuz").write_bytes(kernel())
        (self.root / "edge.gz").write_bytes(initrd("edge") + b"\0")
        with self.assertRaises(ValueError):
            record.write(self.root, REVISION, EDGE)

    def test_pc_fixed_layout_and_payload_change(self):
        pc = FULL | {"target": "x86_64-pc"}
        image = self.root / "paos-live-x86_64.img"
        with image.open("wb") as stream:
            stream.truncate(disk.SECTOR * disk.SECTORS)
            for sector, data in disk.metadata():
                stream.seek(sector * disk.SECTOR)
                stream.write(data)
        with self.assertRaisesRegex(ValueError, "ESP"):
            record.write(self.root, REVISION, pc)
        with image.open("r+b") as stream:
            boot = bytearray(512)
            struct.pack_into("<HBHB", boot, 11, 512, 1, 32, 2)
            struct.pack_into("<III", boot, 28, disk.START, disk.END - disk.START, 3000)
            struct.pack_into("<I", boot, 44, 2)
            struct.pack_into("<I", boot, 67, disk.SERIAL)
            boot[82:90], boot[510:] = b"FAT32   ", b"\x55\xaa"
            stream.seek(disk.START * disk.SECTOR)
            stream.write(boot)
            for offset in (32, 3032):
                stream.seek((disk.START + offset) * disk.SECTOR)
                stream.write(struct.pack("<5I", 0x0ffffff8, *([0x0fffffff] * 4)))
            directory = bytearray(512)
            for pos, name, cluster in ((0, b"EFI", 3), (32, b"BOOT", 4)):
                struct.pack_into("<11sB14xH", directory, pos, name.ljust(11), 16, cluster)
            stream.seek((disk.START + 6032) * disk.SECTOR)
            stream.write(directory)
        for offset in (11, 36, 44, 32 * 512 + 8, 6032 * 512, 6032 * 512 + 26):
            with image.open("r+b") as stream:
                stream.seek(disk.START * disk.SECTOR + offset)
                original = stream.read(1)[0]
                stream.seek(-1, os.SEEK_CUR)
                stream.write(bytes([original ^ 1]))
            with self.subTest(offset=offset), self.assertRaises(ValueError):
                record.write(self.root, REVISION, pc)
            with image.open("r+b") as stream:
                stream.seek(disk.START * disk.SECTOR + offset)
                stream.write(bytes([original]))
        result = record.write(self.root, REVISION, pc)
        self.assertEqual(result["files"][image.name]["size"], 192 << 20)
        self.assertEqual(record.verify(self.root, REVISION, pc), result)
        with image.open("r+b") as stream:
            stream.seek(100 << 20)
            stream.write(b"x")
        with self.assertRaisesRegex(ValueError, "record mismatch"):
            record.verify(self.root, REVISION, pc)

    def test_unexpected_missing_nonregular_and_hard_links(self):
        self.build()
        alias = self.root.parent / "alias"
        for path in (self.elf, self.manifest):
            os.link(path, alias)
            with self.assertRaises(ValueError):
                record.verify(self.root, REVISION, MICRO)
            alias.unlink()
        extra = self.root / ".hidden"
        extra.touch()
        with self.assertRaises(ValueError):
            record.verify(self.root, REVISION, MICRO)
        extra.unlink()
        self.elf.unlink()
        with self.assertRaises(ValueError):
            record.verify(self.root, REVISION, MICRO)
        self.elf.mkdir()
        with self.assertRaises(ValueError):
            record.verify(self.root, REVISION, MICRO)

    def test_links_to_file_or_parent(self):
        self.build()
        alias = self.root.parent / "alias"
        try:
            alias.symlink_to(self.root, target_is_directory=True)
        except OSError as error:
            if getattr(error, "winerror", None) == 1314:
                self.skipTest("Windows symlink privilege unavailable")
            raise
        with self.assertRaises(ValueError):
            record.verify(alias, REVISION, MICRO)
        real = self.root.parent / "real"
        self.manifest.rename(real)
        self.manifest.symlink_to(real)
        with self.assertRaises(ValueError):
            record.verify(self.root, REVISION, MICRO)


if __name__ == "__main__":
    unittest.main()
