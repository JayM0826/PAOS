"""Isolated changed-dependency trials. / 隔离验证依赖变化建议。"""
from contextlib import redirect_stderr, redirect_stdout
from dataclasses import replace
from io import StringIO
import json
from pathlib import Path
import socket
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from . import plan_trial as plan, provider, replan_trial as replan, trial_service as trial
from .budget import Ledger
from .runtime import Target
from .test_plan_trial import packet


class ReplanningTrial(TestCase):
    def setUp(self):
        for obj, name in ((socket, "getaddrinfo"), (socket.socket, "connect")):
            guard = self.enterContext(patch.object(obj, name, side_effect=AssertionError))
            self.addCleanup(guard.assert_not_called)
        self.read = self.enterContext(patch.object(trial.operator, "_read_key", return_value="dummy"))
        self.post = self.enterContext(patch.object(provider, "_post", return_value=packet("recheck")))
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.target = Target(plan.ENDPOINT, plan.MODEL, "rev1", 1000, 2000)
        self.quote = replan.run_replan(self.target)
        self.grant = trial.Approval(self.quote["config"], 1, 320, "case", str(self.root / "ledger"),
                                    str(self.root / "unused"), True, True)

    def test_approval_specific_to_scenario(self):
        original = plan.run_plan(self.target)
        self.assertNotEqual(original["config"], self.quote["config"])
        with self.assertRaises(ValueError):
            plan.run_plan(self.target, self.grant)
        for change in (dict(approve_config=original["config"]), dict(calls=2), dict(cap=319),
                       dict(approve_transfer=False), dict(approve_spend=False)):
            with self.assertRaises(ValueError):
                replan.run_replan(self.target, replace(self.grant, **change))
        with self.assertRaises(ValueError):
            replan.run_replan(self.target, self.grant, proxy_port=8888, pin="b" * 64)
        self.assertFalse(list(self.root.iterdir()))
        self.read.assert_not_called()
        self.post.assert_not_called()

    def test_exact_public_messages_and_no_replay(self):
        result = replan.run_replan(self.target, self.grant)
        self.assertEqual((result["state"], result["label"]), ("SETTLED", "recheck"))
        self.assertEqual(result["charge"], self.target.cost(80, 1))
        self.assertEqual(replan.run_replan(self.target, self.grant)["state"], "DENIED")
        self.post.assert_called_once()
        self.read.assert_called_once()
        host, port, path, _, raw, *_ = self.post.call_args.args
        self.assertEqual((host, port, path), ("llmapi.paratera.com", 443, "/v1/chat/completions"))
        payload = json.loads(raw)
        self.assertEqual(payload["model"], "Qwen3.7-Plus")
        self.assertEqual(payload["messages"], [dict(role="system", content=self.quote["instructions"]),
                                               dict(role="user", content=self.quote["sample"])])
        self.assertIn("revised after inspection", self.quote["sample"])
        self.assertNotIn("dummy", str(result))

    def test_stop_and_malformed_replies(self):
        self.post.return_value = packet("stop")
        result = replan.run_replan(self.target, self.grant)
        self.assertEqual((result["state"], result["label"]), ("SETTLED", "stop"))
        for i, raw in enumerate((packet("inspect"), packet("recheck stop"), packet("RECHECK"),
                                 packet("recheck\nprotect"), packet("recheck", tool_calls=[{}]),
                                 packet("recheck", model="other"), packet("stop", inputs=257))):
            self.post.return_value = raw
            grant = replace(self.grant, ledger=str(self.root / str(i)))
            result = replan.run_replan(self.target, grant)
            self.assertEqual(result["state"], "UNCERTAIN")
            self.assertNotIn("label", result)

    def test_no_retry_after_disconnect(self):
        self.post.side_effect = TimeoutError("private")
        result = replan.run_replan(self.target, self.grant)
        self.assertEqual(result["state"], "UNCERTAIN")
        self.assertNotIn("private", str(result))
        self.assertNotIn("label", result)
        self.assertEqual(Ledger(self.grant.ledger, 320).remaining(), 0)
        self.assertEqual(replan.run_replan(self.target, self.grant)["state"], "DENIED")
        self.post.assert_called_once()

    def test_quote_cli(self):
        args = ["--revision", "rev1", "--input-rate", "1000", "--output-rate", "2000"]
        with redirect_stdout(StringIO()) as output, redirect_stderr(StringIO()) as errors:
            self.assertEqual(replan.main(args), 0)
            self.assertEqual(replan.main(args + ["--online", "--prompt", "private"]), 2)
            self.assertEqual(replan.main(args + ["--online"]), 2)
        self.assertEqual(json.loads(output.getvalue()), self.quote)
        self.assertEqual(self.quote["calls"], 0)
        self.assertNotIn("private", errors.getvalue())
        self.read.assert_not_called()
        self.post.assert_not_called()
