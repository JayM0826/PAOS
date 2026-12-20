"""Offline tests over local socket pairs. / 用本地套接字对离线检查。"""

from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
import json
from pathlib import Path
import shutil
import socket
import ssl
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from distribution.fabric import enroll, trust


class EnrollmentTests(unittest.TestCase):
    def test_no_creation_without_explicit_consent(self):
        with TemporaryDirectory() as scratch:
            dest = Path(scratch) / "identities"
            for approval in (None, False, 1, "yes"):
                with self.subTest(approval=approval), self.assertRaises(PermissionError):
                    enroll.provision(dest, approve=approval)
                self.assertFalse(dest.exists())

    def test_never_overwrite_or_follow_directory_link(self):
        with TemporaryDirectory() as scratch:
            dest = Path(scratch) / "identities"
            dest.mkdir(mode=0o700)
            link = Path(scratch) / "link"
            link.symlink_to(dest, target_is_directory=True)
            with self.assertRaises(PermissionError):
                enroll.provision(link, approve=True)
            dest.chmod(0o755)
            with self.assertRaises(PermissionError):
                enroll.provision(dest, approve=True)
            dest.chmod(0o700)
            (dest / "keep").write_bytes(b"data")
            with self.assertRaises(PermissionError):
                enroll.provision(dest, approve=True)
            self.assertEqual((dest / "keep").read_bytes(), b"data")

    def test_ephemeral_ca_removed_on_failure(self):
        with TemporaryDirectory() as scratch:
            original = subprocess.run

            def fail_after_ca(args, **kwargs):
                if "-CA" in args:
                    raise subprocess.TimeoutExpired("openssl", 10)
                return original(args, **kwargs)

            with patch.object(subprocess, "run", side_effect=fail_after_ca), \
                    self.assertRaises(subprocess.TimeoutExpired):
                enroll.provision(Path(scratch), approve=True)
            self.assertEqual(list(Path(scratch).iterdir()), [])


class PeerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        stack = ExitStack()
        cls.addClassCleanup(stack.close)
        cls.domain = Path(stack.enter_context(TemporaryDirectory()))
        cls.other = Path(stack.enter_context(TemporaryDirectory()))
        for path in (cls.domain, cls.other):
            enroll.provision(path, approve=True)

    def setUp(self):
        self.desktop = trust.Trust("desktop", self.domain / "desktop")
        self.edge = trust.Trust("edge", self.domain / "edge")
        self.server = trust.Trust("server", self.domain / "server")

    def connect(self, client, server, remote, local="desktop", *, denied=False):
        left, right = socket.socketpair()
        self.addCleanup(left.close)
        self.addCleanup(right.close)
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = [pool.submit(client.client, left, remote),
                       pool.submit(server.server, right, local)]
            if denied:
                for job in results:
                    with self.assertRaises(OSError):
                        channel = job.result()
                        self.addCleanup(channel.close)
                return
            channels = []
            for job in results:
                channel = job.result()
                self.addCleanup(channel.close)
                channels.append(channel)
            return channels

    def test_private_three_devices_no_issuer_key(self):
        self.assertEqual({p.name for p in self.domain.iterdir()}, set(trust.PEERS))
        for role in trust.PEERS:
            self.assertEqual({p.name for p in (self.domain / role).iterdir()},
                             {"peer.key", "peer.crt", "ca.crt", "pins.json"})
            self.assertNotEqual((self.domain / role / "peer.crt").read_bytes(),
                                (self.other / role / "peer.crt").read_bytes())

    def test_fresh_authenticated_reconnect_and_application_data(self):
        for term in range(2):
            for role, peer in (("edge", self.edge), ("server", self.server)):
                with self.subTest(term=term, role=role):
                    left, right = self.connect(self.desktop, peer, role)
                    with left, right:
                        for channel in (left, right):
                            self.assertEqual(channel.version(), "TLSv1.3")
                            self.assertFalse(channel.session_reused)
                            self.assertEqual(channel.context.verify_mode, ssl.CERT_REQUIRED)
                            self.assertEqual(channel.context.cert_store_stats()["x509_ca"], 1)
                        self.assertTrue(left.context.check_hostname)
                        self.assertEqual(right.context.num_tickets, 0)
                        left.sendall(b"sample")
                        self.assertEqual(right.recv(32), b"sample")
                        right.sendall(b"ok")
                        self.assertEqual(left.recv(32), b"ok")

    def test_unapproved_roles_and_unknown_claims(self):
        self.connect(self.server, self.edge, "edge", "server", denied=True)
        for role in (None, [], "Desktop", "micro", "desktop", "../server"):
            with self.subTest(role=role):
                self.assertFalse(self.desktop.allowed(role))
                self.connect(self.desktop, self.edge, role, denied=True)

    def test_foreign_issuer_same_role(self):
        wrong = trust.Trust("edge", self.other / "edge")
        self.connect(self.desktop, wrong, "edge", denied=True)

    def test_same_ca_wrong_server_and_client_even_with_substituted_pin(self):
        self.desktop._pins["edge"] = self.desktop._pins["server"]
        self.connect(self.desktop, self.server, "edge", denied=True)
        self.connect(self.server, self.desktop, "desktop", "edge", denied=True)

    def test_server_and_client_require_exact_peer_pin(self):
        for side, role in ((self.desktop, "edge"), (self.edge, "desktop")):
            with self.subTest(side=role), patch.dict(side._pins, {role: "0" * 64}):
                self.connect(self.desktop, self.edge, "edge", denied=True)

    def test_missing_client_certificate_cannot_open_channel(self):
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        ctx.load_verify_locations(cafile=self.domain / "desktop" / "ca.crt")
        self.desktop._client = ctx
        self.connect(self.desktop, self.edge, "edge", denied=True)

    def test_unconfirmed_peer_never_returns_application_socket(self):
        send = ssl.SSLSocket.sendall

        def wrong_ack(channel, data):
            if data == b"S":
                send(channel, b"C")
            else:
                send(channel, b"S")

        with patch.object(ssl.SSLSocket, "sendall", wrong_ack):
            self.connect(self.desktop, self.server, "server", denied=True)

    def test_revoked_while_acknowledging(self):
        send = ssl.SSLSocket.sendall

        def revoke(channel, data):
            if data == b"C":
                self.desktop.revoke("edge")
            send(channel, data)

        with patch.object(ssl.SSLSocket, "sendall", revoke):
            self.connect(self.desktop, self.edge, "edge", denied=True)
        self.assertFalse(self.desktop.allowed("edge"))

    def test_version_downgrade_denied(self):
        ctx = self.edge._server
        ctx.minimum_version = ctx.maximum_version = ssl.TLSVersion.TLSv1_2
        self.connect(self.desktop, self.edge, "edge", denied=True)

    def test_private_material_preflight(self):
        with TemporaryDirectory() as scratch:
            folder = Path(scratch) / "desktop"
            shutil.copytree(self.domain / "desktop", folder)
            with self.assertRaises(PermissionError):
                trust.Trust("edge", folder)
            key = folder / "peer.key"
            key.chmod(0o644)
            with self.assertRaises(PermissionError):
                trust.Trust("desktop", folder)
            key.unlink()
            key.symlink_to(self.domain / "desktop" / "peer.key")
            with self.assertRaises(PermissionError):
                trust.Trust("desktop", folder)

    def test_reject_incomplete_or_ambiguous_pairing(self):
        with TemporaryDirectory() as scratch:
            folder = Path(scratch) / "desktop"
            shutil.copytree(self.domain / "desktop", folder)
            pins = folder / "pins.json"
            raw = pins.read_text(encoding="ascii")
            data = json.loads(raw)
            for invalid in (raw.replace('"peers":', '"peers": {}, "peers":'),
                            json.dumps({**data, "peers": {}}, sort_keys=True),
                            json.dumps({**data, "local": ["desktop", "0" * 64]}, sort_keys=True)):
                pins.write_text(invalid, encoding="ascii")
                with self.assertRaises(PermissionError):
                    trust.Trust("desktop", folder)

    def test_terminal_revoke_closes_active_links_and_rejects_reconnect(self):
        left, _ = self.connect(self.desktop, self.edge, "edge")
        other, _ = self.connect(self.desktop, self.edge, "edge")
        self.desktop.revoke("edge")
        self.desktop.revoke("edge")
        self.assertFalse(self.desktop.allowed("edge"))
        self.assertEqual((left.fileno(), other.fileno()), (-1, -1))
        self.connect(self.desktop, self.edge, "edge", denied=True)
        self.connect(self.edge, self.desktop, "desktop", "edge", denied=True)
        self.connect(self.desktop, self.server, "server")

    def test_stalled_handshake_closes_socket(self):
        left, right = socket.socketpair()
        with left, right:
            left.settimeout(0.02)
            with self.assertRaises(TimeoutError):
                self.desktop.client(left, "server")
            self.assertEqual(left.fileno(), -1)


if __name__ == "__main__":
    unittest.main()
