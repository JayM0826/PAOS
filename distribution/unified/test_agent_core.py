"""Private Core admission and settlement. / 私有核心准入与结算。"""

import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from ..assistant import core
from .agent_core import Runtime


MEM = "memory.read"
FILE = "file.inspect"
PROTECT = "file.protect"


class AdmissionTests(unittest.TestCase):
    def setUp(self):
        self.directory = self.enterContext(TemporaryDirectory())
        client = self.enterContext(patch.object(core, "Client"))
        self.api = client.return_value.__enter__.return_value
        self.fault = ""
        self.api.proc.poll.return_value = None
        self.api.call.side_effect = self.reply
        self.runtime = self.enterContext(Runtime(self.directory))
        self.callback = Mock(return_value=25)

    def reply(self, op, **fields):
        if op == self.fault:
            raise core.Denied()
        if op == "claim":
            return dict(index=False if self.fault == "index" else 0, service="agent." + MEM)
        if op == "inspect":
            return dict(state="DONE", next=True if self.fault == "next" else 1, result="25",
                        steps=[dict(index=0, service="agent." + MEM, result="25")])
        return {}

    def test_dead_process_blocks_dispatch(self):
        self.assertTrue(self.runtime.healthy)
        self.assertTrue(self.runtime.approve(1, MEM))
        self.api.proc.poll.return_value = 0
        self.assertFalse(self.runtime.healthy)
        self.assertIsNone(self.runtime.execute(1, MEM, self.callback))
        self.callback.assert_not_called()

    def test_exact_inputs_and_authority(self):
        for n, cap in ((True, MEM), (0, MEM), (1.0, MEM), (1, "memory.write"), (1, [])):
            self.assertFalse(self.runtime.approve(n, cap))
        self.assertIsNone(self.runtime.execute(1, MEM, self.callback))
        self.assertTrue(self.runtime.approve(1, MEM))
        self.assertFalse(self.runtime.approve(1, FILE))
        self.assertFalse(self.runtime.revoke(1, FILE))
        self.assertIsNone(self.runtime.execute(1, FILE, self.callback))
        self.assertTrue(self.runtime.revoke(1, MEM))
        self.assertIsNone(self.runtime.execute(1, MEM, self.callback))
        self.callback.assert_not_called()

    def test_reentrant_call_and_reissue_blocked(self):
        def read():
            self.assertIsNone(self.runtime.execute(1, MEM, self.callback))
            self.assertFalse(self.runtime.approve(2, MEM))
            return 25
        self.assertTrue(self.runtime.approve(1, MEM))
        self.assertEqual(self.runtime.execute(1, MEM, read), 25)
        self.assertFalse(self.runtime.approve(1, FILE))
        self.assertTrue(self.runtime.approve(2, FILE))
        self.callback.assert_not_called()

    def test_check_precedes_callback(self):
        self.assertTrue(self.runtime.approve(1, MEM))
        self.fault = "check"
        self.assertIsNone(self.runtime.execute(1, MEM, self.callback))
        self.callback.assert_not_called()

    def test_bad_claim(self):
        self.assertTrue(self.runtime.approve(1, MEM))
        self.fault = "index"
        self.assertIsNone(self.runtime.execute(1, MEM, self.callback))
        self.callback.assert_not_called()

    def test_bad_receipt_seals_session(self):
        self.assertTrue(self.runtime.approve(1, MEM))
        self.fault = "next"
        self.assertIsNone(self.runtime.execute(1, MEM, self.callback))
        self.assertIsNone(self.runtime.execute(1, MEM, self.callback))
        self.assertFalse(self.runtime.approve(2, MEM))
        self.callback.assert_called_once_with()


@unittest.skipUnless(os.getenv("PAOS_CORE_CLI"), "reviewed local Rust Core required")
class RustTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(core, "CLI", os.environ["PAOS_CORE_CLI"]))
        self.directory = self.enterContext(TemporaryDirectory())

    def test_same_process_revoke_and_cold_boot(self):
        callback = Mock(return_value=8)
        with Runtime(self.directory) as runtime:
            process = runtime._api.proc
            self.assertTrue(runtime.approve(1, MEM))
            self.assertTrue(runtime.approve(2, FILE))
            self.assertTrue(runtime.approve(3, FILE))
            self.assertTrue(runtime.revoke(3, FILE))
            self.assertIsNone(runtime.execute(3, FILE, callback))
            self.assertEqual(runtime.execute(2, FILE, callback), 8)
            self.assertEqual(runtime.execute(1, MEM, callback), 8)
            self.assertIsNone(runtime.execute(1, MEM, callback))
            self.assertTrue(runtime.approve(4, MEM))
            self.assertIs(runtime._api.proc, process)
            self.assertIsNone(process.poll())
        self.assertEqual(process.poll(), 0)
        self.assertEqual(list(Path(self.directory).iterdir()), [])
        with Runtime(self.directory) as fresh:
            self.assertIsNone(fresh.execute(4, MEM, callback))
            self.assertTrue(fresh.approve(4, MEM))
            self.assertEqual(fresh.execute(4, MEM, callback), 8)
        self.assertEqual(callback.call_count, 3)

    def test_per_capability_results_and_lifecycle(self):
        runtime = Runtime(self.directory)
        self.assertFalse(runtime.healthy)
        with runtime:
            self.assertTrue(runtime.healthy)
            self.assertTrue(runtime.approve(1, MEM))
            self.assertEqual(runtime.execute(1, MEM, lambda: 0), 0)
            for n, value in enumerate((0, 1, 80, 81, True), 2):
                self.assertTrue(runtime.approve(n, FILE))
                result = runtime.execute(n, FILE, Mock(return_value=value))
                self.assertEqual(result, value if n in (3, 4) else None)
        self.assertFalse(runtime.healthy)

    def test_protection_is_distinct_and_only_accepts_integer_one(self):
        with Runtime(self.directory) as runtime:
            self.assertFalse(runtime.approve(1, "file.unprotect"))
            self.assertTrue(runtime.approve(1, FILE))
            callback = Mock(return_value=1)
            self.assertIsNone(runtime.execute(1, PROTECT, callback))
            self.assertTrue(runtime.approve(2, PROTECT))
            self.assertTrue(runtime.revoke(2, PROTECT))
            self.assertIsNone(runtime.execute(2, PROTECT, callback))
            callback.assert_not_called()
            self.assertTrue(runtime.approve(3, PROTECT))
            self.assertEqual(runtime.execute(3, PROTECT, callback), 1)
            self.assertIsNone(runtime.execute(3, PROTECT, callback))
            callback.assert_called_once_with()
            receipt = runtime._api.call("inspect", id="task.3", receipts=True)
            self.assertEqual(receipt["steps"], [
                dict(index=0, service="agent.file.protect", result="1")])
            for n, value in enumerate((True, 1.0, "1", 0, 2, -1), 4):
                self.assertTrue(runtime.approve(n, PROTECT))
                self.assertIsNone(runtime.execute(n, PROTECT, Mock(return_value=value)))
                receipt = runtime._api.call("inspect", id=f"task.{n}", receipts=True)
                self.assertEqual(receipt["state"], "UNKNOWN")

    def test_callback_failure_never_replays(self):
        with Runtime(self.directory) as runtime:
            for n, value in enumerate((False, True, 2**63, -1, "1", RuntimeError()), 1):
                callback = Mock(side_effect=[value])
                self.assertTrue(runtime.approve(n, MEM))
                self.assertIsNone(runtime.execute(n, MEM, callback))
                self.assertIsNone(runtime.execute(n, MEM, callback))
                callback.assert_called_once_with()
                receipt = runtime._api.call("inspect", id=f"task.{n}", receipts=True)
                self.assertEqual(receipt["state"], "UNKNOWN")

    def test_core_revoked_without_host_knowledge(self):
        with Runtime(self.directory) as runtime:
            self.assertTrue(runtime.approve(1, FILE))
            runtime._api.call("revoke", id="permit.1")
            callback = Mock(return_value=3)
            self.assertIsNone(runtime.execute(1, FILE, callback))
            callback.assert_not_called()
