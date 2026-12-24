"""Real Linux child isolation with synthetic replies. / Linux 实际派生工作进程，回复均为替身。"""
import os
import select
import socket
import struct
import subprocess
import sys
import time
import unittest
from unittest.mock import Mock, patch

from . import event_process as ep, service_launch


_SUPERVISOR = """
import os, sys, time
from distribution.unified import event_process as ep

# Do not require guest privileges or contact a provider. Simulate child failure
# before its reply, using a pipe to make each attempted dispatch observable.
# 不要求来宾特权，不连接服务商。用管道记录派发次数，模拟回复前退出。
ep._admit = lambda: None
counter = int(sys.argv[1])
native = int(sys.argv[2])
def answer(fd=None):
    # Reserve this worker's scripted response before publishing readiness.
    # 必须先领取本次模拟回复，再通知测试端可以取消，否则下一进程会错领。
    mode = os.read(int(sys.argv[3]), 1)
    os.write(counter, b'N' if fd is not None else b'R')
    if mode == b'F':
        os._exit(13)
    if mode == b'S':
        time.sleep(60)
    if mode == b'M':
        return b'bad'
    return b'SYS1\\x00\\x30\\x01'
ep._classify = answer
with ep._channel(0) as control:
    ep._supervise(control, None if native == -1 else native)
"""


@unittest.skipUnless(sys.platform == "linux", "Linux seqpacket / Linux 消息通道")
class Recovery(unittest.TestCase):
    def launch(self, modes, native=False):
        desk, supervisor = socket.socketpair(socket.AF_UNIX, socket.SOCK_SEQPACKET)
        ack, counter = os.pipe()
        control, writer = os.pipe()
        self.addCleanup(os.close, ack)
        self.ack = ack
        os.write(writer, modes)
        os.close(writer)
        proc = subprocess.Popen([sys.executable, "-EsBu", "-S", "-c", _SUPERVISOR,
                                 str(counter), str(control if native else -1), str(control)],
                                stdin=supervisor, stdout=supervisor, pass_fds=(counter, control))
        supervisor.close()
        os.close(counter)
        os.close(control)
        self.addCleanup(proc.wait, timeout=5)
        self.addCleanup(proc.kill)
        with patch.dict(os.environ, PAOS_EVENT_SUPERVISED="1", PAOS_EVENT_FD=str(desk.detach())):
            self.process = ep.Process()
        self.addCleanup(self.process.close)
        self.supervisor = proc

    def collect(self):
        deadline = time.monotonic() + 8
        while True:
            left = deadline - time.monotonic()
            self.assertGreater(left, 0)
            self.assertTrue(select.select([self.process.fileno()], [], [], left)[0])
            reply = self.process.poll()
            if reply is not None:
                return reply

    def acked(self, mode=b"R"):
        self.assertTrue(select.select([self.ack], [], [], 8)[0])
        self.assertEqual(os.read(self.ack, 1), mode)

    def test_fresh_start_after_crashes(self):
        self.launch(b"FMO")
        for _ in range(2):
            self.process.start()
            self.acked()
            self.assertRaises(ValueError, self.collect)
            self.assertEqual(self.process.fileno(), -1)
            self.assertIsNone(self.supervisor.poll())
            self.assertFalse(select.select([self.ack], [], [], .1)[0])
        self.process.start()
        self.acked()
        self.assertEqual(self.collect(), ep.provider.Reply("system", 48, 1))
        self.process.close()
        self.assertEqual(self.supervisor.wait(timeout=5), 0)
        self.assertEqual(os.read(self.ack, 1), b"")
        self.assertRaises(ValueError, self.process.start)

    def test_cancel_does_not_consume_next_task(self):
        self.launch(b"SO")
        self.process.start()
        self.acked()
        self.assertRaises(ValueError, self.process.start)
        self.process.cancel()
        self.assertEqual(self.process.fileno(), -1)
        self.process.start()
        self.acked()
        self.assertEqual(self.collect().prompt_tokens, 48)

    def test_close_stops_active_worker(self):
        self.launch(b"S")
        self.process.start()
        self.acked()
        self.process.close()
        self.assertEqual(self.supervisor.wait(timeout=5), 0)
        self.acked(b"")

    def test_native_pipe_never_reverts_to_relay(self):
        self.launch(b"FO", native=True)
        self.process.start()
        self.acked(b"N")
        self.assertRaises(ValueError, self.collect)
        self.assertEqual(self.supervisor.wait(timeout=5), 0)
        self.assertRaises(ValueError, self.process.start)
        self.acked(b"")

    def test_reject_incorrect_transfers(self):
        pair = socket.socketpair(socket.AF_UNIX, socket.SOCK_SEQPACKET)
        with pair[0] as client, pair[1] as service:
            for msg, count in ((b"Q1", 0), (b"other", 1), (b"Q1", 2), (b"Q1", 3)):
                rights = [(socket.SOL_SOCKET, socket.SCM_RIGHTS, struct.pack("i", client.fileno()) * count)]
                client.sendmsg([msg], rights if count else [])
                self.assertRaises(ValueError, ep._receive, service)

    def test_native_fd_passed_to_supervisor_only(self):
        worker, desktop = Mock(), Mock()
        worker.poll.return_value = 0
        desktop.wait.return_value = 0
        read, write = os.pipe()
        self.addCleanup(os.close, write)
        with patch.object(service_launch.subprocess, "Popen", side_effect=[worker, desktop]) as start, \
                patch.object(service_launch, "_disconnect"):
            self.assertRaises(ValueError, service_launch._launch, write)
            start.assert_not_called()
            self.assertEqual(service_launch._launch(read), 0)
        first, second = start.call_args_list
        self.assertEqual(first.kwargs["env"], {"PAOS_NATIVE_FD": str(read)})
        self.assertEqual(first.kwargs["pass_fds"], (read,))
        self.assertNotIn("PAOS_NATIVE_FD", second.kwargs["env"])
        self.assertNotIn(read, second.kwargs["pass_fds"])
        self.assertRaises(OSError, os.fstat, read)
