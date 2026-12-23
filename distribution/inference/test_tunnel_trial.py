"""Offline tunnel and task checks. / 离线隧道与任务检查。"""
from contextlib import nullcontext
import http.client
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import os
import socket
import ssl
import sys
import threading
import time
import unittest
from unittest.mock import Mock, patch

from . import tunnel_trial as t


ROUTE = t.Route("https://api.example.org/v1/chat/completions", 7897)
MODEL = "Qwen3.7-Plus"
PIN = "a" * 64


class Trial(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve() / "attempt"
        self.key = Mock(return_value="synthetic")
        self.call = self.enterContext(patch.object(t.p, "_exchange"))
        self.packet = dict(model=MODEL, choices=[dict(index=0, finish_reason="stop",
                                         message=dict(role="assistant", content="review_memory"))],
                           usage=dict(prompt_tokens=42, completion_tokens=1, total_tokens=43))
        self.call.return_value = json.dumps(self.packet).encode()
        self.digest = t.approval_digest(ROUTE, MODEL, PIN, self.root)

    def invoke(self):
        return t.run_once(ROUTE, MODEL, PIN, self.root, self.key, approval=self.digest)

    def test_connect(self):
        sock = Mock()
        sock.recv.side_effect = [bytes([x]) for x in b"HTTP/1.1 200 OK\r\n\r\n"]
        t._connect(sock, ROUTE.host(), time.monotonic() + 3)
        sock.sendall.assert_called_once_with(
            b"CONNECT api.example.org:443 HTTP/1.1\r\nHost: api.example.org:443\r\n\r\n")

    def test_reject_bad_proxy(self):
        for reply in [b"HTTP/1.1 407", b"HTTP/1.1 302", b"HTTP/1.1 200\r\nContent-Length: 1",
                      b"HTTP/1.1 200\r\nTransfer-Encoding: chunked", b"x" * 4097]:
            sock = Mock()
            sock.recv.side_effect = [bytes([x]) for x in reply + b"\r\n\r\n"]
            with self.assertRaises(t.p.ProviderError):
                t._connect(sock, ROUTE.host(), time.monotonic() + 5)

    def test_explicit_route(self):
        with patch.object(t, "_channel") as connect:
            for route, model, pin, path in [
                    (t.Route(ROUTE.endpoint, 8000), MODEL, PIN, self.root),
                    (t.Route(ROUTE.endpoint, True), MODEL, PIN, self.root),
                    (t.Route("https://127.0.0.1/v1/chat/completions", 8080), MODEL, PIN, self.root),
                    (ROUTE, MODEL, "b"*64, self.root), (ROUTE, MODEL, PIN, self.root.parent),
                    (ROUTE, "other", PIN, self.root)]:
                with self.assertRaises(ValueError):
                    t.run_once(route, model, pin, path, self.key, approval=self.digest)
            connect.assert_not_called()
            self.key.assert_not_called()

    def test_changed_cert(self):
        with patch.object(t, "_channel", return_value=nullcontext((None, "b"*64))):
            self.assertEqual(self.invoke(), dict(state="NOT_SENT", phase="certificate"))
        self.key.assert_not_called()
        self.call.assert_not_called()

    def test_double_failure_does_not_chain_secrets(self):
        self.key.side_effect = ValueError("synthetic-sensitive")
        with patch.object(t, "_channel", return_value=nullcontext((None, PIN))), \
                patch.object(t, "_write", side_effect=[None, OSError("disk error")]):
            result = self.invoke()
        self.assertEqual(result, dict(state="NOT_SENT", phase="credential", failure_recorded=False))
        self.call.assert_not_called()
        with self.assertRaises(FileExistsError):
            self.invoke()

    def test_no_retry(self):
        self.call.side_effect = OSError("synthetic")
        with patch.object(t, "_channel", return_value=nullcontext((None, PIN))):
            self.assertEqual(self.invoke(), dict(state="UNCERTAIN", phase="https"))
            with self.assertRaises(FileExistsError):
                self.invoke()
        self.call.assert_called_once()
        for item in self.root.iterdir():
            self.assertNotIn("synthetic", item.read_text())

    def test_unexpected_advice(self):
        self.packet["choices"][0]["message"]["content"] = "monitor"
        self.call.return_value = json.dumps(self.packet).encode()
        with patch.object(t, "_channel", return_value=nullcontext((None, PIN))):
            self.assertEqual(self.invoke()["phase"], "policy")
        self.assertFalse((self.root / "result.json").exists())

    def test_success(self):
        with patch.object(t, "_channel", return_value=nullcontext((None, PIN))):
            result = self.invoke()
        self.assertEqual(result["state"], "DONE")
        self.assertEqual(result["result"], dict(free_mib=256, shortfall_mib=256, decision="defer"))
        self.assertEqual(json.loads((self.root / "result.json").read_text()), result)
        body = json.loads(self.call.call_args.args[5])
        self.assertEqual(body["messages"][1]["content"], "Available memory: low")
        self.assertFalse(body["enable_thinking"])
        self.assertEqual(body["max_tokens"], 32)

    def test_status(self):
        self.packet["choices"][0]["message"].update(content="system", vendor_id=1)
        self.call.return_value = json.dumps(self.packet).encode()
        digest = t.approval_digest(ROUTE, MODEL, PIN, self.root.as_posix(), "status")
        with patch.object(t, "_channel", return_value=nullcontext((None, PIN))):
            result = t.run_once(ROUTE, MODEL, PIN, self.root, self.key,
                                approval=digest, pressure="status")
        self.assertIn(result["result"]["storage"], ("ready", "low"))
        self.assertEqual(result["action"], "system")
        self.assertEqual(json.loads(self.call.call_args.args[5])["messages"][1]["content"],
                         "Show system storage status.")

    def test_wrong_model_and_active_fields(self):
        for change in [{"tool_calls": [{}]}, {"function_call": {}}, {"refusal": "no"},
                       {"reasoning": "unexpected"}, {"content": "monitor; run"}]:
            message = self.packet["choices"][0]["message"].copy()
            self.packet["choices"][0]["message"].update(change)
            with self.assertRaises(ValueError):
                t._decode(json.dumps(self.packet).encode(), MODEL, t.p.MemoryReply)
            self.packet["choices"][0]["message"] = message
        with self.assertRaises(ValueError):
            t._decode(json.dumps(self.packet).encode(), "other", t.p.MemoryReply)


@unittest.skipUnless(sys.platform == "linux" and os.geteuid() != 0, "unprivileged Linux lab")
class Loopback(unittest.TestCase):
    def exercise(self, trusted):
        from .test_report_tls import _contexts

        authorities = []
        leaves = []
        server, _ = _contexts(authorities, leaves)
        listener = self.enterContext(socket.socket())
        listener.bind(("127.0.0.1", 0))
        listener.settimeout(5)
        listener.listen(1)
        route = t.Route(ROUTE.endpoint, listener.getsockname()[1])
        root = Path(self.enterContext(TemporaryDirectory())).resolve() / "attempt"
        observed = []

        def serve():
            conn, _ = listener.accept()
            with conn:
                conn.settimeout(5)
                header = bytearray()
                while not header.endswith(b"\r\n\r\n") and len(header) < 512:
                    part = conn.recv(1)
                    if not part:
                        return
                    header.extend(part)
                observed.append(bytes(header))
                conn.sendall(b"HTTP/1.1 200 Connection established\r\n\r\n")
                try:
                    channel = server.wrap_socket(conn, server_side=True)
                except ssl.SSLError:
                    observed.append("denied")
                    return
                with channel, channel.makefile("rb") as stream:
                    observed.append(stream.readline())
                    headers = http.client.parse_headers(stream)
                    observed.append(headers["Authorization"] == "Bearer synthetic")
                    request = json.loads(stream.read(int(headers["Content-Length"])))
                    observed.append(request["model"])
                    body = json.dumps(dict(model=MODEL, choices=[dict(index=0, finish_reason="stop",
                                      message=dict(role="assistant", content="system", metadata={}))],
                                      usage=dict(prompt_tokens=71, completion_tokens=1))).encode()
                    channel.sendall(b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\n"
                                    b"Content-Length: %d\r\n\r\n" % len(body) + body)

        def load(context):
            if trusted:
                context.load_verify_locations(cadata=authorities[0])

        with patch.object(ssl.SSLContext, "load_default_certs", load), \
                patch.object(socket, "getaddrinfo", side_effect=AssertionError) as dns:
            thread = threading.Thread(target=serve, daemon=True)
            thread.start()
            key = Mock(return_value="synthetic")
            if trusted:
                # Inspect the generated leaf without sending an HTTP request.
                # 从临时证书直接计算摘要，不发额外请求。
                pin = t.sha256(leaves[0]).hexdigest()
            else:
                pin = PIN
            result = t.run_once(route, MODEL, pin, root, key, pressure="status",
                                approval=t.approval_digest(route, MODEL, pin, root, "status"))
            thread.join(6)
            self.assertFalse(thread.is_alive())
            dns.assert_not_called()
        self.assertEqual(observed[0], b"CONNECT api.example.org:443 HTTP/1.1\r\nHost: api.example.org:443\r\n\r\n")
        if trusted:
            self.assertEqual(result["state"], "DONE")
            self.assertEqual(observed[1:], [b"POST /v1/chat/completions HTTP/1.1\r\n", True, MODEL])
        else:
            self.assertEqual(result["state"], "NOT_SENT")
            self.assertEqual(observed[1:], ["denied"])
            key.assert_not_called()

    def test_real_tls(self):
        self.exercise(True)

    def test_untrusted(self):
        self.exercise(False)
