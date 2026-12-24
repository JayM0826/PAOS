"""Offline contract tests. / 离线契约测试。"""

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from shutil import copyfile
from unittest.mock import Mock

from paos_sdk import Client, ProtocolError


class ClientTests(unittest.TestCase):
    def test_requests(self):
        transport = Mock(return_value={"ok": True, "data": None})
        client = Client(transport)
        client.system_status()
        client.service_list()
        client.file_list()
        client.task_list()
        client.task_create("file.inspect", name="demo")
        client.task_create("file.protect", name="demo")
        client.task_create("memory.read")
        client.task_show(id=1)
        client.task_run(2)
        client.task_receipt(128)
        self.assertEqual([call.args[0] for call in transport.call_args_list], [
            {"op": "system.status"}, {"op": "service.list"},
            {"op": "file.list"}, {"op": "task.list"},
            {"op": "task.create", "cap": "file.inspect", "name": "demo"},
            {"op": "task.create", "cap": "file.protect", "name": "demo"},
            {"op": "task.create", "cap": "memory.read"},
            {"op": "task.show", "id": 1}, {"op": "task.run", "id": 2},
            {"op": "task.receipt", "id": 128},
        ])

    def test_delegated_run_uses_reference_only(self):
        denied = {"ok": False, "error": "denied"}
        legacy = Mock(return_value=denied)
        self.assertEqual(Client(legacy).task_run(1, grant=None), denied)
        legacy.assert_called_once_with({"op": "task.run", "id": 1})
        for grant in (1, 32):
            transport = Mock(return_value=denied)
            self.assertEqual(Client(transport).task_run(128, grant=grant), denied)
            transport.assert_called_once_with({"op": "task.run", "id": 128, "grant": grant})
        transport = Mock()
        client = Client(transport)
        for bad in (True, 0, -1, 129):
            with self.assertRaises(ValueError):
                client.task_run(bad, grant=1)
        for bad in (True, False, -1, 0, 33, 1.0, "1", {}, {"actor": "alpha"}):
            with self.assertRaises(ValueError):
                client.task_run(3, grant=bad)
        for field in ("actor", "owner", "approve", "uses"):
            with self.assertRaises(TypeError):
                client.task_run(3, grant=1, **{field: "alpha"})
        transport.assert_not_called()
        transport.side_effect = TimeoutError
        with self.assertRaises(TimeoutError):
            client.task_run(3, grant=1)
        transport.assert_called_once_with({"op": "task.run", "id": 3, "grant": 1})

    def test_no_self_approval(self):
        denied = {"ok": False, "error": "denied"}
        transport = Mock(return_value=denied)
        client = Client(transport)
        self.assertEqual({name for name in dir(Client) if not name.startswith("_")}, {
            "system_status", "service_list", "file_list", "task_list",
            "task_create", "task_show", "task_run", "task_receipt",
        })
        with self.assertRaises(TypeError):
            client.task_create("memory.read", approve=True)
        with self.assertRaises(TypeError):
            client.task_run(1, actor="owner")
        self.assertEqual(client.task_run(1), denied)
        transport.assert_called_once_with({"op": "task.run", "id": 1})

    def test_invalid_arguments_never_dispatched(self):
        with self.assertRaises(TypeError):
            Client(None)
        transport = Mock()
        client = Client(transport)
        for method in (client.task_show, client.task_run, client.task_receipt):
            for bad in (True, False, 0, -1, 129, 1.0, "1", None, {}):
                with self.assertRaises(ValueError):
                    method(bad)
        for args in (("task.approve",), (None,), ("memory.read", "demo"),
                     ("file.protect",), ("file.protect", "../demo"), ("file.unprotect", "demo"),
                     ("file.protected",), ("file.protect", "1demo"),
                     ("file.inspect",), ("file.inspect", 1), ("file.inspect", "../demo"),
                     ("file.inspect", "9demo"), ("file.inspect", "Demo"),
                     ("file.inspect", "b" * 13), ("file.inspect", "demo\n")):
            with self.assertRaises(ValueError):
                client.task_create(*args)
        transport.assert_not_called()

    def test_protection_result_is_integer_one(self):
        for value in (True, 1.0, 0, 2, None):
            task = dict(cap="file.protect", status="done", result=value)
            for data in (task, [task]):
                transport = Mock(return_value=dict(ok=True, data=data))
                with self.assertRaises(ProtocolError):
                    if data is task:
                        Client(transport).task_receipt(3)
                    else:
                        Client(transport).task_list()
                transport.assert_called_once()

    def test_detached_reply(self):
        reply = {"ok": True, "data": {"values": [None, True, "查文件", 1, 0.5]}}
        result = Client(lambda request: reply).task_list()
        self.assertEqual(result, reply)
        result["data"]["values"].clear()
        self.assertEqual(len(reply["data"]["values"]), 5)

    def test_malformed_reply_never_retried(self):
        cycle = []
        cycle.append(cycle)
        for reply in (None, {}, {"ok": 1, "data": 3}, {"ok": True},
                      {"ok": False, "error": ""}, {"ok": False, "error": 1},
                      {"ok": False, "error": "denied", "data": {}},
                      {"ok": True, "data": {1: 0}}, {"ok": True, "data": (1,)},
                      {"ok": True, "data": cycle}, {"ok": True, "data": float("nan")}):
            transport = Mock(return_value=reply)
            with self.assertRaises(ProtocolError):
                Client(transport).task_run(7)
            transport.assert_called_once_with({"op": "task.run", "id": 7})

    def test_unknown_outcome_never_retried(self):
        transport = Mock(side_effect=TimeoutError)
        with self.assertRaises(TimeoutError):
            Client(transport).task_create("memory.read")
        transport.assert_called_once_with({"op": "task.create", "cap": "memory.read"})

    def test_consumer_outside_checkout(self):
        with tempfile.TemporaryDirectory() as tmp:
            for name in ("paos_sdk.py", "example.py"):
                copyfile(Path(__file__).with_name(name), Path(tmp, name))
            result = subprocess.run([sys.executable, "-E", "-S", "-B", "example.py"],
                                    cwd=tmp, check=True, capture_output=True, text=True, timeout=10)
            self.assertEqual(result.stdout.splitlines(), ["task 1", "denied"])


if __name__ == "__main__":
    unittest.main()
