"""Portable packaging tests. / 不依赖 PAOS 仓库的打包测试。"""

from hashlib import sha256
import json
from pathlib import Path
from shutil import copyfile
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

if __package__:
    from . import paos_app as app
else:
    import paos_app as app


NAME = "org.demo.stat"
CAP = "file.inspect"
PLUS_ONE = "0061736d0100000001060160017f017f030201000707010372756e00000a09010700200041016a0b"


class AppTests(unittest.TestCase):
    def test_exact_package(self):
        raw = app.build(NAME, 1, CAP)
        self.assertEqual(raw, b'{"api":1,"cap":"file.inspect","id":"org.demo.stat","version":1,"wasm":""}')
        self.assertEqual(app.inspect(raw), dict(api=1, cap=CAP, id=NAME, version=1, program=None,
                                               size=len(raw), sha256=sha256(raw).hexdigest()))
        longest = ".".join(["z" * 12] * 3)
        self.assertEqual(app.inspect(app.build(longest, 999, "memory.read"))["id"], longest)

    def test_canonical_programs(self):
        raw = app.build(NAME, 1, CAP, " value  1 + ")
        self.assertEqual(json.loads(raw)["wasm"], PLUS_ONE)
        self.assertEqual(app.inspect(raw)["program"], "value 1 +")
        for token, opcode in zip(("+", "-", "*", "&", "|", "^", ">>"),
                                 ("6a", "6b", "6c", "71", "72", "73", "76"), strict=True):
            program = "value 1 " + token
            package = app.build(NAME, 2, CAP, program)
            self.assertEqual(json.loads(package)["wasm"], PLUS_ONE[:-4] + opcode + "0b")
            self.assertEqual(app.inspect(package)["program"], program)
        for program in ("0", "63", "value", "value value *", "value" + " 1 +" * 15):
            self.assertEqual(app.inspect(app.build(NAME, 1, CAP, program))["program"], program)

    def test_reject_invalid_input(self):
        for name in ("org.demo", "a.b.c.d", "Bad.a.b", "a.b.7", "a..c", "a.b.é", "a.b.c\n",
                     "a.b." + "x" * 13, None):
            with self.assertRaises(ValueError):
                app.build(name, 1, CAP)
        for version in (True, 0, -1, 1000, "1", 1.0):
            with self.assertRaises(ValueError):
                app.build(NAME, version, CAP)
        for cap in ("file.protect", "memory.read ", None):
            with self.assertRaises(ValueError):
                app.build(NAME, 1, cap)
        for program in ("", " ", 1, "value\n", "1 +", "value 2", "01", "64", "-1", "１",
                        "value 0 /", "+ 1 2", "value" + " 1 +" * 16):
            with self.assertRaises(ValueError):
                app.build(NAME, 1, CAP, program)

    def test_noncanonical_bytes_rejected_even_with_matching_digest(self):
        raw = app.build(NAME, 1, CAP, "value 1 +")
        malformed = [raw + b"\n", b" " + raw, raw + b"\xff", b"[" * 1281, None,
                     raw.replace(b'"api":1', b'"api":1,"api":1'),
                     raw.replace(b'"api":1', b'"api":true'),
                     raw.replace(b'"api":1', b'"api":2'),
                     raw.replace(b'"api":1', b'"api":1,"owner":true')]
        for wasm in ("0", "ff" * 513, PLUS_ONE.upper(), PLUS_ONE[:-2], PLUS_ONE + "00",
                     PLUS_ONE.replace("09010700", "09010600"),
                     PLUS_ONE.replace("2000", "2001"), PLUS_ONE.replace("4101", "4140"),
                     PLUS_ONE.replace("6a0b", "100b")):
            malformed.append(raw.replace(PLUS_ONE.encode(), wasm.encode()))
        for obj in malformed:
            with self.assertRaises(ValueError):
                app.inspect(obj)
            if type(obj) is bytes:
                with self.assertRaises(ValueError):
                    app.serial(obj, sha256(obj).hexdigest())

    def test_serial_pinning_and_chunk_boundaries(self):
        raw = app.build(NAME, 999, CAP, "value" + " 1 +" * 15)
        pin = sha256(raw).hexdigest()
        commands = app.serial(raw, pin)
        self.assertEqual(commands[0], "pkg begin " + pin)
        self.assertEqual(commands[-1], "pkg commit")
        chunks = commands[1:-1]
        self.assertGreater(len(chunks), 1)
        for line in chunks:
            self.assertRegex(line, r"\Apkg chunk (?:[a-f0-9]{2}){1,48}\Z")
        self.assertEqual(bytes.fromhex("".join(line.removeprefix("pkg chunk ") for line in chunks)), raw)
        for wrong in (pin.upper(), "0" * 64, pin + "\n", None, sha256(app.build(NAME, 1, CAP)).hexdigest()):
            with self.assertRaises(ValueError):
                app.serial(raw, wrong)

    def test_cli_in_empty_directory(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        tool = copyfile(Path(app.__file__), root / "paos_app.py")

        def run(*args, expected=0):
            result = subprocess.run([sys.executable, "-IBS", str(tool), *args], cwd=root,
                                    capture_output=True, text=True, timeout=10)
            self.assertEqual(result.returncode, expected, result.stderr)
            if expected:
                self.assertEqual(result.stdout, "")
            return result.stdout

        self.assertEqual(run("--version").strip(), "paos-app 1.0 (api 1)")
        expected = app.build(NAME, 1, CAP, "value 1 +")
        pin = sha256(expected).hexdigest()
        report = run("build", NAME, "1", CAP, "--program", "value 1 +", "-o", "app.json")
        self.assertEqual(json.loads(report), app.inspect(expected))
        run("build", NAME, "2", CAP, "-o", "app.json", expected=2)
        self.assertEqual((root / "app.json").read_bytes(), expected)
        self.assertEqual(run("inspect", "app.json"), report)
        run("serial", "app.json", expected=2)
        run("serial", "app.json", "--pin", "0" * 64, expected=2)
        self.assertEqual(run("serial", "app.json", "--pin", pin).splitlines(), app.serial(expected, pin))
        run("build", NAME, "1", CAP, "--program", "+", "-o", "bad.json", expected=2)
        self.assertFalse((root / "bad.json").exists())


if __name__ == "__main__":
    unittest.main()
