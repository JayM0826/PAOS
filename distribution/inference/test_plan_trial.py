"""Private ledger and synthetic replies only. / 仅使用私有账本和合成回复。"""
from contextlib import nullcontext, redirect_stderr, redirect_stdout
from dataclasses import replace
from io import StringIO
import json
from pathlib import Path
import socket
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from . import plan_trial as plan, provider, trial_service as trial, tunnel_trial
from .budget import Ledger
from .runtime import Target


def packet(label="inspect", model=plan.MODEL, inputs=80, **extra):
    message = dict(role="assistant", content=label, **extra)
    choice = dict(index=0, finish_reason="stop", message=message)
    return json.dumps(dict(choices=[choice], model=model,
                           usage=dict(prompt_tokens=inputs, completion_tokens=1))).encode()


class PlanningTrial(TestCase):
    def setUp(self):
        for obj, name in ((socket, "getaddrinfo"), (socket.socket, "connect")):
            guard = self.enterContext(patch.object(obj, name, side_effect=AssertionError))
            self.addCleanup(guard.assert_not_called)
        self.read = self.enterContext(patch.object(trial.operator, "_read_key", return_value="dummy"))
        self.post = self.enterContext(patch.object(provider, "_post", return_value=packet()))
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.target = Target(plan.ENDPOINT, plan.MODEL, "rev1", 1000, 2000)
        self.quote = plan.run_plan(self.target)
        self.grant = trial.Approval(self.quote["config"], 1, 320, "case", str(self.root / "ledger"),
                                    str(self.root / "unused"), True, True)

    def test_dry_run_and_binding(self):
        self.assertEqual(self.quote["calls"], 0)
        self.assertEqual(self.quote["sample"], "How many bytes are in this document?")
        self.assertEqual(self.quote["ceiling"], 320)
        for change in (dict(endpoint="https://api.example.org/v1/chat/completions"),
                       dict(model="other"), dict(input_rate=999), dict(output_rate=0),
                       dict(revision="rev2"), dict(max_tokens=33)):
            with self.assertRaises(ValueError):
                plan.run_plan(replace(self.target, **change), self.grant)
        for change in (dict(approve_config=self.target.config), dict(calls=True), dict(calls=2),
                       dict(cap=319), dict(approve_transfer=False), dict(approve_spend=False),
                       dict(key_file=self.grant.ledger + "-journal")):
            with self.assertRaises(ValueError):
                plan.run_plan(self.target, replace(self.grant, **change))
        for route in (dict(proxy_port=1234), dict(pin="0"*64), dict(proxy_port=1234, pin="a"*64)):
            with self.assertRaises(ValueError):
                plan.run_plan(self.target, self.grant, **route)
        self.read.assert_not_called()
        self.post.assert_not_called()
        self.assertEqual(list(self.root.iterdir()), [])

    def test_direct_single_message_and_duplicate(self):
        result = plan.run_plan(self.target, self.grant)
        self.assertEqual((result["state"], result["label"], result["charge"]), ("SETTLED", "inspect", 82))
        self.assertEqual(Ledger(self.grant.ledger, 320).remaining(), 238)
        self.assertEqual(plan.run_plan(self.target, self.grant)["state"], "DENIED")
        self.read.assert_called_once()
        self.post.assert_called_once()
        args = self.post.call_args.args
        self.assertEqual(args[:3], ("llmapi.paratera.com", 443, "/v1/chat/completions"))
        body = json.loads(args[4])
        self.assertEqual(body["messages"], [{"role": "system", "content": self.quote["instructions"]},
                                           {"role": "user", "content": self.quote["sample"]}])
        self.assertEqual(body["model"], "Qwen3.7-Plus")
        self.assertIs(body["enable_thinking"], False)

    def test_labels_and_malformed_outputs(self):
        for label in ("inspect", "protect", "memory", "unsupported"):
            self.post.return_value = packet(label)
            grant = replace(self.grant, ledger=str(self.root / label))
            self.assertEqual(plan.run_plan(self.target, grant)["label"], label)
        for i, raw in enumerate((packet("inspect;run"), packet("memory inspect"), packet("grant"),
                                 packet(inputs=257), packet(tool_calls=[{}]), packet(model="other"),
                                 packet(function_call={}), b"broken")):
            self.post.return_value = raw
            grant = replace(self.grant, ledger=str(self.root / str(i)))
            result = plan.run_plan(self.target, grant)
            self.assertNotIn("label", result)
            self.assertEqual(result["state"], "UNCERTAIN")

    def test_disconnect_no_retry(self):
        def disconnect(*args):
            self.assertEqual(Ledger(self.grant.ledger, 320).state("case"), "STARTED")
            raise ConnectionError("private")
        self.post.side_effect = disconnect
        result = plan.run_plan(self.target, self.grant)
        self.assertEqual(result["state"], "UNCERTAIN")
        self.assertNotIn("private", str(result))
        self.assertNotIn("label", result)
        self.assertEqual(plan.run_plan(self.target, self.grant)["state"], "DENIED")
        self.assertEqual(Ledger(self.grant.ledger, 320).remaining(), 0)
        self.post.assert_called_once()

    def test_pinned_tunnel_no_direct_fallback(self):
        route = dict(proxy_port=8888, pin="a"*64)
        digest = plan.run_plan(self.target, **route)["config"]
        grant = replace(self.grant, approve_config=digest)
        with patch.object(tunnel_trial, "_channel", return_value=nullcontext((object(), "b"*64))):
            self.assertEqual(plan.run_plan(self.target, grant, **route)["state"], "DENIED")
        self.assertEqual(Ledger(grant.ledger, 320).state("case"), "CANCELED")
        self.read.assert_not_called()
        with patch.object(tunnel_trial, "_channel", return_value=nullcontext((object(), route["pin"]))), \
                patch.object(provider, "_exchange", return_value=packet()) as exchange:
            fresh = replace(grant, invocation="new")
            self.assertEqual(plan.run_plan(self.target, fresh, **route)["label"], "inspect")
            exchange.assert_called_once()
        self.post.assert_not_called()

    def test_cli(self):
        args = ["--revision", "rev1", "--input-rate", "1000", "--output-rate", "2000"]
        g = self.grant
        with redirect_stdout(StringIO()) as out, redirect_stderr(StringIO()) as err:
            self.assertEqual(plan.main(args), 0)
            self.assertEqual(json.loads(out.getvalue()), self.quote)
            self.assertEqual(plan.main(args + ["--online", "--prompt", "private"]), 2)
            self.assertEqual(plan.main(args + ["--key-file", g.key_file]), 2)
            self.read.assert_not_called()
            self.assertEqual(plan.main(args + ["--online", "--approve-config", g.approve_config,
                             "--approve-transfer", "--approve-spend", "--calls", "1", "--cap", "320",
                             "--invocation", "case", "--ledger", g.ledger, "--key-file", g.key_file]), 0)
        self.assertEqual(json.loads(out.getvalue().splitlines()[-1])["label"], "inspect")
        for secret in ("unused", "private", "dummy"):
            self.assertNotIn(secret, out.getvalue() + err.getvalue())
