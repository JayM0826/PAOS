"""Synthetic isolated-service grants. / 独立服务模拟授权，无外发与真实凭据。"""
from contextlib import redirect_stdout, redirect_stderr
from io import StringIO
import unittest
from unittest.mock import Mock, patch

from . import credential, test_resident_query

_HOST = "llmapi.paratera.com"
_MODEL = "Qwen3.7-Plus"
_PIN = "a" * 64


class ServiceLease(unittest.TestCase):
    def setUp(self):
        self.channels = test_resident_query.GuestDocument()
        self.addCleanup(self.channels.doCleanups)
        self.channels.setUp()
        self.enterContext(patch.object(credential, "_disable_dumps"))
        for name, value in (("getresuid", (1102,) * 3), ("getresgid", (1102,) * 3),
                            ("geteuid", 1102), ("getegid", 1102), ("getgroups", [])):
            self.enterContext(patch.object(credential.os, name, return_value=value, create=True))

    def reject(self):
        output = StringIO()
        with redirect_stdout(output), redirect_stderr(output), self.assertRaises(
                credential.provider.ProviderError) as caught:
            credential.query(isolated=True)
        self.assertEqual(output.getvalue(), "")
        self.assertIsNone(caught.exception.__context__)
        self.assertEqual(str(caught.exception), "classification unavailable")
        self.channels.post.assert_not_called()

    def test_exact_identity_before_control(self):
        for name in ("getresuid", "getresgid"):
            for ids in ((1101, 1102, 1102), (1102, 1101, 1102), (1102, 1102, 0)):
                with self.subTest(name=name, ids=ids), patch.object(credential.os, name, return_value=ids):
                    self.reject()
        with patch.object(credential.os, "getgroups", return_value=[1101]):
            self.reject()
        self.channels.socket.assert_not_called()

    def test_single_release_after_tls(self):
        self.assertEqual(credential.query(isolated=True), credential.provider.Reply("system", 68, 1))
        self.channels.channel.sendall.assert_called_once_with(b"READY\n")
        self.channels.post.assert_called_once()
        self.assertIn(b"show memory", self.channels.post.call_args.args[5])

    def test_legacy_mode_refuses_isolated_service(self):
        with self.assertRaises(ValueError):
            credential.query()
        self.channels.socket.assert_not_called()

    def test_wrong_peer(self):
        self.channels.tls.getpeercert.return_value = b"other"
        self.reject()
        self.channels.channel.sendall.assert_not_called()

    def test_fetch_failure_redacted(self):
        self.channels.channel.recv.side_effect = [test_resident_query.frame(), OSError("synthetic")]
        self.reject()
        self.channels.channel.sendall.assert_called_once_with(b"READY\n")

    def test_peer_binding_and_single_spend(self):
        lease = credential._Lease(isolated=True)
        lease.bind_peer(_HOST, _MODEL, _PIN)
        with self.assertRaises(ValueError):
            lease.bind_peer(_HOST, _MODEL, _PIN)
        fetch = Mock()
        for pin in ("b" * 64, _PIN):
            with self.assertRaises(ValueError):
                lease.take(_HOST, _MODEL, fetch, pin=pin)
        fetch.assert_not_called()

    def test_revoke_or_fork_denies_before_fetch(self):
        fetch = Mock()
        lease = credential._Lease(isolated=True)
        lease.bind_peer(_HOST, _MODEL, _PIN)
        with patch.object(credential.os, "getpid", return_value=-1), self.assertRaises(ValueError):
            lease.take(_HOST, _MODEL, fetch, pin=_PIN)
        lease.revoke()
        with self.assertRaises(ValueError):
            lease.take(_HOST, _MODEL, fetch, pin=_PIN)
        fetch.assert_not_called()

    def test_service_identity_lost_during_fetch(self):
        lease = credential._Lease(isolated=True)
        lease.bind_peer(_HOST, _MODEL, _PIN)

        def fetch():
            credential.os.getgroups.return_value = [1101]
            return "synthetic"

        with self.assertRaises(ValueError):
            lease.take(_HOST, _MODEL, fetch, pin=_PIN)
        self.assertNotIn("synthetic", vars(lease).values())

    def test_deadline_cannot_be_extended_by_binding(self):
        fetch = Mock()
        with patch.object(credential.time, "monotonic_ns", side_effect=[0, 24_000_000_000, 25_000_000_000]):
            lease = credential._Lease(isolated=True)
            lease.bind_peer(_HOST, _MODEL, _PIN)
            with self.assertRaises(ValueError):
                lease.take(_HOST, _MODEL, fetch, pin=_PIN)
        fetch.assert_not_called()
