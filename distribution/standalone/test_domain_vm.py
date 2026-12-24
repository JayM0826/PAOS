"""Domain journal and console verification without a VM.
无需虚拟机的域卷与终端验收对照。
"""
from contextlib import ExitStack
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
from distribution.unified import agent_cli, agent_store, domain_identity
from . import agent_vm, domain_vm as d, play_agent


class Controls(unittest.TestCase):
    def test_distinct_labels(self):
        ids = domain_identity.new()
        data = dict(owner=ids["owner"], agents=ids["agents"])
        d._identity(data)
        data["agents"]["alpha"]["id"] = ids["owner"]
        with self.assertRaises(Failure):
            d._identity(data)

    def test_grant_limits(self):
        ids = domain_identity.new()
        domain_identity.grant(ids, "alpha", "file.inspect", "note", 1, 2, 3600)
        expected = [("alpha", 1, 2, 2, False)]
        d._grants(ids["grants"], expected)
        for field, value in (("remaining", 1), ("epoch", 2), ("version", 2), ("actor", "beta"),
                             ("revoked", True), ("gid", True), ("expires", 0)):
            with self.subTest(field=field), self.assertRaises(Failure):
                d._grants([dict(ids["grants"][0], **{field: value})], expected)

    def test_queue_boundary(self):
        done = [dict(id=1, actor="alpha", task=4, status="done"),
                dict(id=2, actor="beta", task=5, status="done")]
        for status in ("cancelled", "denied", "uncertain"):
            ask = Mock(return_value=[done[0], dict(done[1], status=status)])
            with self.assertRaises(Failure):
                d._jobs(ask, time.monotonic()+10)
            self.assertEqual(ask.call_count, 1)
        ask = Mock(return_value=done)
        with self.assertRaises(Failure):
            d._jobs(ask, 0)
        ask.assert_not_called()

    def test_journal_privacy(self):
        domain = domain_identity.new()
        ids = dict(owner=domain["owner"], agents=domain["agents"])
        boot = dict(_proof=(ids, []))
        saved = dict(schema="domain.1", legacy=None, identity=domain,
                     base=dict(files={"note": dict(version=1, text="hello")}))
        self.assertEqual(d._verify(saved, boot), (ids, []))
        self.assertEqual(boot, {})
        domain["owner"] = "wrong"
        with self.assertRaises(Failure):
            d._verify(saved, dict(_proof=(ids, [])))


@unittest.skipUnless(sys.platform == "linux" and os.geteuid() != 0, "ordinary Linux user")
class Domain(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())) / "domain"

    def test_reopen(self):
        from distribution.unified import domain_service
        pin = "a"*64
        with ExitStack() as stack:
            play_agent._disk(stack, self.root, pin, True)
        state = domain_service.new_state()
        path = self.root / "agent.img"
        with agent_store.Store(path) as store:
            store.save(state)
        with ExitStack() as stack:
            fd = play_agent._disk(stack, self.root, pin, False)
            self.assertEqual(agent_store._read(fd)[3], state)
        self.assertEqual(agent_vm._saved_tasks(state), [])
        with agent_store.Store(path) as store:
            store.save(dict(state, identity={}))
        with ExitStack() as stack, self.assertRaises(ValueError):
            play_agent._disk(stack, self.root, pin, False)

    def boot(self, fd, disk, folder, previous):
        from distribution.unified import domain_service

        runtime = Mock(healthy=True)
        runtime.execute.side_effect = lambda n, cap, callback: callback()
        with ExitStack() as stack:
            store = stack.enter_context(agent_store.Store(self.root / "agent.img"))
            service = domain_service.Domain(store, runtime)
            stack.callback(service.close)
            process = Mock()
            process.poll.return_value = None
            read, write = os.pipe()
            process.stdout = stack.enter_context(os.fdopen(read, "rb"))
            pipe = stack.enter_context(os.fdopen(write, "wb", buffering=0))

            def send(raw):
                response = StringIO()
                agent_cli.console(service.user, StringIO(raw.decode("ascii")), response, domain=True)
                pipe.write(response.getvalue().encode("ascii"))
                if raw == b"quit\n":
                    pipe.write(b"PAOS EXIT agent 0\n")
                return len(raw)

            process.stdin.write.side_effect = send
            return d._exercise(process, time.monotonic()+60, previous)

    def test_two_sessions(self):
        with patch.object(agent_vm.shared_vm, "_image", return_value=9), patch.object(d, "_boot", self.boot):
            report = d.run(None, "a"*64, self.root)
        first, second = report["boots"]
        self.assertEqual(first["remaining"], [1])
        self.assertEqual(second["remaining"], [0, 1, 0, 0])
        self.assertEqual([job["status"] for job in second["jobs"]], ["done", "done"])
        self.assertEqual([task["status"] for task in second["tasks"]],
                         ["done", "done", "revoked", "done", "done"])
        saved = (self.root / "report.json").read_text()
        self.assertEqual(json.loads(saved), report)
        with agent_store.Store(self.root / "agent.img") as store:
            ids = store.load()["identity"]
        for label in (ids["owner"], ids["agents"]["alpha"]["id"], ids["agents"]["beta"]["id"]):
            self.assertNotIn(label, saved)
