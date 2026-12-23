"""Single-session memory delegation tests. / 同一会话的内存读取委托测试。"""

from hashlib import sha256
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from ..assistant import core
from ..standalone import guest
from .app_broker import Broker


def declaration(view):
    raw = json.dumps(dict(api=1, id="org.demo.meter", capability="memory.read",
                          view=view), sort_keys=True).encode("ascii")
    return raw, sha256(raw).hexdigest()


FREE = declaration("available_mib")
TOTAL = declaration("total_mib")


class BrokerTests(unittest.TestCase):
    def setUp(self):
        self.api = Mock(spec=core.Client)
        self.api.call.side_effect = self.reply
        self.fault = None
        self.memory = self.enterContext(patch.object(guest, "memory", return_value=(4096, 512)))
        self.broker = Broker(self.api)

    def reply(self, op, **fields):
        if op == self.fault:
            raise core.Denied()
        if op == "claim":
            return dict(index=False if self.fault == "index" else 0, service="memory")
        if op == "finish":
            self.result = fields["result"]
        if op == "inspect":
            result = "other" if self.fault == "receipt" else self.result
            return dict(state="DONE", result=self.result, next=True if self.fault == "next" else 1,
                        steps=[dict(index=0, result=result, service="memory")])
        return {}

    def test_reuse_actor_only_for_same_pin(self):
        for n, (manifest, view, value) in enumerate(((FREE, "available_mib", 512),
                                                     (TOTAL, "total_mib", 4096),
                                                     (FREE, "available_mib", 512)), 1):
            self.assertEqual(self.broker.run(*manifest),
                             dict(id="org.demo.meter", view=view, value=value, task=f"app.{n}"))
            self.assertEqual(self.result, f"{view}.{value}")
        calls = self.api.call.call_args_list
        actors = ["app." + FREE[1], "app." + TOTAL[1]]
        self.assertEqual([c.kwargs for c in calls if c.args[0] == "enroll"],
                         [dict(id="desktop", kind="device"),
                          *(dict(id=actor, kind="user") for actor in actors)])
        self.assertEqual([c.kwargs for c in calls if c.args[0] == "grant"],
                         [dict(id=f"app.allow.{n}", task=f"app.{n}", actor=actor, service="memory")
                          for n, actor in enumerate([*actors, actors[0]], 1)])
        self.assertEqual(self.memory.call_count, 3)

    def test_pin_failure_blocks_any_later_dispatch(self):
        self.api.reset_mock()
        with self.assertRaises(ValueError):
            self.broker.run(FREE[0], TOTAL[1])
        with self.assertRaises(core.CoreError):
            self.broker.run(*FREE)
        self.api.call.assert_not_called()
        self.memory.assert_not_called()

    def test_uncertain_or_denied_never_retries(self):
        for fault in ("enroll", "grant", "submit", "claim", "index", "check",
                      "finish", "inspect", "receipt", "next"):
            with self.subTest(fault=fault):
                self.fault = None
                broker = Broker(self.api)
                self.fault = fault
                self.memory.reset_mock()
                with self.assertRaises(core.CoreError):
                    broker.run(*FREE)
                self.assertEqual(self.memory.call_count, int(fault in ("finish", "inspect", "receipt", "next")))
                self.api.reset_mock()
                with self.assertRaises(core.CoreError):
                    broker.run(*TOTAL)
                self.api.call.assert_not_called()

    def test_bad_sample_never_finishes(self):
        for pair in ((4, True), (0, 0), (3, 4), (4, -1)):
            broker = Broker(self.api)
            self.memory.return_value = pair
            self.api.reset_mock()
            for _ in range(2):
                with self.assertRaises(core.CoreError):
                    broker.run(*TOTAL)
            self.assertEqual(self.api.call.call_args.args, ("check",))


@unittest.skipUnless(os.getenv("PAOS_CORE_CLI"), "real Rust CLI required")
class RustBrokerTests(unittest.TestCase):
    def test_real_memory_and_two_views_on_shared_core(self):
        with TemporaryDirectory() as tmp, patch.object(core, "CLI", os.environ["PAOS_CORE_CLI"]):
            with core.Client(Path(tmp).resolve() / "core.db", "a" * 64) as api:
                broker = Broker(api)
                for n, (manifest, view) in enumerate(((FREE, "available_mib"),
                                                      (TOTAL, "total_mib"),
                                                      (FREE, "available_mib")), 1):
                    item = broker.run(*manifest)
                    self.assertIs(type(item["value"]), int)
                    self.assertGreaterEqual(item["value"], int(view == "total_mib"))
                    self.assertEqual(item, dict(id="org.demo.meter", view=view,
                                                value=item["value"], task=f"app.{n}"))
                    receipt = api.call("inspect", id=item["task"], receipts=True)
                    self.assertEqual(receipt["result"], f"{view}.{item['value']}")
                    with self.assertRaises(core.Denied):
                        api.call("check", id=item["task"], index=0)
                status = api.call("status")
                self.assertEqual((status["principals"], status["services"], status["tasks"]), (3, 1, 3))
