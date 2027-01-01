"""Shared planner/console contract. / 共享规划与控制台契约。"""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    from controller import Controller
finally:
    sys.path.pop(0)


class Guest:
    """Exercise the controller without granting ambient authority. / 不默认授权。"""
    def __init__(self):
        self.rows = [dict(id="org.demo.memory", tool="sample.mem", cap="resources.read", pin="a" * 64),
                     dict(id="org.demo.count", tool="sample.count", cap="process.read", pin="b" * 64)]
        self.allowed = False
        self.calls = []
        self.jobs = {}

    def call(self, *cmd):
        self.calls.append(cmd)
        match cmd:
            case ("tools",):
                return dict(ok=True, data=[r.copy() for r in self.rows])
            case ("dispatch", tool, pin):
                for row in self.rows:
                    if self.allowed and (row["tool"], row["pin"]) == (tool, pin):
                        n = len(self.jobs) + 1
                        self.jobs[str(n)] = dict(n=n, actor="ai", id=row["id"], pin=pin, status="running")
                        return dict(ok=True, data=n)
            case ("task", number) if number in self.jobs:
                return dict(ok=True, data=self.jobs[number].copy())
            case ("cancel", number) if self.jobs[number]["status"] == "running":
                self.jobs[number]["status"] = "cancelled"
                return dict(ok=True, data=True)
        return dict(ok=False, error="denied")


class ControllerTests(unittest.TestCase):
    goal = "plan 查看内存和进程数量"

    def setUp(self):
        self.vm = Guest()
        self.c = Controller(self.vm)

    def ok(self, cmd):
        reply = self.c.execute(cmd)
        self.assertTrue(reply["ok"], reply)
        return reply["data"]

    def denied(self, cmd):
        self.assertFalse(self.c.execute(cmd)["ok"])

    def test_reordered_proposal_and_completion(self):
        self.vm.allowed = True
        self.c = Controller(self.vm, lambda goal, caps: ["process.read", "resources.read"])
        proposal = self.ok(self.goal)
        self.assertEqual(proposal, self.vm.rows[::-1])
        self.assertEqual(self.vm.calls, [("tools",)])
        proposal[0]["pin"] = "c" * 64
        self.vm.rows.reverse()
        self.assertEqual(self.ok("next"), 1)
        self.denied("next")
        self.denied(self.goal)
        self.assertEqual(self.ok("task 1")["id"], "org.demo.count")
        self.vm.jobs["1"]["status"] = "done"
        self.assertEqual(self.ok("next"), 2)
        self.assertEqual(self.vm.jobs["2"]["id"], "org.demo.memory")
        self.vm.jobs["2"]["status"] = "done"
        self.denied("next")
        self.assertEqual(len(self.vm.jobs), 2)

    def test_denied_dispatch_drops_tail(self):
        self.ok(self.goal)
        self.denied("next")
        self.vm.allowed = True
        self.denied("next")
        self.assertEqual(self.vm.jobs, {})

    def test_replacement_rejected(self):
        self.vm.allowed = True
        self.ok(self.goal)
        self.vm.rows[0]["pin"] = "c" * 64
        self.denied("next")
        self.denied("next")
        self.assertFalse(self.vm.jobs)

    def test_wrong_task_receipt(self):
        self.vm.allowed = True
        self.ok(self.goal)
        self.ok("next")
        self.vm.jobs["1"].update(actor="owner", status="done")
        self.denied("next")
        self.assertEqual(len(self.vm.jobs), 1)

    def test_failure_stops_plan(self):
        self.vm.allowed = True
        self.ok(self.goal)
        self.ok("next")
        self.vm.jobs["1"]["status"] = "failed"
        self.denied("next")
        self.denied("next")
        self.assertEqual(len(self.vm.jobs), 1)

    def test_abort(self):
        self.vm.allowed = True
        self.ok(self.goal)
        self.ok("abort")
        self.denied("next")
        self.ok(self.goal)
        self.ok("next")
        self.ok("abort")
        self.denied("next")
        self.assertEqual(self.vm.jobs["1"]["status"], "cancelled")
        self.assertEqual(self.vm.calls.count(("cancel", "1")), 1)
        self.ok(self.goal)

    def test_commands_invalidate_tail(self):
        self.vm.allowed = True
        self.ok(self.goal)
        self.denied("revoke org.demo.memory ai")
        self.denied("next")
        self.ok(self.goal)
        self.denied("plan delete file")
        self.denied("next")
        self.assertFalse(self.vm.jobs)

    def test_invalid_syntax_and_reserved_commands(self):
        for cmd in ("", "   ", 'plan "unfinished', "plan", "next extra", "abort extra",
                    "dispatch sample.mem " + "a" * 64, "quit"):
            with self.subTest(cmd=cmd):
                self.denied(cmd)
        self.assertFalse(any(cmd[0] in ("dispatch", "quit") for cmd in self.vm.calls))

    def test_evicted_task_does_not_resume_old_steps(self):
        self.vm.allowed = True
        self.ok(self.goal)
        self.ok("next")
        self.vm.jobs.clear()
        self.denied("next")
        self.denied("next")
        self.ok(self.goal)
        self.assertFalse(self.vm.jobs)

    def test_unterminated_replacement_drops_old_proposal(self):
        self.vm.allowed = True
        self.ok(self.goal)
        self.denied('plan "unfinished')
        self.denied("next")
        self.assertFalse(self.vm.jobs)

    def test_no_replay_after_transport_loss(self):
        def lost(*args):
            raise EOFError

        self.ok(self.goal)
        self.vm.call = lost
        self.denied("next")
        self.assertTrue(self.c.closed)
        self.denied(self.goal)


if __name__ == "__main__":
    unittest.main()
