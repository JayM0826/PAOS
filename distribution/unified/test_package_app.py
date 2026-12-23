"""Application package boundaries. / 应用包边界。"""
from contextlib import redirect_stderr, redirect_stdout
from hashlib import sha256
from io import StringIO
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from . import package_app as app, userfs

EXAMPLE = Path(__file__).with_name("text_stats.json")
RAW = EXAMPLE.read_bytes()
DIGEST = sha256(RAW).hexdigest()
PATH = "docs/demo.txt"


class Packages(unittest.TestCase):
    def setUp(self):
        self.fs = Mock(spec=["read"])
        self.fs.read.return_value = "a b\n中 ２".encode()
        self.session = app.Session(self.fs)
        self.session.install(RAW, DIGEST)

    def test_strict_manifest(self):
        for raw in (None, bytearray(RAW), b"", b"[]", b"{}", b"\xff", RAW + b"{}",
                    b'{"version":1,' + RAW[1:], b"[" * app.MAX_PACKAGE,
                    RAW + b" " * app.MAX_PACKAGE):
            self.assertRaises(app.PackageError, app.preview, raw)
        for change in (dict(version=True), dict(version=1.0), dict(id="../local"), dict(id="a"*33),
                       dict(path=PATH), dict(script="x"), dict(capability="network"),
                       dict(metrics=[]), dict(metrics=["lines", "lines"]), dict(metrics=[{}]),
                       dict(metrics=["exec"]), dict(metrics="words")):
            raw = json.dumps(dict(json.loads(RAW), **change)).encode()
            self.assertRaises(app.PackageError, app.preview, raw)
        self.fs.read.assert_not_called()

    def test_exact_package_and_selected_computation(self):
        self.assertEqual(app.preview(RAW)["sha256"], DIGEST)
        self.session.uninstall()
        self.assertRaises(app.PackageError, self.session.install, RAW + b" ", DIGEST)
        changed = json.dumps(dict(json.loads(RAW), metrics=["words"])).encode()
        digest = sha256(changed).hexdigest()
        self.session.install(changed, digest)
        self.assertRaises(app.PackageError, self.session.grant, DIGEST, PATH)
        ticket = self.session.grant(digest, PATH)
        self.assertEqual(self.session.run(ticket), {"words": 4})
        self.fs.read.assert_called_once_with(PATH)

    def test_one_shot_and_cross_session(self):
        ticket = self.session.grant(DIGEST, PATH)
        other = app.Session(self.fs)
        other.install(RAW, DIGEST)
        self.assertRaises(app.PackageError, other.run, ticket)
        for forged in (None, object(), DIGEST, PATH):
            self.assertRaises(app.PackageError, self.session.run, forged)
        self.assertEqual(self.session.run(ticket), dict(characters=7, words=4, lines=2, digits=1))
        self.assertRaises(app.PackageError, self.session.run, ticket)
        self.fs.read.assert_called_once_with(PATH)

    def test_revocation_and_uninstall(self):
        first = self.session.grant(DIGEST, PATH)
        second = self.session.grant(DIGEST, "other")
        self.assertRaises(app.PackageError, self.session.run, first)
        self.session.revoke()
        self.assertRaises(app.PackageError, self.session.run, second)
        third = self.session.grant(DIGEST, PATH)
        self.session.uninstall()
        self.assertRaises(app.PackageError, self.session.grant, DIGEST, PATH)
        self.session.install(RAW, DIGEST)
        self.assertRaises(app.PackageError, self.session.run, third)
        self.fs.read.assert_not_called()

    def test_failures_consume_ticket(self):
        for path in ("../demo", "/tmp/x", "", "docs//demo"):
            self.assertRaises(userfs.UserFSError, self.session.grant, DIGEST, path)
        self.fs.read.assert_not_called()
        for raw in (b"\xff", b"z" * (userfs.MAX_FILE_BYTES + 1), None):
            self.fs.read.return_value = raw
            ticket = self.session.grant(DIGEST, PATH)
            self.assertRaises(app.PackageError, self.session.run, ticket)
            self.assertRaises(app.PackageError, self.session.run, ticket)
        self.fs.read.side_effect = userfs.UserFSError("denied")
        ticket = self.session.grant(DIGEST, PATH)
        self.assertRaises(userfs.UserFSError, self.session.run, ticket)
        self.assertRaises(app.PackageError, self.session.run, ticket)
        self.assertEqual(self.fs.read.call_count, 4)


@unittest.skipUnless(sys.platform == "linux" and os.geteuid() != 0, "unprivileged Linux")
class Command(unittest.TestCase):
    def invoke(self, args, expected):
        out, err = StringIO(), StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            self.assertEqual(app.main(args), expected)
        self.assertNotIn("private", out.getvalue() + err.getvalue())
        if expected:
            self.assertEqual(out.getvalue(), "")
            self.assertTrue(err.getvalue().startswith("DENIED"))
        else:
            self.assertEqual(err.getvalue(), "")
            return json.loads(out.getvalue())

    def test_cli_and_preserved_assets(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp) / "volume"
            package = Path(tmp) / "app.json"
            package.write_bytes(RAW)
            run = ["run", str(package), "--root", str(root), "--path", PATH, "--approve", DIGEST]
            with patch.object(userfs, "UserFS") as constructor:
                self.assertEqual(self.invoke(["preview", str(package)], 0)["sha256"], DIGEST)
                self.invoke(run[:-1] + ["0" * 64], 1)
                with redirect_stderr(StringIO()), self.assertRaises(SystemExit) as error:
                    app.main(run + ["--path", "another"])
                self.assertEqual(error.exception.code, 2)
                constructor.assert_not_called()
            fs = userfs.UserFS.create(root)
            fs.mkdir("docs")
            fs.write(PATH, b"private 42")
            output = self.invoke(run, 0)
            self.assertFalse(output["installed"])
            self.assertEqual(output["counts"], dict(characters=10, words=2, lines=1, digits=2))
            self.assertEqual(fs.read(PATH), b"private 42")
            package.write_bytes(RAW + b" ")
            self.invoke(run, 1)
            package.unlink()
            package.symlink_to(EXAMPLE.resolve())
            self.invoke(run, 1)
            package.unlink()
            os.mkfifo(package)
            self.invoke(run, 1)
