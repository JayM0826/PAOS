"""Pipe input and restart without QEMU. / 不启动仿真机的管道输入与重启测试。"""
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory, TemporaryFile
import time
import unittest
from unittest.mock import Mock, patch

from distribution.unified import agent_store
from . import play_agent as play
from .test_run import HANDOFF


@unittest.skipUnless(sys.platform == "linux" and os.geteuid() != 0, "ordinary Linux user")
class Session(unittest.TestCase):
    def setUp(self):
        self.session = Path(self.enterContext(TemporaryDirectory())) / "agent"
        self.path = self.session / "agent.img"
        self.sha = "a"*64
        self.out = self.enterContext(redirect_stdout(StringIO()))
        self.err = self.enterContext(redirect_stderr(StringIO()))
        self.enterContext(patch.object(play.shared_vm, "_image", return_value=18))
        self.launch = self.enterContext(patch.object(play.agent_vm, "_launch", side_effect=self.boot))
        self.power = True
        self.exit = b"PAOS EXIT agent 0\n"
        self.sent = []

    def pipe(self):
        r, w = os.pipe()
        return (self.enterContext(os.fdopen(r, "rb")), self.enterContext(os.fdopen(w, "wb", buffering=0)))

    def boot(self, fd, disk, folder, exercise, *, interactive):
        self.assertTrue(interactive)
        self.assertEqual(fd, 18)
        self.assertEqual(folder, self.session)
        self.assertEqual(os.pread(disk, agent_store.SIZE, 0), agent_store.blank())
        with self.assertRaises(BlockingIOError), agent_store.Store(self.path):
            self.fail("volume unlocked")
        vm = Mock()
        proc = vm.process
        proc.poll.return_value = None
        proc.stdout, serial = self.pipe()
        serial.write(HANDOFF + b"PAOS INIT agent\r\nPAOS CONSOLE READY\r\n")
        deadline = time.monotonic() + 5
        play.agent_vm._ready(proc, deadline)

        def send(raw):
            self.sent.append(raw)
            if raw.strip() in (b"quit", b"paos quit"):
                serial.write(b'{"ok":true,"data":{"quit":true}}\r\n' + self.exit)
            elif raw == b"system status\n":
                serial.write(b'{"ok":true,"data":{"tasks":0}}\r\n')
            elif raw == b"task run 1\n":
                serial.write(b'{"ok":false,"error":"denied"}\r\n')
            else:
                serial.write(b'{"ok":false,"error":"invalid"}\r\n')
            return len(raw)

        proc.stdin.write.side_effect = send
        exercise(vm, deadline)
        return dict(guest_poweroff=self.power)

    def run_pipe(self, data, fresh=True):
        reader, writer = self.pipe()
        writer.write(data)
        writer.close()
        with patch.object(sys, "stdin", reader):
            play.run(None, self.session, self.sha, fresh=fresh)
        replies = [json.loads(s) for s in self.out.getvalue().splitlines()]
        self.out.seek(0)
        self.out.truncate()
        return replies

    def test_pipeline_restart_eof_and_pin(self):
        replies = self.run_pipe(b"system status\r\nbad\ntask run 1\npaos quit\n")
        self.assertEqual(replies, [dict(ok=True, data=dict(tasks=0)), dict(ok=False, error="invalid"),
                                   dict(ok=False, error="denied"), play._QUIT])
        self.assertIn("PAOS CONSOLE READY", self.err.getvalue())
        self.assertEqual(self.run_pipe(b"system status\n", fresh=False), [replies[0], play._QUIT])
        self.assertRaises(FileExistsError, self.run_pipe, b"quit\n")
        self.sha = "b"*64
        self.assertRaises(RuntimeError, self.run_pipe, b"", False)
        self.assertEqual(self.launch.call_count, 2)

    def test_partial_approval_never_sent(self):
        self.assertEqual(self.run_pipe(b"task approve 1"), [dict(ok=False, error="invalid"), play._QUIT])
        self.assertEqual(self.sent, [b"quit\n"])

    def test_unsafe_and_long_lines_are_never_split(self):
        replies = self.run_pipe(b"abc\x03\n" + b"x"*256 + b"task run 1\nquit\n")
        self.assertEqual(replies, [dict(ok=False, error="invalid")]*2 + [play._QUIT])
        self.assertEqual(self.sent, [b"quit\n"])

    def test_no_false_shutdown(self):
        self.power = False
        self.assertRaises(RuntimeError, self.run_pipe, b"quit\n")
        self.power = True
        self.exit = b"PAOS EXIT agent 1\n"
        self.assertRaises(RuntimeError, self.run_pipe, b"quit\n", False)
        self.assertEqual(self.out.getvalue(), "")

    def test_wrong_volume_and_links(self):
        self.run_pipe(b"")
        with agent_store.Store(self.path) as store:
            store.save({"unexpected": True})
        self.assertRaises(ValueError, self.run_pipe, b"", False)
        self.path.write_bytes(bytes(agent_store.SIZE))
        self.assertRaises(ValueError, self.run_pipe, b"", False)
        other = self.session.parent / "other"
        other.hardlink_to(self.path)
        self.assertRaises(RuntimeError, self.run_pipe, b"", False)
        self.path.unlink()
        self.path.symlink_to(other)
        self.assertRaises(RuntimeError, self.run_pipe, b"", False)
        self.launch.assert_called_once()

    def test_large_task_list(self):
        tasks = [dict(id=i, name="abcdefghijkl", cap="file.inspect", status="done", result=80)
                 for i in range(1, 129)]
        reply = dict(ok=True, data=tasks)
        line = json.dumps(reply, separators=(",", ":")).encode("ascii")
        self.assertGreater(len(line), 8192)
        proc = Mock()
        proc.poll.return_value = None
        proc.stdin.write.side_effect = len
        with TemporaryFile() as proc.stdout:
            proc.stdout.write(line + b"\n")
            proc.stdout.seek(0)
            self.assertEqual(play.agent_vm._request(proc, time.monotonic()+10, "task list"), reply)
