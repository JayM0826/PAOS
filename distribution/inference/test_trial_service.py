"""Isolated trial admission and accounting. / 隔离验证评测准入与记账。"""

from contextlib import redirect_stderr, redirect_stdout
from dataclasses import replace
from io import StringIO
import json
from pathlib import Path
import socket
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from . import provider, trial_service as service
from .runtime import Target


class TrialTests(TestCase):
    def setUp(self):
        for obj, name in ((socket, "getaddrinfo"), (socket.socket, "connect")):
            guard = self.enterContext(patch.object(obj, name, side_effect=AssertionError))
            self.addCleanup(guard.assert_not_called)
        self.read = self.enterContext(patch.object(service.operator, "_read_key", return_value="dummy"))
        self.send = self.enterContext(patch.object(provider, "classify",
                                                  return_value=provider.Reply("system", 48, 1)))
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.target = Target("https://api.example.org/v1/chat/completions", "sample", "v1", 1000, 2000)
        self.grant = service.Approval(self.target.config, 1, 1000, "example",
                                      str(self.root / "ledger"), str(self.root / "unused"), True, True)
        self.args = ["--endpoint", self.target.endpoint, "--model", "sample", "--revision", "v1",
                     "--input-rate", "1000", "--output-rate", "2000"]

    def cli(self, extra, code):
        out, err = StringIO(), StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            self.assertEqual(service.main(self.args + extra), code)
        for marker in ("dummy", "unused", "sensitive"):
            self.assertNotIn(marker, out.getvalue() + err.getvalue())
        return json.loads(out.getvalue()) if out.getvalue() else None

    def test_quote_and_partial_options_never_open_files(self):
        data = self.cli([], 0)
        self.assertEqual(data, service.run_trial(self.target))
        self.assertEqual((data["calls"], data["proposed_calls"], data["ceiling"]), (0, 1, 320))
        self.assertEqual(data["sample"], "show memory usage")
        for extra in (["--online"], ["--calls", "1"], ["--online", "--prompt", "sensitive"]):
            self.cli(extra, 2)
        self.assertEqual(list(self.root.iterdir()), [])
        self.read.assert_not_called()
        self.send.assert_not_called()

    def test_deny_before_credential_or_reservation(self):
        for change in (dict(calls=True), dict(calls=2), dict(cap=319), dict(cap=320.0),
                       dict(approve_transfer=1), dict(approve_spend=False),
                       dict(invocation=""), dict(key_file=self.grant.ledger),
                       dict(ledger="relative"), dict(key_file="//host/file")):
            with self.subTest(change=change), self.assertRaises(ValueError):
                service.run_trial(self.target, replace(self.grant, **change))
        for change in (dict(input_rate=0), dict(output_rate=0), dict(model="other"),
                       dict(revision="v2"), dict(input_rate=999), dict(max_tokens=1),
                       dict(endpoint="https://other.example.org/v1/chat/completions")):
            with self.assertRaises(ValueError):
                service.run_trial(replace(self.target, **change), self.grant)
        self.assertEqual(list(self.root.iterdir()), [])
        self.read.assert_not_called()
        self.send.assert_not_called()

    def test_single_shared_reservation_and_no_replay(self):
        g = self.grant
        args = ["--online", "--approve-transfer", "--approve-spend", "--calls", "1",
                "--approve-config", g.approve_config, "--cap", "1000", "--invocation", g.invocation,
                "--ledger", g.ledger, "--key-file", g.key_file]
        for flag in ("--approve-transfer", "--approve-spend"):
            self.cli([v for v in args if v != flag], 2)
        data = self.cli(args, 0)
        self.assertEqual((data["result"]["state"], data["remaining"]), ("SETTLED", 950))
        self.assertEqual(self.cli(args, 1)["result"]["state"], "DENIED")
        self.read.assert_called_once_with(g.key_file)
        self.send.assert_called_once()
        self.assertEqual(self.send.call_args.args[3], "show memory usage")

    def test_uncertain_keeps_ceiling_and_never_retries(self):
        self.send.side_effect = TimeoutError("sensitive")
        data = service.run_trial(self.target, self.grant)
        self.assertEqual((data["result"]["state"], data["remaining"]), ("UNCERTAIN", 680))
        self.assertNotIn("sensitive", str(data))
        self.assertEqual(service.run_trial(self.target, self.grant)["result"]["state"], "DENIED")
        self.send.assert_called_once()
        self.read.assert_called_once()
