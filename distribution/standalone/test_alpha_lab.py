"""Offline relay checks without booting a VM. / 离线验证中继，不启动虚拟机。"""
import json
from pathlib import Path
import socket
import sys
import unittest
from unittest.mock import Mock, call, patch

from . import alpha_lab


_CONFIG = dict(host="api.example.org", model="Qwen3.7-Plus", pin="a" * 64, ca_pem="synthetic\n")
_WIRE = json.dumps(_CONFIG, separators=(",", ":")).encode("ascii") + b"\n"
_KEY = "synthetic-token"


class Control(unittest.TestCase):
    def test_fragmented_ready(self):
        conn = Mock()
        conn.recv.side_effect = [b"R", b"EA", b"DY", b"\n", b""]
        read = Mock(return_value=_KEY)
        alpha_lab._control(conn, _CONFIG, read)
        read.assert_called_once_with()
        self.assertEqual(conn.sendall.call_args_list, [call(_WIRE), call(b"synthetic-token\n")])

    def test_no_credential_before_complete_ready(self):
        for parts in ([b""], [b"READ", b""], [b"READY!"], [b"ready\n"]):
            with self.subTest(parts=parts):
                conn = Mock()
                conn.recv.side_effect = parts
                read = Mock()
                with self.assertRaises(ValueError):
                    alpha_lab._control(conn, _CONFIG, read)
                read.assert_not_called()
                conn.sendall.assert_called_once_with(_WIRE)

    def test_invalid_credentials_never_sent(self):
        for key in ("", None, b"token", "x" * 513, "a\nb", " x", "=", "a=b"):
            with self.subTest(kind=type(key).__name__):
                conn = Mock()
                conn.recv.side_effect = [b"READY\n", b""]
                read = Mock(return_value=key)
                with self.assertRaises(ValueError):
                    alpha_lab._control(conn, _CONFIG, read)
                read.assert_called_once_with()
                conn.sendall.assert_called_once_with(_WIRE)

    def test_second_request_has_no_second_response(self):
        conn = Mock()
        conn.recv.side_effect = [b"READY\n", b"R"]
        read = Mock(return_value=_KEY)
        with self.assertRaises(ValueError):
            alpha_lab._control(conn, _CONFIG, read)
        read.assert_called_once_with()
        self.assertEqual(conn.sendall.call_args_list, [call(_WIRE), call(b"synthetic-token\n")])


@unittest.skipUnless(sys.platform == "linux", "Linux Unix sockets")
class Relay(unittest.TestCase):
    def setUp(self):
        self.args = (Path("synthetic.img"), "b" * 64, Path("evidence"))
        self.read = Mock(return_value=_KEY)
        self.serve = Mock(side_effect=self.peer)
        self.vm = self.enterContext(patch.object(alpha_lab.alpha_vm, "run", side_effect=self.guest))
        self.result = dict(state="DONE", action="system")

    def peer(self, conn):
        if conn.recv(1) != b"?":
            raise ValueError("unexpected probe")
        conn.sendall(b"!")

    def guest(self, image, sha, evidence, tls, control, *, hold_open=False):
        self.assertEqual((image, sha, evidence), self.args)
        self.assertEqual(tls.parent, control.parent)
        self.assertEqual(tls.parent.stat().st_mode & 0o777, 0o700)
        with socket.socket(socket.AF_UNIX) as data, socket.socket(socket.AF_UNIX) as auth:
            data.settimeout(3)
            auth.settimeout(3)
            data.connect(str(tls))
            auth.connect(str(control))
            with auth.makefile("rb") as stream:
                self.assertEqual(stream.readline(1024), _WIRE)
                self.read.assert_not_called()
                data.sendall(b"?")
                if data.recv(1) == b"!":
                    auth.sendall(b"READY\n")
                    expected = b"" if self.read.side_effect else b"synthetic-token\n"
                    self.assertEqual(stream.readline(514), expected)
                    if hold_open:
                        # Keep the guest write end open beyond VM success.
                        # 来宾成功返回后仍持有控制通道写端。
                        self.enterContext(auth.dup())
        return self.result

    def relay(self):
        try:
            return alpha_lab.run(*self.args, _CONFIG, self.read, self.serve)
        finally:
            self.vm.assert_called_once()
            self.assertFalse(self.vm.call_args.args[-1].parent.exists())

    def test_both_channels_complete(self):
        self.assertIs(self.relay(), self.result)
        self.serve.assert_called_once()
        self.read.assert_called_once_with()

    def test_local_cancellation_cannot_supply_missing_guest_eof(self):
        self.vm.side_effect = lambda *args: self.guest(*args, hold_open=True)
        with self.assertRaisesRegex(ValueError, "^relay incomplete$"):
            self.relay()
        self.serve.assert_called_once()
        self.read.assert_called_once_with()

    def test_vm_result_cannot_mask_missing_channels(self):
        self.vm.side_effect = None
        self.vm.return_value = self.result
        with self.assertRaises(ValueError):
            self.relay()
        self.read.assert_not_called()
        self.serve.assert_not_called()

    def test_peer_failure_blocks_result(self):
        def fail(conn):
            conn.recv(1)
            raise RuntimeError(_KEY)

        self.serve.side_effect = fail
        with self.assertRaisesRegex(ValueError, "^relay incomplete$"):
            self.relay()
        self.read.assert_not_called()
        self.serve.assert_called_once()

    def test_credential_failure_blocks_result(self):
        self.read.side_effect = RuntimeError(_KEY)
        with self.assertRaisesRegex(ValueError, "^relay incomplete$"):
            self.relay()
        self.read.assert_called_once_with()
        self.serve.assert_called_once()

    def test_late_ready_after_vm_failure_cannot_read_credential(self):
        auth = self.enterContext(socket.socket(socket.AF_UNIX))
        auth.settimeout(3)

        def abort(image, sha, evidence, tls, control):
            auth.connect(str(control))
            with auth.makefile("rb") as stream:
                self.assertEqual(stream.readline(1024), _WIRE)
            raise RuntimeError("failed after config")

        self.vm.side_effect = abort
        with self.assertRaisesRegex(RuntimeError, "^failed after config$"):
            self.relay()
        try:
            auth.sendall(b"READY\n")
            self.assertEqual(len(auth.recv(1)), 0)
        except (BrokenPipeError, ConnectionResetError):
            pass
        self.read.assert_not_called()
        self.serve.assert_not_called()

    def test_vm_failure_propagates_without_retry(self):
        self.vm.side_effect = RuntimeError("failed boot")
        with self.assertRaisesRegex(RuntimeError, "failed boot"):
            self.relay()
        self.read.assert_not_called()
        self.serve.assert_not_called()
