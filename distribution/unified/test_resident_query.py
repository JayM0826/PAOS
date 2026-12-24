"""In-memory guest channel checks only. / 仅用内存替身验证来宾通道。"""
from contextlib import redirect_stderr, redirect_stdout
from hashlib import sha256
from io import StringIO
import json
import unittest
from unittest.mock import MagicMock, patch

from . import resident_query as client


_CONFIG = dict(host="llmapi.paratera.com", model="Qwen3.7-Plus",
               pin=sha256(b"fixture").hexdigest(),
               ca_pem="-----BEGIN CERTIFICATE-----\nfixture\n-----END CERTIFICATE-----\n")


def frame(**changes):
    return json.dumps(dict(_CONFIG, **changes)).encode() + b"\n"


class GuestDocument(unittest.TestCase):
    def setUp(self):
        self.uid = self.enterContext(patch.object(client.os, "geteuid", return_value=1101, create=True))
        self.enterContext(patch.object(client.os, "getegid", return_value=1101, create=True))
        self.socket = self.enterContext(patch.object(client.socket, "socket"))
        self.control, self.raw = MagicMock(), MagicMock()
        self.socket.side_effect = [self.control, self.raw]
        self.channel = self.control.__enter__.return_value
        self.channel.recv.side_effect = [frame(), b"synthetic\n"]
        self.ctx = self.enterContext(patch.object(client.guest_status, "_context")).return_value
        self.tls = self.ctx.wrap_socket.return_value.__enter__.return_value
        self.tls.getpeercert.return_value = b"fixture"
        self.post = self.enterContext(patch.object(client.provider, "_exchange"))
        self.post.return_value = json.dumps({
            "model": _CONFIG["model"], "choices": [
                dict(index=0, finish_reason="stop", message=dict(role="assistant", content="system"))],
            "usage": dict(prompt_tokens=68, completion_tokens=1)
        }).encode()

    def reject(self, text="show memory"):
        out = StringIO()
        with redirect_stderr(out), redirect_stdout(out), self.assertRaises(client.provider.ProviderError) as exc:
            client.query(text)
        self.assertEqual(out.getvalue(), "")
        self.assertIsNone(exc.exception.__context__)
        self.assertNotIn("synthetic", str(exc.exception))

    def test_exact_document_post(self):
        self.assertEqual(client.query("show memory"), client.provider.Reply("system", 68, 1))
        self.channel.connect.assert_called_once_with(("10.0.2.101", 444))
        self.channel.sendall.assert_called_once_with(b"READY\n")
        stream = self.raw.__enter__.return_value
        stream.connect.assert_called_once_with(("10.0.2.100", 443))
        self.ctx.wrap_socket.assert_called_once_with(stream, server_hostname=_CONFIG["host"])
        self.post.assert_called_once()
        args = self.post.call_args.args
        self.assertEqual(args[:4], (self.tls, _CONFIG["host"], 443, "/v1/chat/completions"))
        self.assertEqual(json.loads(args[5]), dict(
            model=_CONFIG["model"], stream=False, temperature=0, enable_thinking=False, max_tokens=32,
            messages=[dict(role="system", content=client.provider.SYSTEM),
                      dict(role="user", content="show memory")]))

    def test_refuse_before_connect(self):
        for text in ("show memory\n", "private", b"show memory", None):
            self.reject(text)
        self.uid.return_value = 0
        self.reject()
        self.socket.assert_not_called()

    def test_wrong_target_no_credential(self):
        for bad in (frame(host="api.example.org"), frame(model="other"), frame(extra="synthetic")):
            self.socket.side_effect = [self.control]
            self.channel.recv.side_effect = [bad]
            self.reject()
        self.channel.sendall.assert_not_called()
        self.post.assert_not_called()

    def test_wrong_pin_no_credential(self):
        self.tls.getpeercert.return_value = b"other"
        self.reject()
        self.channel.sendall.assert_not_called()
        self.post.assert_not_called()

    def test_failure_never_retries_or_logs(self):
        self.post.side_effect = TimeoutError("synthetic")
        self.reject()
        self.post.assert_called_once()
        self.channel.sendall.assert_called_once_with(b"READY\n")

    def test_bad_credential_no_post(self):
        self.channel.recv.side_effect = [frame(), b"bad key\n"]
        self.reject()
        self.channel.sendall.assert_called_once_with(b"READY\n")
        self.post.assert_not_called()

    def test_unexpected_usage_rejected(self):
        self.post.return_value = self.post.return_value.replace(b'"prompt_tokens": 68', b'"prompt_tokens": 4097')
        self.reject()
        self.post.assert_called_once()
