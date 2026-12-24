"""Disposable Linux file volumes only. / 仅在 Linux 临时文件卷上验证。"""
import os
from pathlib import Path
import stat
import subprocess
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from . import agent_store as volume, journal


@unittest.skipUnless(sys.platform == "linux", "Linux flock / Linux 卷锁")
class AgentStore(unittest.TestCase):
    def setUp(self):
        self.path = Path(self.enterContext(TemporaryDirectory())) / "agent"
        self.path.write_bytes(volume.blank())

    def rejected(self, raw):
        self.path.write_bytes(raw)
        with self.assertRaises(ValueError), volume.Store(self.path):
            self.fail("unexpected open")
        self.assertEqual(self.path.read_bytes(), raw)

    def test_round_trip_and_capacity(self):
        self.assertEqual(self.path.stat().st_size, 1 << 20)
        with volume.Store(self.path) as store:
            self.assertEqual(store.load(), {})
            for i in range(6):
                obj = {"任务": [i, True, "✓", None]}
                store.save(obj)
                store.load().clear()
                self.assertEqual(store.load(), obj)
            full = {"a": "x" * (volume.MAX_BYTES - 8)}
            store.save(full)
            for bad in ([], {}, {"a": full["a"] + "x"}, {1: 2}, {"a": (1,)}, {"x": float("nan")}):
                with self.assertRaises(ValueError):
                    store.save(bad)
            self.assertEqual(store.load(), full)
        with self.assertRaises(ValueError):
            store.load()
        with volume.Store(self.path) as store:
            self.assertEqual(store.load(), full)

    def test_old_media_and_links_rejected_without_mutation(self):
        for raw in (journal.blank(), bytes(volume.SIZE), volume.blank()[:-1], volume.blank() + b"x"):
            self.rejected(raw)
        self.path.write_bytes(volume.blank())
        link = self.path.with_suffix(".link")
        link.symlink_to(self.path)
        with self.assertRaises(ValueError), volume.Store(link):
            self.fail("symlink")
        link.unlink()
        os.link(self.path, link)
        with self.assertRaises(ValueError), volume.Store(link):
            self.fail("hard link")

    def test_lease_and_stale_generation(self):
        with volume.Store(self.path) as store:
            with self.assertRaises(BlockingIOError), volume.Store(self.path):
                self.fail("lease duplicated")
            store.save({"sent": True})
            self.path.write_bytes(volume.blank())
            with self.assertRaises(ValueError):
                store.save({"sent": False})
            self.assertEqual(self.path.read_bytes(), volume.blank())

    def test_only_expected_qemu_volume_matches(self):
        info = SimpleNamespace(st_mode=stat.S_IFBLK, st_rdev=os.makedev(252, 0))
        values = {"sys_vendor": b"QEMU\n", "serial": b"paos-agent\n", "device": b"0x0002\n",
                  "size": b"2048\n", "ro": b"0\n", "dev": b"252:0\n"}
        with patch.object(Path, "read_bytes", lambda path: values[path.name]):
            volume._admit(Path("/dev/vda"), info)
            with self.assertRaises(ValueError):
                volume._admit(Path("/dev/vdb"), info)
            for key, bad in (("serial", b"paos-home\n"), ("sys_vendor", b"unknown\n"),
                             ("size", b"2049\n"), ("ro", b"1\n"), ("dev", b"252:1\n")):
                with patch.dict(values, {key: bad}), self.assertRaises(ValueError):
                    volume._admit(Path("/dev/vda"), info)

    def test_reentrant_callbacks_cannot_publish(self):
        def attempt(stage):
            with self.assertRaises(BlockingIOError):
                store.save({"nested": stage})

        with volume.Store(self.path, attempt) as store:
            store.save({"outer": True})
            self.assertEqual(store.load(), {"outer": True})

    def test_no_fallback_after_damage_or_stale_manifest(self):
        with volume.Store(self.path) as store:
            store.save({"task": "approved"})
            old = self.path.read_bytes()
            store.save({"task": "uncertain"})
        image = self.path.read_bytes()
        for offset in (0, volume._PAGE, 2 * volume._PAGE, 2 * volume._PAGE + 14, -1):
            damaged = bytearray(image)
            damaged[offset] ^= 1
            self.rejected(damaged)
        self.rejected(old[:2 * volume._PAGE] + image[2 * volume._PAGE:])

    def test_inconsistent_generation_and_noncanonical_data(self):
        for generation, payload in ((1, b'{"x":1,"x":2}'), (1, b'[]'), (1, b'{} '),
                                    (1, b'{}'), (3, b'{"x":1}')):
            slots = [volume._slot(0, b"{}"), volume._slot(generation, payload)]
            self.rejected(volume._HEADER + volume._manifest(1, slots) + b"".join(slots))

    def test_empty_state_cannot_reset_history(self):
        with volume.Store(self.path) as store:
            for obj in ({}, {"task": "uncertain"}):
                if obj:
                    store.save(obj)
                before = self.path.read_bytes()
                with self.assertRaises(ValueError):
                    store.save({})
                self.assertEqual(self.path.read_bytes(), before)
                self.assertEqual(store.load(), obj)
        slots = [volume._slot(2, b'{"x":2}'), volume._slot(1, b'{}')]
        self.rejected(volume._HEADER + volume._manifest(2, slots) + b"".join(slots))

    def test_short_write_poisons_handle(self):
        write = os.pwrite

        def torn(fd, data, offset):
            if offset != volume._PAGE:
                data = data[:32]
            return write(fd, data, offset)

        with volume.Store(self.path) as store:
            with patch.object(os, "pwrite", torn), self.assertRaises(OSError):
                store.save({"task": "uncertain"})
            with self.assertRaises(ValueError):
                store.load()
        self.rejected(self.path.read_bytes())

    def test_process_loss_before_and_after_publication(self):
        # Exit without context cleanup. This is not a physical power-cut test.
        # 进程直接退出，不执行清理。此项不等同于实机掉电测试。
        script = """
import os, sys
from distribution.unified.agent_store import Store
def cut(stage):
    if stage == sys.argv[2]:
        os._exit(73)
with Store(sys.argv[1], cut) as store:
    store.save({"task": "uncertain"})
"""
        with volume.Store(self.path) as store:
            store.save({"task": "approved"})
        approved = self.path.read_bytes()
        for stage in ("prepared", "committed"):
            self.path.write_bytes(approved)
            result = subprocess.run([sys.executable, "-B", "-c", script, str(self.path), stage],
                                    cwd=Path(__file__).resolve().parents[2], timeout=20)
            self.assertEqual(result.returncode, 73)
            if stage == "prepared":
                self.rejected(self.path.read_bytes())
            else:
                with volume.Store(self.path) as store:
                    self.assertEqual(store.load(), {"task": "uncertain"})
