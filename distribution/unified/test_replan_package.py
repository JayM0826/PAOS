"""A paused survey survives a file edit and an SDK upgrade. / 巡检跨文档变更与应用升级恢复。"""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from ..assistant import core
from . import agent_cli, agent_core, agent_store, domain_service


APP = "org.demo.stat"
V1 = "127fa170cf1183cd0a5f446d59afa86a55392d41f007660fbf294f7994dc502d"
V2 = "60ef21e533c9aeef153113c138f46eb8283da984fc1471129cf109205c0bebac"


def build_external(version, pin):
    # Only the single-file SDK travels outside the checkout. / 仓库外仅复制单文件 SDK。
    with TemporaryDirectory() as folder:
        shutil.copy(Path(__file__).resolve().parents[2] / "sdk/apps/paos_app.py", folder)

        def sdk(*args):
            return subprocess.check_output(
                [sys.executable, "-I", "-S", "-B", "paos_app.py", *args],
                cwd=folder, env={}, text=True, timeout=15)

        sdk("build", APP, str(version), "file.inspect", "--program",
            f"value {version+1} *", "-o", "app.json")
        return sdk("serial", "app.json", "--pin", pin).splitlines()


@unittest.skipUnless(sys.platform == "linux" and os.getenv("PAOS_CORE_CLI"), "Linux + Rust Core")
class ReplanPackage(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(core, "CLI", os.environ["PAOS_CORE_CLI"]))
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.path = self.root / "domain.img"
        self.path.write_bytes(agent_store.blank())

    @contextmanager
    def boot(self):
        with agent_store.Store(self.path) as store, agent_core.Runtime(self.root) as runtime:
            self.domain = domain_service.Domain(store, runtime)
            try:
                yield
            finally:
                self.domain.close()

    def ask(self, line, *, denied=False):
        reply = self.domain.user(agent_cli.parse(line, domain=True))
        if denied:
            self.assertEqual(reply, dict(ok=False, error="denied"), line)
        else:
            self.assertIs(reply["ok"], True, (line, reply))
            return reply["data"]

    def install(self, version, pin):
        lines = build_external(version, pin)
        for line in lines[:-1]:
            self.assertIs(self.ask(line), True)
        self.assertEqual(self.ask(lines[-1]), dict(id=APP, version=version,
                         pin=pin, cap="file.inspect", kind="wasm"))

    def review(self):
        # Pass snapshots as data. Never execute the suggested text.
        # 仅传递快照，禁止执行建议文本。
        rows = [self.ask("goal show 1"), self.ask("resource list")]
        payload = "".join(json.dumps(dict(ok=True, data=row), separators=(",", ":")) + "\n"
                          for row in rows)
        with TemporaryDirectory() as folder:
            shutil.copy(Path(__file__).resolve().parents[2] / "sdk/replan/paos_replan.py", folder)
            return subprocess.check_output(
                [sys.executable, "-I", "-S", "-B", "paos_replan.py"], input=payload,
                cwd=folder, env={}, text=True, timeout=15).strip()

    def test_upgrade_and_resume(self):
        with self.boot():
            self.ask("file put note hello")
            self.install(1, V1)
            first = self.ask(f"pkg run {APP} {V1} note")
            self.assertEqual(first, dict(n=1, id=APP, version=1, pin=V1, cap="file.inspect",
                                        name="note", revision=1, status="done", reading=5, result=10))
            self.ask("goal submit alpha survey note")
            self.ask("resource grant alpha memory.read - 0 2 3600")
            self.ask("resource grant alpha file.inspect note 1 2 3600")
            self.ask("resource grant alpha file.protect note 1 1 3600")
            self.ask("goal step 1 1")
            self.ask("goal step 1 2")
            memory = self.ask("task receipt 1")
            self.assertEqual(memory["cap"], "memory.read")
            self.assertEqual(self.ask("task receipt 2")["result"], first["reading"])

            self.ask("file put note revised")
            self.install(2, V2)
            self.ask(f"pkg run {APP} {V1} note", denied=True)
            self.ask("goal step 1 3", denied=True)
            self.assertEqual(self.review(), "Review | goal replan 1 2")
            paused = self.ask("goal replan 1 2")
            self.assertEqual(paused["version"], 2)
            self.assertEqual(paused["tasks"], [1])
            self.assertEqual(paused["superseded"], [2])
            self.assertEqual(paused["status"], "paused")

        with self.boot():
            self.assertEqual(self.ask("goal show 1"), paused)
            self.assertEqual(self.ask("pkg history"), [first])
            self.ask(f"pkg run {APP} {V1} note", denied=True)
            self.assertEqual(self.review(), "Review file.inspect | goal step 1 G")
            self.ask("goal step 1 2", denied=True)
            self.ask("resource grant alpha file.inspect note 2 1 3600")
            self.ask("resource grant alpha file.protect note 2 1 3600")
            self.ask("goal step 1 4")
            self.assertEqual(self.review(), "Review file.protect | goal step 1 G")
            done = self.ask("goal step 1 5")
            self.assertEqual(done, dict(paused, tasks=[1, 3, 4], status="done"))
            self.assertEqual(self.ask("file protected"), ["note"])
            # A separate operator approval, independent of the agent grants.
            # 单独批准应用读取，不复用智能体授权。
            before = self.ask("grant list")
            second = self.ask(f"pkg run {APP} {V2} note")
            self.assertEqual(second, dict(first, n=2, pin=V2, version=2, revision=2, reading=7, result=21))
            self.assertEqual(self.ask("grant list"), before)
            self.assertEqual([g["remaining"] for g in before], [1, 1, 1, 0, 0])

        with self.boot():
            self.ask("goal step 1 1", denied=True)
            self.assertEqual(self.ask("goal show 1"), done)
            self.assertEqual(self.ask("pkg history"), [first, second])
            self.assertEqual(self.ask("task receipt 1"), memory)
            self.assertEqual(self.ask("task receipt 2")["result"], first["reading"])
            self.assertEqual(self.ask("task receipt 3")["result"], second["reading"])
            self.assertEqual(self.ask("task receipt 4")["result"], 1)
            self.assertEqual(len(self.ask("task list")), 4)
