"""Disposable synthetic work snapshots only. / 仅用一次性合成 work 快照。"""
from contextlib import redirect_stderr, redirect_stdout
from hashlib import sha256
from io import StringIO
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless
from unittest.mock import patch

from . import beta_probe, beta_recovery as recovery, disk


@skipUnless(sys.platform == "linux" and os.geteuid() != 0, "ordinary Linux account")
class Recovery(TestCase):
    def setUp(self):
        self.base = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.root = self.base / "probe"
        self.root.mkdir(mode=0o700)
        self.source = self.root / "local.img"
        self.target = self.base / "recovered.img"
        self.stage = self.base / ".recovered.img.pending"
        self.raw = disk.encode({}, work={"demo": "hello 42"})
        self.fixture(self.raw)

    def put(self, path, data):
        path.write_bytes(data)
        path.chmod(0o600)

    def fixture(self, raw):
        self.pin = sha256(raw).hexdigest()
        self.put(self.source, raw)
        boots = []
        for name, keys, frames in (("save", beta_probe.SAVE, 3), ("open", beta_probe.OPEN, 2)):
            folder = self.root / name
            folder.mkdir(mode=0o700, exist_ok=True)
            boot = dict(action=name, guest_poweroff=True, keys_sent=len(keys)+1,
                        frames_checked=frames, usb_read_bytes=4096, usb_write_bytes=0,
                        disk_read_bytes=8192, disk_write_bytes=8192 if name == "save" else 0,
                        disk_sha256=self.pin)
            boots.append(boot)
            self.put(folder / "io.json", recovery._canonical(boot))
            self.put(folder / "guest.log",
                     b"PAOS INIT standalone\nSTANDALONE READY 1450 1000 1 1\n"
                     + b"STANDALONE DESK documents\n" * (len(keys)-2)
                     + b"STANDALONE DESK home\nSTANDALONE DESK closed\n"
                       b"STANDALONE STOP\nPAOS EXIT standalone 0\n")
        self.report = dict(schema=beta_probe.SCHEMA, environment="qemu", sha256="a"*64,
                           initial_sha256=sha256(disk.seed()).hexdigest(), boots=boots,
                           physical_evidence="not_run", activation_allowed=False)
        self.put(self.root / "report.json", recovery._canonical(self.report))
        self.report_pin = sha256((self.root / "report.json").read_bytes()).hexdigest()

    def call(self, code=1, args=None):
        if args is None:
            args = [str(self.root), str(self.target), "--sha256", self.pin,
                    "--report-sha256", self.report_pin, "--approve-restore"]
        with redirect_stderr(StringIO()) as err, redirect_stdout(StringIO()) as out:
            self.assertEqual(recovery.main(args), code)
        self.assertNotIn(str(self.base), err.getvalue()+out.getvalue())
        self.assertNotIn("hello", err.getvalue()+out.getvalue())
        if code:
            self.assertEqual(out.getvalue(), "")
        else:
            return json.loads(out.getvalue())

    def test_verified_new_copy_only(self):
        stamp = self.source.stat()
        result = self.call(0)
        self.assertEqual(result, dict(result="restored", bytes=disk.SIZE, disk_sha256=self.pin,
                                      report_sha256=self.report_pin, physical_evidence="not_run", activation_allowed=False))
        self.assertEqual(self.source.stat().st_atime_ns, stamp.st_atime_ns)
        self.assertEqual(self.source.stat().st_ctime_ns, stamp.st_ctime_ns)
        self.assertFalse(self.source.samefile(self.target))
        self.assertFalse(self.stage.exists())
        self.assertEqual(self.target.stat().st_mode & 0o777, 0o600)
        self.call()
        self.assertEqual(self.target.read_bytes(), self.raw)
        self.assertEqual(self.source.read_bytes(), self.raw)

    def test_explicit_approval_and_exact_pin(self):
        for pin, flag in ((self.pin, ""), ("a"*64, "--approve-restore"),
                          (self.pin.upper(), "--approve-restore")):
            self.call(args=[str(self.root), str(self.target), "--sha256", pin,
                            "--report-sha256", self.report_pin, flag])
        self.assertRaises(RuntimeError, recovery.restore, self.root, self.target, self.pin,
                          self.report_pin, approve=1)
        self.assertFalse(self.target.exists())

    def test_even_pinned_wrong_or_torn_disks_fail(self):
        for raw in (disk.seed(), disk.encode({"demo": "hello 42"}),
                    disk.encode({}, work={"demo": "changed"}), self.raw[:-1], self.raw[:-1]+b"x"):
            self.fixture(raw)
            self.call()
        self.assertFalse(self.target.exists())

    def test_reject_locks_and_unsettled_evidence(self):
        import fcntl
        # POSIX record locks conflict across processes. / POSIX 记录锁需跨进程验证。
        lock = ("import fcntl, sys\n"
                "with open(sys.argv[1], 'r+b') as stream:\n"
                "    fcntl.lockf(stream, fcntl.LOCK_EX)\n"
                "    print('locked', flush=True)\n"
                "    sys.stdin.read(1)\n")
        with subprocess.Popen([sys.executable, "-IB", "-c", lock, str(self.source)],
                              stdin=subprocess.PIPE, stdout=subprocess.PIPE) as child:
            self.assertEqual(child.stdout.readline(), b"locked\n")
            self.call()
            child.communicate(b"x", timeout=5)
            self.assertEqual(child.returncode, 0)
        with self.source.open("rb") as stream:
            fcntl.flock(stream, fcntl.LOCK_EX)
            self.call()
        for name in ("failure.json", "pending", "next"):
            path = self.root / name
            path.touch()
            self.call()
            path.unlink()
        self.report["boots"][1]["disk_write_bytes"] = 1
        self.put(self.root / "report.json", recovery._canonical(self.report))
        self.report_pin = sha256((self.root / "report.json").read_bytes()).hexdigest()
        self.put(self.root / "open/io.json", recovery._canonical(self.report["boots"][1]))
        self.call()
        self.assertFalse(self.target.exists())

    def test_reject_incomplete_log_and_replaced_evidence(self):
        self.put(self.root / "open/guest.log", b"incomplete")
        self.call()
        self.fixture(self.raw)
        original = recovery._publish

        def change(*args):
            (self.root / "pending").touch()
            original(*args)

        with patch.object(recovery, "_publish", change):
            self.call()
        self.assertFalse(self.target.exists())

    def test_deny_link_fifo_and_nested_destination(self):
        self.call(args=[str(self.root), str(self.root / "inside.img"),
                        "--sha256", self.pin,
                    "--report-sha256", self.report_pin, "--approve-restore"])
        self.assertFalse((self.root / "inside.img").exists())
        other = self.base / "other"
        self.source.rename(other)
        self.source.symlink_to(other)
        self.call()
        self.source.unlink()
        os.mkfifo(self.source, 0o600)
        self.call()
        self.source.unlink()
        os.link(other, self.source)
        self.call()
        self.assertFalse(self.target.exists())
        self.assertEqual(other.read_bytes(), self.raw)

    def test_destination_conflicts(self):
        self.target.symlink_to(self.source)
        self.call()
        self.assertTrue(self.target.is_symlink())
        self.target.unlink()
        self.put(self.stage, b"unsettled")
        self.call()
        self.assertEqual(self.stage.read_bytes(), b"unsettled")
        self.assertFalse(self.target.exists())

    def test_failed_sync_quarantines_stage(self):
        with patch.object(os, "fsync", side_effect=OSError("storage unavailable")):
            self.call()
        self.assertTrue(self.stage.exists())
        self.call()
        self.assertFalse(self.target.exists())
        self.assertEqual(self.source.read_bytes(), self.raw)

    def test_readback_mismatch_blocks_publication(self):
        pread = os.pread

        def read(fd, size, offset):
            if self.stage.exists() and self.stage.stat().st_ino == os.fstat(fd).st_ino:
                return b"bad"
            return pread(fd, size, offset)

        with patch.object(os, "pread", read):
            self.call()
        self.assertFalse(self.target.exists())
        self.assertTrue(self.stage.exists())
        self.assertEqual(self.source.read_bytes(), self.raw)

    def test_competing_publication_never_replaced(self):
        move = recovery.userfs._move

        def race(*args):
            self.put(self.target, b"existing")
            move(*args)

        with patch.object(recovery.userfs, "_move", race):
            self.call()
        self.assertEqual(self.target.read_bytes(), b"existing")
        self.assertEqual(self.source.read_bytes(), self.raw)

    def test_unconfirmed_publication_preserved(self):
        sync = os.fsync

        def fail_directory_sync(fd):
            if self.target.exists():
                raise OSError("failed directory sync")
            sync(fd)

        with patch.object(os, "fsync", fail_directory_sync):
            self.call()
        self.assertEqual(self.target.read_bytes(), self.raw)
        self.call()
        self.assertEqual(self.source.read_bytes(), self.raw)

    def test_nested_pending_and_frame_link(self):
        pending = self.root / "save/pending"
        pending.touch()
        self.call()
        pending.unlink()
        (self.root / "save/000-ready.png").symlink_to(self.source)
        self.call()
        self.assertFalse(self.target.exists())

    def test_report_digest_is_mandatory(self):
        base = [str(self.root), str(self.target), "--sha256", self.pin]
        self.call(args=[*base, "--approve-restore"])
        for value in ("", "a"*64, self.report_pin.upper(), self.pin):
            self.call(args=[*base, "--report-sha256", value, "--approve-restore"])
        self.assertFalse(self.target.exists())

    def test_usb_digest_substitution_requires_new_approval(self):
        self.report["sha256"] = "b"*64
        self.put(self.root / "report.json", recovery._canonical(self.report))
        self.call()
        self.assertFalse(self.target.exists())
        self.assertFalse(self.stage.exists())

    def test_joint_counter_substitution_rejected_even_when_consistent(self):
        self.report["boots"][0]["usb_read_bytes"] += 512
        self.put(self.root / "report.json", recovery._canonical(self.report))
        self.put(self.root / "save/io.json", recovery._canonical(self.report["boots"][0]))
        self.call()
        self.assertFalse(self.target.exists())
        self.assertFalse(self.stage.exists())

    def test_reserved_output_ancestors_and_image_names(self):
        folder = self.base / "private"
        folder.mkdir(mode=0o700)
        self.target = folder / "snapshot.img"
        for name in (recovery.pc.build.IMAGE, ".incomplete", "next", "cutover.json",
                     "desktop.img", "edge.img"):
            with self.subTest(name=name):
                marker = self.base / name
                marker.symlink_to("missing")
                self.call()
                self.assertFalse(self.target.exists())
                self.assertEqual(list(folder.iterdir()), [])
                marker.unlink()
                if name.endswith(".img"):
                    self.call(args=[str(self.root), str(folder / name), "--sha256", self.pin,
                                    "--report-sha256", self.report_pin, "--approve-restore"])
                    self.assertFalse((folder / name).exists())
