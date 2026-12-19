"""Offline archive layout and substitution tests. / 仅用合成数据检查归档布局与替换。"""
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest

from distribution.forge import bundle, catalog, record
from distribution.forge.test_record import firmware, initrd, kernel
from distribution.pc import disk


REV = "ab" * 20


class Bundle(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        root = Path(tmp.name).resolve()
        cls.pc = root / "paos-live-x86_64.img"
        # Sparse PC fixture with the fixed GPT and FAT header markers.
        # 稀疏测试文件仅包含规定的 GPT 和 FAT 头标记。
        with cls.pc.open("xb") as image:
            image.truncate(disk.SECTOR * disk.SECTORS)
            for sector, data in disk.metadata():
                image.seek(sector * disk.SECTOR)
                image.write(data)
            boot = bytearray(512)
            struct.pack_into("<HBHB", boot, 11, 512, 1, 32, 2)
            struct.pack_into("<III", boot, 28, disk.START, disk.END - disk.START, 3000)
            struct.pack_into("<I", boot, 44, 2)
            struct.pack_into("<I", boot, 67, disk.SERIAL)
            boot[82:90], boot[510:] = b"FAT32   ", b"\x55\xaa"
            image.seek(disk.START * disk.SECTOR)
            image.write(boot)
            for offset in (32, 3032):
                image.seek((disk.START + offset) * disk.SECTOR)
                image.write(struct.pack("<5I", 0x0ffffff8, *([0x0fffffff] * 4)))
            directory = bytearray(512)
            for pos, name, cluster in ((0, b"EFI", 3), (32, b"BOOT", 4)):
                struct.pack_into("<11sB14xH", directory, pos, name.ljust(11), 16, cluster)
            image.seek((disk.START + 6032) * disk.SECTOR)
            image.write(directory)
        record.write(root, REV, catalog.resolve("full", "x86_64-pc", "desktop", "panel"))
        cls.pc_record = (root / "build.json").read_bytes()

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.lab = Path(tmp.name).resolve()
        self.source = self.lab / "source.txt"
        self.source.write_bytes((REV + "\n").encode("ascii"))
        self.plans = self.lab / "plans"
        self.plans.mkdir()
        (self.plans / "pc.json").write_bytes(self.pc_record)
        images = self.lab / "images"
        images.mkdir()
        (images / "vmlinuz").write_bytes(kernel())
        for role, profile, ui in (("desktop", "full", "panel"), ("server", "full", "none"),
                                  ("collector", "edge", "none")):
            name = ("edge" if role == "collector" else role) + ".gz"
            with tempfile.TemporaryDirectory(dir=self.lab) as work:
                root = Path(work)
                (root / "vmlinuz").write_bytes(kernel())
                (root / name).write_bytes(initrd(name[:-3]))
                record.write(root, REV, catalog.resolve(profile, "qemu-x86_64", role, ui))
                (root / "build.json").rename(self.plans / (role + ".json"))
                (root / name).rename(images / name)
        for variant, omit in (("indicator", ()), ("minimal", ("diagnostics",))):
            root = self.lab / variant
            root.mkdir()
            (root / "indicator.elf").write_bytes(firmware(not omit))
            plan = catalog.resolve("micro", "mps2-an385", "indicator", "none", omit=omit)
            record.write(root, REV, plan)
            (root / "build.json").rename(self.plans / (variant + ".json"))

    def cli(self, *options):
        return subprocess.run([sys.executable, "-B", "-m", "distribution.forge.bundle",
                               self.lab, self.pc, *options], capture_output=True, timeout=60)

    def test_cli_verifies_without_modifying_lab(self):
        (self.lab / "unrelated.log").write_bytes(b"ignored")

        def snapshot():
            return {p: p.read_bytes() for p in self.lab.rglob("*") if p.is_file()}

        before = snapshot()
        result = self.cli("--revision", REV)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(result.stdout.startswith(b"PASS 6"))
        self.assertEqual(snapshot(), before)
        for options in ((), ("--revision", REV, "--revision", REV), ("--revision", "0" * 40)):
            invalid = self.cli(*options)
            self.assertNotEqual(invalid.returncode, 0)
            self.assertNotIn(b"PASS", invalid.stdout)

    def test_external_revision_and_exact_source(self):
        for revision in (REV.upper(), REV + "\n", REV[:-1], "f" * 40):
            with self.assertRaises(ValueError):
                bundle.verify(self.lab, self.pc, revision)
        for suffix in (b"", b"\r\n", b"\n\n"):
            self.source.write_bytes(REV.encode("ascii") + suffix)
            with self.assertRaises(ValueError):
                bundle.verify(self.lab, self.pc, REV)

    def test_only_the_six_expected_records(self):
        extra = self.plans / ".unexpected"
        extra.touch()
        with self.assertRaisesRegex(ValueError, "unexpected build record"):
            bundle.verify(self.lab, self.pc, REV)
        extra.unlink()
        (self.plans / "pc.json").unlink()
        with self.assertRaisesRegex(ValueError, "missing build record"):
            bundle.verify(self.lab, self.pc, REV)

    def test_replacing_both_firmware_and_record_cannot_change_the_plan(self):
        (self.lab / "indicator/indicator.elf").write_bytes((self.lab / "minimal/indicator.elf").read_bytes())
        (self.plans / "indicator.json").write_bytes((self.plans / "minimal.json").read_bytes())
        with self.assertRaisesRegex(ValueError, "diagnostics"):
            bundle.verify(self.lab, self.pc, REV)

    def test_each_record_must_match_the_external_revision(self):
        for name in ("desktop", "server", "collector", "indicator", "minimal", "pc"):
            path = self.plans / (name + ".json")
            original = path.read_bytes()
            path.write_bytes(original.replace(REV.encode("ascii"), b"f" * 40))
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "record mismatch"):
                bundle.verify(self.lab, self.pc, REV)
            path.write_bytes(original)

    def test_detect_changed_kernel_and_oversized_record(self):
        altered = kernel()
        altered[-1] ^= 1
        (self.lab / "images/vmlinuz").write_bytes(altered)
        with self.assertRaisesRegex(ValueError, "record mismatch"):
            bundle.verify(self.lab, self.pc, REV)
        (self.plans / "desktop.json").write_bytes(bytes(65537))
        with self.assertRaisesRegex(ValueError, "invalid bundle file"):
            bundle.verify(self.lab, self.pc, REV)

    def test_reject_relative_paths_parent_references_and_hard_links(self):
        for lab, pc in ((Path("."), self.pc), (self.lab / "images/..", self.pc),
                        (self.lab, Path(self.pc.name)), (self.lab, self.source)):
            with self.assertRaises(ValueError):
                bundle.verify(lab, pc, REV)
        os.link(self.plans / "desktop.json", self.lab / "alias")
        with self.assertRaisesRegex(ValueError, "invalid bundle file"):
            bundle.verify(self.lab, self.pc, REV)

    @unittest.skipIf(os.name == "nt", "POSIX file types")
    def test_reject_fifo_and_linked_parent(self):
        path = self.lab / "images/vmlinuz"
        path.unlink()
        os.mkfifo(path)
        with self.assertRaisesRegex(ValueError, "invalid bundle file"):
            bundle.verify(self.lab, self.pc, REV)
        path.unlink()
        path.write_bytes(kernel())
        folder = self.lab / "images"
        folder.rename(self.lab / "elsewhere")
        folder.symlink_to(self.lab / "elsewhere", target_is_directory=True)
        with self.assertRaises(ValueError):
            bundle.verify(self.lab, self.pc, REV)
