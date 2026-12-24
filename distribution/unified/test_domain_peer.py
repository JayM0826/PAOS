"""Kernel-bound local peers and refusal paths. / 内核凭据绑定与拒绝路径。"""
import os
import socket
import subprocess
import sys
import unittest
from unittest.mock import Mock, patch

from . import domain_peer as peer


_LIST = dict(op="service.list")
_RUN = dict(op="task.run", id=1, grant=1)
_OK = dict(ok=True, data=[])
_SCRIPT = """import os,socket,struct,sys
s = socket.socket(fileno=0)
raw = s.recv(129)
assert not s.recv(1)
packet = b"DP1 " + raw
"""


@unittest.skipUnless(sys.platform == "linux", "requires Linux SCM_CREDENTIALS")
class DomainPeer(unittest.TestCase):
    def test_host_assigns_worker_per_request(self):
        dispatch = Mock(return_value=_OK)
        with patch.object(subprocess, "Popen", wraps=subprocess.Popen) as spawn:
            for actor in ("alpha", "beta"):
                self.assertEqual(peer.invoke(actor, _RUN, dispatch), _OK)
                dispatch.assert_called_once_with(actor, _RUN)
                self.assertIsNot(dispatch.call_args.args[1], _RUN)
                dispatch.reset_mock()
        self.assertEqual(spawn.call_count, 2)
        for args, kwargs in spawn.call_args_list:
            self.assertEqual(args[0], [sys.executable, "-EsBu", "-S", "-m",
                                       "distribution.unified.domain_peer"])
            self.assertEqual(kwargs["env"], {})
            self.assertIs(kwargs["close_fds"], True)
            self.assertEqual(kwargs["stdin"].family, socket.AF_UNIX)
            self.assertEqual(kwargs["stdin"].type, socket.SOCK_SEQPACKET)
            self.assertEqual(kwargs["stdin"].fileno(), -1)

    def test_allowed_operations(self):
        dispatch = Mock(return_value=_OK)
        for request in (_LIST, dict(op="task.create", cap="memory.read"),
                        dict(op="task.create", cap="file.inspect", name="demo"),
                        dict(op="task.create", cap="file.protect", name="demo"),
                        dict(op="task.run", id=128), dict(op="task.run", id=128, grant=32),
                        dict(op="task.show", id=1), dict(op="task.receipt", id=1)):
            with self.subTest(request=request):
                self.assertEqual(peer.invoke("alpha", request, dispatch), _OK)
                dispatch.assert_called_once_with("alpha", request)
                dispatch.reset_mock()

    def test_invalid_authority_and_types_before_spawn(self):
        dispatch = Mock()
        rejected = [None, [], {}, dict(op="file.list"), dict(op="file.protected"),
                    dict(op="file.unprotect", name="demo"), dict(op="task.list"),
                    dict(op="task.approve", id=1), dict(op="task.revoke", id=1),
                    dict(op="task.create", cap="file.inspect", name="../demo"),
                    dict(op="task.create", cap="file.protect", name="demo", grant=2),
                    dict(op="task.show", id=1, grant=1), dict(op="receipt", id=1),
                    dict(op="system.status"), dict(op="task.run", grant=1)]
        rejected += [dict(_LIST, **{k: v}) for k, v in (("uid", os.getuid()), ("pid", os.getpid()),
                     ("gid", os.getgid()), ("actor", "beta"), ("principal", "alpha"), ("owner", True))]
        rejected += [dict(_RUN, grant=n) for n in (None, 0, -1, True, "1", 1.0, 33)]
        rejected += [dict(_RUN, id=n) for n in (0, True, 129, "1", 1.0)]
        with patch.object(subprocess, "Popen") as spawn:
            for request in rejected:
                self.assertEqual(peer.invoke("alpha", request, dispatch), dict(ok=False, error="denied"))
            for actor in ("owner", "alpha\n", "gamma", 1, None):
                self.assertEqual(peer.invoke(actor, _RUN, dispatch), dict(ok=False, error="denied"))
            spawn.assert_not_called()
        dispatch.assert_not_called()

    def _substitute(self, script, *, timeout=5):
        original = subprocess.Popen
        processes = []

        def launch(cmd, **kwargs):
            proc = original([sys.executable, "-EsBu", "-S", "-c", _SCRIPT + script], **kwargs)
            processes.append(proc)
            return proc

        dispatch = Mock(return_value=_OK)
        with patch.object(subprocess, "Popen", launch), patch.object(peer, "_TIMEOUT", timeout):
            result = peer.invoke("alpha", _LIST, dispatch)
        child, = processes
        self.assertIsNotNone(child.returncode)
        return result, dispatch

    def test_clean_worker_and_no_identity_in_packet(self):
        fd = os.memfd_create("private", 0)
        self.addCleanup(os.close, fd)
        os.set_inheritable(fd, True)
        script = (f"assert not os.path.exists('/proc/self/fd/{fd}')\n"
                  "assert 'PAOS_PRIVATE_TEST' not in os.environ\n"
                  "assert raw == b'{\"op\":\"service.list\"}'\n"
                  "s.send(packet)")
        with patch.dict(os.environ, PAOS_PRIVATE_TEST="sentinel"):
            result, dispatch = self._substitute(script)
        self.assertEqual(result, _OK)
        dispatch.assert_called_once_with("alpha", _LIST)

    def test_different_sender_pid_on_same_socket_is_rejected(self):
        # A fork inherits the socket and UID/GID, but cannot represent its parent.
        # 子进程继承套接字与用户组身份，不能代替指定的父进程提交。
        result, dispatch = self._substitute(
            "if os.fork() == 0:\n    s.send(packet)\n    os._exit(0)\nos.wait()")
        self.assertFalse(result["ok"])
        dispatch.assert_not_called()

    def test_uid_gid_mismatch(self):
        for field in ("getuid", "getgid"):
            with patch.object(peer.os, field, return_value=getattr(os, field)() + 1):
                result, dispatch = self._substitute("s.send(packet)")
            self.assertFalse(result["ok"])
            dispatch.assert_not_called()

    def test_fail_closed_for_control_and_packet_faults(self):
        scripts = ("pass", "s.send(packet);sys.exit(2)", "s.send(packet);s.send(packet)",
                   "s.send(packet);s.send(b'')", "s.send(packet+b'x'*256)",
                   "s.send(b'DP1 {\"op\":\"task.run\",\"id\":1}')",
                   "s.sendmsg([packet],[(socket.SOL_SOCKET,socket.SCM_RIGHTS,struct.pack('i',1))])")
        for script in scripts:
            with self.subTest(script=script):
                result, dispatch = self._substitute(script)
                self.assertFalse(result["ok"])
                dispatch.assert_not_called()

    def test_stalled_sender_killed_before_dispatch(self):
        for script in ("", "s.send(packet)\n", "s.send(packet)\ns.close()\n"):
            result, dispatch = self._substitute(script + "import time;time.sleep(60)", timeout=.25)
            self.assertEqual(result, dict(ok=False, error="timeout"))
            dispatch.assert_not_called()

    def test_dispatch_lost_receipt_is_not_replayed(self):
        dispatch = Mock(side_effect=TimeoutError("private"))
        self.assertEqual(peer.invoke("beta", _RUN, dispatch), dict(ok=False, error="uncertain"))
        dispatch.assert_called_once_with("beta", _RUN)
