"""Host-only vault tests on private regular files. / 私有普通文件上的宿主测试。"""
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from . import identity, vault


_IMAGE = "a" * 64
_MICRO = "b" * 64
_LABELS = {"desktop": "1" * 16, "edge": "2" * 16}


def change(state):
    # The first bytes are outside the ext4 superblock. Disposable test files only.
    # 仅在一次性测试文件中更改 ext4 超级块之前的字节。
    for role, fd in state.volumes.items():
        data = f"{role}{state.generation + 1}".encode()
        if os.pwrite(fd, data, 0) != len(data):
            raise OSError("short write")


@unittest.skipUnless(sys.platform == "linux", "Linux host")
class Vault(unittest.TestCase):
    def setUp(self):
        self.base = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.path = self.base / "pair"

    def open(self, *, create=False):
        return vault.session(self.path, _IMAGE, _MICRO, create=create, approve=True)

    def seed(self):
        with self.open(create=True):
            pass

    def denied(self, context):
        with self.assertRaises(vault.VaultError), context:
            self.fail("unexpected admission")

    def test_private_pair_and_read_only_inspection(self):
        with self.open(create=True) as current:
            self.assertEqual((current.generation, current.devices), (0, {}))
            root = current.root
            self.assertEqual({p.name for p in root.iterdir()}, {"desktop", "edge"})
            bindings = {}
            for role, fd in current.volumes.items():
                volume = os.fstat(fd)
                self.assertTrue(stat.S_ISREG(volume.st_mode))
                self.assertEqual((volume.st_nlink, volume.st_size), (0, 32 << 20))
                with patch.object(identity, "STATE", root / role):
                    domain, bindings[role] = identity._binding(role, verify=True)
                    self.assertEqual(domain, current.domain)
            self.denied(vault.inspect(self.path))
            self.denied(self.open())
            current.begin()
            change(current)
            current.commit(_LABELS)
            self.assertRaises(vault.VaultError, current.commit, _LABELS)
            self.assertEqual(current.generation, 1)
        self.assertFalse(root.exists())
        self.assertRaises(vault.VaultError, current.begin)
        self.assertEqual(self.path.stat().st_mode, stat.S_IFDIR | 0o700)
        self.assertEqual(len(list(self.path.glob("*.img"))), 2)
        for item in self.path.iterdir():
            self.assertEqual(item.stat().st_mode, stat.S_IFREG | 0o600)
            self.assertNotIn("server", item.name)
            self.assertNotIn("ca.key", item.name)
        with vault.inspect(self.path) as info:
            self.assertEqual((info.generation, info.dirty, info.devices), (1, False, _LABELS))
            self.assertEqual((info.domain, info.enrollments), (domain, bindings))
            self.denied(self.open())
            for role, fd in info.volumes.items():
                self.assertEqual(os.read(fd, len(role)+1), (role+"1").encode())
                with self.assertRaises(OSError):
                    os.pwrite(fd, b"!", 0)

    def test_process_exit_and_reopen(self):
        with self.open(create=True) as current:
            current.begin()
            change(current)
            current.commit(_LABELS)
        script = """from distribution.resident.test_vault import vault, change, _IMAGE, _MICRO, _LABELS
import os, sys
with vault.session(sys.argv[1], _IMAGE, _MICRO, approve=True) as current:
    if current.generation != 1 or current.devices != _LABELS:
        raise ValueError
    for role, fd in current.volumes.items():
        if os.pread(fd, len(role)+1, 0) != (role+'1').encode():
            raise ValueError
    current.begin()
    change(current)
    current.commit(_LABELS)
"""
        result = subprocess.run([sys.executable, "-B", "-c", script, self.path],
                                capture_output=True, timeout=60)
        self.assertEqual(result.returncode, 0)
        self.assertFalse(result.stdout or result.stderr)
        with self.open() as current:
            self.assertEqual(current.generation, 2)
            for role, fd in current.volumes.items():
                self.assertEqual(os.pread(fd, len(role)+1, 0), (role+"2").encode())
        self.assertEqual({p.name for p in self.path.glob("*.img")}, {"desktop.02.img", "edge.02.img"})

    def test_interrupted_launcher_stays_dirty(self):
        self.seed()
        # An outer private tmpfs folder contains the deliberately killed child's staging.
        # 外部私有临时内存目录在子进程强制退出后清理其暂存文件。
        with TemporaryDirectory(dir="/dev/shm") as tmp:
            script = """from distribution.resident.test_vault import vault, _IMAGE, _MICRO
from pathlib import Path
import os, sys
vault._private = lambda stack: Path(sys.argv[2])
with vault.session(sys.argv[1], _IMAGE, _MICRO, approve=True) as current:
    current.begin()
    os._exit(41)
"""
            result = subprocess.run([sys.executable, "-B", "-c", script, self.path, tmp],
                                    capture_output=True, timeout=60)
            self.assertEqual(result.returncode, 41)
            self.assertFalse(result.stdout or result.stderr)
        self.denied(self.open())
        self.denied(self.open(create=True))
        with vault.inspect(self.path) as info:
            self.assertTrue(info.dirty)
            self.assertEqual(info.generation, 0)

    def test_permissions_and_pins(self):
        for approval in (False, 1):
            self.denied(vault.session(self.path, _IMAGE, _MICRO, create=True, approve=approval))
        self.denied(vault.session(self.path, "bad", _MICRO, create=True, approve=True))
        self.denied(self.open())
        self.assertFalse(self.path.exists())
        self.base.chmod(0o750)
        self.denied(self.open(create=True))
        self.base.chmod(0o700)
        self.seed()
        self.denied(self.open(create=True))
        self.denied(vault.session(self.path, _MICRO, _IMAGE, approve=True))
        self.denied(vault.session(self.path / "other", _IMAGE, _MICRO, create=True, approve=True))
        alias = self.base / "alias"
        alias.symlink_to(self.path)
        self.denied(vault.inspect(alias))
        self.path.chmod(0o770)
        self.denied(self.open())
        self.path.chmod(0o700)
        self.denied(vault.session(self.path, _IMAGE, _MICRO, approve=True, create=0))
        with self.open() as current:
            self.assertRaises(vault.VaultError, current.commit, _LABELS)

    def test_reject_unsafe_file_and_damaged_inputs(self):
        self.seed()
        target = self.path / "desktop.peer.key"
        target.chmod(0o640)
        self.denied(vault.inspect(self.path))
        target.chmod(0o600)
        alias = self.base / "alias"
        alias.hardlink_to(target)
        self.denied(self.open())
        alias.unlink()
        target.rename(alias)
        target.symlink_to(alias)
        self.denied(self.open())
        target.unlink()
        alias.rename(target)
        extra = self.path / "extra"
        extra.touch()
        self.denied(self.open())
        extra.unlink()
        for name in ("vault.json", "edge.pins.json", "desktop.peer.key", "edge.00.img"):
            with self.subTest(name=name), (self.path / name).open("r+b", buffering=0) as file:
                byte = file.read(1)
                os.pwrite(file.fileno(), bytes([byte[0] ^ 1]), 0)
                self.denied(vault.inspect(self.path))
                os.pwrite(file.fileno(), byte, 0)

    def test_bad_commit_cannot_be_retried(self):
        with self.open(create=True) as current:
            current.begin()
            self.assertRaises(vault.VaultError, current.commit, _LABELS)
            self.assertRaises(vault.VaultError, current.commit, _LABELS)
        self.denied(self.open())

    def test_changed_device_stops_publication(self):
        with self.open(create=True) as current:
            current.begin()
            change(current)
            current.commit(_LABELS)
        with self.open() as current:
            current.begin()
            change(current)
            self.assertRaises(vault.VaultError, current.commit, dict(_LABELS, edge="e"*16))
        with vault.inspect(self.path) as info:
            self.assertTrue(info.dirty)
            self.assertEqual((info.generation, info.devices), (1, _LABELS))
        self.denied(self.open())

    def test_failed_second_image_keeps_prior_pair_blocked(self):
        with self.open(create=True) as current:
            current.begin()
            change(current)
            original = vault._write

            def fault(path, data):
                if path.name == "edge.01.img":
                    raise OSError("injected disk full")
                original(path, data)

            with patch.object(vault, "_write", side_effect=fault):
                self.assertRaises(vault.VaultError, current.commit, _LABELS)
        self.denied(self.open())
        self.denied(vault.inspect(self.path))
        self.assertTrue(all((self.path / f"{r}.00.img").exists() for r in _LABELS))

    def test_lost_publication_sync_denies_launch(self):
        self.seed()
        with self.open() as current:
            with patch.object(vault.os, "fsync", side_effect=[None, OSError()]):
                self.assertRaises(vault.VaultError, current.begin)
            self.assertRaises(vault.VaultError, current.begin)
        self.denied(self.open())

    def test_changed_second_read_never_reaches_launcher(self):
        self.seed()
        read = vault._bytes
        for role in _LABELS:
            volume = (self.path / f"{role}.00.img").stat()
            reads = 0

            def changed(fd):
                nonlocal reads
                data = read(fd)
                if os.path.samestat(os.fstat(fd), volume):
                    reads += 1
                    if reads == 2:
                        return bytes([data[0] ^ 1]) + data[1:]
                return data

            with self.subTest(role=role), patch.object(vault, "_bytes", side_effect=changed):
                self.denied(self.open())
                self.assertEqual(reads, 2)
        with vault.inspect(self.path) as info:
            self.assertEqual((info.generation, info.dirty), (0, False))

    def test_final_directory_sync_failure_quarantines_new_pair(self):
        fsync = os.fsync
        observed = []

        def fail_clean_sync(fd):
            if stat.S_ISDIR(os.fstat(fd).st_mode):
                state = json.loads((self.path / "vault.json").read_bytes())["state"]
                if state["generation"] == 1 and not state["dirty"]:
                    observed.append(state["generation"])
                    raise OSError("final directory sync failed")
            fsync(fd)

        with self.open(create=True) as current:
            current.begin()
            change(current)
            with patch.object(vault.os, "fsync", side_effect=fail_clean_sync):
                self.assertRaises(vault.PublicationUncertain, current.commit, _LABELS)
            self.assertEqual(observed, [1])
            self.assertRaises(vault.VaultError, current.commit, _LABELS)
        self.denied(self.open())
        with vault.inspect(self.path) as info:
            self.assertEqual((info.generation, info.dirty, info.devices), (1, True, _LABELS))
            for role, fd in info.volumes.items():
                self.assertEqual(os.pread(fd, len(role)+1, 0), (role+"1").encode())

    def test_failure_before_clear_never_reverts(self):
        with self.open(create=True) as current:
            current.begin()
            change(current)
            original = vault._publish

            def stop(folder, directory, state, previous):
                if not state["dirty"]:
                    raise OSError("publication blocked")
                original(folder, directory, state, previous)

            with patch.object(vault, "_publish", side_effect=stop):
                self.assertRaises(vault.VaultError, current.commit, _LABELS)
        self.denied(self.open())
        with vault.inspect(self.path) as info:
            self.assertTrue(info.dirty)
            self.assertEqual(info.generation, 1)
        self.assertFalse((self.path / "desktop.00.img").exists())

    def test_generation_limit_and_noncanonical_manifest(self):
        with self.open(create=True) as current:
            current.begin()
            change(current)
            current.commit(_LABELS)
        with patch.object(vault, "_LIMIT", 1):
            self.denied(self.open())
            with vault.inspect(self.path) as info:
                self.assertEqual(info.generation, 1)
        manifest = self.path / "vault.json"
        record = json.loads(manifest.read_bytes())
        manifest.write_bytes(json.dumps(record).encode())
        self.denied(self.open())
