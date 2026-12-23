"""No network or credential access. / 不联网，不读取凭据。"""

from contextlib import redirect_stderr, redirect_stdout
from dataclasses import replace
from io import StringIO
import json
from pathlib import Path
import socket
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from . import provider, report_service as service, trial_service as trial
from .budget import Ledger
from .runtime import Target


def wire(label="review_memory", inputs=48, **extra):
    message = dict(role="assistant", content=label, **extra)
    choice = dict(index=0, finish_reason="stop", message=message)
    return json.dumps(dict(choices=[choice], usage=dict(prompt_tokens=inputs,
                                                        completion_tokens=2))).encode()


class ReportTests(TestCase):
    def setUp(self):
        for obj, name in ((socket, "getaddrinfo"), (socket.socket, "connect")):
            guard = self.enterContext(patch.object(obj, name, side_effect=AssertionError))
            self.addCleanup(guard.assert_not_called)
        self.read = self.enterContext(patch.object(trial.operator, "_read_key", return_value="dummy"))
        self.post = self.enterContext(patch.object(provider, "_post", return_value=wire()))
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.target = Target("https://api.example.org/v1/chat/completions", "sample", "v1", 1000, 2000)
        self.quote = service.run_report(self.target, "low")
        self.grant = trial.Approval(self.quote["config"], 1, 320, "case", str(self.root / "ledger"),
                                    str(self.root / "unused"), True, True)

    def test_dry_run_and_request_binding(self):
        self.assertEqual(self.quote["fields"], {"memory": "low"})
        self.assertEqual(self.quote["calls"], 0)
        for change in (dict(model="other"), dict(revision="v2"), dict(input_rate=999),
                       dict(output_rate=0), dict(endpoint="https://other.example.org/chat/completions")):
            with self.assertRaises(ValueError):
                service.run_report(replace(self.target, **change), "low", self.grant)
        for value in ("normal", "low 42", None, False, {"note": "private"}, "low\n"):
            with self.assertRaises(ValueError):
                service.run_report(self.target, value, self.grant)
        for change in (dict(calls=True), dict(approve_config=self.target.config), dict(cap=319),
                       dict(approve_transfer=False), dict(approve_spend=False),
                       dict(key_file=self.grant.ledger + "-journal")):
            with self.assertRaises(ValueError):
                service.run_report(self.target, "low", replace(self.grant, **change))
        self.assertEqual(list(self.root.iterdir()), [])
        self.read.assert_not_called()
        self.post.assert_not_called()

    def test_actual_messages_and_account(self):
        data = service.run_report(self.target, "low", self.grant)
        self.assertEqual((data["state"], data["advice"]), ("SETTLED", "review_memory"))
        self.assertEqual((data["charge"], data["remaining"]), (52, 268))
        self.post.assert_called_once()
        body = json.loads(self.post.call_args.args[4])
        self.assertEqual(body["messages"], [{"role": "system", "content": self.quote["instructions"]},
                                           {"role": "user", "content": "Available memory: low"}])
        denied = service.run_report(self.target, "low", replace(self.grant, invocation="other"))
        self.assertEqual(denied["state"], "DENIED")
        self.post.assert_called_once()
        self.read.assert_called_once()

    def test_disconnect_unknown_and_no_second_attempt(self):
        def disconnect(*args):
            self.assertEqual(Ledger(self.grant.ledger, 320).state("case"), "STARTED")
            raise ConnectionError("private")
        self.post.side_effect = disconnect
        result = service.run_report(self.target, "low", self.grant)
        self.assertEqual((result["state"], result["remaining"]), ("UNCERTAIN", 0))
        self.assertNotIn("private", str(result))
        self.assertIsNone(result["charge"])
        self.assertEqual(result["advice"], "unavailable")
        self.assertEqual(service.run_report(self.target, "low", self.grant)["state"], "DENIED")
        self.assertEqual(Ledger(self.grant.ledger, 320).state("case"), "STARTED")
        self.post.assert_called_once()

    def test_prestart_failure_releases_hold(self):
        self.read.side_effect = OSError("private")
        result = service.run_report(self.target, "low", self.grant)
        self.assertEqual((result["state"], result["remaining"]), ("DENIED", 320))
        self.assertEqual(Ledger(self.grant.ledger, 320).state("case"), "CANCELED")
        self.post.assert_not_called()

    def test_closed_reply_enum_and_bounded_usage(self):
        for i, packet in enumerate((wire("system"), wire("shell"), wire(inputs=257),
                                    wire(tool_calls=[{}]), b"broken")):
            self.post.return_value = packet
            grant = replace(self.grant, ledger=str(self.root / str(i)))
            data = service.run_report(self.target, "low", grant)
            self.assertEqual((data["state"], data["advice"]), ("UNCERTAIN", "unavailable"))
        with self.assertRaises(ValueError):
            provider.Reply("monitor", 1, 1)
        with self.assertRaises(ValueError):
            service.validate_advice("unknown")

    def test_cli(self):
        args = ["--endpoint", self.target.endpoint, "--model", "sample", "--revision", "v1",
                "--input-rate", "1000", "--output-rate", "2000", "--pressure", "normal"]
        g = self.grant
        self.post.return_value = wire("monitor")
        with redirect_stdout(StringIO()) as out, redirect_stderr(StringIO()) as err:
            self.assertEqual(service.main(args), 0)
            self.post.assert_not_called()
            config = json.loads(out.getvalue())["config"]
            self.assertEqual(service.main(args + ["--online", "--prompt", "private"]), 2)
            self.assertEqual(service.main(args + ["--online", "--approve-config", config,
                             "--approve-transfer", "--approve-spend", "--calls", "1", "--cap", "320",
                             "--invocation", "test", "--ledger", g.ledger, "--key-file", g.key_file]), 0)
        self.assertEqual(json.loads(out.getvalue().splitlines()[-1])["advice"], "monitor")
        for secret in ("unused", "private", "dummy"):
            self.assertNotIn(secret, out.getvalue() + err.getvalue())
