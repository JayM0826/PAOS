"""Agent pipe and authority checks. / Agent 管道与权限边界测试。"""
import os
import subprocess
import sys
import unittest
from unittest.mock import Mock, patch

from . import agent_channel as channel


class Channel(unittest.TestCase):
    def test_private_request_and_dispatch(self):
        req = dict(op="task.create", cap="file.inspect", name="demo")
        dispatch = Mock(return_value=dict(ok=True, data={"id": 1}))
        with patch.object(subprocess, "Popen", wraps=subprocess.Popen) as spawn:
            self.assertEqual(channel.run_agent(dispatch, req), dispatch.return_value)
        dispatch.assert_called_once_with(req)
        self.assertIsNot(dispatch.call_args.args[0], req)
        spawn.assert_called_once()
        args, kwargs = spawn.call_args
        self.assertEqual(args[0], [sys.executable, "-EsBu", "-S", "-m", "distribution.unified.agent_channel"])
        self.assertEqual(kwargs["cwd"], channel._ROOT)
        self.assertEqual(set(kwargs["env"]), {"SystemRoot"} if os.name == "nt" else set())
        self.assertTrue(kwargs["close_fds"])
        self.assertEqual((kwargs["stdin"], kwargs["stdout"]), (subprocess.PIPE, subprocess.PIPE))
        self.assertNotIn("demo", repr(spawn.call_args))

    def test_structured_allowlist(self):
        requests = [dict(op=op) for op in ("system.status", "service.list", "file.list", "task.list")]
        requests += [dict(op=op, id=n) for op in ("task.run", "task.show", "task.receipt")
                     for n in (1, 128)]
        requests.append(dict(op="task.create", cap="memory.read"))
        requests.append(dict(op="task.create", cap="file.protect", name="demo"))
        dispatch = Mock(return_value=dict(ok=False, error="denied"))
        for req in requests:
            with self.subTest(req=req):
                self.assertEqual(channel.run_agent(dispatch, req), dispatch.return_value)
                dispatch.assert_called_once_with(req)
                dispatch.reset_mock()

    def test_no_identity_grants_or_extra_fields(self):
        reject = [None, [], {}, dict(op="task.approve", id=1), dict(op="grant"),
                  dict(op="file.unprotect", name="demo"), dict(op="file.protected"), dict(op="receipt", id=1),
                  dict(op="task.create", cap="file.unprotect", name="demo"),
                  dict(op="task.create", cap="file.protect"),
                  dict(op="task.create", cap="file.protect", name="demo", unlock=True),
                  dict(op="task.run", id=1, actor="user"), dict(op="task.run", id=1, approved=True),
                  dict(op="task.run", id=1, budget=100), dict(op="service.list", identity="root"),
                  dict(op="task.create", cap="memory.read", name="demo"), dict(op="file.read"),
                  dict(op="task.create", cap="file.inspect", name="demo", grant=True)]
        reject += [dict(op="task.show", id=n) for n in (True, 0, -1, 129, "1", 1.0)]
        reject += [dict(op="task.create", cap="file.inspect", name=name)
                   for name in ("a/b", "1demo", "X", "é", "", "f"*13, ".", "a\n", 7)]
        dispatch = Mock()
        with patch.object(channel, "_exchange") as exchange:
            for request in reject:
                self.assertEqual(channel.run_agent(dispatch, request), dict(ok=False, error="denied"))
            exchange.assert_not_called()
        dispatch.assert_not_called()

    def test_invalid_protection_receipt_is_uncertain(self):
        for value in (True, 1.0, 0, 2, None):
            task = dict(cap="file.protect", status="done", result=value)
            dispatch = Mock(return_value=dict(ok=True, data=task))
            self.assertEqual(channel.run_agent(dispatch, dict(op="task.receipt", id=1)),
                             dict(ok=False, error="uncertain"))
            dispatch.assert_called_once()

    def test_worker_rejects_forgery_duplicate_and_trailing_data(self):
        for raw in (b'{"id":1,"op":"task.approve"}', b'{"actor":"admin","op":"service.list"}',
                    b'{"id":1,"id":1,"op":"task.run"}', b'{"op":"task.list"}{}', b"x"*129):
            proc = subprocess.run([sys.executable, "-EsBu", "-S", "-m", "distribution.unified.agent_channel"],
                                  cwd=channel._ROOT, input=raw, capture_output=True, timeout=5)
            self.assertNotEqual(proc.returncode, 0)
            self.assertEqual((proc.stdout, proc.stderr), (b"", b""))

    def test_mismatched_worker_request_never_dispatched(self):
        dispatch = Mock()
        for packet in (b'AG1 {"id":2,"op":"task.run"}', b'AG1 {"id":1,"op":"task.run"}x', b""):
            with patch.object(channel, "_exchange", return_value=packet):
                self.assertFalse(channel.run_agent(dispatch, dict(op="task.run", id=1))["ok"])
        dispatch.assert_not_called()

    def test_dispatch_interrupted_or_malformed_no_replay(self):
        for invalid in (TimeoutError("internal"), None, dict(ok=True, data=float("nan")),
                        dict(ok=True, data=1, debug="private"), dict(ok=1, data=1)):
            dispatch = Mock(side_effect=[invalid])
            result = channel.run_agent(dispatch, dict(op="task.run", id=1))
            self.assertEqual(result, dict(ok=False, error="uncertain"))
            dispatch.assert_called_once()

    def test_open_writer_invalidates_complete_frame(self):
        read, write = os.pipe()
        with os.fdopen(read, "rb", buffering=0) as reader, os.fdopen(write, "wb", buffering=0) as writer:
            writer.write(b'AG1 {"op":"service.list"}')
            with self.assertRaises(ValueError):
                channel._read_packet(reader)

    def test_timeout_interrupts_worker_without_dispatch_or_retry(self):
        spawn = subprocess.Popen
        children = []

        def stall(cmd, **kwargs):
            child = spawn([sys.executable, "-EsBu", "-S", "-c", "import time;time.sleep(60)"], **kwargs)
            children.append(child)
            return child

        dispatch = Mock()
        with patch.object(subprocess, "Popen", side_effect=stall), patch.object(channel, "_TIMEOUT", .2):
            self.assertEqual(channel.run_agent(dispatch, dict(op="task.run", id=1)),
                             dict(ok=False, error="timeout"))
        dispatch.assert_not_called()
        child, = children
        self.assertIsNotNone(child.returncode)
        self.assertTrue(child.stdin.closed and child.stdout.closed)

    @unittest.skipUnless(sys.platform == "linux", "Linux inherited descriptor check")
    def test_no_inherited_state_or_credentials(self):
        fd = os.memfd_create("private", 0)
        self.addCleanup(os.close, fd)
        os.set_inheritable(fd, True)
        spawn = subprocess.Popen

        def probe(cmd, **kwargs):
            script = ("import os,sys;sys.stdin.buffer.read();"
                      f"assert not os.path.exists('/proc/self/fd/{fd}');"
                      "assert 'PAOS_PRIVATE_TEST' not in os.environ;"
                      "sys.stdout.buffer.write(b'AG1 {\"op\":\"service.list\"}')")
            return spawn([sys.executable, "-EsBu", "-S", "-c", script], **kwargs)

        dispatch = Mock(return_value=dict(ok=True, data=[]))
        with patch.dict(os.environ, PAOS_PRIVATE_TEST="sentinel"), patch.object(subprocess, "Popen", probe):
            self.assertEqual(channel.run_agent(dispatch, dict(op="service.list")), dispatch.return_value)
        dispatch.assert_called_once()
