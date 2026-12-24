"""Package-specific Rust grants and raw readings. / 逐包验证 Rust 授权与原始读数。"""

import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from ..assistant import core
from .agent_core import Runtime


PIN = "c" * 64
OTHER = "c" * 63 + "d"
MEM = "memory.read"
FILE = "file.inspect"


class AppContract(unittest.TestCase):
    def setUp(self):
        root = self.enterContext(TemporaryDirectory())
        client = self.enterContext(patch.object(core, "Client"))
        self.api = client.return_value.__enter__.return_value
        self.api.proc.poll.return_value = None
        self.api.call.return_value = {}
        self.runtime = self.enterContext(Runtime(root))
        self.api.call.reset_mock()
        self.callback = Mock(return_value=7)

    def test_invalid_input_never_touches_core(self):
        for n in (True, 1.0, -1, 0, 129, "1", []):
            self.assertIsNone(self.runtime.app_read(n, PIN, MEM, self.callback))
        for pin in ("", None, PIN.upper(), PIN + "\n", PIN[:-1], "z"*64, PIN.encode()):
            self.assertIsNone(self.runtime.app_read(1, pin, MEM, self.callback))
        for cap in ("file.protect", "file.unprotect", "agent.memory.read", [], None):
            self.assertIsNone(self.runtime.app_read(1, PIN, cap, self.callback))
        self.assertIsNone(self.runtime.app_read(1, PIN, FILE, None))
        self.api.call.assert_not_called()
        self.callback.assert_not_called()

    def test_agent_claim_cannot_authorize_app(self):
        def reply(op, **fields):
            if op == "claim":
                return dict(service="agent." + MEM, index=0)
            return {}

        self.api.call.side_effect = reply
        self.assertIsNone(self.runtime.app_read(1, PIN, MEM, self.callback))
        self.callback.assert_not_called()
        self.assertFalse(self.runtime.healthy)

    def test_failed_binding_has_no_fallback(self):
        self.api.call.side_effect = [{}, core.Denied()]
        self.assertIsNone(self.runtime.app_read(1, PIN, FILE, self.callback))
        self.assertIsNone(self.runtime.app_read(2, OTHER, FILE, self.callback))
        self.callback.assert_not_called()
        self.assertEqual(self.api.call.call_count, 2)
        self.api.call.assert_called_with("bind_identity", id="app." + PIN, fingerprint=PIN)


@unittest.skipUnless(os.getenv("PAOS_CORE_CLI"), "reviewed Linux Rust CLI required")
class AppRust(unittest.TestCase):
    def setUp(self):
        # Resolve the WSL tmpfs alias only for this fixture. / 仅在测试中解析共享内存目录别名。
        root = Path(self.enterContext(TemporaryDirectory(dir="/dev/shm"))).resolve()
        self.enterContext(patch.object(core, "CLI", os.environ["PAOS_CORE_CLI"]))
        self.runtime = self.enterContext(Runtime(root))
        self.api = self.runtime._api

    def test_isolated_devices_receipts_and_legacy_namespace(self):
        runtime = self.runtime
        self.assertTrue(runtime.approve(1, FILE))
        self.assertEqual(runtime.app_read(1, PIN, FILE, lambda: 80), 80)
        self.assertEqual(runtime.execute(1, FILE, lambda: 4), 4)
        self.assertEqual(runtime.app_read(2, OTHER, MEM, lambda: 0), 0)
        self.assertEqual(runtime.app_read(3, OTHER, MEM, lambda: 1337), 1337)
        self.assertEqual(runtime.app_read(4, PIN, FILE, lambda: 1), 1)
        for pin in (PIN, OTHER):
            self.assertEqual(self.api.call("verify_identity", id="app." + pin,
                                           epoch=1, fingerprint=pin), {})
        for task, service, result in (("task.1", "agent." + FILE, "4"),
                                     ("app.task.1", "app." + PIN + "." + FILE, "80"),
                                     ("app.task.2", "app." + OTHER + "." + MEM, "0"),
                                     ("app.task.3", "app." + OTHER + "." + MEM, "1337")):
            receipt = self.api.call("inspect", id=task, receipts=True)
            self.assertEqual(receipt["steps"], [dict(index=0, service=service, result=result)])
        callback = Mock(return_value=5)
        self.assertIsNone(runtime.app_read(1, OTHER, MEM, callback))
        self.assertIsNone(runtime.app_read(1, PIN, FILE, callback))
        callback.assert_not_called()

    def test_invalid_read_is_interrupted_and_never_replayed(self):
        for n, (cap, value) in enumerate(((MEM, True), (MEM, 2**63), (MEM, -1),
                                          (FILE, 81), (FILE, 0), (FILE, RuntimeError())), 1):
            read = Mock(side_effect=[value])
            pin = PIN if cap == MEM else OTHER
            self.assertIsNone(self.runtime.app_read(n, pin, cap, read))
            self.assertIsNone(self.runtime.app_read(n, pin, cap, read))
            read.assert_called_once_with()
            result = self.api.call("inspect", id=f"app.task.{n}", receipts=True)
            self.assertEqual(result["state"], "UNKNOWN")

    def test_package_cannot_switch_capabilities_even_after_interruption(self):
        for n, pin, first, second in ((1, PIN, MEM, FILE), (4, OTHER, FILE, MEM)):
            self.assertIsNone(self.runtime.app_read(n, pin, first, lambda: -1))
            before = self.api.call("status")
            read = Mock(return_value=7)
            self.assertIsNone(self.runtime.app_read(n + 1, pin, second, read))
            self.assertIsNone(self.runtime.app_read(n + 1, pin, first, read))
            self.assertEqual(self.api.call("status"), before)
            read.assert_not_called()
            self.assertEqual(self.runtime.app_read(n + 2, pin, first, read), 7)
            read.assert_called_once_with()

    def test_suspended_device_cannot_use_existing_agent_authority(self):
        self.assertEqual(self.runtime.app_read(1, PIN, MEM, lambda: 17), 17)
        self.assertTrue(self.runtime.approve(2, MEM))
        self.api.call("suspend_identity", id="app." + PIN, epoch=1)
        read = Mock(return_value=99)
        self.assertIsNone(self.runtime.app_read(2, PIN, MEM, read))
        read.assert_not_called()

    def test_full_history_with_distinct_packages(self):
        # Exercise the actual record limit in one process. / 单进程实测完整历史容量。
        for n in range(1, 129):
            pin = format(n, "064x")
            self.assertEqual(self.runtime.app_read(n, pin, MEM, lambda: n), n)
        counts = self.api.call("status")
        self.assertEqual(counts["principals"], 130)
        self.assertEqual(counts["services"], 131)
        self.assertEqual(counts["tasks"], 128)
        self.assertTrue(self.runtime.healthy)
