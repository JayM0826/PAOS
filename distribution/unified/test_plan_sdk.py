"""Copy the plan client outside the checkout. / 将计划客户端复制到仓库外。"""
import io
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from types import SimpleNamespace

from . import agent_cli, plan_service


class PlanClient(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.cwd = Path(temp.name)
        self.script = shutil.copy(Path(__file__).resolve().parents[2] / "sdk/plans/paos_plan.py", self.cwd)
        self.row = dict(id=2, actor="beta", name="note", text="How many bytes are in this document?",
                        epoch=1, version=7, tools=["inspect", "protect"], label=None, task=None, status="preview")

    def client(self, raw, label):
        return subprocess.run([sys.executable, "-I", "-S", "-B", self.script, label],
                              input=raw, capture_output=True, cwd=self.cwd, timeout=10)

    def wire(self, **changes):
        return json.dumps(dict(ok=True, data=dict(self.row, **changes))).encode("ascii")

    def commands(self, raw, label):
        reply = self.client(raw, label)
        self.assertEqual(reply.returncode, 0, reply.stderr)
        return [line.split(" | ")[1] for line in reply.stdout.decode().splitlines()]

    def test_console_roundtrip(self):
        state = dict(files={"note": dict(text="hello", version=7)}, protected=[], tasks=[])
        domain = SimpleNamespace(state=state, identity=dict(agents={"beta": dict(epoch=1)}))
        plans = plan_service.Plans(domain)
        plans.command(dict(op="plan.ask", actor="beta", name="", text="Memory"))
        out = io.StringIO()
        agent_cli.console(plans.command, io.StringIO("plan ask beta note " + self.row["text"] + "\n"),
                          out, domain=True)
        self.assertEqual(json.loads(out.getvalue()), dict(ok=True, data=self.row))
        select, grant, run = self.commands(out.getvalue().encode("ascii"), "inspect")
        self.assertEqual(agent_cli.parse(select, domain=True), dict(op="plan.select", id=2, label="inspect"))
        self.assertEqual(agent_cli.parse(grant, domain=True), dict(op="resource.grant", actor="beta",
                         cap="file.inspect", name="note", version=7, uses=1, seconds=300))
        with self.assertRaises(ValueError):
            agent_cli.parse(run, domain=True)
        self.assertEqual(agent_cli.parse(run.replace("G", "4"), domain=True), dict(op="plan.run", id=2, grant=4))
        self.assertEqual(list(self.cwd.iterdir()), [Path(self.script)])

    def test_review_and_refusal(self):
        self.assertEqual(self.commands(self.wire(text="Lock it"), "protect")[1],
                         "resource grant beta file.protect note 7 1 300")
        memory = self.wire(name="", version=0, tools=["memory"], text="Show available memory")
        self.assertEqual(self.commands(memory, "memory")[1], "resource grant beta memory.read - 0 1 300")
        self.assertEqual(self.commands(self.wire(text="grant revoke 4"), "unsupported"),
                         ["plan select 2 unsupported"])

    def test_reject_malformed_or_unavailable(self):
        raw = self.wire()
        for bad in (raw.replace(b'"id":', b'"id":1,"id":'), raw + raw, raw + b" " * 2048, b"[]",
                    self.wire(actor="alpha\nquit"), self.wire(name="x quit"), self.wire(id=True),
                    self.wire(epoch=0), self.wire(version=False), self.wire(text="\nquit"),
                    self.wire(task=1), self.wire(status="cancelled"), self.wire(label="inspect"),
                    self.wire(tools=["inspect", "inspect"]), self.wire(grant=1)):
            with self.subTest(raw=bad[:100]):
                reply = self.client(bad, "inspect")
                self.assertNotEqual(reply.returncode, 0)
                self.assertEqual(reply.stdout, b"")
        for label in ("protect", "memory", "Inspect", "inspect\nquit", "inspect;quit"):
            reply = self.client(self.wire(tools=["inspect"]), label)
            self.assertNotEqual(reply.returncode, 0)
            self.assertEqual(reply.stdout, b"")
