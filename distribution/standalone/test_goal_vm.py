"""Offline controls for the survey replay harness. / 委托巡检验收的离线对照。"""
from io import StringIO
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import time
import unittest
from unittest.mock import Mock, patch

from distribution.constellation.machines import Failure
from distribution.unified import agent_cli, agent_store
from . import agent_vm, goal_vm as d


class Controls(unittest.TestCase):
    def test_poll_only(self):
        row = dict(id=1, actor="alpha", goal="survey", name="note", version=1,
                   caps=d._CAPS, tasks=[1, 2, 3], status="done")
        ask = Mock(side_effect=[dict(status="queued"), dict(status="running"), row])
        with patch.object(time, "sleep"):
            self.assertEqual(d._settle(ask, time.monotonic()+5), row)
        self.assertEqual([call.args for call in ask.call_args_list], [("goal show 1",)]*3)
        for fields in (dict(status="uncertain"), dict(status="cancelled"), dict(actor="beta"),
                       dict(tasks=[True, 2, 3]), dict(tasks=[2, 1, 3]), dict(version=2)):
            with self.subTest(fields=fields), self.assertRaises(Failure):
                d._settle(Mock(return_value=dict(row, **fields)), time.monotonic()+5)

    def test_expired(self):
        ask = Mock()
        with self.assertRaises(Failure):
            d._settle(ask, 0)
        ask.assert_not_called()


@unittest.skipUnless(sys.platform == "linux" and os.geteuid() != 0, "ordinary Linux user")
class Sessions(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())) / "goal"
        self.effects = []
        self.fault = None

    def boot(self, fd, disk, folder, exercise):
        from distribution.unified import domain_service

        def execute(n, cap, read):
            self.effects.append((n, cap))
            return 512 if cap == "memory.read" else read()

        def request(process, end, text):
            out = StringIO()
            agent_cli.console(service.user, StringIO(text + "\n"), out, domain=True)
            reply = json.loads(out.getvalue())
            if self.fault == "replay" and text == d._START and not reply["ok"]:
                return dict(ok=True, data=True)
            if self.fault == "binding" and text == "task access 2":
                reply["data"]["grant"] = 1
            return reply

        with agent_store.Store(self.root / "agent.img") as store:
            runtime = Mock(healthy=True)
            runtime.execute.side_effect = execute
            service = domain_service.Domain(store, runtime)
            try:
                with patch.object(agent_vm, "_request", request), \
                        patch.object(agent_vm, "_line", return_value=b"PAOS EXIT agent 0"):
                    boot = exercise(Mock(), time.monotonic()+10)
            finally:
                service.close()
            if self.fault == "disk" and folder.name == "restore":
                saved = store.load()
                saved["base"]["files"]["note"]["text"] = "other"
                store.save(saved)
            return boot

    def sessions(self):
        with patch.object(agent_vm.shared_vm, "_image", return_value=9), \
                patch.object(agent_vm, "_launch", side_effect=self.boot):
            return d.run(None, "a"*64, self.root)

    def test_single_execution_two_sessions(self):
        report = self.sessions()
        first, second = report["boots"]
        self.assertEqual(self.effects, list(enumerate(d._CAPS, 1)))
        self.assertEqual(first["tasks"], second["tasks"])
        self.assertEqual([t["result"] for t in second["tasks"]], [512, 5, 1])
        self.assertEqual(first["goal"], second["goal"])
        saved = (self.root / "report.json").read_text()
        self.assertEqual(json.loads(saved), report)
        with agent_store.Store(self.root / "agent.img") as store:
            identity = store.load()["identity"]
        for label in [identity["owner"]] + [item["id"] for item in identity["agents"].values()]:
            self.assertNotIn(label, saved)

    def test_reject_changed_disk(self):
        self.fault = "disk"
        with self.assertRaisesRegex(Failure, "goal journal mismatch"):
            self.sessions()
        self.assertFalse((self.root / "report.json").exists())

    def test_reject_repeat(self):
        self.fault = "replay"
        with self.assertRaisesRegex(Failure, "expected denial"):
            self.sessions()

    def test_reject_wrong_grant(self):
        self.fault = "binding"
        with self.assertRaisesRegex(Failure, "task access 2"):
            self.sessions()
