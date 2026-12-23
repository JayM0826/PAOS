"""Synthetic files only. No boot, build, device or external tool.
仅用合成文件，不启动、不构建、不接触设备或外部工具。
"""
from contextlib import ExitStack, contextmanager, redirect_stderr, redirect_stdout
import io
import json
import os
from pathlib import Path
import stat
import struct
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from . import pc_preflight as pc


def fixture(profile):
    role = b"PAOS_UNIFIED" if profile == "full" else b"PAOS_UNIFIED_EDGE"
    config = (b"set paos_mode=" + role + b"\nset gfxpayload=keep\n"
              b"linux /boot/vmlinuz console=tty0 quiet loglevel=0 rdinit=/init panic=0 "
              b"efi=noruntime consoleblank=0 vt.global_cursor_default=0\n"
              b"initrd /boot/initrd.gz\nboot\nhalt\n")
    pe = bytearray(512)
    pe[:2] = b"MZ"
    struct.pack_into("<I", pe, 60, 64)
    pe[64:70] = b"PE\0\0\x64\x86"
    struct.pack_into("<H", pe, 84, 240)
    struct.pack_into("<H", pe, 88, 0x20b)
    struct.pack_into("<H", pe, 156, 10)
    return bytes(pe) + config, config


def _synthetic_pc(root, enter):
    if root.is_symlink() or any(root.iterdir()):
        raise ValueError("expected an empty test directory")
    # Scale down GPT data for a 64 KiB in-memory fixture. Keep both actual CRC checks.
    # 缩小到 64 KiB 合成布局，保留两份 GPT 及真实校验。
    for field, value in (("SECTORS", 128), ("START", 34), ("END", 90)):
        enter(patch.object(pc.disk, field, value))
    enter(patch.object(pc, "IMAGE_BYTES", 65536))
    artifacts = {}
    for role in pc.PC:
        folder = root / role
        folder.mkdir(mode=0o700)
        for name in (*pc.build.PC_FILES, "image.sha256"):
            path = folder / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"fixture")
        efi, config = fixture(role)
        (folder / "esp/EFI/BOOT/BOOTX64.EFI").write_bytes(efi)
        (folder / "esp/EFI/BOOT/grub.cfg").write_bytes(config)
        data = bytearray(pc.IMAGE_BYTES)
        for lba, block in pc.disk.metadata():
            pos = lba * pc.disk.SECTOR
            data[pos:pos+len(block)] = block
        for pos, item in ((20000, efi), (24000, config)):
            data[pos:pos+len(item)] = item
        (folder / pc.build.IMAGE).write_bytes(data)
        artifacts[f"{role}/{pc.build.IMAGE}"] = dict(bytes=len(data), sha256=pc.build.sha(data))
    return artifacts


@contextmanager
def complete_fixture(root):
    """Build a synthetic three-profile inventory in an empty private test folder.
    在空的私有测试目录中构造三规格合成制品清单。
    """
    with ExitStack() as stack:
        _synthetic_pc(root, stack.enter_context)
        (root / "micro").mkdir(mode=0o700)
        (root / "micro" / pc.build.ELF).write_bytes(b"fixture")
        (root / "edge/local-packages.txt").write_bytes(b"fixture")
        # Keep the builder's exact manifest and hash checks. No mcopy or executable firmware.
        # 使用构建器原有清单及摘要检查，不调用 mcopy 或生成可执行固件。
        stack.enter_context(patch.object(pc.build, "readback"))
        stack.enter_context(patch.object(pc.build, "firmware"))
        raw = pc.build.record(root, pc.build.select("all", "all"), checking=False)
        (root / pc.build.MANIFEST).write_bytes(raw)
        if os.name == "posix":
            for path in root.rglob("*"):
                path.chmod(0o700 if path.is_dir() else 0o600)
        if pc.sys.platform != "linux":
            stack.enter_context(patch.object(pc, "_root", return_value=root))
        stack.enter_context(patch.object(pc, "_verify", pc.build.verify))
        yield pc.build.sha(raw)


class CompleteBundle(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve() / "bundle"
        self.root.mkdir(mode=0o700)
        self.pin = self.enterContext(complete_fixture(self.root))

    def test_builder_inventory_and_hashes(self):
        self.assertEqual(pc.verify_complete(self.root, self.pin), self.pin)
        for name in ("full/esp/boot/vmlinuz", "edge/local-packages.txt", "micro/" + pc.build.ELF):
            path = self.root / name
            original = path.read_bytes()
            path.write_bytes(b"changed")
            with self.subTest(name=name), self.assertRaises(pc.Denied):
                pc.verify_complete(self.root, self.pin)
            path.write_bytes(original)

    @unittest.skipUnless(pc.sys.platform == "linux", "Linux launcher")
    def test_launcher_stops_before_provisioning(self):
        from . import run

        state = self.root.parent / "pair"
        (self.root / "micro" / pc.build.ELF).write_bytes(b"changed")
        with patch.object(run, "locked", side_effect=AssertionError) as locked, \
                patch.object(run, "check_reader", side_effect=AssertionError) as reader, \
                patch.object(pc, "verify_complete", wraps=pc.verify_complete) as verify:
            with self.assertRaises(pc.Denied):
                run.run(self.root, self.pin, self.root.parent / "cli", state, approve=True, fresh=True)
            verify.assert_called_once_with(self.root, self.pin)
            locked.assert_not_called()
            reader.assert_not_called()
        self.assertFalse(state.exists())

    @unittest.skipUnless(pc.sys.platform == "linux", "Linux ownership and permissions")
    def test_writable_directory_and_root_denied(self):
        with patch.object(pc, "_verify") as verify:
            with patch.object(os, "geteuid", return_value=0), self.assertRaises(pc.Denied):
                pc.verify_complete(self.root, self.pin)
            (self.root / "edge/esp/EFI").chmod(0o770)
            with self.assertRaises(pc.Denied):
                pc.verify_complete(self.root, self.pin)
            verify.assert_not_called()

    def test_repinned_role_conflict(self):
        # A fresh digest cannot make a Full loader correct for Edge.
        # 更新摘要也不能把 Full 引导器当作 Edge 引导器。
        for name in ("esp/EFI/BOOT/BOOTX64.EFI", "esp/EFI/BOOT/grub.cfg", pc.build.IMAGE):
            (self.root / "edge" / name).write_bytes((self.root / "full" / name).read_bytes())
        raw = pc.build.record(self.root, pc.build.select("all", "all"), checking=True)
        (self.root / pc.build.MANIFEST).write_bytes(raw)
        with patch.object(pc, "_verify") as verify, self.assertRaises(pc.Denied):
            pc.preflight(self.root, pc.build.sha(raw), "full")
        verify.assert_not_called()

    def test_incomplete_or_overclaimed_evidence(self):
        report = pc.preflight(self.root, self.pin)
        first, second = report["images"]
        invalid = [None, {}, dict(report, schema="unknown"), dict(report, result="denied"),
                   dict(report, manifest_sha256="0" * 64), dict(report, profiles=["edge", "full"]),
                   dict(report, activation_allowed=0), dict(report, activation_allowed=True),
                   dict(report, physical_evidence="passed"), dict(report, boot_test="passed"),
                   dict(report, permission_to_start=True), dict(report, images=[first]),
                   dict(report, images=[first, first])]
        for changed in (None, {}, dict(first, role=second["role"]), dict(first, gpt="unchecked"),
                        dict(first, bytes=float(pc.IMAGE_BYTES)), dict(first, efi="arm"),
                        dict(first, sha256="bad"), dict(first, sha256=second["sha256"])):
            invalid.append(dict(report, images=[changed, second]))
        for i, value in enumerate(invalid):
            with self.subTest(case=i), patch.object(pc, "preflight", return_value=value), \
                    self.assertRaises(pc.Denied):
                pc.verify_complete(self.root, self.pin)


class Preflight(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        artifacts = _synthetic_pc(self.root, self.enterContext)
        self.manifest = dict(schema="paos.unified.local.v1", profiles=dict.fromkeys(pc.PC),
                             artifacts=artifacts)
        raw = json.dumps(self.manifest).encode()
        (self.root / pc.build.MANIFEST).write_bytes(raw)
        self.pin = pc.build.sha(raw)
        if os.name == "posix":
            for path in self.root.rglob("*"):
                path.chmod(0o700 if path.is_dir() else 0o600)
        self.image = self.root / "full" / pc.build.IMAGE

    def test_profiles(self):
        self.assertEqual(pc._selection(self.manifest, "all"), (pc.PC, "all", "x86_64"))
        self.manifest["profiles"]["micro"] = {}
        self.assertEqual(pc._selection(self.manifest, "edge"), (("edge",), "all", "all"))
        self.manifest["profiles"] = {"full": {}}
        self.assertEqual(pc._selection(self.manifest, "full"), (("full",), "full", "x86_64"))
        for bad in ("all", "edge", "micro", "invalid"):
            with self.assertRaises(pc.Denied):
                pc._selection(self.manifest, bad)
        self.manifest["profiles"]["../private"] = {}
        with self.assertRaises(pc.Denied):
            pc._selection(self.manifest, "full")

    def test_delegation_and_redacted_result(self):
        # Replace only Linux path admission and the independent bundle verifier.
        # 仅替换 Linux 路径入口与独立制品验证器。
        before = self.image.read_bytes()
        with patch.object(pc, "_root", return_value=self.root), patch.object(pc, "_verify") as verify:
            result = pc.preflight(self.root, self.pin)
            verify.assert_called_once_with(self.root, self.pin, "all", "x86_64")
            self.assertEqual(result["profiles"], sorted(self.manifest["profiles"]))
            self.assertEqual([i["role"] for i in result["images"]], ["desktop", "edge"])
            self.assertNotIn(str(self.root), json.dumps(result))
            self.assertFalse(result["activation_allowed"])
            self.assertEqual(result["physical_evidence"], "not_run")
            self.assertEqual(result["boot_test"], "not_run")
            self.assertEqual(self.image.read_bytes(), before)
            with self.assertRaises(pc.Denied):
                pc.verify_complete(self.root, self.pin)
            verify.side_effect = subprocess.TimeoutExpired("sensitive", 1)
            with self.assertRaisesRegex(pc.Denied, "^PC preflight denied$"):
                pc.preflight(self.root, self.pin, "edge")

    def test_same_size_write_during_verify(self):
        def mutate(*args):
            old = self.image.stat()
            with self.image.open("r+b") as stream:
                stream.write(b"X")
            # Keep this deterministic on filesystems with coarse timestamps.
            # 兼容时间戳精度较低的文件系统。
            os.utime(self.image, ns=(old.st_atime_ns, old.st_mtime_ns - 2_000_000_000))

        with patch.object(pc, "_root", return_value=self.root), patch.object(pc, "_verify", mutate):
            with self.assertRaises(pc.Denied):
                pc.preflight(self.root, self.pin, "edge")
        self.assertEqual(pc.build.sha((self.root / pc.build.MANIFEST).read_bytes()), self.pin)

    def test_directory_change_during_verify(self):
        def touch_directory(*args):
            directory = self.root / "edge/esp/EFI/BOOT"
            old = directory.stat()
            os.utime(directory, ns=(old.st_atime_ns, old.st_mtime_ns - 2_000_000_000))

        with patch.object(pc, "_root", return_value=self.root), patch.object(pc, "_verify", touch_directory):
            with self.assertRaises(pc.Denied):
                pc.preflight(self.root, self.pin)

    def test_micro_included_in_change_detection(self):
        folder = self.root / "micro"
        folder.mkdir(mode=0o700)
        elf = folder / pc.build.ELF
        elf.write_bytes(b"fixture")
        if os.name == "posix":
            elf.chmod(0o600)
        self.manifest["profiles"]["micro"] = {}
        raw = json.dumps(self.manifest).encode()
        (self.root / pc.build.MANIFEST).write_bytes(raw)
        pin = pc.build.sha(raw)
        with patch.object(pc, "_root", return_value=self.root), patch.object(pc, "_verify") as verify:
            report = pc.preflight(self.root, pin, "full")
            self.assertEqual(report["profiles"], ["edge", "full", "micro"])
            verify.side_effect = lambda *args: elf.write_bytes(b"changed fixture")
            with self.assertRaises(pc.Denied):
                pc.preflight(self.root, pin, "full")

    def test_verify_command_is_read_only(self):
        with patch.object(subprocess, "run") as run:
            run.return_value = subprocess.CompletedProcess([], 0, (self.pin + "\n").encode())
            pc._verify(self.root, self.pin, "all", "x86_64")
            args = run.call_args.args[0]
            self.assertEqual(args[-2:], ["--verify", self.pin])
            self.assertIn("distribution.unified.build", args)
            self.assertNotIn("--cli", args)
            self.assertEqual(run.call_args.kwargs["stderr"], subprocess.DEVNULL)
            for code, output in ((0, b"unexpected"), (1, (self.pin + "\n").encode())):
                run.return_value = subprocess.CompletedProcess([], code, output)
                with self.assertRaises(pc.Denied):
                    pc._verify(self.root, self.pin, "all", "x86_64")

    def test_reject_before_external_tool(self):
        source = self.image.read_bytes()
        with patch.object(pc, "_root", return_value=self.root), patch.object(pc, "_verify") as verify:
            with self.assertRaises(pc.Denied):
                pc.preflight(self.root, "f" * 64)
            for pos in (510, 512, 20000, len(source)-512):
                changed = bytearray(source)
                changed[pos] ^= 1
                self.image.write_bytes(changed)
                with self.subTest(pos=pos), self.assertRaises(pc.Denied):
                    pc.preflight(self.root, self.pin)
            self.image.write_bytes(source[:-1])
            with self.assertRaises(pc.Denied):
                pc.preflight(self.root, self.pin)
            verify.assert_not_called()

    def test_mode_and_loader(self):
        for role, other in (("full", "edge"), ("edge", "full")):
            efi, config = fixture(role)
            pc._loader(efi, config, role)
            for pos in (0, 60, 64, 68, 88, 156):
                changed = bytearray(efi)
                changed[pos] ^= 1
                with self.subTest(pos=pos), self.assertRaises(pc.Denied):
                    pc._loader(changed, config, role)
            with self.assertRaises(pc.Denied):
                pc._loader(efi, config, other)
            with self.assertRaises(pc.Denied):
                pc._loader(efi, config+b"extra", role)
            for bad in (efi, efi + config * 2, efi + fixture(other)[1],
                        efi + config + b"PAOS_LAB", efi + config + b"PAOS_STANDALONE"):
                with self.assertRaises((pc.Denied, RuntimeError)):
                    pc._mode(bad, role, config)

    def test_paths_and_links(self):
        with patch.object(pc.sys, "platform", "linux"), patch.object(os, "geteuid", create=True, return_value=42), \
                patch.object(pc.disk, "check_directory") as check:
            for bad in ("relative", "/dev/fake", "/proc/self/fd/8", "/sys/block/fake", "/run/fake",
                        "/", "//server/share", "/tmp/../private", "/a//b", r"\\.\PhysicalDrive0"):
                with self.subTest(path=bad), self.assertRaises(pc.Denied):
                    pc._root(bad)
            check.assert_not_called()
        with self.assertRaises(pc.Denied):
            pc._read(self.root, 4096)
        link = self.root / "alias"
        link.hardlink_to(self.image)
        with self.assertRaises(pc.Denied):
            pc._guard(self.root / "full", "full")

    def test_denied_file_types(self):
        for kind, attr in ((stat.S_IFBLK, 0), (stat.S_IFCHR, 0), (stat.S_IFLNK, 0),
                           (stat.S_IFIFO, 0), (stat.S_IFREG, 0x400)):
            info = SimpleNamespace(st_mode=kind | 0o600, st_nlink=1, st_size=20, st_file_attributes=attr)
            with patch.object(Path, "lstat", return_value=info), patch("builtins.open") as opened, \
                    self.assertRaises(pc.Denied):
                pc._read(self.image, 4096)
            opened.assert_not_called()

    @unittest.skipUnless(os.name == "posix", "Linux symlink and FIFO fixtures")
    def test_links_and_fifo(self):
        link = self.root / "alias"
        link.symlink_to(self.image)
        pipe = self.root / "pipe"
        os.mkfifo(pipe)
        for item in (link, pipe):
            with patch("builtins.open") as opened, self.assertRaises(pc.Denied):
                pc._read(item, pc.IMAGE_BYTES)
            opened.assert_not_called()

    def test_no_error_echo(self):
        for args in (["private-path", "secret"], ["private-path", self.pin, "--bad-flag"],
                     ["private-path", self.pin, "--profile", "full", "--profile", "edge"]):
            out, err = io.StringIO(), io.StringIO()
            with redirect_stdout(out), redirect_stderr(err), patch.object(pc, "_root") as root:
                self.assertEqual(pc.main(args), 1)
            root.assert_not_called()
            self.assertEqual(err.getvalue(), "")
            self.assertEqual(json.loads(out.getvalue()), dict(schema=pc.SCHEMA, result="denied", **pc.FLAGS))
