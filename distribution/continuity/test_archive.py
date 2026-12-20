"""Exercise the archive command across processes. / 跨进程验证归档命令。"""

import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from distribution.corelab.check import Session

_OWNER = "domain.private"
_MODULE = "distribution.continuity.archive"


def _run(*args):
    return subprocess.run([sys.executable, "-B", "-m", _MODULE, *args],
                          cwd=Path(__file__).resolve().parents[2], timeout=15,
                          stdin=subprocess.DEVNULL, capture_output=True, env={})


class ArchiveHelpTests(unittest.TestCase):
    def test_bilingual_help(self):
        result = _run("--help")
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stderr, b"")
        self.assertIn("save SOURCE TARGET OWNER", result.stdout.decode())
        self.assertIn("--sha256 DIGEST", result.stdout.decode())
        self.assertIn("不重放任务", result.stdout.decode())


@unittest.skipUnless(os.environ.get("PAOS_CORE_CLI"), "requires PAOS_CORE_CLI")
class ArchiveCommandTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.live = self.root / "live store.db"
        self.archive = self.root / "history.db"
        self.recovered = self.root / "checked.db"
        self.cli = Path(os.environ["PAOS_CORE_CLI"])
        with Session(self.cli, self.live, owner=_OWNER) as core:
            core.call("enroll", id="d", kind="device")
            self.events = core.call("events", after=0, limit=10)
        self.before = self.live.read_bytes()

    def reject(self, *args, code=1):
        result = _run(*args)
        self.assertEqual(result.returncode, code)
        self.assertEqual(result.stdout, b"")
        error = "archive_failed" if code == 1 else "invalid_arguments"
        self.assertEqual(json.loads(result.stderr), {"error": error})
        self.assertEqual(self.live.read_bytes(), self.before)

    def save(self):
        result = _run("save", self.live, self.archive, _OWNER)
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stderr, b"")
        digest = hashlib.sha256(self.archive.read_bytes()).hexdigest()
        self.assertEqual(json.loads(result.stdout), dict(operation="save", archived=True,
                                                         sha256=digest))
        return digest

    def test_read_only_history_and_independent_pin(self):
        digest = self.save()
        result = _run("restore", self.archive, self.recovered, _OWNER, "--sha256", digest)
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stderr, b"")
        self.assertEqual(json.loads(result.stdout), dict(operation="restore", archived=True,
                                                         sha256=digest))
        self.assertEqual(self.archive.read_bytes(), self.recovered.read_bytes())
        for path in (self.archive, self.recovered):
            with Session(self.cli, path, mode="system-read", owner=_OWNER) as reader:
                self.assertEqual(reader.call("store_info"), {"version": 2, "archived": True})
                self.assertEqual(reader.call("events", after=0, limit=10), self.events)
                reader.reject("recover_interrupted")
        self.assertEqual(self.live.read_bytes(), self.before)

    def test_malformed_arguments_never_echo_inputs_or_write_files(self):
        restore = ("restore", self.archive, self.recovered, _OWNER)
        for args in (("save", self.live, self.archive, _OWNER, "--force"),
                     ("save", "relative", self.archive, _OWNER),
                     ("save", self.live, str(self.archive) + "/", _OWNER),
                     restore, (*restore, "--sha", "bad"),
                     (*restore, "--sha256", "a" * 64, "--sha256", "b" * 64)):
            self.reject(*args, code=2)
        self.assertEqual(list(self.root.iterdir()), [self.live])

    def test_wrong_domain_pin_and_occupied_paths(self):
        self.reject("save", self.live, self.archive, "other")
        digest = self.save()
        self.reject("save", self.live, self.archive, _OWNER)
        self.reject("restore", self.archive, self.live, _OWNER, "--sha256", digest)
        self.reject("restore", self.archive, self.recovered, _OWNER, "--sha256", "0" * 64)
        self.reject("restore", self.archive, self.recovered, "other", "--sha256", digest)
        self.assertFalse(self.recovered.exists())
        self.assertEqual(hashlib.sha256(self.archive.read_bytes()).hexdigest(), digest)

    def test_refuse_shared_source_and_unsafe_target(self):
        self.live.chmod(0o640)
        self.reject("save", self.live, self.archive, _OWNER)
        self.live.chmod(0o600)
        shared = self.root / "shared"
        shared.mkdir()
        shared.chmod(0o755)
        self.reject("save", self.live, shared / "out", _OWNER)
        self.assertFalse((shared / "out").exists())
        self.assertFalse(self.archive.exists())
