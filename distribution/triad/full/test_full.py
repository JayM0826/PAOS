"""Run the actual Full control path against a trusted Rust CLI.
用可信 Rust CLI 检查 Full 控制路径。"""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest


class Full(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cli = Path(os.environ.get("PAOS_CLI", "target/release/paos")).absolute()
        if not cls.cli.is_file():
            raise FileNotFoundError("Build the Rust CLI first or set PAOS_CLI")
        directory = tempfile.TemporaryDirectory()
        cls.addClassCleanup(directory.cleanup)
        cls.controller = Path(directory.name) / "guest"
        subprocess.run(["gcc", "-DFULL_HOST_TEST", "-std=gnu11", "-Wall", "-Wextra",
                        "-Werror", "-O2", Path(__file__).with_name("init.c"),
                        "-o", cls.controller], check=True, timeout=60)

    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.db = Path(scratch.name) / "core.db"

    def exchange(self, data, expected, status=1, cli=None):
        reply = subprocess.run([self.controller, cli or self.cli, self.db],
                               input=data, capture_output=True, timeout=20)
        self.assertEqual(reply.returncode, status, reply.stderr)
        self.assertEqual(reply.stdout, b"FULL READY\n" + expected)

    def inspect(self):
        result = subprocess.run([self.cli, "system-read", self.db, "75" * 32],
                                input=b'{"op":"inspect","id":"lighting"}\n',
                                capture_output=True, check=True, timeout=10)
        return json.loads(result.stdout)["ok"]

    def test_delegation_record(self):
        self.exchange(b"START\nACCEPT 1\n", b"DELEGATE 1 30\nFULL OFFLINE\n", 0)
        self.assertEqual(self.inspect(), {"state": "DONE", "next": 1, "result": "accepted"})

    def test_fetch_record(self):
        self.exchange(b"RESUME\nRESULT 1 12 ON\n", b"FETCH 1\nFULL DONE 1 12 ON\n", 0)
        self.assertEqual(self.inspect(), {"state": "DONE", "next": 1, "result": "lux12.on"})

    def test_invalid_request(self):
        for line in (b"ACCEPT 1\n", b"START\r\n", b"RESUME\x00junk\n", b"START",
                     b" " * 31 + b"START\n", b"\xff\n", b"\n", b"start\n"):
            with self.subTest(line=line):
                self.exchange(line, b"DENY\n")
                self.assertFalse(self.db.exists())

    def test_bad_ack(self):
        self.exchange(b"START\nACCEPT 2\nACCEPT 1\n", b"DELEGATE 1 30\nDENY\n")
        self.assertNotEqual(self.inspect()["state"], "DONE")

    def test_bad_result(self):
        self.exchange(b"RESUME\nRESULT 1 12 OFF\n", b"FETCH 1\nDENY\n")
        self.assertNotEqual(self.inspect()["state"], "DONE")

    def test_lost_reply(self):
        self.exchange(b"START\n", b"DELEGATE 1 30\nDENY\n")
        self.assertNotEqual(self.inspect()["state"], "DONE")

    def test_no_core(self):
        self.exchange(b"START\nACCEPT 1\n", b"DENY\n", cli="/bin/false")

    def test_existing_store_refused(self):
        self.db.write_bytes(b"occupied")
        self.exchange(b"RESUME\nRESULT 1 12 ON\n", b"DENY\n")
        self.assertEqual(self.db.read_bytes(), b"occupied")


if __name__ == "__main__":
    unittest.main()
