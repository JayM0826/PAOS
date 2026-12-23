"""Synthetic disk handoff only. / 只测试合成磁盘交接。"""
from contextlib import redirect_stderr, redirect_stdout
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

from distribution.unified import package_app, userfs
from . import disk, import_document as imp


@unittest.skipUnless(sys.platform == "linux" and os.geteuid() != 0, "ordinary Linux user")
class ImportTests(unittest.TestCase):
    def setUp(self):
        self.base = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.root = self.base / "probe"
        self.root.mkdir(mode=0o700)
        self.dest = self.base / "files"
        self.pin = "a" * 64
        self.args = [str(self.root), str(self.dest), "--sha256", self.pin, "--approve-demo"]
        self.image = self.root / "local.img"
        self.report = self.root / "report.json"
        self.fixture(disk.encode({"demo": "q"}))

    def put(self, path, data):
        path.write_bytes(data)
        path.chmod(0o600)

    def fixture(self, data):
        self.put(self.image, data)
        boots = []
        for action, count in (("save", 9), ("open", 2)):
            folder = self.root / action
            folder.mkdir(mode=0o700, exist_ok=True)
            record = dict(action=action, guest_poweroff=True, disk_read_bytes=4096,
                          disk_write_bytes=4096 if action == "save" else 0, usb_read_bytes=8192,
                          usb_write_bytes=0, keys_sent=count+3, frames_checked=2,
                          disk_sha256=sha256(data).hexdigest())
            boots.append(record)
            self.put(folder / "io.json", imp._canonical(record))
            self.put(folder / "guest.log",
                     b"PAOS INIT standalone\nSTANDALONE READY 1450 1100 1 1\n"
                     + b"STANDALONE DESK documents\n" * count
                     + b"STANDALONE DESK home\nSTANDALONE DESK closed\n"
                       b"STANDALONE STOP\nPAOS EXIT standalone 0\n")
        report = dict(schema="paos.standalone.persistent.v1", environment="qemu", sha256=self.pin,
                      initial_sha256=sha256(disk.seed()).hexdigest(), boots=boots,
                      physical_evidence="not_run", activation_allowed=False)
        self.put(self.report, imp._canonical(report))

    def denied(self, args=None):
        with redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()) as err:
            self.assertEqual(imp.main(self.args if args is None else args), 1)
        self.assertEqual(out.getvalue(), "")
        self.assertEqual(err.getvalue(), "Import denied / 导入拒绝\n")
        self.assertFalse(self.dest.exists())

    def test_separate_app_grant(self):
        with redirect_stdout(io.StringIO()) as out:
            self.assertEqual(imp.main(self.args), 0)
        self.assertEqual(json.loads(out.getvalue()), dict(path="demo.txt", bytes=1, app_granted=False))
        fs = userfs.UserFS(self.dest)
        self.assertEqual(fs.list(), ["demo.txt"])
        self.assertEqual(fs.read("demo.txt"), b"q")
        package = Path(package_app.__file__).with_name("text_stats.json").read_bytes()
        session = package_app.Session(fs)
        expected = sha256(package).hexdigest()
        session.install(package, expected)
        with self.assertRaises(package_app.PackageError):
            session.grant("0" * 64, "demo.txt")
        ticket = session.grant(expected, "demo.txt")
        self.assertEqual(session.run(ticket), dict(characters=1, words=1, lines=1, digits=0))
        with self.assertRaises(package_app.PackageError):
            session.run(ticket)

    def test_no_overwrite_or_nested_output(self):
        self.denied(self.args[:1] + [str(self.root / "new")] + self.args[2:])
        self.assertFalse((self.root / "new").exists())
        self.dest.mkdir(mode=0o700)
        with self.assertRaises(userfs.UserFSError):
            imp.import_demo(self.root, self.dest, self.pin, approve=True)
        self.assertEqual(list(self.dest.iterdir()), [])

    def test_approval_and_pin(self):
        self.denied(self.args[:-1])
        self.denied(self.args + ["--approve-demo"])
        self.denied(self.args[:3] + ["b"*64, "--approve-demo"])

    def test_reject_noncanonical_and_inconsistent_reports(self):
        original = self.report.read_bytes()
        for key, value in (("guest_poweroff", 1), ("keys_sent", 4), ("frames_checked", 1),
                           ("usb_write_bytes", False), ("disk_write_bytes", 1),
                           ("disk_sha256", "a"*64), ("extra", True)):
            obj = json.loads(original)
            obj["boots"][1][key] = value
            self.put(self.report, imp._canonical(obj))
            self.denied()
        self.put(self.report, b'{"boots":[],' + original[1:])
        self.denied()

    def test_failed_session_or_partial_evidence(self):
        marker = self.root / "failure.json"
        marker.touch()
        self.denied()
        marker.unlink()
        (self.root / "save/io.json").write_bytes(b"{}")
        self.denied()
        self.fixture(self.image.read_bytes())
        (self.root / "open/guest.log").write_bytes(b"PAOS EXIT standalone 0\n")
        self.denied()

    def test_reject_bad_disk_even_with_matching_digest(self):
        for data in (disk.seed(), disk.encode({"demo": "x"}), disk.encode({"demo": "q", "x": ""}),
                     disk.seed()[:-1], disk.seed()[:-1] + b"x"):
            self.fixture(data)
            self.denied()

    def test_busy_and_linked_disk(self):
        import fcntl
        with self.image.open("rb") as stream:
            fcntl.flock(stream, fcntl.LOCK_EX)
            self.denied()
        other = self.base / "other"
        os.link(self.image, other)
        self.denied()
        self.image.unlink()
        self.image.symlink_to(other)
        self.denied()
