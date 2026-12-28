"""Live discovery, scoped access and recovery with Rust Core. / 真实核心的资源发现、授权与恢复。"""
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
class ResourceDomain(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(core, "CLI", os.environ["PAOS_CORE_CLI"]))
        self.clock = self.enterContext(patch.object(domain_identity, "_now", return_value=1000))
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.path = self.root / "domain.img"
        self.path.write_bytes(agent_store.blank())
        self.inspect = dict(cap="file.inspect", name="note", version=1)
        self.protect = dict(self.inspect, cap="file.protect")
        self.memory = dict(cap="memory.read", name="", version=0)
        self.issue = dict(actor="beta", uses=2, seconds=60, **self.inspect)
        self.call = dict(actor="beta", grant=1)

    @contextmanager
    def boot(self):
        with agent_store.Store(self.path) as store, agent_core.Runtime(self.root) as runtime:
            self.domain = domain_service.Domain(store, runtime)
            try:
                yield
            finally:
                self.domain.close()

    def ask(self, op, **fields):
        reply = self.domain.user(dict(op=op, **fields))
        self.assertIs(reply["ok"], True, (op, reply))
        return reply["data"]

    def denied(self, op, **fields):
        self.assertEqual(self.domain.user(dict(op=op, **fields)), dict(ok=False, error="denied"))

    def test_discover_call_revoke_and_reboot(self):
        with self.boot():
            self.assertEqual(self.ask("resource.list"), [self.memory])
            self.ask("file.put", name="note", text="hello")
            self.assertCountEqual(self.ask("resource.list"), [self.memory, self.inspect, self.protect])
            self.assertEqual(self.ask("resource.grant", **self.issue), {"id": 1})
            receipt = self.ask("resource.call", **self.call)
            self.assertEqual(receipt, dict(id=1, cap="file.inspect", name="note", status="done", result=5))
            self.assertEqual(self.ask("task.access", id=1), dict(actor="beta", epoch=1, grant=1, version=1))
            self.ask("grant.revoke", id=1)
            self.denied("resource.call", **self.call)
        with self.boot():
            self.denied("resource.call", **self.call)
            self.assertEqual(self.ask("task.receipt", id=1), receipt)
            self.assertEqual(self.ask("task.list"), [receipt])
            grant, = self.ask("grant.list")
            self.assertTrue(grant["revoked"])
            self.assertEqual(grant["remaining"], 1)

    def test_stale_discovery_and_prior_grant_cannot_target_new_version(self):
        with self.boot():
            self.ask("file.put", name="note", text="hello")
            self.ask("resource.grant", **self.issue)
            self.ask("file.put", name="note", text="updated")
        with self.boot():
            self.denied("resource.grant", **self.issue)
            self.denied("resource.call", **self.call)
            self.assertEqual(self.ask("task.list"), [])
            self.assertEqual(self.ask("grant.list")[0]["remaining"], 2)
            current = dict(self.inspect, version=2)
            self.assertIn(current, self.ask("resource.list"))
            self.ask("resource.grant", **dict(self.issue, **current))
            self.assertEqual(self.ask("resource.call", actor="beta", grant=2)["result"], 7)

    def test_malformed_scope_and_impersonation_leave_no_draft(self):
        with self.boot():
            self.ask("file.put", name="note", text="hello")
            for invalid in (dict(version=True), dict(version=1.0), dict(name="missing"),
                            dict(cap="file.delete"), dict(uses=0), dict(seconds=True),
                            dict(actor=[]), dict(cap="memory.read"), dict(epoch=1)):
                self.denied("resource.grant", **dict(self.issue, **invalid))
            self.assertEqual(self.ask("grant.list"), [])
            self.ask("resource.grant", **self.issue)
            for req in (dict(op="resource.list"), dict(op="resource.grant", **self.issue),
                        dict(op="resource.call", **self.call)):
                self.assertFalse(self.domain.as_agent("beta", req)["ok"])
            for invalid in (dict(actor="alpha"), dict(grant=True), dict(grant=0),
                            dict(grant=2), dict(cap="file.protect"), dict(name="other")):
                self.denied("resource.call", **dict(self.call, **invalid))
            self.assertEqual(self.ask("task.list"), [])
            grant, = self.ask("grant.list")
            self.assertEqual(grant["remaining"], 2)

    def test_protection_disappears_until_owner_unlocks(self):
        with self.boot():
            self.ask("file.put", name="note", text="hello")
            scope = dict(self.issue, **self.protect)
            self.ask("resource.grant", **scope)
            self.assertEqual(self.ask("resource.call", **self.call)["result"], 1)
            self.denied("file.put", name="note", text="changed")
        with self.boot():
            self.assertNotIn(self.protect, self.ask("resource.list"))
            self.denied("resource.grant", **scope)
            self.denied("resource.call", **self.call)
            self.assertEqual(self.ask("grant.list")[0]["remaining"], 1)
            self.ask("file.unprotect", name="note")
            self.assertIn(self.protect, self.ask("resource.list"))

    def test_single_memory_use_has_one_winner(self):
        with self.boot():
            self.ask("resource.grant", **dict(self.issue, uses=1, **self.memory))
            with ThreadPoolExecutor(max_workers=2) as pool:
                replies = list(pool.map(self.domain.user, [dict(op="resource.call", **self.call) for _ in range(2)]))
            self.assertCountEqual([r["ok"] for r in replies], [True, False])
            self.assertIn(dict(ok=False, error="denied"), replies)
            task, = self.ask("task.list")
            self.assertEqual(task["cap"], "memory.read")
            self.assertGreaterEqual(task["result"], 0)
        with self.boot():
            self.denied("resource.call", **self.call)
            self.assertEqual(self.ask("grant.list")[0]["remaining"], 0)

    def test_expiry_and_epoch_changes_survive_restart(self):
        with self.boot():
            self.ask("file.put", name="note", text="hello")
            self.ask("resource.grant", **self.issue)
            self.ask("resource.grant", **dict(self.issue, actor="alpha", seconds=120))
            self.ask("identity.rotate", actor="alpha")
            self.clock.return_value = 1060
            self.denied("resource.call", **self.call)
        self.clock.return_value = 1059
        with self.boot():
            self.denied("resource.call", **self.call)
            self.clock.return_value = 1061
            self.denied("resource.call", actor="alpha", grant=2)
            self.assertEqual(self.ask("task.list"), [])
            self.assertEqual([g["remaining"] for g in self.ask("grant.list")], [2, 2])

    def test_lost_intent_ack_charges_once_without_dispatch_or_replay(self):
        with self.boot():
            self.ask("file.put", name="note", text="hello")
            self.ask("resource.grant", **dict(self.issue, uses=1, **self.protect))
            store = self.domain.store
            save = store.save

            def lose_ack(snapshot):
                save(snapshot)
                tasks = snapshot["base"]["tasks"]
                if tasks and tasks[0]["status"] == "uncertain":
                    raise OSError("lost acknowledgement")

            with patch.object(store, "save", lose_ack), patch.object(self.domain.core, "execute") as execute:
                self.assertEqual(self.domain.user(dict(op="resource.call", **self.call)),
                                 dict(ok=False, error="uncertain"))
                execute.assert_not_called()
        with self.boot():
            self.assertEqual(self.ask("task.show", id=1)["status"], "uncertain")
            self.denied("task.receipt", id=1)
            self.denied("resource.call", **self.call)
            self.assertEqual(self.ask("grant.list")[0]["remaining"], 0)
            self.assertEqual(self.ask("file.protected"), [])
