"""TLS over anonymous Unix streams only. / 仅使用匿名 Unix 流测试 TLS。"""
from concurrent.futures import ThreadPoolExecutor
import os
import socket
import ssl
import sys
import unittest
from unittest.mock import Mock, patch

from ..inference import guest_status, provider
from .alpha_fixture import fixture


@unittest.skipUnless(sys.platform == "linux" and os.geteuid() != 0, "unprivileged Linux lab")
class AlphaFixture(unittest.TestCase):
    def query(self, config, read_key, serve, *, denied=False):
        server, client = socket.socketpair(socket.AF_UNIX)
        with server, client, ThreadPoolExecutor(max_workers=1) as pool:
            task = pool.submit(serve, server)
            # Substitute only the guest transport. TLS, pin and HTTP remain real.
            # 仅替换来宾底层传输，真实执行 TLS、证书固定及 HTTP。
            with patch.object(guest_status, "socket") as transport, \
                    patch.object(socket.socket, "connect") as connect, \
                    patch.object(socket, "getaddrinfo", side_effect=AssertionError) as dns:
                transport.socket.return_value = client
                if denied:
                    with self.assertRaises(provider.ProviderError):
                        guest_status.query(**config, read_key=read_key)
                    with self.assertRaisesRegex(ValueError, "^status fixture rejected$") as failed:
                        task.result(timeout=5)
                    self.assertIsNone(failed.exception.__context__)
                else:
                    reply = guest_status.query(**config, read_key=read_key)
                    self.assertEqual(reply.label, "system")
                    self.assertIsNone(task.result(timeout=5))
                connect.assert_called_once_with(("10.0.2.100", 443))
                dns.assert_not_called()

    def consumed(self, serve):
        server, client = socket.socketpair(socket.AF_UNIX)
        with server, client:
            with self.assertRaises(ValueError):
                serve(server)
            self.assertEqual(server.fileno(), -1)

    def test_guest_status_once(self):
        with fixture() as (config, key, serve):
            self.assertEqual(set(config), {"host", "model", "pin", "ca_pem"})
            self.assertEqual(config["host"], "api.example.org")
            self.assertEqual(config["model"], "Qwen3.7-Plus")
            self.assertTrue(config["ca_pem"].isascii())
            ssl.PEM_cert_to_DER_cert(config["ca_pem"])
            read = Mock(return_value=key)
            self.query(config, read, serve)
            read.assert_called_once_with()
            self.consumed(serve)

    def test_fresh_credentials_and_expiry(self):
        with fixture() as (first, token, closed):
            pass
        self.consumed(closed)
        with fixture() as (second, key, serve):
            for field in ("ca_pem", "pin"):
                self.assertNotEqual(first[field], second[field])
            self.assertFalse(key == token)
            self.query(second, lambda: token, serve, denied=True)
            self.consumed(serve)

    def test_wrong_pin_stops_before_credential(self):
        with fixture() as (config, _, serve):
            read = Mock()
            self.query(dict(config, pin="0" * 64), read, serve, denied=True)
            read.assert_not_called()

    def test_reject_changed_sample_or_model(self):
        for sample, model in (("Show system storage status!", "Qwen3.7-Plus"),
                              ("Show system storage status.", "Other")):
            with self.subTest(model=model), fixture() as (config, key, serve):
                body = provider._payload(model, key, sample, 32, provider.SYSTEM)
                with patch.object(provider, "_payload", return_value=body):
                    self.query(config, lambda: key, serve, denied=True)
                self.consumed(serve)

    def test_non_stream_burns_attempt(self):
        with fixture() as (_, _, serve):
            server, client = socket.socketpair(socket.AF_UNIX, socket.SOCK_DGRAM)
            with server, client, self.assertRaises(ValueError):
                serve(server)
            self.consumed(serve)
