"""Synthetic TLS and transport only. / 只使用合成 TLS 与传输替身。"""

from hashlib import sha256
import json
import socket
import ssl
import unittest
from unittest.mock import MagicMock, Mock, patch

from . import guest_status as guest, provider


_HOST = "api.example.org"
_MODEL = "sample"
_LEAF = b"synthetic leaf"
_PIN = sha256(_LEAF).hexdigest()
_CA = b"-----BEGIN CERTIFICATE-----\nfixture\n-----END CERTIFICATE-----\n"


def _packet(model=_MODEL, label="system", tokens=1, **extra):
    choice = dict(index=0, finish_reason="stop",
                  message=dict(role="assistant", content=label, **extra))
    return json.dumps(dict(model=model, choices=[choice],
                           usage=dict(prompt_tokens=34, completion_tokens=tokens))).encode()


class GuestStatus(unittest.TestCase):
    def setUp(self):
        dns = self.enterContext(patch.object(socket, "getaddrinfo", side_effect=AssertionError))
        self.addCleanup(dns.assert_not_called)
        self.socket = self.enterContext(patch.object(socket, "socket"))
        self.raw = self.socket.return_value.__enter__.return_value
        self.context = self.enterContext(patch.object(ssl, "SSLContext"))
        self.ctx = self.context.return_value
        self.ctx.verify_mode = ssl.CERT_REQUIRED
        self.ctx.check_hostname = True
        self.ctx.keylog_filename = None
        self.tls = self.ctx.wrap_socket.return_value.__enter__.return_value
        self.tls.getpeercert.return_value = _LEAF
        self.key = Mock(return_value="synthetic")
        self.exchange = self.enterContext(patch.object(provider, "_exchange", return_value=_packet()))

    def invoke(self, **overrides):
        options = dict(host=_HOST, model=_MODEL, pin=_PIN, ca_pem=_CA, read_key=self.key)
        return guest.query(**dict(options, **overrides))

    def denied(self, phase, **overrides):
        with self.assertRaises(provider.ProviderError) as raised:
            self.invoke(**overrides)
        self.assertEqual(raised.exception.args, (phase,))
        self.assertIsNone(raised.exception.__context__)
        self.assertIsNone(raised.exception.__cause__)

    def test_one_direct_channel_and_exact_request(self):
        calls = MagicMock()
        calls.attach_mock(self.tls.getpeercert, "leaf")
        calls.attach_mock(self.key, "read")
        calls.attach_mock(self.exchange, "post")
        self.exchange.return_value = _packet(label=" system\n")
        self.assertEqual(self.invoke(), provider.Reply("system", 34, 1))
        self.assertEqual([c[0] for c in calls.mock_calls], ["leaf", "read", "post"])
        self.socket.assert_called_once_with(socket.AF_INET, socket.SOCK_STREAM)
        self.raw.connect.assert_called_once_with(("10.0.2.100", 443))
        self.raw.sendall.assert_not_called()
        self.context.assert_called_once_with(ssl.PROTOCOL_TLS_CLIENT)
        self.assertFalse(self.ctx.hostname_checks_common_name)
        self.assertEqual(self.ctx.minimum_version, ssl.TLSVersion.TLSv1_2)
        self.ctx.load_verify_locations.assert_called_once_with(cadata=_CA.decode())
        self.ctx.load_default_certs.assert_not_called()
        self.ctx.wrap_socket.assert_called_once_with(self.raw, server_hostname=_HOST)
        self.tls.getpeercert.assert_called_once_with(binary_form=True)
        args = self.exchange.call_args.args
        self.assertEqual(args[:4], (self.tls, _HOST, 443, "/v1/chat/completions"))
        self.assertEqual(json.loads(args[5]), dict(model=_MODEL, stream=False, temperature=0,
                         max_tokens=32, messages=[dict(role="system", content=provider.SYSTEM),
                         dict(role="user", content="Show system storage status.")]))

    def test_bad_route_or_ca_never_connects(self):
        for changes in (dict(host="127.0.0.1"), dict(host=_HOST+":443"), dict(host=_HOST+"/path"),
                        dict(host="a.local"), dict(pin=_PIN.upper()), dict(model="bad model"),
                        dict(ca_pem=""), dict(ca_pem=b"x" * 1048577), dict(read_key=None)):
            self.denied("config", **changes)
        self.ctx.load_verify_locations.side_effect = ssl.SSLError("private")
        self.denied("config", ca_pem=_CA.decode())
        self.socket.assert_not_called()
        self.key.assert_not_called()

    def test_unsafe_context(self):
        for field, value in (("verify_mode", ssl.CERT_NONE), ("check_hostname", False),
                             ("keylog_filename", "private")):
            with patch.object(self.ctx, field, value):
                self.denied("config")
        self.socket.assert_not_called()
        self.key.assert_not_called()

    def test_transport_and_trust_fail_before_credential(self):
        self.raw.connect.side_effect = TimeoutError("private")
        self.denied("tunnel")
        self.raw.connect.side_effect = None
        self.ctx.wrap_socket.side_effect = ssl.SSLCertVerificationError("private")
        self.denied("certificate")
        self.ctx.wrap_socket.side_effect = None
        self.denied("certificate", pin="0"*64)
        self.tls.getpeercert.return_value = b""
        self.denied("certificate", pin=sha256(b"").hexdigest())
        self.key.assert_not_called()
        self.exchange.assert_not_called()

    def test_credential_and_deadline_fail_closed(self):
        self.key.side_effect = [OSError("private"), "invalid value", "synthetic"]
        self.denied("credential")
        self.denied("credential")
        with patch.object(guest.time, "monotonic", side_effect=[0, 1, 2, 3, 26]):
            self.denied("credential")
        self.exchange.assert_not_called()

    def test_no_retry_and_no_exception_chain(self):
        self.exchange.side_effect = OSError("private")
        self.denied("https")
        self.exchange.assert_called_once()
        self.key.assert_called_once_with()
        self.socket.assert_called_once()
        self.ctx.wrap_socket.return_value.__exit__.assert_called_once()

    def test_exact_response_model_label_and_usage(self):
        for packet in (_packet(model="Sample"), _packet(label="system private"), b"private",
                       _packet(tool_calls=[{}]), _packet(tokens=33), _packet(tokens=True)):
            self.exchange.return_value = packet
            self.denied("response")
        for label in ("task", "service", "unknown"):
            self.exchange.return_value = _packet(label=label)
            self.denied("policy")
