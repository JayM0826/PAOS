"""Interrupt only private Linux test children. / 仅中断本测试创建的 Linux 子进程。"""
from contextlib import closing, contextmanager
import os
from pathlib import Path
import signal
import subprocess
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from ..assistant import core
from . import agent_core, agent_store, domain_peer, domain_service


@unittest.skipUnless(sys.platform == "linux" and os.geteuid() != 0 and os.getenv("PAOS_CORE_CLI"),
                     "requires non-root Linux and PAOS_CORE_CLI")
class DomainRecovery(unittest.TestCase):
    def setUp(self):
        cli = Path(os.environ["PAOS_CORE_CLI"])
        self.assertTrue(cli.is_absolute() and cli.is_file() and os.access(cli, os.X_OK))
        self.enterContext(patch.object(core, "CLI", str(cli)))
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.path = self.root / "local.img"
        self.path.write_bytes(agent_store.blank())
        self.dispatches = []

    @contextmanager
    def boot(self):
        with (agent_store.Store(self.path) as store, agent_core.Runtime(self.root) as runtime):
            execute = runtime.execute

            def count(n, cap, callback):
                self.dispatches.append((n, cap))
                return execute(n, cap, callback)

            # Observe startup too. / 也记录重开时可能发生的派发。
            with (patch.object(runtime, "execute", count),
                  closing(domain_service.Domain(store, runtime)) as service):
                self.service = service
                yield runtime

    def data(self, reply):
        self.assertIs(reply["ok"], True, reply)
        return reply["data"]

    def prepare(self):
        self.data(self.service.user(dict(op="file.put", name="note", text="hi")))
        issue = dict(op="grant.issue", actor="alpha", name="note", cap="file.inspect",
                     uses=1, seconds=3600)
        gid = self.data(self.service.user(issue))["id"]
        n = self.create()
        self.assertEqual((gid, n), (1, 1))
        return dict(op="task.run", id=n, grant=gid)

    def create(self):
        return self.data(self.service.as_agent("alpha", dict(
            op="task.create", cap="file.inspect", name="note")))["id"]

    def check_state(self, status, remaining):
        grants = self.data(self.service.user(dict(op="grant.list")))
        self.assertEqual(len(grants), 1)
        self.assertEqual(grants[0]["remaining"], remaining)
        task = self.data(self.service.user(dict(op="task.show", id=1)))
        self.assertEqual(task["status"], status)
        self.assertEqual(task["result"], 2 if status == "done" else None)
        receipt = self.service.user(dict(op="task.receipt", id=1))
        if status == "done":
            self.assertEqual(self.data(receipt), task)
        else:
            self.assertEqual(receipt, dict(ok=False, error="denied"))

    def test_worker_killed_before_request_keeps_grant_unused(self):
        workers = []
        def interrupt(argv, **kwargs):
            self.assertEqual(argv[-2:], ["-m", "distribution.unified.domain_peer"])
            # The worker is waiting for its first packet. / 父进程还未发送首包。
            proc = subprocess.Popen(argv, **kwargs)
            workers.append(proc)
            proc.kill()
            proc.wait(timeout=5)
            return proc

        with self.boot() as runtime:
            request = self.prepare()
            # Replace only this module's binding. / 仅在该模块内替换启动函数。
            launcher = SimpleNamespace(Popen=interrupt, DEVNULL=subprocess.DEVNULL,
                                       TimeoutExpired=subprocess.TimeoutExpired,
                                       SubprocessError=subprocess.SubprocessError)
            with patch.object(domain_peer, "subprocess", launcher):
                reply = self.service.as_agent("alpha", request)
            self.assertEqual([p.returncode for p in workers], [-signal.SIGKILL])
            self.assertEqual(reply, dict(ok=False, error="unavailable"))
            self.assertTrue(runtime.healthy)
            self.check_state("draft", 1)

        with self.boot():
            self.check_state("draft", 1)
            self.assertEqual(self.dispatches, [])
            denied = dict(ok=False, error="denied")
            self.assertEqual(self.service.as_agent("beta", request), denied)
            receipt = self.data(self.service.as_agent("alpha", request))
            self.assertEqual(receipt["result"], 2)
            self.check_state("done", 0)

        with self.boot():
            self.check_state("done", 0)
            self.assertEqual(self.service.as_agent("alpha", request), denied)
            self.assertEqual(self.dispatches, [(1, "file.inspect")])

    def test_core_killed_after_finish_before_receipt_does_not_replay(self):
        # Rust accepted finish, but the session cannot return a verified receipt.
        # Rust 已确认 finish，客户端尚未读取核验回执。
        finished = []
        # Closing the Core session reports abnormal child exit.
        # 关闭核心会话时应报告子进程异常退出。
        with self.assertRaisesRegex(core.CoreError, "invalid Core response"):
            with self.boot() as runtime:
                request = self.prepare()
                api = runtime._api
                call = api.call

                def interrupt(op, **fields):
                    result = call(op, **fields)
                    if op == "finish":
                        finished.append(fields["id"])
                        api.proc.kill()
                        api.proc.wait(timeout=5)
                    return result

                with patch.object(api, "call", interrupt):
                    reply = self.service.as_agent("alpha", request)
                self.assertEqual(reply, dict(ok=False, error="uncertain"))
                self.assertEqual(api.proc.returncode, -signal.SIGKILL)
                self.assertFalse(runtime.healthy)
                self.assertEqual(self.service.user(dict(op="task.show", id=1)),
                                 dict(ok=False, error="unavailable"))
        self.assertEqual(finished, ["task.1"])
        with self.boot():
            self.check_state("uncertain", 0)
            denied = dict(ok=False, error="denied")
            self.assertEqual(self.service.as_agent("alpha", request), denied)
            self.assertEqual(self.service.as_agent("alpha", dict(request, id=self.create())), denied)
            self.check_state("uncertain", 0)
            self.assertEqual(self.dispatches, [(1, "file.inspect")])
