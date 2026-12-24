"""Offline SDK, serial and restart controls. / 离线 SDK、串口与重启对照。"""
from contextlib import ExitStack
from hashlib import sha256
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
from distribution.unified import agent_cli, agent_store, domain_service
from . import agent_vm, package_vm as d


@unittest.skipUnless(sys.platform == "linux" and os.geteuid() != 0, "ordinary Linux user")
class Sessions(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())) / "package"
        self.reads = []
        self.fault = None

    def test_wrong_transfer(self):
        fake = b"""
def build(*args): return b'{}'
def serial(raw, pin): return ['pkg begin ' + pin, 'pkg chunk ab', 'pkg commit']
"""
        with self.assertRaisesRegex(Failure, "unexpected SDK transfer"):
            d._build(fake, d._SPECS[0])

    def boot(self, fd, disk, folder, exercise):
        def sample(n, pin, cap, read):
            self.reads.append(n)
            return read()

        with ExitStack() as stack:
            store = stack.enter_context(agent_store.Store(self.root / "agent.img"))
            runtime = Mock(healthy=True)
            runtime.app_read.side_effect = sample
            service = domain_service.Domain(store, runtime)
            stack.callback(service.close)
            vm = Mock()
            process = vm.process
            process.poll.return_value = None
            read, write = os.pipe()
            process.stdout = stack.enter_context(os.fdopen(read, "rb"))
            pipe = stack.enter_context(os.fdopen(write, "wb", buffering=0))

            def dispatch(request):
                reply = service.user(request)
                if self.fault == "result" and request["op"] == "pkg.run" and reply["ok"]:
                    reply["data"]["result"] = 5
                if self.fault == "pin" and request["op"] == "pkg.run" and not reply["ok"]:
                    return dict(ok=True, data=None)
                return reply

            def send(raw):
                response = StringIO()
                agent_cli.console(dispatch, StringIO(raw.decode("ascii")), response, domain=True)
                pipe.write(response.getvalue().encode("ascii"))
                if raw == b"quit\n":
                    pipe.write(b"PAOS EXIT agent 0\n")
                return len(raw)

            process.stdin.write.side_effect = send
            result = exercise(vm, time.monotonic()+30)
            if self.fault == "file" and folder.name == "restore":
                saved = store.load()
                saved["base"]["files"]["note"]["text"] = "other"
                store.save(saved)
            return result

    def sessions(self):
        with patch.object(agent_vm.shared_vm, "_image", return_value=9), \
                patch.object(agent_vm, "_launch", side_effect=self.boot):
            return d.run(None, "a"*64, self.root)

    def test_install_restart_upgrade(self):
        report = self.sessions()
        self.assertEqual(json.loads((self.root / "report.json").read_bytes()), report)
        first, last = report["boots"]
        self.assertEqual(self.reads, list(range(1, 7)))
        self.assertEqual([row["result"] for row in last["history"]], [10, 6, 5, 10, 6, 15])
        self.assertEqual(first["history"], last["history"][:3])
        for row in last["history"]:
            path = self.root / "create" / f"{row['id']}-v{row['version']}.json"
            self.assertEqual(sha256(path.read_bytes()).hexdigest(), row["pin"])
        with agent_store.Store(self.root / "agent.img") as store:
            saved = store.load()
        self.assertEqual(saved["base"]["files"], {"note": dict(version=1, text="hello")})
        self.assertEqual(saved["packages"]["history"], last["history"])
        self.assertTrue(all(item["raw"] is item["pin"] is None
                            for item in saved["packages"]["registry"].values()))

    def test_reject_wrong_result(self):
        self.fault = "result"
        with self.assertRaisesRegex(Failure, "unexpected package reply"):
            self.sessions()

    def test_reject_cross_pin(self):
        self.fault = "pin"
        with self.assertRaisesRegex(Failure, "unexpected package reply"):
            self.sessions()
        self.assertEqual(self.reads, [])

    def test_reject_changed_file(self):
        self.fault = "file"
        with self.assertRaisesRegex(Failure, "package journal mismatch"):
            self.sessions()
        self.assertFalse((self.root / "report.json").exists())
