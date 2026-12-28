"""Offline controls for the resource boot harness. / 资源启动验证的离线对照。"""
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
from . import agent_vm, resource_vm as d


class Catalog(unittest.TestCase):
    def test_exact_discovery(self):
        memory = dict(cap="memory.read", name="", version=0)
        inspect = dict(cap="file.inspect", name="note", version=1)
        protect = dict(inspect, cap="file.protect")
        d._catalog([protect, inspect, memory], 1)
        for last in (memory, protect, dict(inspect, name="other"), dict(inspect, version=True),
                     dict(inspect, version=2), dict(inspect, text="hello")):
            with self.subTest(last=last), self.assertRaises(Failure):
                d._catalog([memory, protect, last], 1)


@unittest.skipUnless(sys.platform == "linux" and os.geteuid() != 0, "ordinary Linux user")
class Sessions(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())) / "resource"
        self.fault = None
        self.effects = []

    def boot(self, fd, disk, folder, exercise):
        from distribution.unified import domain_service

        def execute(n, cap, read):
            self.effects.append((n, cap))
            return read()

        def request(process, end, text):
            out = StringIO()
            agent_cli.console(service.user, StringIO(text + "\n"), out, domain=True)
            reply = json.loads(out.getvalue())
            if folder.name == "restore" and self.fault == text:
                return dict(ok=True, data=True)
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
                saved["identity"]["grants"][0]["revoked"] = False
                store.save(saved)
            return boot

    def sessions(self):
        with patch.object(agent_vm.shared_vm, "_image", return_value=9), \
                patch.object(agent_vm, "_launch", side_effect=self.boot):
            return d.run(None, "a"*64, self.root)

    def test_single_execution_two_sessions(self):
        report = self.sessions()
        first, second = report["boots"]
        self.assertEqual(self.effects, [(1, "file.inspect")])
        self.assertEqual(first["tasks"], second["tasks"])
        self.assertEqual(first["remaining"], [2])
        self.assertEqual(second["remaining"], [2, 3])
        self.assertEqual(second["tasks"][0]["result"], 5)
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

    def test_reject_lost_revocation(self):
        self.reject("disk", "resource journal mismatch")

    def test_reject_revoked_success(self):
        self.reject(d._CALL, "expected denial")

    def test_reject_stale_success(self):
        self.reject("resource call alpha 2", "expected denial")

    def test_reject_invalid_receipt(self):
        self.reject("task receipt 1", "unexpected reply")


if __name__ == "__main__":
    unittest.main()
