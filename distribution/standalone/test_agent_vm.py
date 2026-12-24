"""Serial and restart controls without a VM or network.
无需虚拟机或网络的串口与重启对照。
"""
from io import StringIO
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import time
import unittest
from unittest.mock import Mock, patch

from distribution.unified import agent_cli, agent_store
from . import agent_vm as d
from .test_run import HANDOFF


class Controls(unittest.TestCase):
    def test_console_only(self):
        args = d.command(21, 22, Path("/tmp/example"))
        self.assertEqual(args[args.index("-nic")+1], "none")
        self.assertEqual(args[args.index("-display")+1], "none")
        self.assertEqual(args[args.index("-serial")+1], "stdio")
        self.assertEqual(args.count("-drive"), 4)
        self.assertIn("if=none,id=usb,format=raw,readonly=on,file=/proc/self/fd/21", args)
        self.assertIn("virtio-blk-pci,drive=local,serial=paos-agent", args)
        self.assertNotIn("usb-kbd", " ".join(args))
        self.assertFalse(set(args) & {"-netdev", "-append", "-kernel", "-smbios", "-fw_cfg"})

    def test_bad_responses(self):
        for raw in (b"quit twice", b'{"ok":true,"ok":false}', b'{"ok":NaN}',
                    b'{"ok":true}trailing', b"[]"):
            with patch.object(d, "_line", return_value=raw), self.assertRaises(d.Failure):
                d._request(Mock(), 0, "quit")

    def test_wrong_handoff(self):
        with patch.object(d, "_line", side_effect=[d._INIT, d._READY]), self.assertRaises(d.Failure):
            d._ready(None, 0)


@unittest.skipUnless(sys.platform == "linux" and os.geteuid() != 0, "ordinary Linux user")
class Sessions(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())) / "agent"
        self.corrupt = None
        self.executed = []

    def dispatch(self, request):
        op = request["op"]
        tasks = self.state["tasks"]
        if op == "system.status":
            data = dict(core="ready", tasks=len(tasks))
        elif op == "service.list":
            data = [dict(cap="memory.read"), dict(cap="file.inspect"), dict(cap="file.protect")]
        elif op == "file.list":
            data = sorted(self.state["files"])
        elif op == "file.protected":
            data = self.state["protected"]
        elif op == "file.unprotect":
            self.state["protected"].remove(request["name"])
            data = True
        elif op == "file.put":
            if request["name"] in self.state["protected"] and self.corrupt != "write":
                return dict(ok=False, error="denied")
            self.state["files"][request["name"]] = request["text"]
            data = dict(name=request["name"], version=1)
        elif op == "task.list":
            data = tasks
        elif op == "task.create":
            data = dict(id=len(tasks)+1, cap=request["cap"], status="draft",
                        name=request.get("name", ""), result=None)
            tasks.append(data)
        else:
            data = tasks[request["id"]-1]
            if op == "task.approve":
                data["status"] = "approved"
            elif op == "task.revoke":
                data["status"] = "revoked"
            elif op == "task.run":
                if data["status"] != "approved":
                    if self.corrupt == "permit":
                        return dict(ok=True, data=data)
                    return dict(ok=False, error="denied")
                self.executed.append(data["id"])
                if data["cap"] == "file.protect":
                    self.state["protected"].append(data["name"])
                    value = 1
                else:
                    value = len(self.state["files"][data["name"]]) if data["name"] else 777
                data.update(status="done", result=value)
            elif op == "task.receipt" and self.restore and self.corrupt == "receipt":
                data = dict(data, result=999)
        return dict(ok=True, data=data)

    def boot(self, fd, disk, folder, previous):
        self.restore = previous is not None
        with agent_store.Store(self.root / "agent.img") as store:
            self.state = store.load() or dict(tasks=[], files={}, protected=[])
            if self.restore and self.corrupt == "lost":
                self.state["protected"].clear()
            proc = Mock()
            proc.poll.return_value = None
            read, write = os.pipe()
            proc.stdout = self.enterContext(os.fdopen(read, "rb"))
            pipe = self.enterContext(os.fdopen(write, "wb", buffering=0))
            pipe.write(HANDOFF + b"PAOS INIT agent\r\nPAOS CONSOLE READY\r\n")

            def send(raw):
                response = StringIO()
                agent_cli.console(self.dispatch, StringIO(raw.decode("ascii")), response)
                if self.restore:
                    pipe.write(raw.replace(b"\n", b"\r\n"))
                pipe.write(response.getvalue().encode("ascii"))
                if raw == b"quit\n":
                    pipe.write(b"PAOS EXIT agent 0\n")
                return len(raw)

            proc.stdin.write.side_effect = send
            deadline = time.monotonic() + 10
            d._ready(proc, deadline)
            result = d._exercise(proc, deadline, previous)
            if self.corrupt == "disk":
                self.state["tasks"][0]["result"] = 10
            store.save(self.state)
            return result

    def sessions(self):
        with patch.object(d.shared_vm, "_image", return_value=9), patch.object(d, "_boot", side_effect=self.boot):
            return d.run(None, "a"*64, self.root)

    def test_two_boot_exchange(self):
        report = self.sessions()
        self.assertEqual(json.loads((self.root / "report.json").read_bytes()), report)
        self.assertEqual(self.executed, [1, 2, 4])
        first, second = report["boots"]
        self.assertEqual(first["tasks"][:2], second["tasks"][:2])
        self.assertEqual(first["tasks"][2]["status"], "approved")
        self.assertEqual(second["tasks"][2]["status"], "revoked")
        self.assertEqual(first["tasks"][3], second["tasks"][3])
        self.assertEqual(second["tasks"][3]["result"], 1)
        self.assertTrue(second["protection_restored"] and second["operator_unprotected"])
        self.assertEqual(self.state["protected"], [])
        self.assertEqual(self.state["files"], {"demo": "hello world"})
        self.assertNotEqual(first["disk_sha256"], second["disk_sha256"])
        with self.assertRaises(FileExistsError):
            self.sessions()

    def test_corrupt_receipt(self):
        self.corrupt = "receipt"
        with self.assertRaisesRegex(d.Failure, "unexpected console response"):
            self.sessions()
        self.assertFalse((self.root / "report.json").exists())

    def test_changed_disk(self):
        self.corrupt = "disk"
        with self.assertRaisesRegex(d.Failure, "task journal mismatch"):
            self.sessions()

    def test_lost_lock(self):
        self.corrupt = "lost"
        with self.assertRaisesRegex(d.Failure, "unexpected console response"):
            self.sessions()

    def test_overwrite_allowed(self):
        self.corrupt = "write"
        with self.assertRaisesRegex(d.Failure, "expected denied"):
            self.sessions()

    def test_unexpected_permission(self):
        self.corrupt = "permit"
        with self.assertRaisesRegex(d.Failure, "expected denied"):
            self.sessions()
        self.assertEqual(self.executed, [])
