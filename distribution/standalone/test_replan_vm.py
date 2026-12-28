"""Offline controls for changed dependencies. / 依赖变化的离线对照。"""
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
from . import agent_vm, replan_vm as d


@unittest.skipUnless(sys.platform == "linux" and os.geteuid() != 0, "ordinary Linux user")
class Sessions(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())) / "replan"
        self.effects = []
        self.fault = None

    def boot(self, fd, disk, folder, exercise):
        from distribution.unified import domain_service, resource_status

        def execute(n, cap, read):
            self.effects.append((n, cap))
            return 512 if cap == "memory.read" else read()

        def request(process, end, text):
            out = StringIO()
            agent_cli.console(service.user, StringIO(text + "\n"), out, domain=True)
            reply = json.loads(out.getvalue())
            if self.fault == text:
                return dict(ok=True, data=True)
            if self.fault == "binding" and text == "task access 3":
                reply["data"]["grant"] = 2
            if self.fault == "result" and text == "task receipt 3":
                reply["data"]["result"] = 5
            if self.fault == "network" and text == "resource status network":
                reply["data"]["interfaces"] = True
            return reply

        def snapshot(kind):
            field = dict(process="threads", network="interfaces", device="block_devices")[kind]
            return {"kind": kind, field: 2}

        with agent_store.Store(self.root / "agent.img") as store:
            runtime = Mock(healthy=True)
            runtime.execute.side_effect = execute
            service = domain_service.Domain(store, runtime)
            try:
                with patch.object(agent_vm, "_request", request), \
                        patch.object(resource_status, "snapshot", snapshot), \
                        patch.object(agent_vm, "_line", return_value=b"PAOS EXIT agent 0"):
                    boot = exercise(Mock(), time.monotonic()+10)
            finally:
                service.close()
            if self.fault == "disk" and folder.name == "create":
                saved = store.load()
                saved["base"]["files"]["note"]["text"] = "other"
                store.save(saved)
            return boot

    def sessions(self):
        with patch.object(agent_vm.shared_vm, "_image", return_value=9), \
                patch.object(agent_vm, "_launch", side_effect=self.boot):
            return d.run(None, "a"*64, self.root)

    def test_resume_only_changed_dependency(self):
        report = self.sessions()
        first, second = report["boots"]
        self.assertEqual(self.effects, list(enumerate(
            ("memory.read", "file.inspect", "file.inspect", "file.protect"), 1)))
        self.assertEqual(first["tasks"], second["tasks"][:2])
        self.assertEqual([t["result"] for t in second["tasks"]], [512, 5, 11, 1])
        self.assertEqual(first["goal"]["tasks"], [1])
        self.assertEqual(second["goal"]["tasks"], [1, 3, 4])
        self.assertEqual(second["goal"]["superseded"], [2])
        self.assertEqual(second["remaining"], [1, 1, 2, 1, 1, 2])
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

    def test_stale_success(self):
        self.reject("goal step 1 3", "expected rejection")

    def test_revoked_success(self):
        self.reject("goal step 1 6", "expected rejection")

    def test_wrong_grant(self):
        self.reject("binding", "task access 3")

    def test_stale_inspection(self):
        self.reject("result", "wrong task result")

    def test_disk_mismatch(self):
        self.reject("disk", "replan journal mismatch")

    def test_invalid_counts(self):
        self.reject("network", "invalid status")
