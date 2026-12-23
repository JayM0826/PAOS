"""Isolated task demonstration. / 隔离待办演示。"""

from dataclasses import replace
import json
import os
from pathlib import Path
import socket
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from . import provider, report_service, task_action, trial_service
from .budget import Ledger
from .runtime import Target


def packet(label):
    message = dict(role="assistant", content=label)
    return json.dumps(dict(choices=[dict(index=0, finish_reason="stop", message=message)],
                           usage=dict(prompt_tokens=48, completion_tokens=2))).encode()


@unittest.skipUnless(os.name == "posix", "private POSIX directory")
class Tasks(unittest.TestCase):
    def setUp(self):
        for obj, name in ((socket, "getaddrinfo"), (socket.socket, "connect")):
            guard = self.enterContext(patch.object(obj, name, side_effect=AssertionError))
            self.addCleanup(guard.assert_not_called)
        self.read = self.enterContext(patch.object(trial_service.operator, "_read_key",
                                                   return_value="dummy"))
        self.post = self.enterContext(patch.object(provider, "_post", return_value=packet("review_memory")))
        base = Path(self.enterContext(TemporaryDirectory())).resolve()
        folder = base / "private"
        folder.mkdir(mode=0o700)
        self.path = str(folder / "ledger")
        self.target = Target("https://api.example.org/v1/chat/completions", "sample", "v1", 1000, 2000)
        quote = report_service.run_report(self.target, "low")
        self.grant = trial_service.Approval(quote["config"], 1, 1000, "sample", self.path,
                                            str(base / "unused"), True, True)
        self.confirm = Mock(side_effect=lambda proposal: proposal["confirm"])

    def execute(self):
        return task_action.run_task(self.target, "low", self.grant, self.confirm)

    def test_demo_create_reopen_void_and_block_replay(self):
        row = self.execute()
        self.assertEqual((row["state"], row["action"]), ("OPEN", "review_memory"))
        self.assertEqual(task_action.list_tasks(self.path), (row,))
        self.assertEqual(self.confirm.call_args.args[0]["effect"], "create_local_todo")
        self.assertEqual(Ledger(self.path, 1000).remaining(), 948)
        with self.assertRaises(ValueError):
            task_action.void_task(self.path, row["id"], approve=1)
        self.assertEqual(task_action.void_task(self.path, row["id"], approve=True), "VOID")
        self.assertEqual(task_action.list_tasks(self.path), (dict(row, state="VOID"),))
        with self.assertRaises(ValueError):
            self.execute()
        with self.assertRaises(ValueError):
            task_action.void_task(self.path, row["id"], approve=True)
        self.post.assert_called_once()
        self.read.assert_called_once()

    def test_missing_half_never_recreated(self):
        self.execute()
        self.read.reset_mock()
        self.post.reset_mock()
        self.grant = replace(self.grant, invocation="another")
        for path in (Path(self.path), Path(self.path + ".tasks")):
            backup = path.with_suffix(".saved")
            path.rename(backup)
            with self.assertRaises(ValueError):
                self.execute()
            self.assertFalse(path.exists())
            backup.rename(path)
        self.read.assert_not_called()
        self.post.assert_not_called()

    def test_other_generation_cannot_use_sidecar(self):
        row = self.execute()
        self.read.reset_mock()
        self.post.reset_mock()
        Path(self.path).rename(self.path + ".saved")
        Ledger(self.path, 1000)
        with self.assertRaises(ValueError):
            self.execute()
        with self.assertRaises(ValueError):
            task_action.list_tasks(self.path)
        with self.assertRaises(ValueError):
            task_action.void_task(self.path, row["id"], approve=True)
        self.read.assert_not_called()
        self.post.assert_not_called()

    def test_ledger_swapped_after_selection(self):
        original = report_service.run_report

        def swap(*args, **kwargs):
            if kwargs.get("_ledger") is not None:
                Path(self.path).rename(self.path + ".saved")
                Ledger(self.path, 1000)
            return original(*args, **kwargs)

        with patch.object(report_service, "run_report", side_effect=swap), self.assertRaises(ValueError):
            self.execute()
        self.read.assert_not_called()
        self.post.assert_not_called()

    def test_sidecar_lost_after_reservation(self):
        def remove(_):
            Path(self.path + ".tasks").rename(self.path + ".saved")
            return "dummy"
        self.read.side_effect = remove
        with self.assertRaises(ValueError):
            self.execute()
        self.post.assert_not_called()
        self.assertFalse(Path(self.path + ".tasks").exists())
        self.assertEqual(Ledger(self.path, 1000).state("sample"), "STARTED")

    def test_normal_only_monitor(self):
        proposal = report_service.run_report(self.target, "normal")
        grant = replace(self.grant, approve_config=proposal["config"])
        self.post.return_value = packet("monitor")
        row = task_action.run_task(self.target, "normal", grant, self.confirm)
        self.assertEqual(row["action"], "monitor")

    def test_review_refusal_preserves_charge(self):
        self.confirm.side_effect = lambda proposal: True
        with self.assertRaises(ValueError):
            self.execute()
        self.assertEqual(task_action.list_tasks(self.path), ())
        self.assertEqual(Ledger(self.path, 1000).state("sample"), "SETTLED")

    def test_late_confirmation_denied(self):
        clock = Mock()
        clock.monotonic.side_effect = [10, 310]
        with patch.object(task_action, "time", clock), self.assertRaises(ValueError):
            self.execute()
        self.assertEqual(task_action.list_tasks(self.path), ())

    def test_offline_or_bad_grant(self):
        for grant in (None, replace(self.grant, approve_transfer=False),
                      replace(self.grant, key_file=self.path + ".tasks"),
                      replace(self.grant, approve_config=self.target.config)):
            with self.assertRaises(ValueError):
                task_action.run_task(self.target, "low", grant, self.confirm)
        self.post.assert_not_called()
        self.read.assert_not_called()

    def test_fabricated_receipt_has_no_settlement(self):
        quote = report_service.run_report(self.target, "low")
        forged = dict(scope="external", state="SETTLED", config=quote["config"], unit="micro-USD",
                      advice="review_memory", charge=52, remaining=948)
        with patch.object(report_service, "run_report", side_effect=[quote, forged]):
            with self.assertRaises(ValueError):
                self.execute()
        self.confirm.assert_not_called()
        self.assertEqual(task_action.list_tasks(self.path), ())

    def test_uncertain_and_invalid_advice_never_reach_review(self):
        self.post.side_effect = [TimeoutError(), packet("monitor"), packet("run command")]
        for i in range(3):
            self.grant = replace(self.grant, invocation=str(i))
            with self.assertRaises(ValueError):
                self.execute()
        self.confirm.assert_not_called()
        self.assertEqual(task_action.list_tasks(self.path), ())
        self.assertEqual(Ledger(self.path, 1000).state("0"), "STARTED")
        self.assertEqual(self.post.call_count, 3)


if __name__ == "__main__":
    unittest.main(verbosity=2)
