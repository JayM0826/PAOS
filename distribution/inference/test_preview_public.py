"""Isolated unpriced public-trial tests. / 未计价公开样本的隔离测试。"""
from contextlib import nullcontext, redirect_stdout
from io import StringIO
import json
import socket
from unittest import TestCase
from unittest.mock import patch

from . import preview_public as public
from .test_plan_trial import packet


class PublicPreview(TestCase):
    def setUp(self):
        self.out = self.enterContext(redirect_stdout(StringIO()))
        for obj, name in ((socket, "getaddrinfo"), (socket.socket, "connect")):
            guard = self.enterContext(patch.object(obj, name, side_effect=AssertionError))
            self.addCleanup(guard.assert_not_called)
        self.read = self.enterContext(patch.object(public.plan.trial.operator, "_read_key",
                                                   return_value="private-fixture"))
        self.channel = self.enterContext(patch.object(public.tunnel_trial, "_channel",
                                                     return_value=nullcontext(("fixture", "c"*64))))
        self.exchange = self.enterContext(patch.object(public.provider, "_exchange",
                                                      return_value=packet("memory")))
        self.flags = dict(allow_unpriced_test=True, approve_transfer=True, approve_spend=True)
        self.args = ["--allow-unpriced-test", "--approve-transfer", "--approve-spend",
                     "--approve-monitor", "--proxy-port", "8080", "--pin", "c"*64,
                     "--key-file", "unused", "--monitor-pin", "a"*64, "--process-pin", "b"*64,
                     "--bundle", "bundle", "--distribution", "test", "--session", "test"]
        self.calls = []
        self.rows = [dict(id="org.example.process", tool="probe.process", cap="process.read", pin="b"*64),
                     dict(id="org.example.monitor", tool="resource.monitor", cap="resources.read", pin="a"*64)]
        bridge = self.enterContext(patch("sdk.preview.winbridge.Bridge"))
        bridge.return_value.__enter__.return_value.call.side_effect = self.vm_call

    def vm_call(self, *args):
        self.calls.append(args)
        return dict(ok=True, data={
            "tools": self.rows, "grant": True, "dispatch": 7, "logs": ["memory_mib=512"],
            "task": dict(status="done", n=7, id="org.example.monitor", actor="ai", pin="a"*64)
        }[args[0]])

    def test_explicit_opt_in(self):
        self.assertEqual(public.main([]), 0)
        for flag in self.flags:
            with self.assertRaises(ValueError):
                public.chooser("unused", 8080, "c"*64, **dict(self.flags, **{flag: 1}))
        for flag in self.args[:4]:
            public.main([arg for arg in self.args if arg != flag])
        self.assertFalse(self.calls)
        self.channel.assert_not_called()
        self.read.assert_not_called()

    def test_only_two_reviewed_pins(self):
        for pin in ("a"*64, "b"*64):
            self.assertEqual(public.main(["d"*64 if arg == pin else arg for arg in self.args]), 2)
        self.rows.append(self.rows[0])
        self.assertEqual(public.main(self.args), 2)
        self.assertEqual(self.calls, [("tools",)] * 3)
        self.channel.assert_not_called()
        self.read.assert_not_called()

    def test_scope_and_certificate_before_credential(self):
        choose = public.chooser("unused", 8080, "e"*64, **self.flags)
        for text, caps in (("private", public.plan.CAPS), (public.plan.SAMPLE, ("process.read",))):
            with self.assertRaises(ValueError):
                choose(text, caps)
        self.channel.assert_not_called()
        for _ in range(2):
            with self.assertRaises(ValueError):
                choose(public.plan.SAMPLE, public.plan.CAPS)
        self.channel.assert_called_once()
        self.read.assert_not_called()
        self.exchange.assert_not_called()

    def test_one_request_one_task_unknown_cost(self):
        self.assertEqual(public.main(self.args), 0)
        self.channel.assert_called_once()
        self.read.assert_called_once_with("unused")
        self.exchange.assert_called_once()
        args = self.exchange.call_args.args
        self.assertEqual(args[:4], ("fixture", "llmapi.paratera.com", 443, "/v1/chat/completions"))
        payload = json.loads(args[5])
        self.assertEqual(payload["model"], "Qwen3.7-Plus")
        self.assertEqual(payload["messages"], [dict(role="system", content=public.plan.SYSTEM),
                                               dict(role="user", content=public.plan.SAMPLE)])
        self.assertEqual([c for c in self.calls if c[0] == "dispatch"],
                         [("dispatch", "resource.monitor", "a"*64)])
        self.assertNotIn("private-fixture", self.out.getvalue())
        rows = [json.loads(line) for line in self.out.getvalue().splitlines()]
        bills = [row for row in rows if type(row) is dict and "cost" in row]
        self.assertEqual(len(bills), 1)
        self.assertIsNone(bills[0]["cost"])
        self.assertEqual(bills[0]["prompt_tokens"], 80)

    def test_disconnect_stops_without_retry(self):
        self.exchange.side_effect = ConnectionError("private-fixture")
        choose = public.chooser("unused", 8080, "c"*64, **self.flags)
        with self.assertRaises(ConnectionError):
            choose(public.plan.SAMPLE, public.plan.CAPS)
        with self.assertRaises(ValueError):
            choose(public.plan.SAMPLE, public.plan.CAPS)
        self.exchange.assert_called_once()

    def test_wrong_choice_and_active_fields_never_dispatch(self):
        for reply in (packet("process"), packet("memory", tool_calls=[{}]), packet("unsupported")):
            self.exchange.return_value = reply
            self.assertEqual(public.main(self.args), 2)
        self.assertEqual(self.exchange.call_count, 3)
        self.assertNotIn("dispatch", [c[0] for c in self.calls])
        self.assertNotIn("private-fixture", self.out.getvalue())
