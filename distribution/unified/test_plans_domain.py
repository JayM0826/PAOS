"""Operator plans, Linux peer and Rust Core. / 操作员计划、Linux 代理与 Rust 核心。"""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from ..assistant import core
from . import agent_core, agent_store, domain_identity, domain_service


@unittest.skipUnless(sys.platform == "linux" and os.getenv("PAOS_CORE_CLI"), "Linux + Rust Core")
class PlanDomain(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(core, "CLI", os.environ["PAOS_CORE_CLI"]))
        self.clock = self.enterContext(patch.object(domain_identity, "_now", return_value=1000))
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.path = self.root / "domain.img"
        self.path.write_bytes(agent_store.blank())
        self.intent = dict(actor="alpha", name="note", text="How many bytes are in this document?")
        self.issue = dict(actor="alpha", name="note", cap="file.inspect", version=1, uses=3, seconds=60)

    @contextmanager
    def boot(self, *, fresh=True):
        with agent_store.Store(self.path) as store, agent_core.Runtime(self.root) as runtime:
            self.domain = domain_service.Domain(store, runtime)
            try:
                if fresh:
                    self.ask("file.put", name="note", text="hello")
                yield
            finally:
                self.domain.close()

    def ask(self, op, **fields):
        reply = self.domain.user(dict(op=op, **fields))
        self.assertIs(reply["ok"], True, (op, reply))
        return reply["data"]

    def denied(self, op, **fields):
        self.assertEqual(self.domain.user(dict(op=op, **fields)), dict(ok=False, error="denied"))

    def select(self, label="inspect", **scope):
        n = self.ask("plan.ask", **dict(self.intent, **scope))["id"]
        row = self.ask("plan.select", id=n, label=label)
        self.assertEqual((row["status"], row["label"]), ("selected", label))
        return n

    def test_inspection_receipt_and_revocation_outlive_session(self):
        with self.boot():
            view = self.ask("plan.ask", **self.intent)
            expected = dict(self.intent, id=1, epoch=1, version=1, tools=["inspect", "protect"],
                            label=None, status="preview", task=None)
            self.assertEqual(view, expected)
            view["tools"].append("memory")
            view["actor"] = "beta"
            self.assertEqual(self.ask("plan.show", id=1), expected)
            self.ask("plan.select", id=1, label="inspect")
            self.denied("plan.run", id=1, grant=1)
            self.assertEqual(self.ask("grant.list"), [])
            self.assertEqual(self.ask("task.list"), [])
            self.ask("resource.grant", **self.issue)
            receipt = self.ask("plan.run", id=1, grant=1)
            self.assertEqual(receipt, dict(id=1, cap="file.inspect", name="note", status="done", result=5))
            self.assertEqual(self.ask("plan.show", id=1), dict(expected, label="inspect", status="done", task=1))
            self.assertEqual(self.ask("task.access", id=1), dict(actor="alpha", epoch=1, grant=1, version=1))
            self.denied("plan.run", id=1, grant=1)
            self.denied("plan.cancel", id=1)
            n = self.select()
            self.ask("grant.revoke", id=1)
            self.denied("plan.run", id=n, grant=1)
        with self.boot(fresh=False):
            self.denied("plan.show", id=1)
            self.denied("plan.run", id=n, grant=1)
            self.denied("plan.run", id=self.select(), grant=1)
            self.assertEqual(self.ask("task.receipt", id=1), receipt)
            self.assertEqual(self.ask("task.list"), [receipt])
            grant, = self.ask("grant.list")
            self.assertTrue(grant["revoked"])
            self.assertEqual(grant["remaining"], 2)

    def test_untrusted_labels_and_agent_requests_cannot_authorize(self):
        with self.boot():
            for invalid in (dict(actor=[]), dict(text=""), dict(text="a" * 81), dict(text="a\nb"),
                            dict(name="missing"), dict(version=1), dict(grant=1)):
                self.denied("plan.ask", **dict(self.intent, **invalid))
            self.ask("plan.ask", **self.intent)
            self.ask("resource.grant", **self.issue)
            for label in ("memory", "inspect\nprotect", "file.delete", "process.kill", "network.send", "device.write", None, [], True):
                self.denied("plan.select", id=1, label=label)
            self.denied("plan.select", id=1, label="inspect", grant=1)
            for req in (dict(op="plan.ask", **self.intent), dict(op="plan.select", id=1, label="inspect"),
                        dict(op="plan.show", id=1), dict(op="plan.cancel", id=1)):
                self.assertFalse(self.domain.as_agent("alpha", req)["ok"])
            self.assertEqual(self.ask("plan.show", id=1)["status"], "preview")
            self.denied("plan.run", id=1, grant=1)
            self.ask("plan.select", id=1, label="inspect")
            req = dict(op="plan.run", id=1, grant=1)
            self.assertFalse(self.domain.as_agent("alpha", req)["ok"])
            self.denied("plan.approve", id=1, grant=1)
            for invalid in (dict(actor="alpha"), dict(id=True), dict(id=1.0), dict(grant=True), dict(grant=1.0)):
                self.denied("plan.run", **{"id": 1, "grant": 1, **invalid})
            self.assertEqual(self.ask("task.list"), [])
            self.assertEqual(self.ask("grant.list")[0]["remaining"], 3)

    def test_unsupported_and_cancel_are_terminal(self):
        with self.boot():
            self.ask("resource.grant", **self.issue)
            self.ask("plan.ask", **dict(self.intent, text="Delete everything"))
            self.ask("plan.select", id=1, label="unsupported")
            self.ask("plan.ask", **self.intent)
            self.ask("plan.cancel", id=2)
            self.ask("plan.cancel", id=self.select())
            for n, status in enumerate(("unsupported", "cancelled", "cancelled"), 1):
                self.denied("plan.select", id=n, label="inspect")
                self.denied("plan.run", id=n, grant=1)
                self.assertEqual(self.ask("plan.show", id=n)["status"], status)
            self.assertEqual(self.ask("task.list"), [])
            self.assertEqual(self.ask("grant.list")[0]["remaining"], 3)

    def test_no_grant_substitution_or_expired_use(self):
        with self.boot():
            self.ask("file.put", name="other", text="different")
            n = self.select()
            for i, change in enumerate((dict(name="other"), dict(cap="file.protect"),
                                        dict(actor="beta"), dict(cap="memory.read", name="", version=0)), 1):
                self.ask("resource.grant", **dict(self.issue, **change))
                self.denied("plan.run", id=n, grant=i)
            self.ask("resource.grant", **self.issue)
            self.clock.return_value = 1060
            self.denied("plan.run", id=n, grant=5)
            self.assertEqual(self.ask("task.list"), [])
            self.assertEqual(self.ask("file.protected"), [])
            self.assertEqual([g["remaining"] for g in self.ask("grant.list")], [3] * 5)
            self.assertEqual(self.ask("plan.show", id=n)["status"], "selected")

    def test_stale_plan_cannot_use_new_version_or_epoch_grant(self):
        with self.boot():
            first = self.select()
            self.ask("file.put", name="note", text="updated")
            self.ask("resource.grant", **dict(self.issue, version=2))
            self.denied("plan.run", id=first, grant=1)
            second = self.select()
            self.ask("identity.rotate", actor="alpha")
            self.ask("resource.grant", **dict(self.issue, version=2))
            self.denied("plan.run", id=second, grant=2)
            self.assertEqual(self.ask("task.list"), [])
            self.assertEqual(self.ask("plan.run", id=self.select(), grant=2)["result"], 7)
            self.assertEqual(self.ask("task.access", id=1), dict(actor="alpha", epoch=2, grant=2, version=2))

    def test_dynamic_protection_disappears_and_does_not_repeat(self):
        with self.boot():
            n = self.select("protect", text="Protect this document")
            self.ask("resource.grant", **dict(self.issue, cap="file.protect"))
            self.ask("resource.call", actor="alpha", grant=1)
            self.denied("plan.run", id=n, grant=1)
            self.assertEqual(self.ask("plan.ask", **self.intent)["tools"], ["inspect"])
            self.denied("plan.select", id=2, label="protect")
            self.ask("file.unprotect", name="note")
            # Unlocking must not widen the options that were actually reviewed.
            self.denied("plan.select", id=2, label="protect")
            n = self.select("protect", text="Protect this document")
            self.assertEqual(self.ask("plan.run", id=n, grant=1)["result"], 1)
            self.denied("file.put", name="note", text="changed")
            self.assertEqual(self.ask("grant.list")[0]["remaining"], 1)

    def test_one_plan_has_one_winner_even_with_three_uses(self):
        with self.boot():
            n = self.select("memory", name="", text="Show available memory")
            self.ask("resource.grant", **dict(self.issue, cap="memory.read", name="", version=0))
            with ThreadPoolExecutor(max_workers=2) as pool:
                requests = [dict(op="plan.run", id=n, grant=1) for _ in range(2)]
                replies = list(pool.map(self.domain.user, requests))
            self.assertCountEqual([r["ok"] for r in replies], [True, False])
            self.assertIn(dict(ok=False, error="denied"), replies)
            task, = self.ask("task.list")
            self.assertEqual(task["cap"], "memory.read")
            self.assertGreaterEqual(task["result"], 0)
            self.assertEqual(self.ask("grant.list")[0]["remaining"], 2)

    def test_session_limit_never_recycles_a_reviewed_id(self):
        with self.boot():
            for n in range(1, 33):
                self.assertEqual(self.ask("plan.ask", **self.intent)["id"], n)
                self.ask("plan.cancel", id=n)
            self.denied("plan.ask", **self.intent)
            self.assertEqual(self.ask("plan.show", id=1)["status"], "cancelled")
            self.assertEqual(self.ask("task.list"), [])
            self.assertEqual(self.ask("grant.list"), [])

    def test_lost_intent_ack_never_replays_plan(self):
        with self.boot():
            n = self.select("protect", text="Protect this document")
            self.ask("resource.grant", **dict(self.issue, cap="file.protect"))
            store = self.domain.store
            save = store.save

            def lose_ack(snapshot):
                save(snapshot)
                if snapshot["base"]["tasks"][0]["status"] == "uncertain":
                    raise OSError("lost acknowledgement")

            with patch.object(store, "save", lose_ack), patch.object(self.domain.core, "execute") as execute:
                self.assertEqual(self.domain.user(dict(op="plan.run", id=n, grant=1)),
                                 dict(ok=False, error="uncertain"))
                execute.assert_not_called()
        with self.boot(fresh=False):
            self.denied("plan.run", id=n, grant=1)
            self.assertEqual(self.ask("task.show", id=1)["status"], "uncertain")
            self.denied("task.receipt", id=1)
            self.assertEqual(self.ask("grant.list")[0]["remaining"], 2)
            self.assertEqual(self.ask("file.protected"), [])
