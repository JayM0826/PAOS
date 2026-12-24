"""Disposable loopback TLS and synthetic pipes. No external routing or real key.
仅使用临时回环 TLS 与合成管道，不接入公网或真实密钥。
"""
from contextlib import redirect_stdout, redirect_stderr
from io import StringIO
import json
import os
from pathlib import Path
import socket
import sys
from tempfile import TemporaryFile
import threading
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from . import credential, native_transport as native
from ..standalone import alpha_fixture


# Only parsed and compared. The test socket can connect only to the local listener.
# 此地址仅用于解析和比对，测试套接字只能连接本地监听器。
_IP = "1.1.1.1"
_KEY = "synthetic-test"
_HOST = "llmapi.paratera.com"


@unittest.skipUnless(sys.platform == "linux", "Linux pipe / Linux 管道")
class Native(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(credential, "_disable_dumps"))
        self.uid = self.enterContext(patch.object(os, "getresuid", return_value=(1102,) * 3))
        self.enterContext(patch.object(os, "getresgid", return_value=(1102,) * 3))
        self.enterContext(patch.object(os, "getgroups", return_value=[]))
        self.relay = self.enterContext(patch.object(credential.resident_query, "_attempt"))

    def tearDown(self):
        self.relay.assert_not_called()

    def pipe(self, data):
        rd, wr = os.pipe()
        with os.fdopen(wr, "wb") as stream:
            stream.write(data)
        return rd

    def reject(self, fd, isolated=True):
        out = StringIO()
        with redirect_stdout(out), redirect_stderr(out), self.assertRaises(ValueError) as caught:
            credential.query(isolated=isolated, native_fd=fd)
        self.assertIsNone(caught.exception.__context__)
        self.assertNotIn(_KEY, str(caught.exception))
        self.assertEqual(out.getvalue(), "")
        self.assertRaises(OSError, os.fstat, fd)

    def test_only_anonymous_read_end(self):
        with TemporaryFile() as file:
            self.reject(os.dup(file.fileno()))
        rd, wr = os.pipe()
        try:
            self.reject(wr)
        finally:
            os.close(rd)
        left, right = socket.socketpair()
        with left, right as unused:
            self.reject(os.dup(unused.fileno()))

    def test_invalid_addresses_bad_pin_and_unexpected_fields(self):
        base = dict(ip=_IP, pin="a"*64, ca_pem="fixture")
        with patch.object(native, "socket") as sockets, patch.object(native.guest_status, "_context") as tls:
            for ip in ("127.0.0.1", "10.0.2.100", "192.168.0.1", "169.254.1.1", "224.0.0.1",
                       "198.18.0.1", "0.0.0.0", "::1", "host.invalid", "001.1.1.1", 0):
                self.reject(self.pipe(json.dumps(dict(base, ip=ip)).encode() + b"\n"))
            for cfg in (dict(base, pin="A"*64), dict(base, host=_HOST), dict(base, model="x"),
                        {"ip": _IP}, None, []):
                self.reject(self.pipe(json.dumps(cfg).encode() + b"\n"))
            self.reject(self.pipe(b'{"ip":"1.1.1.1","ip":"1.1.1.1"}' + b"\n"))
            self.reject(self.pipe(b"bad\r\n"))
            self.reject(self.pipe(b"no delimiter"))
            tls.assert_not_called()
            sockets.socket.assert_not_called()

    def test_refuse_nonisolated_or_wrong_owner_before_read(self):
        for isolated in (False, True):
            self.uid.return_value = (1101,) * 3
            fd = self.pipe(b"unused")
            with os.fdopen(os.dup(fd), "rb") as audit:
                self.reject(fd, isolated)
                self.assertEqual(audit.read(), b"unused")

    def test_malformed_and_duplicate_values(self):
        for frame in (b"\n", b"bad key\n", b"a"*513+b"\n", b"x\nx\n", b"x\r\n", b"x"):
            with os.fdopen(self.pipe(frame), "rb") as source, self.assertRaises(ValueError):
                native._key(source.fileno(), time.monotonic()+2)

    @unittest.skipUnless(Path("/usr/bin/openssl").is_file() and getattr(os, "geteuid", lambda: 0)() != 0,
                         "Unprivileged TLS lab / 非特权 TLS 台架")
    def test_real_tls_release_only_after_host_chain_and_leaf(self):
        for failure in ("", "pin", "name", "chain"):
            with self.subTest(failure=failure):
                self.loopback(failure)

    def loopback(self, failure):
        server, config = alpha_fixture._identity("other.invalid" if failure == "name" else _HOST)
        if failure == "name":
            server.sni_callback = None
        wire = dict(ip=_IP, pin="0"*64 if failure == "pin" else config["pin"], ca_pem=config["ca_pem"])
        if failure == "chain":
            wire["ca_pem"] = alpha_fixture._identity(_HOST)[1]["ca_pem"]
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            listener.listen(1)
            listener.settimeout(5)
            result = []
            calls = []
            local = listener.getsockname()

            class LocalSocket(socket.socket):
                def connect(self, addr):
                    calls.append(addr)
                    return super().connect(local)

            def serve():
                try:
                    with listener.accept()[0] as conn:
                        conn.settimeout(5)
                        with server.wrap_socket(conn, server_side=True) as tls:
                            if failure:
                                result.append(tls.recv(1))
                            else:
                                alpha_fixture._respond(tls, _KEY, time.monotonic()+5,
                                                       _HOST, alpha_fixture._body("show memory"))
                                result.append("ok")
                except OSError:
                    result.append("closed")

            thread = threading.Thread(target=serve)
            thread.start()
            transport = SimpleNamespace(socket=LocalSocket, AF_INET=socket.AF_INET,
                                        SOCK_STREAM=socket.SOCK_STREAM)
            fd = self.pipe((json.dumps(wire)+"\n"+_KEY+"\n").encode("ascii"))
            with os.fdopen(os.dup(fd), "rb") as audit, patch.object(native, "socket", transport):
                if failure:
                    self.reject(fd)
                    self.assertEqual(audit.read(), (_KEY+"\n").encode("ascii"))
                else:
                    reply = credential.query(isolated=True, native_fd=fd)
                    self.assertEqual(reply, native.provider.Reply("system", 48, 1))
                    self.assertEqual(audit.read(), b"")
                    self.assertRaises(OSError, os.fstat, fd)
            thread.join(6)
            self.assertFalse(thread.is_alive())
            self.assertEqual(calls, [(_IP, 443)])
            self.assertIn(result, ([b""], ["closed"]) if failure else (["ok"],))
