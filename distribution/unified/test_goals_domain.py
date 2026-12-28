"""Resident goals with a real Rust Core and private volume. / 常驻目标、真实核心与私有卷。"""
from contextlib import contextmanager
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from threading import Event
import time
import unittest
from unittest.mock import patch

from ..assistant import core
from . import agent_core, agent_store, domain_identity, domain_service


@unittest.skipUnless(sys.platform == "linux" and os.getenv("PAOS_CORE_CLI"), "Linux + Rust Core")
class ResidentGoals(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(core, "CLI", os.environ["PAOS_CORE_CLI"]))
        self.clock = self.enterContext(patch.object(domain_identity, "_now", return_value=1000))
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.path = self.root / "domain.img"
        self.path.write_bytes(agent_store.blank())
        self.dispatches = []

    @contextmanager
    def boot(self):
        with agent_store.Store(self.path) as store, agent_core.Runtime(self.root) as runtime:
            execute = runtime.execute

            def record(n, cap, read):
                self.dispatches.append((n, cap))
                return execute(n, cap, read)

            runtime.execute = record
            self.domain = domain_service.Domain(store, runtime)
            try:
                yield
            finally:
                self.domain.close()

    def ask(self, op, **fields):
        reply = self.domain.user(dict(op=op, **fields))
        self.assertIs(reply["ok"], True, (op, reply))
        return reply["data"]

    def grant(self, cap, actor="alpha"):
        name = "" if cap == "memory.read" else "note"
        return self.ask("grant.issue", actor=actor, cap=cap, name=name, uses=2, seconds=60)["id"]

    def preview(self, goal="guard", actor="alpha"):
        self.ask("file.put", name="note", text="hello")
        row = self.ask("goal.submit", actor=actor, goal=goal, name="note")
        self.assertEqual(row["id"], 1)
        self.assertEqual(self.ask("file.protected"), [])
        self.assertEqual(self.ask("task.list"), [])
        return row

    def wait_for(self, expected):
        end = time.monotonic() + 20
        while True:
            row = self.ask("goal.show", id=1)
            if row["status"] == expected:
                return row
            self.assertIn(row["status"], ("running", "queued"), row)
            self.assertLess(time.monotonic(), end, row)
            time.sleep(.02)

    def denied(self, grants):
        # A known mismatch can be rejected before enqueue or by the worker.
        # 已知不匹配可在入队前拒绝，也可由工作线程拦截。
        reply = self.domain.user(dict(op="goal.start", id=1, grants=grants))
        if reply["ok"]:
            self.wait_for("blocked")
        else:
            self.assertEqual(reply["error"], "denied")
        self.assertEqual(self.ask("file.protected"), [])
        self.assertFalse(any(t["status"] in ("done", "uncertain") for t in self.ask("task.list")))
        self.assertTrue(all(g["remaining"] == 2 for g in self.ask("grant.list")))

    def test_survey_receipts_survive_reboot_without_replay(self):
        caps = ["memory.read", "file.inspect", "file.protect"]
        with self.boot():
            self.assertEqual(self.preview("survey", "beta")["caps"], caps)
            grants = [self.grant(cap, "beta") for cap in caps]
            self.ask("goal.start", id=1, grants=grants)
            row = self.wait_for("done")
            self.assertEqual(row["tasks"], [1, 2, 3])
            tasks = [self.ask("task.receipt", id=n) for n in row["tasks"]]
            self.assertEqual([t["cap"] for t in tasks], caps)
            self.assertGreaterEqual(tasks[0]["result"], 0)
            self.assertEqual([t["result"] for t in tasks[1:]], [5, 1])
            for n, gid in zip(row["tasks"], grants):
                access = self.ask("task.access", id=n)
                self.assertEqual((access["actor"], access["grant"]), ("beta", gid))
        with self.boot():
            self.assertEqual(self.ask("goal.show", id=1), row)
            self.assertEqual(self.ask("file.protected"), ["note"])
            self.assertFalse(self.domain.user(dict(op="file.put", name="note", text="changed"))["ok"])
            self.assertFalse(self.domain.user(dict(op="goal.start", id=1, grants=grants))["ok"])
            self.assertEqual(self.ask("task.list"), tasks)
            self.assertEqual([g["remaining"] for g in self.ask("grant.list")], [1, 1, 1])

    def test_revoked_first_grant_blocks_later_protection(self):
        with self.boot():
            self.preview()
            grants = [self.grant("file.inspect"), self.grant("file.protect")]
            self.ask("grant.revoke", id=grants[0])
            self.denied(grants)

    def test_new_grants_cannot_retarget_an_old_preview(self):
        with self.boot():
            self.preview()
            self.ask("file.put", name="note", text="replacement")
            self.denied([self.grant("file.inspect"), self.grant("file.protect")])

    def test_new_epoch_cannot_inherit_a_previous_goal(self):
        with self.boot():
            self.preview()
            self.ask("identity.rotate", actor="alpha")
        with self.boot():
            self.denied([self.grant("file.inspect"), self.grant("file.protect")])

    def test_expired_grants_cannot_start_an_audit(self):
        with self.boot():
            self.preview("audit")
            grants = [self.grant("memory.read"), self.grant("file.inspect")]
            self.clock.return_value = 1060
            self.denied(grants)

    def test_other_actor_grants_and_agent_self_start_denied(self):
        with self.boot():
            self.preview()
            grants = [self.grant("file.inspect", "beta"), self.grant("file.protect", "beta")]
            for actor in ("alpha", "beta"):
                self.assertFalse(self.domain.as_agent(actor, dict(op="goal.start", id=1, grants=grants))["ok"])
            self.denied(grants)

    def test_audit_after_reboot_requires_explicit_start(self):
        with self.boot():
            self.preview("audit")
            grants = [self.grant("memory.read"), self.grant("file.inspect")]
        with self.boot():
            self.assertEqual(self.ask("task.list"), [])
            self.assertEqual(self.dispatches, [])
            self.ask("goal.start", id=1, grants=grants)
            self.assertEqual(self.wait_for("done")["tasks"], [1, 2])
            self.assertEqual(self.dispatches, [(1, "memory.read"), (2, "file.inspect")])
            self.assertEqual(self.ask("task.receipt", id=2)["result"], 5)
            self.assertEqual(self.ask("file.protected"), [])
            self.assertEqual([g["remaining"] for g in self.ask("grant.list")], [1, 1])

    def interrupt_guard(self, at):
        with self.boot():
            self.preview()
            grants = [self.grant("file.inspect"), self.grant("file.protect")]
            committed = Event()
            store = self.domain.store
            save = store.save

            def lose_ack(obj):
                # Persist the real snapshot, then lose its acknowledgement.
                # 先真实提交快照，再丢弃应答。
                save(obj)
                tasks = obj["base"]["tasks"]
                if tasks and tasks[0]["status"] == at and not committed.is_set():
                    committed.set()
                    raise OSError("goal acknowledgement lost")

            with patch.object(store, "save", lose_ack):
                self.ask("goal.start", id=1, grants=grants)
                self.assertTrue(committed.wait(20), at)
        return grants

    def test_uncertain_first_intent_blocks_every_resume(self):
        grants = self.interrupt_guard("uncertain")
        with self.boot():
            self.assertEqual(self.ask("goal.show", id=1)["status"], "uncertain")
            self.assertEqual(self.ask("task.show", id=1)["status"], "uncertain")
            for attempt in (grants, grants[1:]):
                self.assertFalse(self.domain.user(dict(op="goal.start", id=1, grants=attempt))["ok"])
            self.assertEqual([g["remaining"] for g in self.ask("grant.list")], [1, 2])
            self.assertEqual(self.ask("file.protected"), [])
            self.assertEqual(self.dispatches, [])

    def test_committed_prefix_resumes_only_remaining_step(self):
        grants = self.interrupt_guard("done")
        with self.boot():
            self.assertEqual(self.ask("goal.show", id=1)["status"], "paused")
            self.assertEqual(self.ask("task.receipt", id=1)["result"], 5)
            self.assertEqual(self.ask("file.protected"), [])
            self.assertEqual(self.dispatches, [(1, "file.inspect")])
            self.assertFalse(self.domain.user(dict(op="goal.start", id=1, grants=grants))["ok"])
            self.ask("goal.start", id=1, grants=grants[1:])
            self.assertEqual(self.wait_for("done")["tasks"], [1, 2])
            self.assertEqual(self.dispatches, [(1, "file.inspect"), (2, "file.protect")])
            self.assertEqual(self.ask("file.protected"), ["note"])
            self.assertEqual([g["remaining"] for g in self.ask("grant.list")], [1, 1])

    def test_expiry_during_preview_survives_rollback(self):
        with self.boot():
            grants = [self.grant(c) for c in self.preview()["caps"]]
            self.clock.side_effect = [1059, 1059, 1060]
            req = dict(op="goal.start", id=1, grants=grants)
            self.assertFalse(self.domain.user(req)["ok"])
            self.clock.side_effect = None
            self.clock.return_value = 1059
        with self.boot():
            self.assertEqual(self.domain.identity["clock"], 1060)
            self.assertFalse(self.domain.user(req)["ok"])
            self.assertEqual(self.ask("task.list"), [])

    def test_expiry_at_peer_admission(self):
        with self.boot():
            grants = [self.grant(c) for c in self.preview()["caps"]]
            invoke = domain_service.domain_peer.invoke

            def expire(*args):
                self.clock.return_value = 1060
                return invoke(*args)

            with patch.object(domain_service.domain_peer, "invoke", expire):
                self.ask("goal.start", id=1, grants=grants)
                self.wait_for("preview")
            self.assertEqual(self.ask("task.list"), [])
            self.assertEqual([g["remaining"] for g in self.ask("grant.list")], [2, 2])
        with self.boot():
            self.assertEqual(self.domain.identity["clock"], 1060)
