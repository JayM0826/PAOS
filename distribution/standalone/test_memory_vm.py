"""Offline controls for memory triggers. / 记忆触发的离线对照。"""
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
from . import agent_vm, memory_vm as d


@unittest.skipUnless(sys.platform == "linux" and os.geteuid() != 0, "ordinary Linux user")
class Sessions(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())) / "watch"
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
            if self.fault == text or (self.fault == "forgotten" and text == "memory show alpha note"
                                      and not reply["ok"]):
                return dict(ok=True, data=True)
            if self.fault == "binding" and text == "task access 3":
                reply["data"]["grant"] = 2
            if self.fault == "result" and text == "task receipt 3":
                reply["data"]["result"] = 5
            if self.fault == "watch" and text == "memory show alpha note":
                reply["data"]["armed"] = True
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
            if self.fault == "disk" and folder.name == "create":
                saved = store.load()
                del saved["memories"]
                store.save(saved)
            if self.fault == "resurrection" and folder.name == "restore":
                saved = store.load()
                saved["memories"] = [dict(d._MEMORY, version=3, goal_id=1)]
                store.save(saved)
            return boot

    def sessions(self, label=None):
        with patch.object(agent_vm.shared_vm, "_image", return_value=9), \
                patch.object(agent_vm, "_launch", side_effect=self.boot):
            return d.run(None, "a"*64, self.root, label=label)

    def test_resume_only_changed_dependency(self):
        report = self.sessions()
        first, second = report["boots"]
        self.assertEqual(self.effects, list(enumerate(
            ("memory.read", "file.inspect", "file.inspect", "file.protect"), 1)))
        self.assertEqual(first["tasks"], second["tasks"][:2])
        self.assertEqual([t["result"] for t in second["tasks"]], [512, 5, 7, 1])
        self.assertEqual(first["goal"]["tasks"], [1, 2])
        self.assertEqual(second["goal"]["tasks"], [1, 3, 4])
        self.assertEqual(second["goal"]["superseded"], [2])
        self.assertEqual(second["remaining"], [1, 1, 1, 1])
        self.assertEqual(first["suggestion"], "fixture")
        self.assertGreaterEqual(first["idle"]["samples_at_first_query"], 3)
        self.assertGreaterEqual(first["idle"]["milliseconds"], 4000)
        self.assertIsNone(second["idle"])
        saved = (self.root / "report.json").read_text()
        self.assertEqual(json.loads(saved), report)
        with agent_store.Store(self.root / "agent.img") as store:
            identity = store.load()["identity"]
        for label in [identity["owner"]] + [item["id"] for item in identity["agents"].values()]:
            self.assertNotIn(label, saved)

    def reject(self, fault, message):
        self.fault = fault
        with self.assertRaisesRegex(Failure, message):
            self.sessions()
        self.assertFalse((self.root / "report.json").exists())

    def test_external_recheck_requires_full_review(self):
        report = self.sessions("recheck")
        for boot in report["boots"]:
            self.assertEqual(boot["suggestion"], "external_unverified")
        self.assertIn("goal replan 1 3", report["boots"][1]["commands"])

    def test_cannot_inject_model_command(self):
        for label in ("stop", "recheck\nquit", ["recheck"], True):
            with self.assertRaisesRegex(Failure, "unexpected plan label"):
                self.sessions(label)
        self.assertFalse(self.root.exists())

    def test_operator_tick_alone_is_not_idle_evidence(self):
        with patch("distribution.unified.domain_service.Thread"):
            self.reject(None, "resident idle observations missing")

    def test_stale_suggestion(self):
        self.reject("memory suggest alpha note 2 recheck", "expected rejection")

    def test_wrong_binding(self):
        self.reject("binding", "task access 3")

    def test_stale_inspection(self):
        self.reject("result", "wrong task result")

    def test_lost_record(self):
        self.reject("disk", "watch journal mismatch")

    def test_forgotten_record_reappeared_on_disk(self):
        self.reject("resurrection", "forgotten watch persisted")

    def test_arm_not_consumed(self):
        self.reject("watch", "memory show alpha note")

    def test_revoked_access(self):
        self.reject("resource call alpha 1", "expected rejection")

    def test_retained_after_forget(self):
        self.reject("forgotten", "expected rejection")
