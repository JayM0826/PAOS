"""Offline launcher checks. / 启动器离线检查。"""
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    import native_vm as native
finally:
    sys.path.pop(0)


class NativeBoot(unittest.TestCase):
    def setUp(self):
        self.base = Path(self.enterContext(tempfile.TemporaryDirectory()))
        (self.base / "OVMF_VARS_4M.fd").write_bytes(b"vars")
        self.scratch = self.base / "boot"
        self.scratch.mkdir()

    def test_system_shutdown_after_seat(self):
        log = self.scratch / "guest.log"
        for tail in (b"", b"PAOS EXIT native 1", b"PAOS EXIT native 0\nerror"):
            log.write_bytes(b"PAOS450 EXIT history=1\n" + tail)
            with self.assertRaises(ValueError):
                native.clean_exit(self.scratch)
        log.write_bytes(b"PAOS EXIT native 0\r\n")
        native.clean_exit(self.scratch)

    def test_no_network_or_port(self):
        for check in (False, True):
            args = native.machine(self.base, self.base, self.scratch, False, check)
            self.assertEqual(args[args.index("-nic") + 1], "none")
            self.assertNotIn("-smbios", args)
            self.assertNotIn("-chardev", args)
            self.assertNotIn("virtio", " ".join(args))
            self.assertNotIn("-netdev", args)
            self.assertIn("usb-kbd,bus=xhci.0", args)
            self.assertEqual("-qmp" in args, check)
            self.assertTrue(any("readonly=on" in a and "boot.img" in a for a in args))
            self.assertTrue(any(a.startswith("usb-storage") for a in args))
            if check:
                self.assertEqual(args[args.index("-qmp")+1], "unix:check.sock,server=on,wait=off")
        self.assertFalse((self.base / "native.img").exists())

    def test_existing_volume(self):
        disk = self.base / "native.img"
        disk.touch()
        with disk.open("r+b") as f:
            f.truncate(native.live._DISK_SIZE)
        args = native.machine(self.base, self.base, self.scratch, True, True)
        self.assertIn("serial=PAOS-DP450", " ".join(args))
        self.assertEqual(args[args.index("-nic") + 1], "none")
        self.assertNotIn("-chardev", args)
        self.assertIn("file=../native.img", " ".join(args))
        disk.write_bytes(b"unexpected")
        with self.assertRaises(ValueError):
            native.machine(self.base, self.base, self.scratch, True, False)
        self.assertEqual(disk.read_bytes(), b"unexpected")

    def test_reject_bad_frame(self):
        frame = self.base / "test.ppm"
        for raw in (b"", b"P6\n640 400\n255\nxyz", b"P6\n640 400\n255\n" + b"\0"*768000):
            frame.write_bytes(raw)
            with self.assertRaises(ValueError):
                native.frame(frame)
