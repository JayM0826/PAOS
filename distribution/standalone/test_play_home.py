"""Interactive command and disk boundaries without launching QEMU. / 不启动仿真机的交互参数和磁盘边界测试。"""
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from distribution.constellation.machines import Failure
from distribution.unified import journal, recovery_guest, task_store
from . import play_home as play


class Command(unittest.TestCase):
    def test_graphical_no_automation(self):
        args = play.command(21, 22, 23)
        self.assertEqual(args[args.index("-display")+1], "gtk")
        self.assertEqual(args[args.index("-serial")+1], "null")
        self.assertEqual(args[args.index("-nic")+1], "none")
        self.assertEqual(args[args.index("-monitor")+1], "none")
        self.assertIn("if=pflash,unit=1,format=raw,file=/proc/self/fd/23", args)
        self.assertIn("if=none,id=usb,format=raw,readonly=on,file=/proc/self/fd/21", args)
        self.assertIn("if=none,id=local,format=raw,file=/proc/self/fd/22", args)
        self.assertFalse(set(args) & {"-qmp", "-no-shutdown", "-netdev", "-kernel", "-smbios", "-fw_cfg"})

    def test_remote_display_refused(self):
        with patch.dict(os.environ, {"DISPLAY": "host:10"}, clear=True):
            self.assertRaises(Failure, play._display)


@unittest.skipUnless(sys.platform == "linux" and os.geteuid() != 0, "ordinary Linux user")
class Session(unittest.TestCase):
    def setUp(self):
        self.parent = Path(self.enterContext(TemporaryDirectory()))
        self.image = self.parent / "usb"
        self.session = self.parent / "session"
        self.home = self.session / "home.img"
        self.sha = "a"*64
        self.enterContext(patch.dict(os.environ, {"DISPLAY": ":0", "SECRET_SENTINEL": "private"}))
        self.enterContext(patch.object(play.boot, "VARS", self.parent / "vars"))
        play.boot.VARS.write_bytes(b"ovmf")
        self.spawn = self.enterContext(patch.object(play.subprocess, "run"))

    def launch(self, *, fresh=False):
        with patch.object(play.shared_vm, "_image", return_value=91):
            play.run(self.image, self.session, self.sha, fresh=fresh)

    def save(self):
        with self.home.open("r+b") as stream:
            pages = task_store.Pages(stream.fileno(), recovery_guest._METER, recovery_guest._PIN, self.fail)
            pages.commit("root", {"demo": "count files"})

    def test_roundtrip_and_conflicting_writer(self):
        def inspect(args, **options):
            usb, disk, variables = options["pass_fds"]
            self.assertEqual(usb, 91)
            self.assertEqual(args, play.command(usb, disk, variables))
            self.assertEqual(os.pread(variables, 4, 0), b"ovmf")
            self.assertNotIn("SECRET_SENTINEL", options["env"])
            self.assertEqual(options["stderr"], subprocess.DEVNULL)
            with self.home.open("r+b") as stream:
                self.assertRaises(BlockingIOError, journal.read, stream.fileno())
            self.assertRaises(BlockingIOError, self.launch)

        self.spawn.side_effect = inspect
        self.launch(fresh=True)
        self.assertEqual(self.home.read_bytes(), journal.blank())
        self.assertEqual(self.home.stat().st_mode & 0o777, 0o600)
        self.assertEqual(self.session.stat().st_mode & 0o777, 0o700)
        self.assertRaises(FileExistsError, self.launch, fresh=True)
        self.save()
        self.launch()
        self.assertEqual(self.spawn.call_count, 2)
        self.sha = "b"*64
        self.assertRaises(Failure, self.launch)
        self.assertEqual(self.spawn.call_count, 2)

    def test_blank_corrupt_or_foreign_journal(self):
        self.launch(fresh=True)
        self.assertRaises(ValueError, self.launch)
        with self.home.open("r+b") as stream:
            journal.commit(stream.fileno(), 0, b'{"profile":"other"}')
        self.assertRaises(ValueError, self.launch)
        self.home.write_bytes(bytes(journal.SIZE))
        self.assertRaises(ValueError, self.launch)
        self.spawn.assert_called_once()

    def test_no_writes_to_unrelated_files(self):
        self.assertRaises(FileNotFoundError, self.launch)
        self.launch(fresh=True)
        self.save()
        self.home.chmod(0o644)
        self.assertRaises(Failure, self.launch)
        self.home.chmod(0o600)
        self.session.chmod(0o755)
        self.assertRaises(Failure, self.launch)
        self.session.chmod(0o700)
        other = self.parent / "other"
        other.hardlink_to(self.home)
        self.assertRaises(Failure, self.launch)
        self.home.unlink()
        self.home.symlink_to(other)
        self.assertRaises(Failure, self.launch)
        self.home.unlink()
        os.mkfifo(self.home)
        self.assertRaises(Failure, self.launch)
        self.spawn.assert_called_once()

    def test_real_preflight_before_creation(self):
        self.image.write_bytes(b"not a USB image")
        for image in (self.image, Path("/dev/null"), Path("relative.img")):
            with self.assertRaises(Failure):
                play.run(image, self.session, self.sha, fresh=True)
            self.assertFalse(self.session.exists())
        self.spawn.assert_not_called()
