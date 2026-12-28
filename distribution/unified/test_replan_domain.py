"""Real Linux peers, Rust Core and a reopened domain. / Linux 对端、Rust 核心与重开域卷。"""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from copy import deepcopy
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from ..assistant import core
from . import agent_core, agent_store, domain_identity, domain_service


@unittest.skipUnless(sys.platform == "linux" and os.getenv("PAOS_CORE_CLI"), "Linux + Rust Core")
class ReplanDomain(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(core, "CLI", os.environ["PAOS_CORE_CLI"]))
        self.clock = self.enterContext(patch.object(domain_identity, "_now", return_value=1000))
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.path = self.root / "domain.img"
        self.path.write_bytes(agent_store.blank())
        self.calls = []

    @contextmanager
    def boot(self, goal=None):
        with agent_store.Store(self.path) as store, agent_core.Runtime(self.root) as runtime:
            execute = runtime.execute

            def trace(n, cap, read):
                self.calls.append((n, cap))
                return execute(n, cap, read)

            runtime.execute = trace
            self.d = domain_service.Domain(store, runtime)
            try:
                if goal:
                    self.put("hello")
                    self.ask("goal.submit", actor="alpha", goal=goal, name="note")
                yield
            finally:
                self.d.close()

    def ask(self, op, **fields):
        reply = self.d.user(dict(op=op, **fields))
        self.assertIs(reply["ok"], True, (op, reply))
        return reply["data"]

    def deny(self, op, **fields):
        self.assertEqual(self.d.user(dict(op=op, **fields)), dict(ok=False, error="denied"))

    def put(self, text):
        self.ask("file.put", name="note", text=text)

    def grant(self, cap, actor="alpha"):
        name = "" if cap == "memory.read" else "note"
        return self.ask("grant.issue", cap=cap, name=name, actor=actor, seconds=60, uses=2)["id"]

    def step(self, gid):
        return self.ask("goal.step", id=1, grant=gid)

    def test_two_revisions_retain_only_independent_read_across_restart(self):
        with self.boot("survey"):
            memory, inspect, protect = [self.grant(cap) for cap in self.ask("goal.show", id=1)["caps"]]
            self.assertEqual(self.step(memory)["tasks"], [1])
            self.assertEqual(self.step(inspect)["tasks"], [1, 2])
            self.put("seven!!")
            self.deny("goal.step", id=1, grant=protect)
            row = self.ask("goal.replan", id=1, version=2)
            self.assertEqual((row["tasks"], row["superseded"], row["status"]), ([1], [2], "paused"))
            row["superseded"].clear()
            self.deny("goal.step", id=1, grant=inspect)
            self.assertEqual(self.step(self.grant("file.inspect"))["tasks"], [1, 3])
            self.put("nine!!!!!")
            self.deny("goal.replan", id=1, version=2)
            row = self.ask("goal.replan", id=1, version=3)
            self.assertEqual((row["tasks"], row["superseded"]), ([1], [2, 3]))
            for history in ([], [1, 2], [2], [3, 2], [2, 2], [2, True], [2, 4], [2, 3.0]):
                forged = deepcopy(self.d.domain)
                forged["goals"][0]["superseded"] = history
                with self.assertRaises(ValueError):
                    domain_service.validate(forged)
            grants = [self.grant(cap) for cap in ("file.inspect", "file.protect")]
        with self.boot():
            self.assertEqual(self.ask("goal.show", id=1), row)
            self.deny("goal.step", id=1, grant=grants[1])
            self.step(grants[0])
            final = self.step(grants[1])
            self.assertEqual((final["tasks"], final["status"]), ([1, 4, 5], "done"))
            self.assertEqual(self.ask("file.protected"), ["note"])
            self.assertEqual([self.ask("task.receipt", id=i)["result"] for i in range(2, 6)], [5, 7, 9, 1])
            self.assertEqual([self.ask("task.access", id=i)["version"] for i in range(2, 6)], [1, 2, 3, 3])
        with self.boot():
            self.assertEqual(self.ask("goal.show", id=1), final)
            self.deny("goal.step", id=1, grant=grants[1])
            self.assertEqual(self.calls, list(enumerate(
                ["memory.read", "file.inspect", "file.inspect", "file.inspect", "file.protect"], 1)))
            self.assertEqual([g["remaining"] for g in self.ask("grant.list")], [1, 1, 2, 1, 1, 1])

    def test_status_never_delegates_or_takes_a_path(self):
        with self.boot():
            for kind in ("process", "network", "device"):
                req = dict(op="resource.status", kind=kind)
                self.assertEqual(self.ask(**req)["kind"], kind)
                self.assertFalse(self.d.as_agent("alpha", req)["ok"])
                self.deny(**req, path="/")
            self.deny("resource.status", kind="device.write")
            self.assertEqual(self.ask("task.list"), [])

    def test_guard_loses_entire_prefix_and_rechecks_grants(self):
        with self.boot("guard"):
            self.step(self.grant("file.inspect"))
            self.put("changed")
            row = self.ask("goal.replan", id=1, version=2)
            self.assertEqual((row["tasks"], row["superseded"], row["status"]), ([], [1], "preview"))
            revoked = self.grant("file.inspect")
            self.ask("grant.revoke", id=revoked)
            other = self.grant("file.inspect", "beta")
            expired = self.grant("file.inspect")
            self.deny("goal.step", id=1, grant=revoked)
            self.deny("goal.step", id=1, grant=other)
            self.clock.return_value = 1060
            self.deny("goal.step", id=1, grant=expired)
            self.assertEqual(self.ask("goal.show", id=1), row)
            self.assertEqual([g["remaining"] for g in self.ask("grant.list")], [1, 2, 2, 2])
            self.assertEqual(self.calls, [(1, "file.inspect")])

    def test_no_implicit_retarget_or_cross_epoch_resume(self):
        with self.boot("audit"):
            self.deny("goal.replan", id=1, version=1)
            self.put("v2")
            for version in (True, 2.0, "2", 0, 1, 3):
                self.deny("goal.replan", id=1, version=version)
            self.deny("goal.replan", id=1, version=2, actor="alpha")
            memory = self.grant("memory.read")
            self.deny("goal.step", id=1, grant=memory)
            for req in (dict(op="goal.replan", id=1, version=2), dict(op="goal.step", id=1, grant=memory)):
                self.assertFalse(self.d.as_agent("alpha", req)["ok"])
            row = self.ask("goal.replan", id=1, version=2)
            self.assertEqual((row["version"], row["tasks"], row["status"]), (2, [], "preview"))
            for gid in (True, 1.0, "1", 0, -1):
                self.deny("goal.step", id=1, grant=gid)
            self.deny("goal.step", id=1, grant=memory, version=2)
            self.ask("identity.rotate", actor="alpha")
            self.deny("goal.step", id=1, grant=self.grant("memory.read"))
            self.put("v3")
            self.deny("goal.replan", id=1, version=3)
            self.assertEqual(self.calls, [])

    def test_queued_work_cannot_be_stepped_or_replanned(self):
        with self.boot("guard"), self.d.lock:
            grants = [self.grant("file.inspect"), self.grant("file.protect")]
            self.ask("goal.start", id=1, grants=grants)
            self.deny("goal.step", id=1, grant=grants[0])
            self.put("changed")
            self.deny("goal.replan", id=1, version=2)
            self.ask("goal.cancel", id=1)
            self.deny("goal.replan", id=1, version=2)
            self.deny("goal.step", id=1, grant=grants[0])
            self.assertEqual(self.calls, [])

    def test_racing_replans_and_steps_have_one_winner(self):
        with self.boot("guard"), ThreadPoolExecutor(max_workers=2) as pool:
            self.put("updated")
            gid = self.grant("file.inspect")
            for req in (dict(op="goal.replan", id=1, version=2), dict(op="goal.step", id=1, grant=gid)):
                replies = list(pool.map(self.d.user, [dict(req), dict(req)]))
                self.assertEqual(sum(reply["ok"] for reply in replies), 1)
                self.assertIn(dict(ok=False, error="denied"), replies)
            self.assertEqual(self.calls, [(1, "file.inspect")])
            self.assertEqual(self.ask("grant.list")[0]["remaining"], 1)

    def test_lost_intent_ack_cannot_be_replanned_or_replayed(self):
        with self.boot("guard"):
            gid = self.grant("file.inspect")
            save = self.d.store.save

            def lose_ack(snapshot):
                save(snapshot)
                tasks = snapshot["base"]["tasks"]
                if tasks and tasks[-1]["status"] == "uncertain":
                    raise OSError("lost acknowledgement")

            with patch.object(self.d.store, "save", lose_ack):
                reply = self.d.user(dict(op="goal.step", id=1, grant=gid))
                self.assertEqual(reply, dict(ok=False, error="uncertain"))
        with self.boot():
            self.assertEqual(self.ask("goal.show", id=1)["status"], "uncertain")
            self.deny("goal.step", id=1, grant=gid)
            self.put("changed")
            self.deny("goal.replan", id=1, version=2)
            self.assertEqual(self.ask("grant.list")[0]["remaining"], 1)
            self.assertEqual(self.calls, [])

    def test_lost_replan_ack_restores_committed_revision_once(self):
        with self.boot("guard"):
            self.step(self.grant("file.inspect"))
            self.put("second")
            save = self.d.store.save

            def lose_ack(snapshot):
                save(snapshot)
                if snapshot["goals"][0]["version"] == 2:
                    raise OSError("lost replan acknowledgement")

            with patch.object(self.d.store, "save", lose_ack):
                self.assertEqual(self.d.user(dict(op="goal.replan", id=1, version=2)),
                                 dict(ok=False, error="uncertain"))
        with self.boot():
            self.deny("goal.replan", id=1, version=2)
            self.assertEqual(self.ask("goal.show", id=1)["superseded"], [1])
            self.assertEqual(self.calls, [(1, "file.inspect")])
            self.assertEqual(self.step(self.grant("file.inspect"))["tasks"], [2])
