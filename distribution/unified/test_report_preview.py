"""Synthetic audit inputs, real lock and report decoder. / 合成审计输入，真实锁及报告解码。"""

from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
from pathlib import Path
import socket
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from ..inference import provider, trial_service
from . import audit, renew, renewal_consent, report_preview, reports, run


class SelectionTests(TestCase):
    def setUp(self):
        for obj, name in ((socket, "getaddrinfo"), (socket.socket, "connect")):
            guard = self.enterContext(patch.object(obj, name, side_effect=AssertionError))
            self.addCleanup(guard.assert_not_called)
        self.read = self.enterContext(patch.object(trial_service.operator, "_read_key",
                                                   return_value="dummy"))
        self.post = self.enterContext(patch.object(provider, "advise_memory",
                                                   return_value=provider.MemoryReply("monitor", 32, 1)))
        base = Path(self.enterContext(TemporaryDirectory(dir="/dev/shm"))).resolve()
        self.base = base
        self.root = base / "pair"
        self.pin = "a" * 64
        self.state = dict(build=self.pin, boots=1, completed=3, allowed=False,
                          devices=dict(desktop="0" * 16, edge="1" * 16),
                          pins=dict(desktop="2" * 64, edge="3" * 64))
        with run.locked(self.root, True):
            run.write(self.root / "checkpoint.json", self.state)
            folder = self.root / "volumes"
            folder.mkdir(mode=0o700)
            self.path = folder / "desktop.img"
            self.path.touch()
        self.enterContext(patch.object(renew, "_build"))
        self.inspect = self.enterContext(patch.object(renewal_consent, "inspect", return_value=self.state))
        self.audit = self.enterContext(patch.object(renew, "_audit", side_effect=self.check_lock))
        self.snapshot = self.enterContext(patch.object(audit, "_snapshot",
                                           return_value=(7, audit._stamp(self.path.stat()))))
        record = SimpleNamespace(domain="b" * 64, enrollment="c" * 64, grant=False)
        self.enterContext(patch.object(audit, "_role", return_value=(record, {}, ("desktop",) * 3, 3)))
        raw = reports.encode(record.domain, record.enrollment, tuple(
            ("desktop", 512, 123, (not low, low)) for low in (True, True, False)))
        self.reader = self.enterContext(patch.object(audit.reader, "_tool", return_value=raw))

    def check_lock(self, *args):
        with self.assertRaises(BlockingIOError), run.locked(self.root, False):
            self.fail("unlocked audit")

    def call(self, number="1", extra=(), code=0):
        args = [str(self.base / "bundle"), self.pin, str(self.base / "reader"), str(self.root),
                number, "--endpoint", "https://api.example.org/v1/chat/completions", "--model",
                "sample", "--revision", "v1", "--input-rate", "1000", "--output-rate", "2000"]
        with redirect_stdout(StringIO()) as out, redirect_stderr(StringIO()) as err:
            self.assertEqual(report_preview.main(args + list(extra)), code)
        for hidden in ("dummy", "desktop_mib", "edge_mib", self.pin, str(self.base), "sensitive"):
            self.assertNotIn(hidden, out.getvalue() + err.getvalue())
        return json.loads(out.getvalue()) if out.getvalue() else None

    def test_flags_and_approval(self):
        first = self.call()
        self.snapshot.assert_called_once_with(self.snapshot.call_args.args[0], self.path, "2" * 64)
        self.assertEqual(first["fields"], {"memory": "low"})
        self.assertEqual(self.call("3")["fields"], {"memory": "normal"})
        self.assertNotEqual(first["config"], self.call("2")["config"])
        args = ["--online", "--approve-transfer", "--approve-spend", "--calls", "1",
                "--approve-config", first["config"], "--invocation", "example", "--cap", "320",
                "--ledger", str(self.base / "ledger"), "--key-file", str(self.base / "unused")]
        self.call("2", args, 2)
        self.state["pins"]["edge"] = "4" * 64
        checkpoint = self.root / "checkpoint.json"
        checkpoint.write_bytes(run._canonical(self.state))
        self.call("1", args, 2)
        self.read.assert_not_called()
        self.post.assert_not_called()
        args[args.index(first["config"])] = self.call()["config"]
        self.assertEqual(self.call("1", args)["state"], "SETTLED")
        self.assertEqual(self.post.call_args.args[3], "low")
        self.call("1", args, 1)
        self.post.assert_called_once()

    def test_blocked_inputs_and_states(self):
        for number in ("0", "4", "-1", "True"):
            self.call(number, code=2)
        self.call(extra=["--pressure=normal"], code=2)
        with run.locked(self.root, False):
            self.call(code=2)
        self.state["allowed"] = True
        (self.root / "checkpoint.json").write_bytes(run._canonical(self.state))
        self.call(code=2)
        self.state["allowed"] = False
        (self.root / "checkpoint.json").write_bytes(run._canonical(self.state))
        (self.root / "cutover.json").touch()
        self.call(code=2)
        self.audit.assert_not_called()
        self.post.assert_not_called()

    def test_failed_audit_and_changed_bytes(self):
        self.audit.side_effect = RuntimeError("sensitive")
        self.call(code=2)
        self.snapshot.assert_not_called()
        self.audit.side_effect = self.check_lock
        self.reader.return_value = self.reader.return_value.replace(b"123", b"456")
        self.call(code=2)
        self.read.assert_not_called()
        self.post.assert_not_called()
