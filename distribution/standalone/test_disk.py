"""Ordinary fixtures only, never open host block devices. / 仅普通样本，不打开宿主磁盘。"""
from hashlib import sha256
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory, TemporaryFile
import unittest
from unittest.mock import Mock, patch

from . import disk, guest, panel

HERE = Path(__file__).parent


class LocalDisk(unittest.TestCase):
    def volume(self):
        stream = self.enterContext(TemporaryFile())
        stream.write(disk.seed())
        stream.flush()
        return stream.fileno()

    def test_canonical(self):
        raw = disk.seed()
        self.assertEqual(len(raw), 1048576)
        self.assertEqual(disk.decode(raw), {})
        full = {str(i): "a"*90 for i in range(8)}
        self.assertEqual(disk.decode(disk.encode(full)), full)
        for bad in (bytes(len(raw)), raw[:-1], raw+b"!", b"X"+raw[1:], raw[:-1]+b"!",
                    raw[:4096]+bytes(4096)+raw[8192:]):
            self.assertRaises(disk.DiskError, disk.decode, bad)
        for bad in (None, {1: "x"}, {"": "x"}, {"../": "x"}, {"a": "x"*91},
                    {"a": "x\n"}, {"name": True}, {**full, "z": ""}):
            self.assertRaises(disk.DiskError, disk.encode, bad)

    def test_legacy_layout_and_strict_import(self):
        data = b'{"demo":"q"}'
        legacy = (b"PAOS-LOCAL-141\n".ljust(4096, b"\0") + sha256(data).digest() + data).ljust(1 << 20, b"\0")
        root = {"demo": "q"}
        self.assertEqual(disk.encode(root), legacy)
        self.assertEqual(disk.encode(root, work={}), legacy)
        self.assertEqual(disk.decode_folders(legacy), {"root": root, "work": {}})
        raw = disk.encode(root, work=root)
        self.assertEqual(raw[:8192], legacy[:8192])
        self.assertEqual(raw[8192:8224], sha256(b"work\0" + data).digest())
        self.assertEqual(disk.decode_folders(raw), {"root": root, "work": root})
        self.assertRaises(disk.DiskError, disk.decode, raw)
        for bad in (raw[:8192]+raw[4096:8192]+raw[12288:],
                    raw[:4096]+raw[8192:12288]+raw[8192:],
                    raw[:8224]+b"!"+raw[8225:], raw[:-1]+b"!"):
            self.assertRaises(disk.DiskError, disk.decode_folders, bad)

    def test_isolation_and_cold_reopen(self):
        fd = self.volume()
        root = disk._Store(fd)
        for name in ("", "root", "Work", "work/", "../work", None, 1):
            self.assertRaises(disk.DiskError, root.folder, name)
        work = root.folder("work")
        with patch.object(os, "pwrite", wraps=os.pwrite) as write:
            work.save("demo", "hello 42")
            before = os.pread(fd, disk.SIZE, 0)
            root.save("demo", "q")
            after = os.pread(fd, disk.SIZE, 0)
            self.assertEqual(before[8192:], after[8192:])
            work.rename("demo", "other")
            self.assertEqual(os.pread(fd, 8192, 0), after[:8192])
            self.assertEqual([(len(c.args[1]), c.args[2]) for c in write.call_args_list],
                             [(4096, 8192), (4096, 4096), (4096, 8192)])
        with patch.object(os, "pwrite", side_effect=AssertionError):
            reopened = disk._Store(fd)
            self.assertEqual(reopened.load(), {"demo": "q"})
            self.assertEqual(reopened.folder("work").load(), {"other": "hello 42"})
        reopened.folder("work").remove("other")
        self.assertEqual(os.pread(fd, disk.SIZE, 0), disk.encode({"demo": "q"}))

    def test_each_directory_has_eight_slots(self):
        fd = self.volume()
        root = disk._Store(fd)
        work = root.folder("work")
        for folder, text in ((root, "a"*90), (work, "b"*90)):
            for i in range(8):
                folder.save(str(i), text)
            with patch.object(os, "pwrite", side_effect=AssertionError):
                self.assertRaises(disk.DiskError, folder.save, "8", "")
                self.assertRaises(disk.DiskError, folder.save, "0", text+"x")
        self.assertEqual(root.load(), {str(i): "a"*90 for i in range(8)})
        self.assertEqual(work.load(), {str(i): "b"*90 for i in range(8)})

    def test_stats_and_switch_recheck_the_disk(self):
        for key in ("s", "w"):
            fd = self.volume()
            root = disk._Store(fd)
            root.save("a", "old")
            editor = disk.documents.Documents(root)
            if key == "w":
                os.pwrite(fd, disk.encode({"a": "new"}), 0)
                editor.handle(key)
            else:
                with patch.object(os, "pread", side_effect=PermissionError()):
                    editor.handle(key)
            self.assertEqual(editor.snapshot()["mode"], "error")
            self.assertRaises(disk.DiskError, root.load)
            self.assertRaises(disk.DiskError, root.folder("work").load)

    def test_uncertain_and_stale_writes_block_both_directories(self):
        fd = self.volume()
        root, stale = disk._Store(fd), disk._Store(fd)
        work = root.folder("work")
        work.save("a", "text")
        with patch.object(os, "pwrite", side_effect=AssertionError):
            self.assertRaises(disk.DiskError, stale.save, "b", "x")
        with patch.object(os, "pwrite", return_value=10):
            self.assertRaises(disk.DiskError, work.remove, "a")
        with patch.object(os, "pwrite", side_effect=AssertionError):
            for folder in (root, work, stale.folder("work")):
                self.assertRaises(disk.DiskError, folder.load)
                self.assertRaises(disk.DiskError, folder.save, "a", "x")

    def test_cold_reopen_does_not_write_or_sample(self):
        fd = self.volume()
        for keys in (["f8", "n", *"demo", "f6", "q", "f6"], ["f8", "o"]):
            session, keyboard, show = Mock(), Mock(), Mock()
            keyboard.read.side_effect = [*keys, "esc", "esc", "q"]
            with (patch.object(guest, "Path") as path, patch.object(guest, "event") as emit,
                  patch.object(guest, "memory", return_value=(4, 1)),
                  patch.object(os, "pwrite", wraps=os.pwrite) as write):
                path.return_value.is_file.return_value = True
                guest.console(session, show, keyboard, desk=guest._workspace(disk._Store(fd)))
            session.measure.assert_not_called()
            self.assertEqual(os.pread(fd, disk.SIZE, 0), disk.encode({"demo": "q"}))
            self.assertEqual(write.call_count, 0 if keys[-1] == "o" else 2)
            for item in show.call_args_list:
                self.assertTrue(item.args[0]["local_disk"])
                if item.kwargs:
                    self.assertTrue(item.kwargs["desk"]["local_disk"])
            self.assertNotIn("demo", repr(emit.call_args_list))
        doc = show.call_args_list[2].kwargs["desk"]["documents"]
        self.assertEqual((doc["names"], doc["text"]), (["demo"], "q"))

    def test_rename_remove_and_stale_writer(self):
        fd = self.volume()
        stale, files = disk._Store(fd), disk._Store(fd)
        files.save("a", "text")
        with patch.object(os, "pwrite") as write:
            self.assertRaises(disk.DiskError, stale.save, "b", "x")
            write.assert_not_called()
        files.rename("a", "b")
        self.assertEqual(disk._Store(fd).load(), {"b": "text"})
        files.remove("b")
        self.assertEqual(disk._Store(fd).load(), {})

    def test_no_retry_after_uncertain_write(self):
        for fault in (patch.object(os, "pwrite", return_value=1),
                      patch.object(os, "pwrite", return_value=4096),
                      patch.object(os, "fsync", side_effect=OSError())):
            files = disk._Store(self.volume())
            with fault:
                self.assertRaises(disk.DiskError, files.save, "a", "x")
            with patch.object(os, "pwrite") as write:
                self.assertRaises(disk.DiskError, files.save, "a", "x")
                write.assert_not_called()

    def test_disk_close_failure_cannot_report_normal_poweroff(self):
        path = Path(self.enterContext(TemporaryDirectory())) / "fixture"
        path.write_bytes(disk.seed())
        close = os.close

        def delayed_error(fd):
            close(fd)
            raise OSError("late write failure")

        with (patch.dict(os.environ, PAOS_LOCAL_DISK="1", PAOS_KEYBOARD="1"),
              patch.object(os, "geteuid", return_value=1101),
              patch.object(disk, "_admit", return_value=(path, path.stat())),
              patch.object(os, "close", side_effect=delayed_error) as closer,
              patch.object(guest, "Client") as client, patch.object(guest, "_workspace"),
              patch.object(guest, "console"), patch.object(panel, "Keyboard"),
              patch.object(guest, "event") as emit):
            client.return_value.__enter__.return_value.call.return_value = {}
            with self.assertRaisesRegex(disk.DiskError, "close failed"):
                guest.run()
            closer.assert_called_once()
            emit.assert_not_called()

    def test_no_fallback_or_host_path(self):
        with patch.dict(os.environ, {}, clear=True), patch.object(os, "open") as opened:
            with self.assertRaises(disk.DiskError), disk.volume():
                self.fail()
            opened.assert_not_called()

    @unittest.skipUnless(Path("/bin/busybox").is_file(), "Linux BusyBox")
    def test_pid1_routes_only_one_offline_qemu_disk(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        init = (HERE.parent / "unified/init.sh").read_text()
        source = init[init.index("select_mode()"):init.index("check_volume()")]
        source = source.replace("/sys/", "./sys/").replace("/busybox ", "/bin/busybox ")
        script = ('set -eu\nrole=desktop\ndurable=no\nfail() { echo "$1"; exit 0; }\n'
                  + source + '\nselect_mode\necho "$durable"')
        vendor = root / "sys/class/dmi/id/sys_vendor"
        vendor.parent.mkdir(parents=True)
        vendor.write_text("QEMU\n")

        def run():
            return subprocess.run(["/bin/busybox", "sh", "-c", script], cwd=root, check=True,
                                  capture_output=True, timeout=3, text=True).stdout.strip()

        self.assertEqual(run(), "no")
        bus = root / "sys/bus/virtio/devices"
        (bus / "virtio0").mkdir(parents=True)
        (bus / "virtio0/device").write_text("0x0002\n")
        self.assertEqual(run(), "local")
        vendor.write_text("other\n")
        self.assertEqual(run(), "virtual-machine")
        (bus / "virtio1").mkdir()
        (bus / "virtio1/device").write_text("0x0001\n")
        self.assertEqual(run(), "yes")
        (bus / "virtio1/device").write_text("0x0002\n")
        self.assertEqual(run(), "disk-count")

    @unittest.skipUnless(Path("/bin/busybox").is_file(), "Linux BusyBox")
    def test_pid1_rejects_disk_before_grant(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        init = (HERE / "init.sh").read_text()
        source = init[init.index("local_volume()"):init.index("eligible()")]
        for path in ("standalone-init", "role", "sys/", "dev/", "drivers/"):
            source = source.replace("/"+path, "./"+path)
        source = (source.replace("[ -b ", "[ -f ").replace("/busybox insmod", ":")
                  .replace("/busybox chmod", ":").replace("/busybox chown", "echo grant")
                  .replace("/busybox ", "/bin/busybox "))
        script = ('set -eu\ncore_lab=no\nfail() { echo "$1"; exit 0; }\n' + source + '\nlocal_volume')
        fields = {"role": "desktop", "standalone-init": "", "sys/class/dmi/id/sys_vendor": "QEMU",
                  "sys/block/vda/device/device": "0x0002", "sys/block/vda/serial": disk.SERIAL,
                  "sys/block/vda/size": "2048", "sys/block/vda/ro": "0"}
        for path, value in fields.items():
            (root / path).parent.mkdir(parents=True, exist_ok=True)
            (root / path).write_text(value+"\n")
        (root / "dev").mkdir()
        (root / "dev/vda").write_bytes(disk.seed())

        def run():
            return subprocess.run(["/bin/busybox", "sh", "-c", script], cwd=root, check=True,
                                  capture_output=True, timeout=3, text=True).stdout.strip()

        self.assertTrue(run().startswith("grant "))
        for path in (*fields, "dev/vda"):
            if path == "standalone-init":
                continue
            saved = (root / path).read_bytes()
            (root / path).write_bytes(b"wrong")
            self.assertIn(run(), ("virtual-machine", "local-identity", "local-marker"))
            (root / path).write_bytes(saved)
        tag = root / "sys/class/dmi/id/product_serial"
        tag.write_text("PAOS-RECOVERY-seed")
        self.assertEqual(run(), "local-identity")
        (root / "sys/block/vda/serial").write_text("paos-recover-240")
        self.assertEqual(run(), "local-marker")
        (root / "dev/vda").write_bytes(b"PAOS-JOURNAL-V1\n")
        self.assertTrue(run().startswith("grant "))
        tag.write_text("PAOS-RECOVERY-invalid")
        self.assertEqual(run(), "local-identity")
        tag.unlink()
        self.assertEqual(run(), "local-identity")
        (root / "sys/block/vda/serial").write_text(disk.SERIAL)
        (root / "dev/vda").write_bytes(disk.seed())
        serial = root / "sys/block/vda/serial"
        serial.write_text("paos-home")
        self.assertEqual(run(), "local-marker")
        (root / "dev/vda").write_bytes(b"PAOS-JOURNAL-V1\n")
        self.assertTrue(run().startswith("grant "))
        serial.write_text(disk.SERIAL)
        (root / "dev/vda").write_bytes(disk.seed())
        (root / "sys/block/vdb").mkdir()
        self.assertEqual(run(), "local-identity")
