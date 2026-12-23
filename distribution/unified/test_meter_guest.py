"""Disposable Linux files only. / 仅用 Linux 临时文件，不访问设备。"""
from hashlib import sha256
import os
from pathlib import Path
import stat
import subprocess
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from . import meter_guest as guest


_RAW = guest.recovery_guest._METER
_PIN = guest.recovery_guest._PIN
_RECEIPT = dict(task="app.1", id="org.demo.meter", view="available_mib", value=1536)


@unittest.skipUnless(sys.platform == "linux", "Linux guest / Linux 来宾")
class MeterGuest(unittest.TestCase):
    def setUp(self):
        self.state = Path(self.enterContext(TemporaryDirectory()))
        self.disk = self.state / "volume"
        self.disk.write_bytes(guest.journal.blank())
        self.inputs(_RAW, _PIN)
        self.enterContext(patch.object(guest.core_guest, "_STATE", self.state))
        self.enterContext(patch.object(guest, "_DISK", self.disk))
        self.enterContext(patch.object(guest, "_identity"))
        self.admit = self.enterContext(patch.object(guest, "_admit", side_effect=self.disk.stat))
        self.runtime = self.enterContext(patch.object(guest.app_runtime, "run", return_value=_RECEIPT))

    def inputs(self, raw, pin):
        for name, data in (("app", raw), ("pin", pin.encode())):
            path = self.state / name
            path.unlink(missing_ok=True)
            path.write_bytes(data)
            path.chmod(0o400)

    def test_run_once(self):
        def run(raw, pin, *, lease_fd):
            self.assertEqual((raw, pin), (_RAW, _PIN))
            root = self.state / "meter-registry"
            self.assertTrue(os.path.samestat(os.fstat(lease_fd), root.stat()))
            self.assertRaises(BlockingIOError, guest.app_registry.load, root, pin)
            return _RECEIPT

        self.runtime.side_effect = run
        with patch.object(os, "open", wraps=os.open) as opened, guest.open_meter() as meter:
            opened.assert_any_call(self.disk, os.O_RDWR | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC)
            for key in "igr":
                self.assertTrue(meter.handle(key))
            self.assertEqual(meter.snapshot()["result"], 1536)
        self.assertFalse((self.state / "meter-registry").exists())
        with guest.open_meter() as restored:
            self.assertEqual(restored.snapshot()["status"], "done")
            self.assertFalse(restored.handle("r"))
        self.runtime.assert_called_once()

    def test_wrong_input_precedes_disk(self):
        other = _RAW.replace(b"available_mib", b"total_mib")
        for raw, pin in ((other, sha256(other).hexdigest()), (_RAW, "0"*64), (_RAW, _PIN+"\n")):
            self.inputs(raw, pin)
            with self.assertRaises(ValueError), guest.open_meter():
                self.fail()
        self.admit.assert_not_called()

    def test_wrong_disk_closes(self):
        for data in (bytes(guest.journal.SIZE), guest.journal.blank()[:-1]):
            self.disk.write_bytes(data)
            with patch.object(os, "close", wraps=os.close) as closed:
                with self.assertRaises(ValueError), guest.open_meter():
                    self.fail()
                closed.assert_called_once()
        self.runtime.assert_not_called()

    def test_receipt_and_cleanup(self):
        for change in (dict(value=True), dict(value=-1), dict(value=1537), dict(extra=1),
                       dict(task="app.2"), dict(id="other"), dict(view="total_mib")):
            self.runtime.return_value = dict(_RECEIPT, **change)
            self.assertRaises(ValueError, guest._run, _RAW, _PIN)
            self.assertFalse((self.state / "meter-registry").exists())
        self.runtime.side_effect = RuntimeError
        self.assertRaises(RuntimeError, guest._run, _RAW, _PIN)
        self.assertFalse((self.state / "meter-registry").exists())

    def test_cleanup_failure_latches(self):
        with guest.open_meter() as meter, patch.object(guest.app_registry, "uninstall", side_effect=OSError):
            for key in "ig":
                self.assertTrue(meter.handle(key))
            self.assertFalse(meter.handle("r"))
        with guest.open_meter() as restored:
            self.assertEqual(restored.snapshot()["status"], "uncertain")
            self.assertFalse(restored.handle("r"))
        self.runtime.assert_called_once()


@unittest.skipUnless(sys.platform == "linux", "Linux sysfs / Linux 设备属性")
class Admission(unittest.TestCase):
    def test_profile(self):
        info = SimpleNamespace(st_mode=stat.S_IFDIR | 0o700, st_uid=1101)
        with (patch.dict(os.environ, {"PAOS_METER": "1"}, clear=True),
              patch.object(os, "geteuid", return_value=1101), patch.object(os, "getegid", return_value=1101),
              patch.object(Path, "lstat", return_value=info)):
            guest._identity()
            for name in ("PAOS_METER", "PAOS_LOCAL_DISK", "PAOS_RECOVERY"):
                with patch.dict(os.environ, {name: "other"}):
                    self.assertRaises(ValueError, guest._identity)
            info.st_mode |= 0o004
            self.assertRaises(ValueError, guest._identity)

    def test_disk(self):
        info = SimpleNamespace(st_mode=stat.S_IFBLK | 0o600, st_uid=1101, st_gid=1101,
                               st_rdev=os.makedev(254, 0))
        block = guest._BLOCK
        data = {Path("/role"): b"desktop\n", Path("/sys/class/dmi/id/sys_vendor"): b"QEMU\n",
                block/"serial": b"paos-meter-245", block/"size": b"2048\n", block/"ro": b"0\n",
                block/"device/device": b"0x0002\n", block/"dev": b"254:0\n"}
        with (patch.object(Path, "read_bytes", lambda path: data[path]), patch.object(Path, "lstat", return_value=info),
              patch.object(Path, "is_file", return_value=True), patch.object(Path, "glob", return_value=[block])):
            self.assertIs(guest._admit(), info)
            for key in data:
                with patch.dict(data, {key: b"wrong"}):
                    self.assertRaises(ValueError, guest._admit)
            with patch.object(Path, "glob", return_value=[block, block.parent/"vdb"]):
                self.assertRaises(ValueError, guest._admit)
            info.st_mode = stat.S_IFREG | 0o600
            self.assertRaises(ValueError, guest._admit)

    @unittest.skipUnless(Path("/bin/busybox").is_file(), "Linux BusyBox")
    def test_pid1_meter(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        init = (Path(__file__).resolve().parents[1] / "standalone/init.sh").read_text()
        gate = init[init.index("core_lab=no"):init.index("while read -r module")]
        source = init[init.index("local_volume()"):init.index("eligible()")] + gate
        for path in ("standalone-init", "role", "sys/", "dev/", "drivers/"):
            source = source.replace("/"+path, "./"+path)
        source = (source.replace("[ -b ", "[ -f ").replace("/busybox insmod", ":")
                  .replace("/busybox chmod", ":").replace("/busybox chown", ":")
                  .replace("/busybox ", "/bin/busybox "))
        script = ('set -eu\nfail() { echo "$1"; exit 0; }\nlocal_disk=$1\n'
                  + init[init.index("unset PAOS_LOCAL_DISK"):init.index("local_disk=no")]
                  + source + '\nlocal_volume\necho "$core_lab $PAOS_METER ${PAOS_LOCAL_DISK-unset}"')
        fields = {"role": "desktop", "standalone-init": "", "sys/class/dmi/id/sys_vendor": "QEMU",
                  "sys/class/dmi/id/product_serial": "PAOS-METER-245", "sys/block/vda/device/device": "0x0002",
                  "sys/block/vda/serial": "paos-meter-245", "sys/block/vda/size": "2048", "sys/block/vda/ro": "0",
                  "dev/vda": "PAOS-JOURNAL-V1"}
        for path, value in fields.items():
            (root / path).parent.mkdir(parents=True, exist_ok=True)
            (root / path).write_text(value+"\n")

        def run(local):
            return subprocess.run(["/bin/busybox", "sh", "-c", script, "sh", local], cwd=root, check=True,
                                  env={"PAOS_LOCAL_DISK": "1"}, capture_output=True, timeout=3, text=True).stdout.strip()

        self.assertEqual(run("yes"), "yes 1 unset")
        self.assertEqual(run("no"), "local-identity")
        (root / "sys/block/vda/serial").write_text("paos-recover-240")
        self.assertEqual(run("yes"), "local-identity")
