"""Offline adapter checks. / 仅离线适配器检查。"""
from contextlib import redirect_stdout
from dataclasses import replace
from io import StringIO
import json
from pathlib import Path
import socket
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from . import preview_plan as p, provider, trial_service as trial
from .test_plan_trial import packet
from sdk.preview.controller import Controller


class PreviewPlan(TestCase):
    def setUp(self):
        for obj, method in ((socket, "getaddrinfo"), (socket.socket, "connect")):
            guard = self.enterContext(patch.object(obj, method, side_effect=AssertionError))
            self.addCleanup(guard.assert_not_called)
        self.read = self.enterContext(patch.object(trial.operator, "_read_key", return_value="dummy"))
        self.post = self.enterContext(patch.object(provider, "_post", return_value=packet("memory")))
        self.out = self.enterContext(redirect_stdout(StringIO()))
        root = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.target = p.Target(p.plan_trial.ENDPOINT, p.plan_trial.MODEL, "rev1", 1000, 2000)
        self.quote = p.quote(self.target)
        self.approval = trial.Approval(self.quote["config"], 1, 320, "trial", str(root / "ledger"),
                                      str(root / "unused"), True, True)

    def test_quote_and_binding(self):
        self.assertEqual(p.main(["--revision", "rev1", "--input-rate", "1000", "--output-rate", "2000"]), 0)
        self.assertEqual(json.loads(self.out.getvalue()), self.quote)
        self.assertNotEqual(self.quote["config"], p.plan_trial.run_plan(self.target)["config"])
        for change in (dict(approve_config="0"*64), dict(calls=2), dict(cap=319), dict(approve_spend=False)):
            with self.assertRaises(ValueError):
                p.chooser(self.target, replace(self.approval, **change))
        choose = p.chooser(self.target, self.approval)
        for text, caps in (("private", p.CAPS), (p.SAMPLE, p.CAPS[:1]), (p.SAMPLE, p.CAPS + ("extra",))):
            with self.assertRaises(ValueError):
                choose(text, caps)
        self.read.assert_not_called()
        self.post.assert_not_called()

    def test_no_retry(self):
        choose = p.chooser(self.target, self.approval)
        self.post.side_effect = ConnectionError("private")
        for attempt in (choose, choose, p.chooser(self.target, self.approval)):
            with self.assertRaises(ValueError):
                attempt(p.SAMPLE, p.CAPS)
        self.post.assert_called_once()

    def test_untrusted_choice(self):
        for i, label in enumerate(("process", "unsupported", "grant", "memory;next")):
            self.post.return_value = packet(label)
            choose = p.chooser(self.target, replace(self.approval, invocation="case" + str(i),
                                                   ledger=self.approval.ledger + str(i)))
            with self.assertRaises(ValueError):
                choose(p.SAMPLE, p.CAPS)

    def test_single_settlement_and_review(self):
        pin = "a"*64
        rows = [dict(id="org.example.process", tool="probe.process", cap="process.read", pin="b"*64),
                dict(id="org.example.monitor", tool="resource.monitor", cap="resources.read", pin=pin)]
        calls = []

        class VM:
            def call(self, *args):
                calls.append(args)
                return dict(ok=True, data={
                    "tools": rows, "grant": True, "dispatch": 8, "logs": ["memory_mib=3"],
                    "task": dict(status="done", actor="ai", id=rows[1]["id"], n=8, pin=pin)
                }[args[0]])

        ctrl = Controller(VM(), choose=p.chooser(self.target, self.approval))
        with self.assertRaises(ValueError):
            p._session(ctrl, "c"*64, "b"*64)
        self.post.assert_not_called()
        with patch("builtins.input", side_effect=lambda prompt: prompt[:-3]):
            p._session(ctrl, pin, "b"*64)
        self.assertEqual(calls[-3:-1], [("dispatch", "resource.monitor", pin), ("task", "8")])
        self.assertFalse(ctrl.execute("plan " + p.SAMPLE)["ok"])
        self.post.assert_called_once()
        self.read.assert_called_once()
        self.assertEqual(json.loads(self.post.call_args.args[4])["messages"], [
            dict(role="system", content=p.SYSTEM), dict(role="user", content=p.SAMPLE)])
