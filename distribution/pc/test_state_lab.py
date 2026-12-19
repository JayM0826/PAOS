"""No emulator, mounting or formatting. / 离线核对状态实验边界和反例。"""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

if __package__:
    from . import state_lab as lab
else:
    import state_lab as lab


class Lab(unittest.TestCase):
    def test_topology_is_fixed(self):
        for phase in (1, 2):
            args = lab.command("kernel", "initrd", phase)
            self.assertEqual(args.count("-drive"), 1)
            self.assertEqual(args[args.index("-drive")+1],
                             "if=none,id=state,format=raw,cache=writethrough,file=state.fat")
            self.assertIn("usb-storage,bus=xhci.0,drive=state,removable=on,serial=PAOS-STATE-FIXTURE", args)
            for flag, value in (("-accel", "tcg"), ("-machine", "q35"), ("-nic", "none"),
                                ("-kernel", "kernel"), ("-initrd", "initrd")):
                self.assertEqual(args[args.index(flag)+1], value)
            self.assertIn("-nodefaults", args)
            self.assertIn("-no-user-config", args)
            self.assertIn(f"paos_lab={phase}", args[-1].split())
            self.assertIn("rdinit=/lab-init", args[-1].split())
        for invalid in (True, 0, 3, "1"):
            with self.assertRaises(RuntimeError):
                lab.command("kernel", "initrd", invalid)

    def test_only_exact_result_and_clean_exit(self):
        for phase, marker in enumerate(lab.MARKERS, 1):
            ok = marker.encode() + b"\n"
            lab.verify_exit(ok, 0, phase)
            lab.verify_exit(ok[:-1] + b"\r\n", 0, phase)
            for bad in (b"", ok[:-1], ok + ok, b"\0" + ok, b"hidden\n" + ok,
                        ok.replace(b"1 1 1", b"1 1 2"), ok + b"private"):
                with self.assertRaises(RuntimeError):
                    lab.verify_exit(bad, 0, phase)
            for code in (False, 1, -9):
                with self.assertRaises(RuntimeError):
                    lab.verify_exit(ok, code, phase)
            with self.assertRaises(RuntimeError):
                lab.verify_exit(ok, 0, 3-phase)
        with self.assertRaisesRegex(RuntimeError, "failed at unmount"):
            lab.verify_exit(b"PAOS STATE FAILED unmount\n", 0, 2)
        with self.assertRaises(RuntimeError) as ex:
            lab.verify_exit(b"PAOS STATE FAILED sensitive\n", 0, 1)
        self.assertNotIn("sensitive", str(ex.exception))

    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.kernel = self.root / "kernel"
        self.archive = self.root / "lab-initrd"
        self.kernel.write_bytes(b"kernel")
        self.archive.write_bytes(b"lab")
        self.disk = self.root / "state.fat"

    def format_fixture(self, cmd, **kwargs):
        self.assertEqual(cmd, ["mkfs.fat", "-F", "32", "-n", "PAOSLAB", "state.fat"])
        self.assertEqual(kwargs["cwd"], self.root)
        self.assertTrue(kwargs["check"])
        self.assertEqual(self.disk.stat().st_size, 4096)
        with self.disk.open("r+b") as stream:
            stream.seek(71)
            stream.write(b"PAOSLAB    FAT32   ")
            stream.seek(510)
            stream.write(b"\x55\xaa")

    def simulate(self, action):
        with patch.object(lab, "DISK_BYTES", 4096), \
             patch.object(lab.subprocess, "run", side_effect=self.format_fixture), \
             patch.object(lab, "_boot", side_effect=action):
            return lab._exercise(self.root, self.kernel, self.archive)

    def test_second_boot_sees_first_write_but_never_exports_media(self):
        seen = []

        def write(tmp, kernel, initrd, phase):
            self.assertEqual((tmp, kernel, initrd), (self.root, self.kernel, self.archive))
            with self.disk.open("r+b") as stream:
                stream.seek(1024)
                seen.append(stream.read(1))
                stream.seek(1024)
                stream.write(bytes([phase]))

        result = self.simulate(write)
        self.assertEqual(seen, [b"\x00", b"\x01"])
        self.assertEqual(result["boots"], list(lab.MARKERS))
        self.assertEqual(result["exit_codes"], [0, 0])
        self.assertNotIn(str(self.root), str(result))
        self.assertEqual(lab.DISK_BYTES, 67108864)

    def test_reject_existing_disk_or_external_initrd(self):
        self.disk.write_bytes(b"keep")
        with self.assertRaises(FileExistsError):
            self.simulate(None)
        self.assertEqual(self.disk.read_bytes(), b"keep")
        with self.assertRaisesRegex(RuntimeError, "private initrd"):
            lab._exercise(self.root, self.kernel, self.root.parent / "other")

    def test_no_write_and_truncated_volume_are_denied(self):
        with self.assertRaisesRegex(RuntimeError, "persistent state"):
            self.simulate(lambda *_: None)
        self.disk.unlink()
        with self.assertRaisesRegex(RuntimeError, "volume replaced"):
            self.simulate(lambda *_: self.disk.write_bytes(b"cut"))
