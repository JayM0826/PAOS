"""Run the read-only goal reviewer outside PAOS. / 在仓库外运行只读目标审核器。"""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from . import agent_cli, goal_planner, resource_registry


class ReplanClient(unittest.TestCase):
    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        shutil.copy(Path(__file__).resolve().parents[2] / "sdk/replan/paos_replan.py", self.folder)
        self.goal = dict(id=1, actor="alpha", epoch=1, goal="survey", name="note", version=1,
                         caps=goal_planner.compile_goal("survey", "note"), tasks=[1, 2], status="paused")
        self.state = dict(files={"note": dict(version=2, text="hello")}, protected=[], tasks=[])

    def snapshots(self, rows=None, **changes):
        if rows is None:
            rows = resource_registry.discover(self.state)
        return b"".join(json.dumps(dict(ok=True, data=data)).encode("ascii") + b"\n"
                        for data in (dict(self.goal, **changes), rows))

    def run_client(self, raw):
        return subprocess.run([sys.executable, "-I", "-S", "-B", "paos_replan.py"],
                              input=raw, cwd=self.folder, capture_output=True, timeout=10)

    def review(self, **changes):
        result = self.run_client(self.snapshots(**changes))
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout.decode("ascii").strip()

    def test_fresh_process_each_step(self):
        self.assertEqual(self.review(), "Review | goal replan 1 2")
        self.assertEqual(agent_cli.parse("goal replan 1 2", domain=True),
                         dict(op="goal.replan", id=1, version=2))
        self.goal.update(version=2, superseded=[2], tasks=[1])
        self.assertEqual(self.review(), "Review file.inspect | goal step 1 G")
        command = self.review(tasks=[1, 3])
        self.assertEqual(command, "Review file.protect | goal step 1 G")
        with self.assertRaises(ValueError):
            agent_cli.parse(command.split(" | ")[1], domain=True)
        self.assertEqual([p.name for p in self.folder.iterdir()], ["paos_replan.py"])

    def test_other_goals(self):
        for goal, cap in (("audit", "memory.read"), ("guard", "file.inspect")):
            self.assertEqual(self.review(goal=goal, caps=goal_planner.compile_goal(goal, "note"),
                                         tasks=[], status="preview", version=2),
                             f"Review {cap} | goal step 1 G")

    def test_stop_on_invalid_or_unavailable_snapshots(self):
        rows = resource_registry.discover(self.state)
        raw = self.snapshots()
        for bad in (raw * 2, raw.splitlines()[0], raw + b" " * 12288, raw.replace(b'"id":', b'"id":1,"id":'),
                    self.snapshots(id=True), self.snapshots(version=3), self.snapshots(epoch=False),
                    self.snapshots(status="uncertain"), self.snapshots(status="queued"), self.snapshots(status="done"),
                    self.snapshots(status="cancelled"), self.snapshots(tasks=[1, 1]), self.snapshots(name="x\nquit"),
                    self.snapshots(caps=["file.protect"]), self.snapshots(grant=1),
                    self.snapshots(version=2, tasks=[1], superseded=[1]),
                    self.snapshots(version=2, tasks=[1], superseded=[]),
                    self.snapshots(rows[:-1]), self.snapshots(rows + rows),
                    self.snapshots(rows[:-1] + [dict(rows[-1], version=3)])):
            with self.subTest(data=bad[:180]):
                result = self.run_client(bad)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(result.stdout, b"")
