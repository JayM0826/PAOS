"""Resident queue with a fake Core, peer and disk. / 常驻队列，替身 Core、对端与卷。"""
from copy import deepcopy
import time
import unittest
from unittest.mock import Mock, patch

from . import agent_service, domain_identity, domain_peer, domain_service


class GoalRecovery(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(domain_identity, "_now", return_value=100))
        self.enterContext(patch.object(agent_service, "memory", return_value=(64, 40)))
        self.enterContext(patch.object(domain_peer, "invoke",
                                       lambda actor, req, dispatch: dispatch(actor, req)))
        self.disk = None
        self.service = None
        self.executed = []
        self.boot()
        self.issue("file.put", name="note", text="hello")
        for cap in ["memory.read", "file.inspect", "file.protect"]:
            self.issue("grant.issue", cap=cap, actor="alpha", uses=2, seconds=60,
                       name="" if cap == "memory.read" else "note")

    def tearDown(self):
        self.service.close()

    def boot(self):
        if self.service:
            self.service.close()

        def save(state):
            self.disk = deepcopy(state)

        def execute(n, cap, read):
            self.executed.append((n, cap))
            return read()

        store = Mock()
        store.load.side_effect = lambda: deepcopy(self.disk)
        store.save.side_effect = save
        core = Mock(healthy=True)
        core.approve.return_value = True
        core.execute.side_effect = execute
        self.service = domain_service.Domain(store, core)

    def issue(self, op, *, denied=False, **fields):
        reply = self.service.user(dict(op=op, **fields))
        self.assertIs(reply["ok"], not denied, (op, reply))
        return reply.get("data")

    def submit(self, goal="guard"):
        return self.issue("goal.submit", goal=goal, actor="alpha", name="note")["id"]

    def wait_idle(self):
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            with self.service.lock:
                if not self.service.goals.active:
                    self.assertFalse(self.service.stopped)
                    return
            time.sleep(.005)
        self.fail("goal queue did not drain")

    def interrupt(self, op, **fields):
        # Insert the exact owner command after receipt publication, before
        # the worker checks its next grant. / 首步结算后、次步检查前插入所有者命令。
        n = self.submit()
        worker = self.service.goals
        step = worker._step
        replies = []

        def interrupt_once(*args):
            result = step(*args)
            if not replies:
                replies.append(self.service.user(dict(op=op, **fields)))
            return result

        with patch.object(worker, "_step", interrupt_once):
            self.issue("goal.start", id=n, grants=[2, 3])
            self.wait_idle()
        self.assertEqual([reply["ok"] for reply in replies], [True])
        self.assertEqual(self.executed, [(1, "file.inspect")])
        self.assertEqual(self.issue("file.protected"), [])
        self.assertEqual([g["remaining"] for g in self.issue("grant.list")], [2, 1, 2])
        self.boot()
        self.wait_idle()
        self.assertEqual(self.executed, [(1, "file.inspect")])
        self.assertEqual(self.issue("goal.show", id=n)["tasks"], [1])

    def test_cancel_between_steps_survives_boot(self):
        self.interrupt("goal.cancel", id=1)
        self.assertEqual(self.issue("goal.show", id=1)["status"], "cancelled")
        self.issue("goal.start", id=1, grants=[3], denied=True)

    def test_revoke_between_steps_requires_explicit_resume(self):
        self.interrupt("grant.revoke", id=3)
        self.assertEqual(self.issue("goal.show", id=1)["status"], "paused")
        self.issue("goal.start", id=1, grants=[3], denied=True)
        gid = self.issue("grant.issue", actor="alpha", cap="file.protect",
                         name="note", uses=1, seconds=60)["id"]
        self.issue("goal.start", id=1, grants=[gid])
        self.wait_idle()
        self.assertEqual(self.executed, [(1, "file.inspect"), (2, "file.protect")])
        self.assertEqual(self.issue("file.protected"), ["note"])

    def test_never_retarget_when_version_changes(self):
        self.interrupt("file.put", name="note", text="again")
        gid = self.issue("grant.issue", actor="alpha", cap="file.protect",
                         name="note", uses=1, seconds=60)["id"]
        self.issue("goal.start", id=1, grants=[gid], denied=True)
        self.assertEqual(self.issue("grant.list")[-1]["remaining"], 1)

    def test_reboot_after_first_receipt_with_still_valid_grants(self):
        n = self.submit()
        worker = self.service.goals
        step = worker._step

        def stop_after_receipt(row, grants):
            step(row, grants)
            return False

        with patch.object(worker, "_step", stop_after_receipt):
            self.issue("goal.start", id=n, grants=[2, 3])
            self.wait_idle()
        self.boot()
        self.wait_idle()
        self.assertEqual(self.issue("goal.show", id=n)["status"], "paused")
        self.assertEqual(self.executed, [(1, "file.inspect")])
        self.assertEqual(self.issue("file.protected"), [])
        self.issue("goal.start", id=n, grants=[2, 3], denied=True)
        self.issue("goal.start", id=n, grants=[3])
        self.wait_idle()
        self.assertEqual(self.executed, [(1, "file.inspect"), (2, "file.protect")])

    def test_invalid_actor_or_injected_scope(self):
        for actor in ("owner", "gamma", [], 1):
            self.issue("goal.submit", actor=actor, goal="audit", name="note", denied=True)
        self.assertEqual(self.issue("goal.list"), [])
        n = self.submit()
        for injected in [dict(actor="beta"), dict(name="other"), dict(version=2)]:
            self.issue("goal.start", id=n, grants=[2, 3], denied=True, **injected)
        self.assertEqual(self.executed, [])

    def test_duplicate_start_and_cross_goal_receipt_reuse(self):
        for _ in range(2):
            n = self.submit("audit")
            with self.service.lock:
                self.issue("goal.start", id=n, grants=[1, 2])
                self.issue("goal.start", id=n, grants=[1, 2], denied=True)
            self.wait_idle()
            self.issue("goal.start", id=n, grants=[1, 2], denied=True)
        self.assertEqual(len(self.executed), 4)
        domain_service.validate(self.disk)
        forged = deepcopy(self.disk)
        a, b = forged["goals"]
        b["tasks"] = a["tasks"].copy()
        with self.assertRaises(ValueError):
            domain_service.validate(forged)
        swapped = deepcopy(self.disk)
        a, b = swapped["goals"]
        a["tasks"], b["tasks"] = b["tasks"], a["tasks"]
        with self.assertRaises(ValueError):
            domain_service.validate(swapped)
        orphan = deepcopy(self.disk)
        del orphan["goals"]
        with self.assertRaises(ValueError):
            domain_service.validate(orphan)
