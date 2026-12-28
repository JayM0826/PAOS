"""Offline controls for the two-boot plan trial. / 双启动计划验收的离线对照。"""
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
from . import agent_vm, plan_vm as d


class Inputs(unittest.TestCase):
    def test_unexpected_suggestions_stop_before_launch(self):
        with patch.object(agent_vm, "_sessions") as sessions:
            for label in ("", "protect", "unsupported", "inspect\nquit", ["inspect"], True):
                with self.subTest(label=label), self.assertRaises(Failure):
                    d.run(None, "a"*64, None, label=label)
            sessions.assert_not_called()

    def test_cli_rejects_duplicate_label(self):
        with patch.object(d, "run") as run, self.assertRaises(ValueError):
            d.main(["image", "output", "--sha256", "a"*64, "--label", "inspect", "--label", "inspect"])
        run.assert_not_called()


@unittest.skipUnless(sys.platform == "linux" and os.geteuid() != 0, "ordinary Linux user")
class Sessions(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())) / "plan"
        self.effects = []
        self.fault = None

    def boot(self, fd, disk, folder, exercise):
        from distribution.unified import domain_service

        def execute(n, cap, read):
            self.effects.append((n, cap))
            return read()

        def request(process, end, text):
            out = StringIO()
            agent_cli.console(service.user, StringIO(text + "\n"), out, domain=True)
            reply = json.loads(out.getvalue())
            if self.fault == (folder.name, text):
                return dict(ok=True, data=True)
            return reply

        with agent_store.Store(self.root / "agent.img") as store:
            runtime = Mock(healthy=True)
            runtime.execute.side_effect = execute
            service = domain_service.Domain(store, runtime)
            try:
                with patch.object(agent_vm, "_request", request), \
                        patch.object(agent_vm, "_line", return_value=b"PAOS EXIT agent 0"):
                    boot = exercise(Mock(), time.monotonic()+30)
            finally:
                service.close()
            if self.fault == "disk" and folder.name == "restore":
                saved = store.load()
                saved["identity"]["grants"][0]["revoked"] = False
                store.save(saved)
            return boot

    def sessions(self, label=None):
        with patch.object(agent_vm.shared_vm, "_image", return_value=9), \
                patch.object(agent_vm, "_launch", side_effect=self.boot):
            return d.run(None, "a"*64, self.root, label=label)

    def test_single_execution_two_sessions(self):
        report = self.sessions()
        first, second = report["boots"]
        self.assertEqual(self.effects, [(1, "file.inspect")])
        self.assertEqual(first["tasks"], second["tasks"])
        self.assertEqual(second["tasks"][0]["result"], 5)
        for boot in (first, second):
            self.assertEqual(boot["suggestion"], "fixture")
            self.assertEqual(boot["remaining"], 2)
            self.assertTrue(boot["revoked_denied"])
        self.assertIn("plan cancel 2", first["commands"])
        self.assertIn("plan select 3 unsupported", first["commands"])
        saved = (self.root / "report.json").read_text()
        self.assertEqual(json.loads(saved), report)
        with agent_store.Store(self.root / "agent.img") as store:
            identity = store.load()["identity"]
        for label in [identity["owner"]] + [item["id"] for item in identity["agents"].values()]:
            self.assertNotIn(label, saved)

    def test_external_suggestion_is_unverified(self):
        for boot in self.sessions("inspect")["boots"]:
            self.assertEqual(boot["suggestion"], "external_unverified")

    def reject(self, fault, message):
        self.fault = fault
        with self.assertRaisesRegex(Failure, message):
            self.sessions()
        self.assertFalse((self.root / "report.json").exists())

    def test_reject_lost_revocation(self):
        self.reject("disk", "plan journal mismatch")

    def test_reject_cancelled_success(self):
        self.reject(("create", "plan run 2 1"), "expected denial")

    def test_reject_unsupported_success(self):
        self.reject(("create", "plan run 3 1"), "expected denial")

    def test_reject_revoked_success(self):
        self.reject(("restore", "plan run 1 1"), "expected denial")

    def test_reject_invalid_receipt(self):
        self.reject(("restore", "task receipt 1"), "unexpected reply")


if __name__ == "__main__":
    unittest.main()
