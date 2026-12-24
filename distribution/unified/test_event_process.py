"""Private event channel with no provider access. / 不连接供应商的私有事件通道测试。"""
import os
import select
import signal
import socket
import subprocess
import sys
import unittest
from unittest.mock import Mock, patch

from . import event_process as ep


_LINUX = sys.platform == "linux"
_VALID = b"SYS1\x10\x00\x20"


@unittest.skipUnless(_LINUX, "Linux socketpair / Linux 套接字对")
class Events(unittest.TestCase):
    def pair(self, kind=None):
        desk, worker = socket.socketpair(socket.AF_UNIX, kind or socket.SOCK_SEQPACKET)
        self.addCleanup(worker.close)
        with patch.dict(os.environ, PAOS_EVENT_FD=str(desk.detach())):
            process = ep.Process()
            self.assertNotIn("PAOS_EVENT_FD", os.environ)
        self.addCleanup(process.close)
        self.assertEqual(process.fileno(), -1)
        return process, worker

    def test_one_frame_then_eof(self):
        process, worker = self.pair()
        process.start()
        self.assertFalse(os.get_inheritable(process.fileno()))
        self.assertEqual(worker.recv(3), b"Q1")
        self.assertIsNone(process.poll())
        worker.send(_VALID)
        self.assertIsNone(process.poll())
        worker.shutdown(socket.SHUT_WR)
        self.assertEqual(process.poll(), ep.provider.Reply("system", 4096, 32))
        self.assertEqual(process.fileno(), -1)
        self.assertRaises(ValueError, process.poll)
        self.assertRaises(ValueError, process.start)

    def test_terminal_errors(self):
        for frames in ((), (_VALID, _VALID), (_VALID[:-1],), (_VALID+b"!",),
                       (b"ABCD"+_VALID[4:],), (b"SYS1\x10\x01\x01",),
                       (b"SYS1\x00\x00\x01",), (_VALID[:-1]+b"\x00",), (_VALID[:-1]+b"!",)):
            with self.subTest(frames=frames):
                process, worker = self.pair()
                process.start()
                worker.recv(3)
                for packet in frames:
                    worker.send(packet)
                worker.shutdown(socket.SHUT_WR)
                self.assertRaises(ValueError, process.poll)
                self.assertEqual(process.fileno(), -1)
                self.assertRaises(ValueError, process.start)

    def test_cancel_timeout_and_early_frame(self):
        for action in ("cancel", "deadline", "early"):
            process, worker = self.pair()
            if action == "early":
                worker.send(_VALID)
                self.assertRaises(ValueError, process.start)
            else:
                process.start()
                worker.recv(3)
                worker.send(_VALID)
                if action == "cancel":
                    process.cancel()
                    process.close()
                else:
                    process._deadline = 0
                self.assertRaises(ValueError, process.poll)
            self.assertEqual(process.fileno(), -1)

    def test_reject_bad_fd_and_stream(self):
        for fd in ("", "0", "2", "003", "+3", "-1", "data", "1234567890"):
            with patch.dict(os.environ, PAOS_EVENT_FD=fd):
                self.assertRaises(ValueError, ep.Process)
        self.assertRaises(ValueError, self.pair, socket.SOCK_STREAM)

    def test_identity_and_access(self):
        with (patch.object(os, "getresuid", return_value=(1102,)*3) as uid,
              patch.object(os, "getresgid", return_value=(1102,)*3),
              patch.object(os, "getgroups", return_value=[]) as groups,
              patch.object(os.path, "samestat", return_value=True),
              patch.object(os, "access") as access):
            access.side_effect = lambda path, flag: flag == os.F_OK
            ep._admit()
            uid.return_value = (1102, 1102, 0)
            self.assertRaises(ValueError, ep._admit)
            uid.return_value = (1102,)*3
            groups.return_value = [1101]
            self.assertRaises(ValueError, ep._admit)
            groups.return_value = []
            for name in ("/dev/vda", "/dev/fb0", "/state", "/dev/shm"):
                for mode in (os.R_OK, os.W_OK):
                    access.side_effect = lambda path, flag: flag == os.F_OK or (path, flag) == (name, mode)
                    self.assertRaises(ValueError, ep._admit)

    def test_only_isolated_credential_and_fixed_label(self):
        from . import credential

        query = Mock(return_value=ep.provider.Reply("system", 4096, 32))
        with patch.object(credential, "query", query):
            self.assertEqual(ep._classify(), _VALID)
            query.assert_called_once_with(isolated=True)
            query.return_value = ep.provider.Reply("task", 1, 1)
            self.assertRaises(ValueError, ep._classify)

    def child(self, worker, slow=False, timeout=10):
        script = """
import os, time
from distribution.unified import event_process as e
e._classify = lambda: time.sleep(30) if %r else b'SYS1\\x10\\x00\\x20'
e._TIMEOUT = %d
try:
    with e._channel(0) as channel:
        e._serve(channel)
except BaseException:
    os._exit(1)
os._exit(0)
""" % (slow, timeout)
        child = subprocess.Popen([sys.executable, "-EsBu", "-S", "-c", script],
                                 stdin=worker, stdout=worker, stderr=subprocess.DEVNULL, close_fds=True)
        worker.close()
        self.addCleanup(child.wait)
        self.addCleanup(child.kill)
        return child

    def test_real_worker_notification(self):
        process, worker = self.pair()
        child = self.child(worker)
        process.start()
        self.assertTrue(select.select([process.fileno()], [], [], 10)[0])
        self.assertEqual(child.wait(timeout=5), 0)
        self.assertEqual(process.poll(), ep.provider.Reply("system", 4096, 32))

    def test_real_worker_abort_and_watchdog(self):
        for mode in ("idle", "cancel", "alarm"):
            with self.subTest(mode=mode):
                process, worker = self.pair()
                child = self.child(worker, slow=True, timeout=1 if mode == "alarm" else 10)
                if mode != "idle":
                    process.start()
                if mode == "alarm":
                    self.assertIn(child.wait(timeout=10), (1, -signal.SIGALRM))
                    self.assertRaises(ValueError, process.poll)
                else:
                    process.cancel()
                    self.assertEqual(child.wait(timeout=5), 0 if mode == "idle" else 1)
